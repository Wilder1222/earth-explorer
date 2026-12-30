// Fitted ACES RRT/ODT with a lifted toe for dark ink and a soft shoulder.
vec3 filmic(vec3 rgb){
 const mat3 inputMatrix=mat3(.59719,.076,.0284,.35458,.90834,.13383,.04823,.01566,.83777);
 const mat3 outputMatrix=mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602);
 vec3 v=inputMatrix*rgb*1.60;
 vec3 a=v*(v+.0245786)-.000090537;
 vec3 b=v*(.983729*v+.432951)+.238081;
 return max(vec3(0.),mix(outputMatrix*(a/b)*1.09,rgb/(1.+rgb*.2),.22));
}
void main(){
 vec3 c=texture(resolved,st).rgb;
 float alpha=texture(pigmentMap,st).a;
 float z=depthAt(st);
 float seed=noise(gl_FragCoord.xy);
 if(texture(depthMap,st).r<1.){
   vec2 velocity=(previous(z).xy-st)/texel;
   float speed=length(velocity);
   vec2 blur=velocity*min(exposureTime,9./max(.01,speed));
   float coc=min(1.,max(0.,abs(1.-focus/z)-.18)*1.42)*(1.-orbit)*mix(1.2,2.85,paper);
   if(coc>.32||length(blur)>.65){
     float weight=1.;
     vec2 v=vec2(cos(seed*6.283),sin(seed*6.283));
     for(int i=0;i<8;i++){
       v=mat2(-.7374,-.6755,.6755,-.7374)*v;
       float f=(float(i)+.5)/8.;
       vec2 q=st+texel*(v*sqrt(f)*coc+blur*(f-.5));
       vec4 s=texture(resolved,q);
       float w=1.-smoothstep(.035,.22,abs(s.a-log2(z)));
       c+=w*s.rgb;weight+=w;
     }
     c/=weight;
   }
 }
 vec3 bloom=vec3(0.);
 for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)
   bloom+=texture(bloomMap,st+vec2(i,j)*texel*5.5).rgb*float((2-abs(i))*(2-abs(j)));
 c+=bloom*(.073/16.);
 // Mild focus-plane reconstruction compensates for the temporal filter.
 float sharp=1.-smoothstep(.10,.42,abs(1.-focus/z));
 if(sharp>0. && orbit<.95){
   vec3 mean=(texture(resolved,st+vec2(texel.x,0)).rgb+texture(resolved,st-vec2(texel.x,0)).rgb+
              texture(resolved,st+vec2(0,texel.y)).rgb+texture(resolved,st-vec2(0,texel.y)).rgb)*.25;
   c+=clamp(c-mean,vec3(-.06),vec3(.08))*.21*sharp;
 }
 c=filmic(max(c,vec3(0.))/max(alpha,.001));
 c*=1.-.082*smoothstep(.2,.54,dot(st-.5,st-.5));
 c=sRGBTransferOETF(vec4(c,1.)).rgb;
 c*=mix(vec3(1.),vec3(1.018,1.002,.977),paper);
 c+=(seed-.5)*(.004+.012*paper);
 gl_FragColor=vec4(clamp(c,0.,1.)*alpha,alpha);
}
