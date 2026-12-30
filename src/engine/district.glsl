// Four nested scales. The high precision origin is subtracted on the CPU.
uniform highp sampler2DArray districts;
uniform vec4 districtFrames[4];
uniform vec3 districtPages[36];
vec4 district(vec2 dm,out float coverage){
 vec4 ink=vec4(0.);coverage=0.;
 for(int k=0;k<4;k++){
   vec4 frame=districtFrames[k];
   vec2 offset=dm*frame.z, pos=frame.xy+offset;
   if(frame.w<=0.||square(pos-.5)>=1.5)continue;
   ivec2 q=ivec2(floor(pos))+1;
   vec3 tileInfo=districtPages[k*9+q.y*3+q.x];
   if(tileInfo.x<.5)continue;
   int edges=int(tileInfo.z+.5);
   vec2 p=fract(pos);
   float edge=min(min((edges&1)!=0?p.x:1.,(edges&2)!=0?1.-p.x:1.),
                  min((edges&4)!=0?p.y:1.,(edges&8)!=0?1.-p.y:1.));
   float a=frame.w*tileInfo.y*smoothstep(0.,.125,edge)*(1.-smoothstep(.87,1.49,square(offset)));
   vec4 c=textureLod(districts,vec3(p,tileInfo.x-1.),0.);
   ink=mix(ink,c,a);
   coverage=mix(coverage,1.,a);
 }
 return ink;
}
float band(float t,float center){return 1.-smoothstep(.048,.091,abs(t-center));}
