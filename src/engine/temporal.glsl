void main(){
 float z=depthAt(st);
 vec3 h=previous(z);
 vec3 c=texture(litMap,st).rgb;
 if(historyWeight>0. && h.z>0. && !outside(h.xy) && texture(depthMap,st).r<1.){
   vec4 old=texture(historyMap,h.xy);
   float diff=abs(old.a-log2(h.z));
   vec3 lo=c,hi=c;
   for(int i=0;i<4;i++){
     vec2 delta=i<2?vec2(1,0):vec2(0,1);
     vec3 v=texture(litMap,st+delta*texel*(i%2==0?1.:-1.)).rgb;
     lo=min(lo,v);hi=max(hi,v);
   }
   float speed=length((h.xy-st)/texel);
   // A stationary jittered silhouette alternates foreground and background.
   // Keep both samples there, but still reject disocclusions during motion.
   float valid=mix(1.,1.-smoothstep(.012,.055,diff),smoothstep(.025,.32,speed));
   float weight=historyWeight*valid*(1.-.78*smoothstep(1.,24.,speed));
   vec3 span=(hi-lo)*.08+.0015;
   c=mix(c,clamp(old.rgb,lo-span,hi+span),weight);
 }
 gl_FragColor=vec4(c,log2(z));
}
