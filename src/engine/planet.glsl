// East / up / south, metres. The page offsets retain fractional tile precision
// independently of the integer part of a Web Mercator address.
const float R = 6371000.;
const float PI = 3.14159265359;
uniform vec4 basis; // center longitude, latitude (radians), cos and sin latitude
uniform vec4 table[11];
uniform highp sampler2DArray pages;
uniform sampler2D lookup,globalDEM,everest,alps,arve;
uniform float distanceM, exaggeration, theme, clockTime,cloudPower;
uniform vec3 sun;
varying vec3 localP, radial;
varying vec2 delta,geo;
varying float meters,reefBand;
varying vec4 coverA,coverB;
float square(vec2 v){return max(abs(v.x),abs(v.y));}
float weight(vec2 uv){return 1.-smoothstep(.405,.495,square(uv-.5));}
float decode(vec2 p){return dot(p,vec2(65280.,255.));}
vec2 relativeUV(vec2 ll,vec4 rect){
 return (degrees(basis.xy)-rect.xy+degrees(ll))*vec2(1.,-1.)/rect.zw+.5;
}
vec2 valleyUV(vec2 ll){return relativeUV(ll,vec4(6.83,45.903,.06,.042));}
vec2 cityUV(vec2 ll){return relativeUV(ll,vec4(2.2945,48.8583,.05,.03290));}
vec2 massifUV(vec2 ll){return relativeUV(ll,vec4(6.615,45.9625,1.02,.545));}
vec2 worldUV(vec2 ll){return (basis.xy+ll)/vec2(2.*PI,-PI)+.5;}
vec4 tile(int k,vec2 dm){
 vec4 t=table[k];
 vec2 offset=dm*t.z;
 float f=t.w*(1.-smoothstep(.8,1.65,square(offset)));
 if(f<=0.)return vec4(0.);
 vec2 index=t.xy+offset;
 vec3 item=texelFetch(lookup,ivec2(floor(index))+ivec2(2,k*5+2),0).rgb;
 if(item.r<.001)return vec4(0.);
 int edges=int(item.b*255.+.5);
 vec2 p=fract(index);
 float edge=min(min((edges&1)!=0?p.x:1.,(edges&2)!=0?1.-p.x:1.),
                min((edges&4)!=0?p.y:1.,(edges&8)!=0?1.-p.y:1.));
 return vec4(textureLod(pages,vec3(p,item.r*255.-1.),0.).rgb,f*item.g*smoothstep(0.,.22,edge));
}
