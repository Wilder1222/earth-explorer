// Split-sum environment BRDF approximation (Karis). GGX radiance comes
// from the convolved HDR cubemap; F0 reflects water, glass or metal.
vec3 envBRDF(vec3 f0,float r,float nv){
 vec4 c=r*vec4(-1.,-.0275,-.572,.022)+vec4(1.,.0425,1.04,-.04);
 float a=min(c.x*c.x,exp2(-9.28*nv))*c.x+c.y;
 return max(vec3(0.),f0*(c.z-1.04*a)+c.w+1.04*a);
}
vec3 decodeNormal(vec2 oct){
 vec2 a=oct*2.-1.;
 vec3 n=vec3(a,1.-abs(a.x)-abs(a.y));
 n.xy-=sign(n.xy)*max(-n.z,0.);
 return normalize(n);
}
vec2 screenUV(vec3 p){
 vec4 clip=P*vec4(p,1.);
 return .5+.5*clip.xy/clip.w+jitterUV;
}
// Project short sun rays into the depth buffer for contact penumbrae.
// Normal offset and bounded thickness prevent self-shadow and halos.
float contact(vec3 p,vec3 n,vec3 l,float seed){
 float pixel=-2.*p.z*texel.y/P[1][1];
 vec3 start=p+n*pixel*1.65;
 float amount=0.;
 for(int i=0;i<6;i++){
   float t=(float(i)+seed+.6)*2.;
   vec3 q=start+l*pixel*t;
   vec2 uv=screenUV(q);
   if(outside(uv)) break;
   float dz=(-q.z-depthAt(uv))/pixel;
   amount=max(amount,smoothstep(.35,1.5,dz)*(1.-smoothstep(3.,9.,dz))*(1.-t/16.));
 }
 return amount;
}
// Screen hits supply local reflections. Unseen or occluded directions
// retain the roughness-filtered environment instead of stretching edges.
vec3 reflection(vec3 p,vec3 ray,vec3 env,float rough){
 float stride=-p.z*.008;
 float t=stride,old=0.;
 for(int i=0;i<12;i++){
   vec3 q=p+ray*t;
   if(q.z>=-nearPlane)break;
   vec2 uv=screenUV(q);
   if(outside(uv))break;
   float delta=-q.z-depthAt(uv);
   if(delta>0.){
     if(delta>stride*2.)break;
     for(int j=0;j<4;j++){
       float mid=(old+t)*.5;
       vec3 m=p+ray*mid;
       if(-m.z>depthAt(screenUV(m)))t=mid;else old=mid;
     }
     q=p+ray*t;
     uv=screenUV(q);
     if(abs(-q.z-depthAt(uv))>stride*.3)break;
     float edge=max(abs(uv.x-.5),abs(uv.y-.5));
     float hit=(1.-smoothstep(.36,.49,edge))*(1.-smoothstep(.16,.34,rough));
     return mix(env,sRGBTransferEOTF(texture(pigmentMap,uv)).rgb,hit);
   }
   old=t; stride*=1.33; t+=stride;
 }
 return env;
}
void main(){
 vec4 tint=texture(pigmentMap,st);
 float z=depthAt(st);
 if(texture(depthMap,st).r>=1.){
   gl_FragColor=vec4(sRGBTransferEOTF(vec4(tint.rgb/max(tint.a,.001),1.)).rgb*tint.a,1.);
   return;
 }
 vec3 p=viewPoint(st,z);
 vec3 world=(viewToWorld*vec4(p,1.)).xyz;
 vec3 V=normalize(-mat3(viewToWorld)*p);
 vec4 prop=texture(surfaceMap,st);
 vec3 N=decodeNormal(prop.xy);
 if(dot(N,V)<0.)N=-N;
 vec3 up=normalize(world+vec3(0.,6371000.,0.));
 float day=smoothstep(-.14,.24,dot(up,sunDir));
 // Tangent space projected on the dominant face. Periodic phase locks
 // the texture to geography rather than the camera or screen.
 vec3 xyz=world+vec3(phase.x,0.,phase.y);
 vec3 axis=abs(N.y)>.78?vec3(0,0,1):vec3(0,1,0);
 vec3 T=normalize(cross(axis,N)),B=cross(N,T);
 vec2 uv=abs(N.y)>.78?xyz.xz:vec2(abs(N.x)>abs(N.z)?xyz.z:xyz.x,xyz.y);
 float water=1.-smoothstep(.14,.2,prop.b);
 vec3 map=texture(detailMap,uv*mix(.125,.0625,water)).rgb;
 float amount=(1.-smoothstep(3000.,24000.,z));
 N=normalize(N+mat3(T,B,N)*vec3((map.rg*2.-1.)*mix(.23,.061,water)*amount,0.));
 float rough=clamp(prop.b+(map.b-.5)*.32*amount,.095,1.);
 float metal=prop.a;
 vec3 base=sRGBTransferEOTF(vec4(max(tint.rgb,vec3(0.)),1.)).rgb;
 vec3 F0=mix(vec3(mix(.04,.02037,water)),base,metal);
 vec3 H=normalize(V+sunDir);
 float nv=max(.001,dot(N,V)), nl=max(0.,dot(N,sunDir)), nh=max(0.,dot(N,H));
 float a2=square(square(rough));
 float D=a2/(3.141593*square(1.+nh*nh*(a2-1.)));
 float vis=.5/max(.0001,nl*sqrt(nv*nv*(1.-a2)+a2)+nv*sqrt(nl*nl*(1.-a2)+a2));
 vec3 F=F0+(1.-F0)*pow(clamp(1.-dot(V,H),0.,1.),5.);
 mat3 toView=transpose(mat3(viewToWorld));
 float occ=0.;
 if(orbit<.9 && nl>0. && day>.01)
   occ=contact(p,toView*N,toView*sunDir,noise(gl_FragCoord.xy+frameIndex*5.));
 vec3 R=reflect(-V,N);
 vec3 spec=textureLod(skyMap,R,lastMip*rough*(2.-rough)).rgb;
 vec3 irradiance=textureLod(skyMap,N,lastMip).rgb;
 if(rough<.33 && orbit<.6 && day>.05)spec=reflection(p,toView*R,spec,rough);
 vec3 brdf=envBRDF(F0,rough,nv);
 // Retain the cartographic diffuse wash and baked geographic shadows.
 vec3 diffuse=base*mix(vec3(1.),vec3(.82)+.25*irradiance,day);
 diffuse*=1.+.14*(nl-max(0.,dot(decodeNormal(prop.xy),sunDir)))*day;
 vec3 radiance=diffuse*(1.-brdf)*(1.-metal)+day*(spec*brdf+
    vec3(1.,.925,.8)*min(vec3(4.),F*D*vis*nl)*.82);
 radiance*=1.-occ*.48*(1.-orbit);
 float haze=(1.-orbit)*day*(1.-exp(-max(0.,z/focus-1.)*.075));
 radiance=mix(radiance,vec3(.6,.75,.88),min(.28,haze));
 gl_FragColor=vec4(max(radiance,vec3(0.)),1.);
}
