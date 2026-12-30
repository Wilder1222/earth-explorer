// Receivers share the planet's light pass. Unbind the depth attachment while
// writing it, including for meshes that play both roles.
export const miniatureShadow = `
 uniform mat4 lightVP;
 uniform sampler2D castMap;
 uniform float hasShadows;
 uniform float shadowPixel;
 vec3 washShadow(vec3 world, vec3 n, vec3 toSun) {
   if(hasShadows<=.01)return vec3(1.);
   vec3 q=(lightVP*vec4(world+n*shadowPixel*.76,1.)).xyz*.5+.5;
   float edge=max(abs(q.x-.5),abs(q.y-.5));
   if(edge>.498||q.z<0.||q.z>1.)return vec3(1.);
   float sum=0.;
   for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){
      vec2 uv=q.xy+vec2(float(i),float(j))*.83/2048.;
      sum+=step(textureLod(castMap,uv,0.).r+.000022,q.z);
   }
   float f=hasShadows*(1.-smoothstep(.41,.49,edge))*sum/9.;
   return mix(vec3(1.),vec3(.55,.618,.754),f*(.53+.47*max(0.,dot(n,toSun))));
 }`;
