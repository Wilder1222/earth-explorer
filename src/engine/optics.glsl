varying vec2 st;
uniform sampler2D pigmentMap,surfaceMap,depthMap,detailMap,litMap,historyMap,resolved,bloomMap;
uniform samplerCube skyMap;
uniform vec2 texel,jitterUV,phase;
uniform vec3 sunDir;
uniform mat4 viewToWorld,invP,P,reprojection;
uniform float nearPlane,farPlane,lastMip,focus,paper,orbit,frameIndex,exposureTime,historyWeight;

float depthAt(vec2 uv){
 float z=texture(depthMap,uv).r;
 return nearPlane/(1.-z*(1.-nearPlane/farPlane));
}
vec3 viewPoint(vec2 uv,float z){
 vec4 ray=invP*vec4(2.*uv-1.,0.,1.);
 return ray.xyz*(-z/ray.z);
}
// Previous unjittered pixel position and expected linear depth, including
// rotation and translation of the floating tangent frame during globe pans.
vec3 previous(float z){
 vec4 q=reprojection*vec4(viewPoint(st,z),1.);
 return vec3(.5+.5*q.xy/max(.001,q.w)-jitterUV,q.w);
}
float noise(vec2 p){return fract(52.982*fract(dot(p,vec2(.06711056,.00583715))));}
float square(float x){return x*x;}
bool outside(vec2 p){return max(abs(p.x-.5),abs(p.y-.5))>.4999;}
