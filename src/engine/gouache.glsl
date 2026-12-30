// Hand-tinted topographic relief. The geometric slopes and hydrology determine
// the pigment, including a scale-dependent symbol width for narrow streams.
uniform sampler2D brush,alpineInk;
uniform vec2 paperPhase;
float parisWater(vec2 uv){return texture(alpineInk,uv*vec2(2048./3072.,2048./2752.)).a;}
uniform vec4 editionArea;
uniform vec3 editionTint;
uniform vec4 foliageTint;
vec3 gouache(vec2 uv,vec3 land,vec3 up,vec3 face,vec3 n,vec3 view,inout float water,float far,float daylight,float slant){
 vec2 map=relativeUV(geo,vec4(6.79,45.905,.56,.35));
 vec2 alp=massifUV(geo);
 float area=weight(map);
 float region=weight(alp);
 float local=1.-smoothstep(55000.,250000.,distanceM);
 float close=1.-smoothstep(550.,5700.,distanceM);
 float visible=1.-smoothstep(31000.,94000.,distanceM);
 // The phase is reduced in double precision before upload. Fine and broad
 // paper marks stay registered to the ground while orbiting or panning.
 vec2 m=paperPhase+delta*40030173.6;
 vec2 st=m/8192.;
 vec4 wash=texture(brush,st);
 vec4 med=texture(brush,st*4.);
 vec4 dry=texture(brush,st*16.);
 vec4 tiny=texture(brush,st*128.);
 float wide=wash.r-.5;
 float brushwork=(med.r-.5)*.43+(wash.g-.5)*.31+(dry.g-.5)*.26;
 float grain=mix(brushwork,(tiny.r-.5)*.33+(dry.g-.5)*.24+(med.g-.5)*.23,close);
 float pigment=wide*.65+grain;
 vec3 contour=texture(alpineInk,map).rgb*255.;
 float width=clamp(distanceM*.0081,0.,218.);
 float riverD=min((contour.r-128.)*3.53-width*1.16,(contour.g-128.)*1.76-width*.26);
 float pen=max(.82,distanceM*.00066);
 float river=(1.-smoothstep(-pen,pen,riverD))*area;
 float trailDist=(contour.b-128.)*1.09-width*.15;
 float trail=(1.-smoothstep(-pen,pen,trailDist))*area*smoothstep(900.,5300.,distanceM);
 vec2 c=cityUV(geo),v=valleyUV(geo);
 float seineMask=weight(c)*parisWater(c);
 float arveMask=weight(v)*texture(arve,v).b;
 float lake=texture(alps,alp).b*region;
 float stream=max(max(mix(lake,river,area),arveMask),seineMask)*local;
 float globeRiver=smoothstep(.27,.83,texture(clouds,uv).g)*smoothstep(390000.,1550000.,distanceM);

 // Modulate the wash by real vegetation and soil colours. Use only
 // the chroma and value in a limited palette, preserving the paper texture.
 vec4 tint=vec4(0.);
 if(distanceM<2600000.){
   for(int i=3;i<=6;i++){
     vec4 im=tile(i,delta);
     tint.rgb=mix(tint.rgb,im.rgb,im.a);
     tint.a=max(tint.a,im.a);
   }
 }
 float verdure=smoothstep(.002,.067,tint.g-tint.r)*smoothstep(-.04,.016,tint.g-tint.b);
 float soil=smoothstep(.015,.15,tint.r-tint.g);
 float wet=smoothstep(.021,.081,tint.b-tint.r)*(1.-smoothstep(.13,.24,tint.r))*smoothstep(-.018,.042,tint.b-tint.g);
 float atlas=tint.a*(1.-region*.82)*(1.-weight(c));
 float ocean=max(water,wet*atlas*(1.-smoothstep(1600.,3350.,meters)));

 float shore=(1.-smoothstep(-.45*pen,3.*pen,abs(riverD)))*area*local;
 // Resolve the narrower IGN shore without retaining the overview outline.
 float fineBank=weight(v)*(1.-smoothstep(430.,1000.,distanceM));
 stream=mix(stream,arveMask,fineBank);
 float pool=clamp(max(max(stream,globeRiver*.87),ocean),0.,1.);
 
 float beach=(1.-smoothstep(0.,6.*pen,riverD))*area*local;
 if(fineBank>0.){
   vec2 dx=vec2(1.72/2048.,0.);
   float reach=max(max(texture(arve,v+dx).b,texture(arve,v-dx).b),max(texture(arve,v+dx.yx).b,texture(arve,v-dx.yx).b));
   beach=mix(beach,smoothstep(.045,.91,reach),fineBank);
   shore=mix(shore,1.-smoothstep(.0,.46,abs(arveMask-.42)),fineBank);
 }
 float coverage;
 vec4 osm=district(delta,coverage);
 // Keep the hand-drawn alpine chart intact at its original map scale.
 float printWeight=1.-area*smoothstep(3800.,11200.,distanceM);
 float outer=coverage*printWeight;
 float hydro=outer*(1.-max(area,weight(c)));
 float wetMask=osm.r/max(.001,coverage);
 pool=mix(pool,smoothstep(.38,.89,wetMask),hydro);
 shore=max(shore,hydro*(1.-smoothstep(.03,.35,abs(wetMask-.51))));
 beach=max(beach,hydro*smoothstep(.01,.34,wetMask)*(1.-smoothstep(.35,.72,wetMask)));
 float woodland=osm.g*printWeight;
 float category=osm.b/max(.001,coverage);
 float cityInk=band(category,.196)*outer;
 float farm=band(category,.4)*outer;
 float sand=band(category,.6)*outer;
 float cliff=band(category,.8)*outer;
 float ice=band(category,1.)*outer;
 // Avoid overwriting precise live banks or drawing a forest across roads.
 float localCover=1.-area;
 woodland=max(woodland,coverA.x*.87*localCover);
 farm=max(farm,coverA.z*localCover);
 cityInk=max(cityInk,coverA.w*.91*localCover);
 sand=max(sand,coverB.x*(.46+.48*editionTint.y)*localCover);
 ice=max(ice,coverB.y*localCover);
 pool=max(pool,coverB.z*localCover*(1.-.97*hydro));
 float road=osm.a*printWeight;
 float latitude=abs(sin(geo.y+basis.y));
 float green=land.g-land.r;
 float dryLand=smoothstep(.011,.17,-green)*smoothstep(.24,.64,land.r);
 float canopy=texture(alps,alp).a*region;
 float grass=clamp(.56+wide*1.06+grain*.34+.114*visible*sin(st.y*4.712389+st.x*1.570796)-.14*canopy,0.,1.);
 vec3 meadow=mix(vec3(.345,.578,.309),vec3(.795,.875,.532),grass);
 vec3 jade=mix(vec3(.196,.416,.285),vec3(.58,.757,.402),grass);
 meadow=mix(meadow,jade,.42*canopy+.19*smoothstep(.015,.093,green));
 meadow=mix(meadow,vec3(.89,.696,.403)+pigment*.27,dryLand*(1.-region));
 vec3 field=mix(vec3(.792,.804,.508),vec3(.158,.418,.253),verdure);
 field=mix(field,vec3(.894,.674,.368),soil);
 field*=.72+.60*sqrt(clamp(tint.g,0.,1.));
 meadow=mix(meadow,field,atlas*.63);
 meadow=mix(meadow,mix(vec3(.718,.817,.489),vec3(.352,.546,.262),smoothstep(.004,.093,green)),weight(c)*.75);
 vec3 grove=mix(vec3(.234,.536,.342),vec3(.117,.362,.275),latitude);
 vec3 leafWash=foliageTint.rgb+vec3(.04,.14,.045);
 grove=mix(grove,leafWash,foliageTint.a*coverA.x);
 meadow=mix(meadow,vec3(.753,.836,.443)+pigment*.22,coverA.y*.33);
 meadow=mix(meadow,vec3(.249,.574,.421)+grain*.27,coverB.w*.56);
 meadow=mix(meadow,grove+vec3(wide*.3+grain*.13),woodland*.81);
 meadow=mix(meadow,vec3(.839,.747,.584)+grain*.12,cityInk*.91);
 meadow=mix(meadow,vec3(.859,.735,.375)+pigment*.26,farm*.5);
 meadow=mix(meadow,vec3(.926,.749,.494)+pigment*.19,sand*.83);
 meadow=mix(meadow,vec3(.914,.802,.661)+pigment*.17,band(road,.215)*outer*.8);
 vec3 east=normalize(vec3(basis.z*up.y+basis.w*up.z,-up.x*basis.z,-up.x*basis.w));
 vec4 g=texture(globalDEM,uv);
 vec3 hill=normalize(up+((g.b-.502)*east+(g.a-.502)*cross(up,east))*6.3);
 vec3 normal=normalize(mix(mix(n,face,.35*visible),hill,far));
 float steep=1.-clamp(dot(normal,up),0.,1.);
 float noon=dot(sun,normal);
 float lit=clamp(.45+noon*.67,0.,1.);
 float ochre=smoothstep(.72,.95,grass+wide+.03)*(1.-smoothstep(.04,.21,steep));
 meadow=mix(meadow,vec3(.945,.749,.455),ochre*.53);
 float treeLine=mix(3500.,1400.,smoothstep(.12,.94,latitude));
 float snowLevel=mix(5430.,500.,smoothstep(.34,.99,latitude));
 // Seasonal summit tint for Fuji, independent of the DEM sample.
 float cone=weight(relativeUV(geo,vec4(138.727,35.36,.35,.28)));
 snowLevel=mix(snowLevel,2310.,region);
 snowLevel=mix(snowLevel,2670.,cone);
 treeLine=mix(treeLine,2080.,cone);
 float elev=meters+pigment*590.+grain*375.;
 float high=smoothstep(treeLine+160.,treeLine+655.,elev+steep*430.);
 float snow=smoothstep(snowLevel-310.,snowLevel+380.,elev-steep*490.);
 float cut=clamp(steep*2.+wide*.91+grain*.52,0.,1.);
 float planeNoon=dot(normalize(mix(face,n,.29)),sun);
 float planes=clamp(floor((planeNoon*.81+.224)*5.+grain*1.6)*.24,0.,1.);
 vec3 clay=mix(vec3(.169,.213,.295),vec3(.748,.662,.556),smoothstep(.19,.95,planes));
 clay=mix(clay,vec3(.357,.343,.342),cut*.43);
 vec3 frost=mix(vec3(.258,.348,.501),vec3(1.,.995,.944),smoothstep(.19,.76,.17*lit+.83*planes));
 float crag=smoothstep(.16,.51,steep+grain*.48+wide*.28);
 snow=clamp(snow*(1.-crag*.97)+smoothstep(.91,.986,latitude)*.83,0.,1.);
 high=max(high,cliff*.86);
 snow=max(snow,ice*(1.-crag*.44));
 vec3 slopePaint=mix(clay,frost,smoothstep(.15,.88,snow));
 vec3 turf=meadow*(.69+.375*lit+.084*planes);
 turf+=vec3(.069,.03,-.01)*lit;
 turf=mix(turf,vec3(.19,.36,.225),clamp(.33-noon*.92,0.,.53));
 vec3 ink=mix(turf,slopePaint,max(high,snow));
 // On the Colorado Plateau the exposed strata follow elevation. These are
 // illustrated pigments, independent of the measured terrain and water mask.
 vec2 plate=abs(localP.xz-editionArea.xy)/max(1.,editionArea.z);
 float fadePlate=editionArea.w*(1.-smoothstep(.58,.98,max(plate.x,plate.y)));
 float rim=fadePlate*smoothstep(.035,.26,steep+wide*.05)*(1.-snow);
 vec3 fleck=mix(vec3(.42,.39,.382),vec3(.937,.856,.69),clamp(.44+wide+.18*grain+.36*lit,0.,1.));
 ink=mix(ink,fleck*(.68+.42*lit),rim*editionTint.x*.79);
 vec3 strata=mix(vec3(.709,.373,.217),vec3(.966,.77,.47),.54+.37*sin(meters*.35+wide*.5));
 ink=mix(ink,strata*(.59+.44*lit),rim*editionTint.y*.77);
 float canyon=weight(relativeUV(geo,vec4(-112.35,36.18,3.9,1.7)))*local;
 if(canyon>.001){
   float cutbank=(1.-smoothstep(1880.,2330.,meters+pigment*146.))*(1.-woodland*.87);
   float h=meters+wide*32.+grain*16.;
   float layer=.5+.5*sin(h*.0305+sin(h*.017)*1.24);
   float ledge=smoothstep(.58,.92,layer)*.34+smoothstep(1430.,1760.,h)*.31;
   vec3 sandstone=mix(vec3(.673,.316,.205),vec3(.971,.731,.483),ledge+grain*.32);
   sandstone=mix(vec3(.394,.274,.268),sandstone,smoothstep(620.,940.,h));
   sandstone*=.595+.358*lit+.192*planes;
   ink=mix(ink,sandstone,cutbank*canyon);
 }
 ink+=vec3(.145,.125,.084)*pigment;
 ink+=vec3(.14,.13,.102)*grain*(1.+high*.39);
 // Ochre edge and the broken dark line of the trail.
 ink=mix(ink,vec3(.961,.729,.422)*(.83+.2*lit),trail*.93);
 float dash=step(.52,fract((st.x+.66*st.y)*28.));
 ink=mix(ink,vec3(.294,.19,.117),trail*dash*(1.-smoothstep(0.,.48*pen,abs(trailDist+width*.14)))*.62);
 ink=mix(ink,vec3(.895,.727,.412)+wide*.18,beach*.75);
 ink=mix(ink,vec3(.292,.36,.204),shore*.60);
 vec3 aqua=mix(vec3(.241,.577,.712),vec3(.473,.776,.86),clamp(.58+pigment+dot(up,view)*.24,0.,1.));
 aqua=mix(aqua,vec3(.176,.408,.647),ocean*smoothstep(0.,6200.,-meters)*.85);
 float glints=mix(mix(texture(brush,st*3.).b,wash.b,area),tiny.b,close);
 aqua=mix(aqua,vec3(1.,.985,.853),smoothstep(.23,.67,glints)*(.81+.17*sin(clockTime*1.3+wide*37.)));
 aqua*=1.-.29*shore;
 aqua=mix(aqua,vec3(.255,.795,.736)+.05*grain,fadePlate*editionTint.z*(1.-smoothstep(0.,61.,-meters))*.5);
 if(reefBand>.002){
   float spurs=reefBand+wide*.47+brushwork*.36+grain*.31;
   float bar=smoothstep(.29,.79,spurs);
   vec3 shelf=mix(vec3(.079,.486,.57),vec3(.176,.805,.749),bar);
   shelf=mix(shelf,vec3(.82,.888,.649),smoothstep(.704,1.,spurs+grain*.26));
   shelf=mix(shelf,vec3(.15,.552,.44),smoothstep(.866,1.08,spurs+wide*.32));
   float foam=1.-smoothstep(.016,.054,abs(spurs-.745));
   shelf+=.2*foam*smoothstep(-.22,.09,brushwork)+grain*.24;
   aqua=mix(aqua,shelf,smoothstep(.06,.46,reefBand)*.91);
 }
 float depthInk=fadePlate*editionTint.z;
 float shallows=1.-smoothstep(0.,340.,-meters);
 float bed=sin(log(1.+max(.0,-meters))*9.7+wide*.6);
 aqua=mix(aqua,mix(vec3(.081,.292,.54),vec3(.346,.837,.796),shallows)+vec3(.06,.07,.049)*bed+grain*.19,depthInk*.55*(1.-smoothstep(.01,.63,reefBand)));
 water=pool;
 ink=mix(ink,aqua,pool);
 ink=mix(ink,vec3(.773,.571,.356),smoothstep(.285,.64,road)*.88);
 ink=mix(ink,vec3(.996,.887,.638)*(.86+.14*lit),smoothstep(.58,.91,road)*.92);
 float lighting=1.-occlusion(localP)*.365;
 ink*=vec3(lighting,lighting*.915+.085,lighting*.69+.31);
 ink=mix(ink,vec3(.812,.869,.769),smoothstep(1.29,3.05,slant/distanceM)*.63*local);
 ink=mix(ink,mix(vec3(.831,.864,.713),vec3(.658,.795,.878),high),smoothstep(3.1,12.,slant/distanceM)*.83*local);
 float sunlight=smoothstep(-.75,.39,dot(up,sun));
 ink=mix(ink*vec3(.45,.57,.72),ink,mix(daylight,sunlight,far));
 float limb=pow(1.-max(dot(up,view),0.),3.)*far;
 ink=mix(ink,vec3(.588,.872,.918),limb*.57);
 return clamp(ink,0.,1.);
}
