uniform sampler2D dayMap,nightMap,oceans,clouds,rock;
uniform vec2 noiseOrigin;
uniform mat4 lightVP;
uniform sampler2D castMap;
uniform float hasShadows;
float occlusion(vec3 pos){
 if(hasShadows<.01)return 0.;
 vec3 q=(lightVP*vec4(pos,1.)).xyz*.5+.5;
 if(square(q.xy-.5)>.498||q.z<0.||q.z>1.)return 0.;
 float sum=0.;
 for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){
   float d=textureLod(castMap,q.xy+vec2(float(i),float(j))/2048.,0.).r;
   sum+=step(d+.00018,q.z);
 }
 return sum/9.*hasShadows*(1.-smoothstep(.41,.49,square(q.xy-.5)));
}
// Continuous normals are evaluated from the DEM in geographic space. This
// avoids highlighting the camera grid in long mountain views.
vec3 slope(sampler2D field, vec2 p, vec2 res, vec2 metres, float coef){
 vec2 d=1./res;
 float a=decode(texture(field,p-vec2(d.x,0.)).rg);
 float b=decode(texture(field,p+vec2(d.x,0.)).rg);
 float c=decode(texture(field,p-vec2(0.,d.y)).rg);
 float e=decode(texture(field,p+vec2(0.,d.y)).rg);
 return normalize(vec3((a-b)/metres.x*coef,2.,(c-e)/metres.y*coef));
}

uniform vec4 profile; // relative longitude range and latitude, width
uniform float isProfile;
vec3 ramp(float h){
 vec3 sea=mix(vec3(.025,.067,.18),vec3(.098,.45,.64),smoothstep(-8400.,-1200.,h));
 sea=mix(sea,vec3(.44,.85,.8),smoothstep(-1350.,-10.,h));
 vec3 land=mix(vec3(.24,.51,.37),vec3(.91,.79,.54),smoothstep(0.,1800.,h));
 land=mix(land,vec3(.64,.35,.24),smoothstep(1600.,3800.,h));
 return mix(sea,mix(land,vec3(.98,.97,.94),smoothstep(3500.,6200.,h)),smoothstep(-8.,5.,h));
}
vec3 atmosphere(vec3 rgb, float d, float day){
 float airDistance=max(0.,d-distanceM*.82);
 float pathLength=mix(5300.,13500.,smoothstep(400.,5300.,localP.y))+.67*distanceM;
 float fog=1.-exp(-pow(airDistance/pathLength,1.15));
 float haze=(1.-smoothstep(11000.,195000.,distanceM))*fog;
 return mix(rgb,mix(vec3(.02,.044,.1),vec3(.77,.853,.94),day),haze);
}
// GOUACHE
void main(){
 vec3 view=normalize(cameraPosition-localP);
 vec3 up=normalize(radial);
 float facing=max(0.,dot(view,up));
 vec3 n=normalize(cross(dFdx(localP),dFdy(localP)));
 vec3 facet=n;
 vec2 uv=worldUV(geo);
 // Reconstruct the spherical uv at the poles and across the date line.
 if(distanceM>150000.){
   float p=up.y*basis.z+up.z*basis.w;
   uv=vec2(.5+(basis.x+atan(up.x,p))/(2.*PI),.5-atan(up.y*basis.w-up.z*basis.z,length(vec2(p,up.x)))/PI);
 }
 vec4 g=texture(globalDEM,uv);
 float sunUp=dot(up,sun);
 float light=smoothstep(-.13,.22,sunUp);
 float far=smoothstep(120000.,2500000.,distanceM);
 float mountain=smoothstep(3550.,5900.,meters+abs(sin(geo.y+basis.y))*1300.);
 float coast=texture(oceans,uv).r;
 float water=mix(1.-smoothstep(-1.,2.,meters),smoothstep(.24,.73,coast),far);
 vec3 land=texture(dayMap,uv).rgb;
 float terrain=decode(g.rg)-12000.;
 vec3 sea=mix(vec3(.016,.09,.237),vec3(.066,.27,.46),smoothstep(-5500.,-60.,terrain));
 sea=mix(sea,vec3(.26,.56,.61),smoothstep(-310.,-10.,terrain));
 land=mix(land*vec3(1.027,1.05,1.018),vec3(.91,.95,1.),mountain*.69);
 vec3 color=mix(land,sea,water);
 float near=1.-smoothstep(50000.,520000.,distanceM);
 float slant=length(cameraPosition-localP);
 vec2 alp=massifUV(geo),himalaya=relativeUV(geo,vec4(86.925,27.988,.64,.48)),ar=valleyUV(geo);
 float aw=weight(alp),hw=weight(himalaya),vw=weight(ar);
 n=normalize(mix(n,up,.73*smoothstep(distanceM*1.4,distanceM*5.,slant)));
 if(aw>0.)n=normalize(mix(n,slope(alps,alp,vec2(1536.,1184.),vec2(51.4,51.2),exaggeration),aw*near));
 if(hw>0.)n=normalize(mix(n,slope(everest,himalaya,vec2(2048.,1536.),vec2(30.7,34.75),exaggeration),hw*near));
 if(vw>0.)n=normalize(mix(n,slope(arve,ar,vec2(2048.),vec2(2.27,2.28),exaggeration/32.),vw*near));
 float flatness=clamp(dot(n,up),0.,1.);
 float wet=0.;
 float mountainShadow=0.;
 if(hw>0.&&sun.y>.0&&near>.0){
    float base=decode(textureLod(everest,himalaya,0.).rg);
    float occ=0.;
    for(int i=0;i<8;i++){
      float reach=60.*exp2(float(i));
      float high=decode(textureLod(everest,himalaya+sun.xz*reach/vec2(62860.,53376.),0.).rg);
      occ=max(occ,(high-base-4.)/reach-sun.y/exaggeration);
    }
    mountainShadow=smoothstep(.01,.15,occ)*hw*near;
 }
 if(theme<.5 && distanceM<3400000.){
   float detail=0.;
   for(int k=3;k<10;k++){
      vec4 im=tile(k,delta);
      float f=im.a*(1.-.86*water*(1.-near));
      vec3 tone=im.rgb;
      if(k<7)tone=clamp((tone-.35)*1.08+.342,0.,1.);
      color=mix(color,tone,f);
      detail=max(detail,f);
   }
   vec2 v=valleyUV(geo),c=cityUV(geo),a=massifUV(geo);
   vec4 cover=texture(arve,v);
   float river=cover.b*weight(v);
   float paris=parisWater(c)*weight(c);
   float lake=texture(alps,a).b*weight(a);
   wet=max(max(river,paris),lake*(1.-weight(v)))*near;
   float tree=cover.a*weight(v);
   float stone=smoothstep(1690.,3070.,meters)*(1.-smoothstep(.54,.96,flatness));
   vec2 coord=noiseOrigin+vec2(delta.x,delta.y)*(2.*PI*R*basis.z);
   vec2 st=coord+vec2(.32,-.41)*localP.y;
   float big=texture(rock,st/365.).r;
   float grain=texture(rock,st/43.).r;
   float fine=texture(rock,st/7.).r;
   float textureValue=big*.48+grain*.32+fine*.2;
   float macro=clamp(.47+textureValue*1.02,.47,1.28);
   float ridge=texture(rock,st/1120.).r;
   stone=clamp(stone*1.31+stone*(ridge-.45),0.,1.);
   float crag=stone*(.17+abs(big-grain));
   n=normalize(n+vec3(grain-.53,fine-.5,big-.48)*crag);
   vec3 rockColor=mix(vec3(.16,.15,.16),vec3(.68,.62,.54),textureValue);
   float snow=smoothstep(3200.,4400.,meters+650.*sin(basis.y)-max(0.,.88-basis.y)*6300.);
   snow*=smoothstep(.54,.93,flatness+(big-.5)*.36+(grain-.5)*.26+(ridge-.5)*.25);
   vec3 snowColor=mix(vec3(.68,.78,.91),vec3(1.,.99,.97),textureValue);
   color=mix(color,rockColor,near*stone*.8);
   color=mix(color,snowColor,near*snow*.56);
   float faceNoise=texture(rock,(coord*vec2(1.03,.36)+vec2(.18,.59)*localP.y)/670.).r;
   float fissure=texture(rock,vec2(coord.x+.41*coord.y,localP.y+.27*coord.y)/232.).r;
   color*=1.+stone*(fissure-.415)*1.06*near;
   float iceLine=smoothstep(.5,.79,flatness+faceNoise*.51+grain*.25-.41);
   color=mix(color,vec3(.13,.14,.17)+faceNoise*vec3(.35,.31,.29),stone*near*(1.-iceLine)*.49);
   color*=1.+near*min(1.,mountain+stone)*(.76*(faceNoise-.42)+.37*(big-.42));
   color=mix(color,vec3(.087,.168,.116)*macro,tree*.57*near);
   color*=mix(1.,macro,near*.84);
   float shimmer=texture(rock,coord*vec2(.047,.18)+clockTime*.024).r;
   vec3 stream=mix(vec3(.045,.268,.335),vec3(.32,.72,.74),shimmer);
   stream=mix(stream,vec3(.098,.251,.274)+shimmer*.095,paris);
   stream+=vec3(.38,.41,.44)*pow(max(0.,1.-facing),4.)+smoothstep(.65,.88,shimmer)*.19;
   color=mix(color,stream,wet*.94);
   water=max(water*(1.-detail),wet);
 }
 if(theme>1.5)color=ramp(meters);
 vec3 east=normalize(vec3(basis.z*up.y+basis.w*up.z,-up.x*basis.z,-up.x*basis.w));
 vec3 hill=normalize(up+((g.b-.502)*east+(g.a-.502)*cross(up,east))*3.5*(1.-water));
 vec3 normal=normalize(mix(n,hill,far));
 float diffuse=max(dot(normal,sun),0.)*(1.-mountainShadow);
 vec3 skyLight=vec3(.39,.515,.70)*(.61+.39*flatness);
 vec3 lit=color*(skyLight*(1.-mountainShadow*.21)+vec3(.78,.66,.5)*diffuse);
 vec3 distant=color*sqrt(max(.055,dot(hill,sun)*1.12+.345));
 vec3 fill=mix(lit,distant,far);
 vec3 rgb=mix(color*vec3(.085,.127,.25)+vec3(.007,.013,.04),fill,light);
 // The shared GGX pass supplies water highlights.
 float lamp=smoothstep(.018,.86,texture(nightMap,uv).r);
 if(theme<.5){
    rgb+=vec3(1.54,1.,.51)*lamp*(1.-smoothstep(-.22,.03,sunUp))*mix(.38,1.,far);
    float amount=smoothstep(80000.,700000.,distanceM)*cloudPower;
    vec2 cloudUV=uv-vec2(clockTime*.00009,0.);
    float cloud=smoothstep(.19,.99,texture(clouds,cloudUV).r);
    float shadow=smoothstep(.29,.88,texture(clouds,cloudUV-vec2(.0011,.0018)).r);
    rgb*=1.-.24*shadow*amount;
    rgb=mix(rgb,vec3(.96,.98,1.)*(.1+light*(.69+.24*cloud)),cloud*amount*.87);
 }
 float rim=pow(1.-facing,3.8)*smoothstep(16000.,1350000.,distanceM);
 rgb=mix(rgb,vec3(.38,.70,1.)*(light*.94+.08),rim*.82);
 rgb+=vec3(.46,.55,.65)*rim*rim*light;
 rgb*=mix(vec3(1.),vec3(.42,.54,.68),occlusion(localP)*light);
 rgb=atmosphere(rgb,slant,light);
 if(theme>.5&&theme<1.5)rgb=gouache(uv,land,up,facet,n,view,water,far,light,slant);
 if(isProfile>.5&&abs(geo.x)<profile.x){
    float dist=abs(geo.y-profile.y)*R;
    float b=1.-smoothstep(profile.z,profile.z*1.55,dist);
    if(abs(geo.x-profile.w)<profile.z*5./R)b=max(b,1.-smoothstep(3.*profile.z,4.*profile.z,dist));
    rgb=mix(rgb,vec3(1.,.78,.32),b);
 }
 writeSurface(mix(normal,up,water*.86),mix(.82,.13,water),0.);
    gl_FragColor=vec4(rgb,1.);
}

