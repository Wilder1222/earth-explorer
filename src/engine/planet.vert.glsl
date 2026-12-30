// One continuous topological disk. Linear inner spacing resolves the focus;
// the outer bands expand past the geometric horizon as the camera descends.
uniform float extent;
uniform sampler2D editionDem;
uniform vec4 editionArea;
uniform float landHalf;
uniform vec4 monumentPad;
uniform vec2 alignment;
void main(){
 vec2 uv=position.xy;
 float inner=min(extent*.54,distanceM*1.12);
 vec2 u=max(vec2(0.),(abs(uv)-.46)/.54);
 float slope0=.54/.46;
 vec2 radius=inner*exp(u*(slope0+u*(log(extent/inner)-slope0)));
 vec2 projected=sign(uv)*mix(inner*abs(uv)/.46,radius,step(vec2(.46),abs(uv)));
 vec2 xz=mat2(alignment.x,-alignment.y,alignment.y,alignment.x)*projected;
 float theta=length(xz)/R;
 float s=sin(theta),c=cos(theta);
 radial=vec3(xz.x,0.,xz.y)*(s/max(1.e-10,length(xz)))+vec3(0.,c,0.);
 float p=basis.z*c+basis.w*radial.z;
 float latY=basis.w*c-basis.z*radial.z;
 float latX=length(vec2(p,radial.x));
 float dl=atan(radial.x,p);
 // Stable near-tangent atan2. Avoid subtracting nearly equal latitudes.
 float dp=atan(basis.z*latY-basis.w*latX,basis.z*latX+basis.w*latY);
 float dm=(asinh(tan(basis.y))-asinh(latY/max(.0001,latX)));
 float ratio=theta/max(basis.z,.00001);
 if(ratio<.08){
   float correction=radial.x*radial.x/(max(.000001,latX+p));
   dp=atan(-radial.z-basis.w*correction,c+basis.z*correction);
   float q=dp/basis.z;
   dm=-q*(1.+q*(basis.w*.5+q*((1.+basis.w*basis.w)/6.+q*basis.w*(5.+basis.w*basis.w)/24.)));
 }
 delta=vec2(dl,dm)/(2.*PI);
 geo=vec2(dl,dp);
 float h=decode(textureLod(globalDEM,worldUV(geo),0.).rg)-12000.;
 for(int layer=0;layer<4;layer++){
   int k=layer==3?10:layer;
   vec4 e=tile(k,delta);
   float next=decode(e.rg)+e.b*(255./256.)-32768.;
   if(h> -200.||abs(next)>.01)h=mix(h,next,e.a);
 }
 reefBand=0.;coverA=vec4(0.);coverB=vec4(0.);
 if(editionArea.w>0.){
   vec2 q=(xz-editionArea.xy)/editionArea.z;
   float f=editionArea.w*(1.-smoothstep(.76,.997,max(abs(q.x),abs(q.y))));
   float c=float(textureSize(editionDem,0).x);
   vec3 relief=textureLod(editionDem,.5+.5*q*(1.-1./c),0.).rgb;
   reefBand=relief.b*f;
   vec2 pixel=(xz-editionArea.xy)/landHalf;
   float m=editionArea.w*(1.-smoothstep(.74,.96,square(pixel)));
   if(m>.001){
     int k=int(.5+texelFetch(editionDem,ivec2((.5+.5*pixel)*(c-1.)+.5),0).a*255.);
     coverA=m*vec4(k==10||k==95,k==20||k==30||k==100,k==40,k==50);
     coverB=m*vec4(k==60,k==70,k==80,k==90);
   }
   float dh=(decode(relief.rg)-32768.)*.25;
   h=mix(h,dh,f);
 }
 vec2 a=massifUV(geo);
 if(weight(a)>0.)h=mix(h,decode(textureLod(alps,a,0.).rg),weight(a));
 vec2 b=relativeUV(geo,vec4(86.925,27.988,.64,.48));
 if(weight(b)>0.)h=mix(h,decode(textureLod(everest,b,0.).rg),weight(b));
 vec2 v=valleyUV(geo);
 if(weight(v)>0.)h=mix(h,700.+decode(textureLod(arve,v,0.).rg)/32.,weight(v));
 // Architectural datum, independent of the source height query.
 h=mix(h,34.,weight(cityUV(geo)));
 h=mix(h,23.,weight(relativeUV(geo,vec4(12.4923,41.8902,.012,.009))));
 if(monumentPad.z>0.)h=mix(monumentPad.w,h,smoothstep(monumentPad.z,monumentPad.z*1.56,distance(xz,monumentPad.xy)));
 meters=h;
 float lift=(theme>1.5?h:max(0.,h))*exaggeration;
 float halfChord=sin(.5*theta);
 localP=vec3(radial.x*R,-2.*R*halfChord*halfChord,radial.z*R)+radial*lift;
 gl_Position=projectionMatrix*viewMatrix*vec4(localP,1.);
}

