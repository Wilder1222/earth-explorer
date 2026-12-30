import {miniatureShadow} from './miniature-shadow.js';
import * as T from 'three';
import {relative} from './fields.js';
import {smooth} from './stream.js';

// Each page is one indexed draw, attached to the same local EUS frame as
// the planet. Per-building bases follow the *display* height, never the reverse.
export function neighbourhood(scene, fields, sun, page, frame) {
  const {v, ix, bases} = page;
  const geometry = new T.BufferGeometry();
  const buf = new T.InterleavedBuffer(v, 6);
  geometry.setAttribute('position', new T.InterleavedBufferAttribute(buf, 3, 0));
  geometry.setAttribute('codes', new T.InterleavedBufferAttribute(buf, 3, 3));
  geometry.setIndex(new T.BufferAttribute(ix, 1));
  const z = new T.BufferAttribute(new Float32Array(v.length / 6), 1).setUsage(T.DynamicDrawUsage);
  geometry.setAttribute('base', z);
  const replace = new T.BufferAttribute(new Float32Array(z.count), 1).setUsage(T.DynamicDrawUsage);
  geometry.setAttribute('replaceAmount', replace);
  // Each building keeps a single pivot. Compress only foreground streets
  // obscuring a nearby landmark, continuously as the camera approaches.
  const centers = new Float32Array(2 * z.count),
    pivot = new T.Vector3();
  for (let i = 0; i < bases.length; i += 3) {
    relative(frame, bases[i], bases[i + 1], 0, pivot);
    const end = bases[i + 5] ?? z.count;
    for (let j = bases[i + 2]; j < end; j++) {
      centers[j * 2] = pivot.x;
      centers[j * 2 + 1] = pivot.z;
    }
  }
  geometry.setAttribute('streetPivot', new T.BufferAttribute(centers, 2));
  const mat = new T.ShaderMaterial({
    side: T.DoubleSide,
    uniforms: {
      sun,
      ...fields.shading,
      ruin: {value: new T.Vector3((23.72648 - frame.lon) * 87650, (frame.lat - 37.97153) * 111195, 192)},
      maya: {value: new T.Vector3((-88.56778 - frame.lon) * 104030, (frame.lat - 20.68291) * 111195, 480)},
      appear: {value: 0},
      edge: {value: frame.side / 2},
      range: {value: 0},
    },
    vertexShader: `attribute vec2 streetPivot;uniform vec4 monumentPad;attribute float base,replaceAmount;attribute vec3 codes;
  varying vec3 point,paint;varying float level;
  uniform float appear,range;
  void main(){
    vec3 p=position;
    float r=length((modelMatrix*vec4(p.x,0.,p.z,1.)).xz);
    float f=(1.-replaceAmount)*appear*(1.-smoothstep(range*.54,range,r));
    vec2 c=(modelMatrix*vec4(streetPivot.x,0.,streetPivot.y,1.)).xz;
    float R=monumentPad.z;
    if (R>0. && length(monumentPad.xy)<R*2.) {
      vec2 aim=c-monumentPad.xy;
      vec2 view=cameraPosition.xz-monumentPad.xy;
      float dist=max(.001,length(view));
      vec2 dir=view/dist;
      float depth=dot(aim,dir);
      float side=abs(dot(aim,vec2(dir.y,-dir.x)));
      float fade=(1.-smoothstep(R*.52,R*2.,length(monumentPad.xy)))*(1.-smoothstep(1850.,4000.,dist));
      float corridor=(1.-smoothstep(R*.68+19.,R*1.65+38.,side))*smoothstep(0.,R*.76,depth)*(1.-smoothstep(dist,dist*1.22+15.,depth));
      float clear=max(3.,(cameraPosition.y-base)*.62*max(0.,depth)/dist);
      float cut=clamp(clear/max(1.,codes.y),.03,1.);
      f*=mix(1.,cut,fade*corridor);
    }
    float height=p.y>0.?p.y*f:p.y;
    p.y=base+height-.35*(1.-f)-replaceAmount*replaceAmount*12.;
    level=position.y;point=p;paint=codes;
    gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
  }`,
    fragmentShader:
      miniatureShadow +
      `varying vec3 point,paint;varying float level;
  uniform vec3 sun,ruin,maya;uniform float edge,range;uniform mat4 modelMatrix;
  void main(){
    vec3 n=normalize(cross(dFdx(point),dFdy(point)));
    if(max(abs(point.x),abs(point.z))>edge)discard;
    float seed=fract(paint.z);
    float glass=smoothstep(26.,125.,paint.y)*(.55+.45*seed);
    vec3 stone=mix(vec3(.81,.7,.563),vec3(1.,.948,.819),seed);
    vec3 ink=mix(stone,mix(vec3(.467,.621,.681),vec3(.738,.81,.784),seed),glass);
    vec2 bay=vec2(paint.x/(2.75+seed),level/3.34);
    float screen=1.-smoothstep(.46,1.55,max(fwidth(bay.x),fwidth(bay.y)));
    vec2 q=abs(fract(bay)-.5);
    vec2 line=1.-smoothstep(vec2(.13,.19),vec2(.235,.32),q);
    vec3 pane=mix(vec3(.16,.214,.234),vec3(.205,.35,.428),glass);
    ink=mix(ink,pane,screen*line.x*line.y*.85*smoothstep(.4,1.35,level));
    ink=mix(ink,stone,smoothstep(paint.y-.69,paint.y-.27,level)*.82);
    ink*=.82+.18*smoothstep(.0,3.,level);
    if(paint.z>1.5){
      vec3 tile=mix(vec3(.581,.21,.123),vec3(.886,.433,.234),seed);
      if(seed<.455 || paint.y>28.)tile=mix(vec3(.35,.391,.4),vec3(.834,.792,.665),seed);
      ink=tile*(1.+.033*sin(dot(point.xz,vec2(4.8,1.2))));
    }
    float heritage=min(length(point.xz-ruin.xy)/ruin.z,length(point.xz-maya.xy)/maya.z);
    vec3 limestone=mix(vec3(.62,.53,.42),vec3(.886,.774,.598),seed);
    ink=mix(ink,limestone*(.95+.05*sin(level*6.28)),1.-smoothstep(.74,1.03,heritage));
    float lit=max(0.,dot(sun,n));
    ink*=vec3(.57,.639,.713)+vec3(.563,.495,.36)*lit+.097*n.y;
    float night=1.-smoothstep(-.18,.21,sun.y);
    ink*=1.-night*vec3(.83,.81,.72);
    if(paint.z<1.5&&fract(sin(dot(floor(bay),vec2(52.,73.))+seed*101.)*4284.)>.56)ink=mix(ink,vec3(1.,.79,.421),night*line.x*line.y*screen);
    ink*=washShadow((modelMatrix*vec4(point,1.)).xyz,n,sun);
    float haze=smoothstep(range*.54,range*1.23,length((modelMatrix*vec4(point,1.)).xz));
    writeSurface(n,mix(.78,.21,screen*line.x*line.y*step(.4,level)*(1.-step(1.5,paint.z))),0.);
    gl_FragColor=vec4(mix(ink,vec3(.81,.847,.71),haze*.61),1.);
  }`,
  });
  const mesh = new T.Mesh(geometry, mat);
  mesh.visible = false;
  mesh.frustumCulled = false;
  mesh.layers.enable(1);
  scene.add(mesh);
  let stamp = '',
    changed = true;
  const local = new T.Vector3();
  function update(s, scale, fade, rev) {
    const f = fade * (1 - smooth(4300, 10300, s.d));
    mesh.visible = f > 0.005;
    if (!mesh.visible) return 0;
    relative(s, frame.lon, frame.lat, 0, mesh.position);
    mat.uniforms.appear.value = f;
    mat.uniforms.range.value = Math.min(2.0 * frame.side, Math.max(1900, s.d * 3.6));
    const key = [scale.toFixed(3), rev].join('/');
    if (key !== stamp || changed) {
      stamp = key;
      for (let i = 0; i < bases.length; i += 3) {
        const lon = bases[i],
          lat = bases[i + 1];
        const h = Math.max(0, fields.sample(lon, lat, true)) * scale;
        relative(frame, lon, lat, h, local);
        replace.array.fill(fields.edition?.cover(lon, lat) || 0, bases[i + 2], bases[i + 5] ?? z.count);
        z.array.fill(local.y, bases[i + 2], bases[i + 5] ?? z.count);
      }
      replace.needsUpdate = true;
      z.needsUpdate = true;
      changed = false;
    }
    return bases.length / 3;
  }
  return {
    update,
    hide() {
      mesh.visible = false;
      changed = true;
    },
    dispose() {
      scene.remove(mesh);
      mat.dispose();
      geometry.dispose();
    },
  };
}
