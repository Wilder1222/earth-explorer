import * as T from 'three';
import {HDRLoader} from 'three/addons/loaders/HDRLoader.js';
import skyURL from './kloofendal_48d_partly_cloudy_puresky_1k.hdr?url';
import detailURL from './surface-detail.png?url';
import common from './optics.glsl?raw';
import lighting from './lighting.glsl?raw';
import temporal from './temporal.glsl?raw';
import output from './film.glsl?raw';
import {relative} from './fields.js';
import {RAD, R, smooth} from './stream.js';

// Encode world normals octahedrally. A separate attachment avoids exceeding
// WebGL2's 16 fragment sampler minimum on the streamed terrain shader.
const surface = `
layout(location=1) out vec4 properties;
void writeSurface(vec3 n,float r,float metal){
  n/=max(.000001,dot(abs(n),vec3(1.)));
  if(n.z<0.) n.xy=(1.-abs(n.yx))*mix(vec2(-1.),vec2(1.),step(vec2(0.),n.xy));
  properties=vec4(.5+.5*n.xy,r,metal);
}
`;
const installed = new WeakSet();
function instrument(m,air,hdr) {
  if(installed.has(m)) return;
  installed.add(m);
  const standard=m.isMeshStandardMaterial;
  m.customProgramCacheKey=()=> 'surface-'+Number(hdr)+'-'+Number(air);
  m.onBeforeCompile=shader=>{
    let body=shader.fragmentShader;
    if(!m.isShaderMaterial){
      const props=standard?
        'writeSurface(inverseTransformDirection(normal,viewMatrix),roughnessFactor,metalnessFactor);':
        'writeSurface(normalize(cross(dFdx(leafPosition),dFdy(leafPosition))),.87,0.);';
      if(!standard){
        shader.vertexShader='varying vec3 leafPosition;\n'+shader.vertexShader.replace(
          '#include <project_vertex>', '#include <project_vertex>\n leafPosition=(vec4(mvPosition.xyz,0.)*viewMatrix).xyz;');
        body='varying vec3 leafPosition;\n'+body;
      }
      body=body.replace('#include <colorspace_fragment>',props+'\ngl_FragColor=sRGBTransferOETF(gl_FragColor);');
    }
    if(air) body=body.replace(/}\s*$/, 'writeSurface(vec3(0.,1.,0.),1.,0.); }');
    shader.fragmentShader=(hdr?surface:'void writeSurface(vec3 n,float r,float m){}\n')+body;
  };
}
// Columns are east, up and south in Earth-centred coordinates.
function basis({lon,lat}) {
  const p=lon*RAD,q=lat*RAD, a=Math.sin(p),b=Math.cos(p),c=Math.sin(q),d=Math.cos(q);
  return new T.Matrix4().set(-a,b*d,b*c,0, b,a*d,a*c,0, 0,c,-d,0, 0,0,0,1);
}
const jitter=[[1,-3],[-1,3],[5,1],[-3,-5],[-5,5],[-7,-1],[3,7],[7,-7]];
export async function cinema(renderer) {
  const hdr=renderer.extensions.has('EXT_color_buffer_float')||renderer.extensions.has('EXT_color_buffer_half_float');
  function prepare(scene,sky){
    scene.traverseVisible(o=>{ if(o.material) instrument(o.material,o===sky,hdr); });
  }
  if(!hdr) return {prepare,stats:{hdr:false},dispose(){},render(scene,camera){
    renderer.render(scene,camera);return renderer.info.render.triangles;
  }};
  const [image,detail]=await Promise.all([new HDRLoader().loadAsync(skyURL),new T.TextureLoader().loadAsync(detailURL)]);
  detail.wrapS=detail.wrapT=T.RepeatWrapping;
  const pmrem=new T.PMREMGenerator(renderer);
  const env=pmrem.fromEquirectangular(image);
  image.dispose(); pmrem.dispose();
  const g=new T.WebGLRenderTarget(1,1,{count:2,depthTexture:new T.DepthTexture(1,1),type:T.HalfFloatType});
  g.textures[1].type=T.UnsignedByteType;
  g.textures[1].minFilter=g.textures[1].magFilter=T.NearestFilter;
  const target=()=> new T.WebGLRenderTarget(1,1,{type:T.HalfFloatType,depthBuffer:false});
  const light=target(),glow=target();
  let read=target(),write=target();
  const u=Object.fromEntries(Object.entries({
    pigmentMap:g.texture,surfaceMap:g.textures[1],depthMap:g.depthTexture,detailMap:detail,
    skyMap:env.texture,lastMip:Math.log2(env.width)-3,litMap:light.texture,historyMap:null,
    resolved:null,bloomMap:glow.texture,texel:new T.Vector2(),sunDir:new T.Vector3(),
    phase:new T.Vector2(),viewToWorld:new T.Matrix4(),invP:new T.Matrix4(),P:new T.Matrix4(),
    reprojection:new T.Matrix4(),jitterUV:new T.Vector2(),focus:1,nearPlane:1,farPlane:1,
    paper:1,exposureTime:0,historyWeight:0,orbit:0,frameIndex:0
  }).map(([key,value])=>[key,{value}]));
  const geom=new T.PlaneGeometry(2,2);
  const meshes=[];
  function pass(code){
    const mesh=new T.Mesh(geom,new T.ShaderMaterial({uniforms:u,depthTest:false,depthWrite:false,
      vertexShader:'varying vec2 st;void main(){st=uv;gl_Position=vec4(position.xy,0.,1.);}',
      fragmentShader:common+'\n'+code}));
    mesh.frustumCulled=false;
    meshes.push(mesh);
    return mesh;
  }
  const shade=pass(lighting), resolve=pass(temporal), film=pass(output);
  const bright=pass(`
    void main(){
      vec3 c=vec3(0.);
      for(int i=0;i<4;i++){
        vec2 o=vec2(i%2,i/2)*2.-1.;
        vec3 v=texture(resolved,st+texel*o).rgb;
        c+=min(v,vec3(5.))*smoothstep(.68,1.65,max(v.r,max(v.g,v.b)));
      }
      gl_FragColor=vec4(c*.25,1.);
    }`);
  const stats={hdr:true,pmrem:env.width};
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  let prev,frames=0,settled=0;
  return {
    prepare,stats,
    get pending(){return settled<8;},
    render(scene,camera,s,sun,targetY,now,info){
      const {width:w,height:h}=renderer.domElement;
      const resized=g.width!==w||g.height!==h;
      if(resized){
        for(const t of [g,light,read,write])t.setSize(w,h);
        glow.setSize(Math.ceil(w/4),Math.ceil(h/4));
        u.texel.value.set(1/w,1/h);
      }
      const {lon,lat,d,style}=s;
      const center=basis(s);
      const vp=new T.Matrix4().multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);
      const shift=prev?relative(prev,lon,lat):new T.Vector3();
      const dt=prev?now-prev.time:0;
      const reset=!prev||resized||dt>300||prev.style!==style||Math.abs(Math.log(d/prev.d))>.65||
        shift.length()>d*.65||prev.sun.dot(sun)<.985||prev.scale!==s.heightScale;
      const moving=reset||shift.length()>.00001||!vp.equals(prev.vp)||info.fading;
      settled=moving?0:Math.min(8,settled+1);
      const fromLocal=prev?prev.center.clone().transpose().multiply(center).setPosition(shift):new T.Matrix4();
      u.reprojection.value.copy(prev?.vp||vp).multiply(fromLocal).multiply(camera.matrixWorld);
      u.viewToWorld.value.copy(camera.matrixWorld);
      u.nearPlane.value=camera.near;
      u.farPlane.value=camera.far;
      u.focus.value=camera.position.distanceTo(new T.Vector3(0,targetY,0));
      u.sunDir.value.copy(sun);
      u.phase.value.set((lon*RAD*R*Math.cos(lat*RAD))%256,(-lat*RAD*R)%256);
      u.orbit.value=smooth(50000,1800000,d);
      u.paper.value=style==='mini'?1:0;
      u.exposureTime.value=reset||reduced.matches||!moving?0:Math.min(.46,12/Math.max(8,dt));
      u.historyWeight.value=reset?0:(moving?.76:.875);
      const [jx,jy]=jitter[frames++%8];
      u.frameIndex.value=frames%8;
      u.jitterUV.value.set(jx/(16*w),jy/(16*h));
      u.P.value.copy(camera.projectionMatrix);
      const e=camera.projectionMatrix.elements;
      e[8]-=2*u.jitterUV.value.x; e[9]-=2*u.jitterUV.value.y;
      u.invP.value.copy(camera.projectionMatrix).invert();
      renderer.setRenderTarget(g);
      try{renderer.render(scene,camera);}finally{camera.projectionMatrix.copy(u.P.value);}
      const triangles=renderer.info.render.triangles;
      function draw(mesh,t){renderer.setRenderTarget(t);renderer.render(mesh,camera);}
      u.historyMap.value=read.texture;
      draw(shade,light);
      draw(resolve,write);
      u.resolved.value=write.texture;
      draw(bright,glow);
      draw(film,null);
      [read,write]=[write,read];
      prev={lon,lat,d,style,time:now,vp,center,sun:sun.clone(),scale:s.heightScale};
      Object.assign(stats,{frames,settled,history:u.historyWeight.value,shutter:u.exposureTime.value,width:w,height:h});
      return triangles;
    },
    dispose(){
      for(const t of [g,light,read,write,glow,env,detail,geom])t.dispose();
      for(const m of meshes)m.material.dispose();
    }
  };
}
