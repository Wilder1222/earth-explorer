uniform mat4 invView;
uniform vec3 sun;
uniform sampler2D clouds;
uniform float cloudPower,clockTime;
uniform float distanceM,theme;
varying vec2 screen;
void main(){
 vec3 ray=normalize((invView*vec4(screen,1.,1.)).xyz);
 vec3 eye=cameraPosition+vec3(0.,6371000.,0.);
 vec3 tangent=eye-ray*dot(ray,eye);
 float alt=max(0.,length(tangent)/6371000.-1.);
 float body=smoothstep(160000.,1800000.,distanceM);
 float day=smoothstep(-.18,.26,sun.y);
 float facing=dot(normalize(tangent),sun);
 float halo=exp(-48.*alt)*.47+exp(-215.*alt)*.82;
 float strength=halo*(smoothstep(-.55,.82,facing)*.96+.04);
 vec3 rim=mix(vec3(.08,.32,.8),vec3(.69,.89,1.),exp(-132.*alt));
 vec3 sky=mix(vec3(.77,.853,.94),vec3(.058,.313,.615),pow(smoothstep(.0,.83,ray.y),.365));
 float m=texture(clouds,vec2(.351,.413)+ray.xz*.015/max(.092,ray.y)+vec2(clockTime*.00016,0.)).r;
 float cirrus=cloudPower*.6*smoothstep(.092,.24,ray.y)*smoothstep(.18,.88,m);
 sky=mix(sky,vec3(.99,.97,.925),cirrus*.49);
 float disk=max(0.,dot(ray,sun));
 sky+=vec3(1.,.77,.43)*(.32*pow(disk,14.)+.85*pow(disk,255.)+pow(disk,1200.));
 sky=mix(vec3(.006,.017,.051),sky,day);
 float air=(1.-body)*day;
 gl_FragColor=vec4(mix(sky,rim,body),clamp(air+strength*body,0.,1.));
 if(theme>.5&&theme<1.5){
   vec3 pale=mix(vec3(.96,.926,.812),vec3(.512,.765,.842),smoothstep(0.,.36,ray.y));
   pale=mix(pale,vec3(1.,.99,.91),cirrus);
   vec3 night=mix(vec3(.052,.106,.155),vec3(.107,.225,.265),exp(-2.8*alt));
   night+=vec3(.329,.588,.598)*strength*.76;
   float fade=clamp(.81+strength*.26,.81,1.);
   gl_FragColor=vec4(mix(pale*mix(.56,1.,day),night,body),mix(1.,fade,body));
 }
}
