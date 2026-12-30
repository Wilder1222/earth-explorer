"""Real-elevation meshes for the Europe-facing atlas and the Chamonix-side massif."""
from math import pi

import bpy
import numpy as np

from atlas_landmarks import colosseum, eiffel, midi
from atlas_stage import RELIEF_PALETTE, atmosphere, forest, paint, shot
from scene_tools import ASSETS, ROOT, bilinear, camera, collection, link, rgb, vertex_attribute


def blend(a,b,t):
    a,b=np.asarray(a),np.asarray(b)
    return a+(b-a)*np.asarray(t)[...,None]


def palette(height,stops):
    colors=np.array([rgb(c)[:3] for _,c in stops])
    return np.stack([np.interp(height,[z for z,_ in stops],c) for c in colors.T],axis=-1)


def satellite_frame(lon,lat):
    lon,lat=np.radians([lon,lat])
    east=[-np.sin(lon),np.cos(lon),0]
    up=[np.cos(lat)*np.cos(lon),np.cos(lat)*np.sin(lon),np.sin(lat)]
    return np.array([east,np.cross(up,east),up])


def focus(d,k):
    # Stereographic radial scaling is continuous and invertible even on the far hemisphere.
    x,y,z=d.T
    den=(1+k*k)+(1-k*k)*z
    return np.column_stack([2*k*x/den,2*k*y/den,((1-k*k)+(1+k*k)*z)/den])


class Europe:
    def __init__(self):
        self.frame=satellite_frame(9.0,60.0)
        self.eye=np.array([0.,-12.9,11.4])
        self.k=.31
        self.axes=np.array([3.22,3.22,2.15])
        self.rome=self.direction(12.4923,41.8902)[0]
        self.low=np.fromfile(ASSETS/"world-height.i16",'<i2').reshape(1080,2160)
        with np.load(ROOT/"data/raw/atlas-europe.npz") as f:
            self.detail=f['elevation']
            self.water=f['water']
            self.satellite=f['satellite']
            self.w,self.s,self.e,self.n=f['bounds']

    def elevation(self,l,p):
        l,p=np.atleast_1d(l),np.atleast_1d(p)
        z=bilinear(self.low,(l+180)/360,(90-p)/180,wrap=True)
        use=(l>self.w)&(l<self.e)&(p>self.s)&(p<self.n)
        z[use]=bilinear(self.detail,(l[use]-self.w)/(self.e-self.w),(self.n-p[use])/(self.n-self.s))
        return z

    def geodetic(self,direction):
        earth=focus(direction,self.k)@self.frame
        return np.degrees(np.arctan2(earth[:,1],earth[:,0])),np.degrees(np.arcsin(np.clip(earth[:,2],-1,1)))

    def direction(self,l,p):
        l,p=np.radians(l),np.radians(p)
        v=np.column_stack([np.cos(p)*np.cos(l),np.cos(p)*np.sin(l),np.sin(p)])
        return focus(v@self.frame.T,1/self.k)

    def placement(self,direction,z):
        # A smooth local map enlargement makes Rome's inland site legible at model scale.
        # The tangent shift decays before the surrounding countries and preserves the site itself.
        dot=np.clip(direction@self.rome,-1,1)
        stretch=.65*np.exp(-np.arccos(dot)/.033)
        direction=direction+(direction-dot[:,None]*self.rome)*stretch[:,None]
        direction/=np.linalg.norm(direction,axis=1)[:,None]
        normal=direction/self.axes
        normal/=np.linalg.norm(normal,axis=1)[:,None]
        pos=np.maximum(z,0)
        upland=np.clip((pos-680)/1650,0,1)
        rise=pos*.000076 + .011*(1-np.exp(-pos/110)) + .044*upland**1.45
        return direction*self.axes+normal*rise[:,None],normal

    def site(self,l,p):
        point,normal=self.placement(self.direction(l,p),self.elevation(l,p))
        return point[0]-normal[0]*.008,normal[0]

    def gardens(self,points):
        # Level only the small architectural footprints. The scientific DEM stays untouched.
        for l,p,r in [(2.2945,48.8583,.181),(12.4923,41.8902,.067)]:
            anchor,_=self.site(l,p)
            dist=np.linalg.norm(points[:,:2]-anchor[:2],axis=1)
            region=(dist<r*1.9)&(points[:,2]>0)
            f=np.clip((dist[region]/r-1)/.9,0,1)
            f=f*f*(3-2*f)
            points[region,2]=anchor[2]*(1-f)+points[region,2]*f


def globe_mesh(folder,nx=1152,ny=660):
    lon,lat=np.meshgrid(np.arange(nx)*2*pi/nx,np.linspace(-pi/2,pi/2,ny+1)[1:-1])
    local=np.stack([np.cos(lat)*np.cos(lon),np.cos(lat)*np.sin(lon),np.sin(lat)],axis=-1).reshape(-1,3)
    south,north=len(local),len(local)+1
    local=np.vstack([local,[0,0,-1],[0,0,1]])
    rings=np.arange(south,dtype=np.int32).reshape(ny-1,nx)
    adjacent=np.roll(rings,-1,axis=1)
    quads=np.stack([rings[:-1],adjacent[:-1],adjacent[1:],rings[1:]],axis=-1).reshape(-1,4)
    tris=np.vstack([np.column_stack([np.full(nx,south),adjacent[0],rings[0]]),
                    np.column_stack([rings[-1],adjacent[-1],np.full(nx,north)])]).astype(np.int32)
    data=bpy.data.meshes.new("ETOPO • continuous regional focus sphere")
    data.vertices.add(len(local))
    corners=np.concatenate([quads.ravel(),tris.ravel()])
    starts=np.concatenate([np.arange(0,quads.size,4,dtype=np.int32),
                           quads.size+np.arange(0,tris.size,3,dtype=np.int32)])
    data.loops.add(len(corners)); data.loops.foreach_set('vertex_index',corners)
    data.polygons.add(len(starts)); data.polygons.foreach_set('loop_start',starts)
    return link("Europe • spherical ETOPO terrain and ocean",data,folder),local


def europe_scene():
    geo=Europe()
    obj,local=globe_mesh(collection("Europe • globe relief"))
    data=obj.data
    lon,lat=geo.geodetic(local)
    elev=geo.elevation(lon,lat)
    world,_=geo.placement(local,elev)
    geo.gardens(world)
    data.vertices.foreach_set('co',np.asarray(world,np.float32).ravel())
    data.polygons.foreach_set('use_smooth',np.ones(len(data.polygons),bool))
    data.update(calc_edges=True)
    vertex_attribute(data,'elevation_meters',elev)
    vertex_attribute(data,'longitude_deg',lon)
    vertex_attribute(data,'latitude_deg',lat)
    dry=np.clip((41-lat)/8+.19*np.cos(lon*.23)+.09*np.sin(lat*.6),0,1)
    hues=RELIEF_PALETTE
    land=palette(elev,[(0,'a2a46a'),(300,'8f9d61'),(780,'6b8054'),(1430,'868965'),
                       (2170,hues['graniteFace']),(3380,hues['graniteEdge'])])
    arid=palette(elev,[(0,'c8af78'),(680,'bba16b'),(2300,'a79a7b')])
    land=blend(land,arid,dry)
    sat=np.stack([bilinear(geo.satellite[:,:,k],(lon+180)/360,(90-lat)/180,True) for k in range(3)],axis=-1)/255.
    vegetation=np.clip((sat[:,1]-sat[:,0]+.028)*7,0,1)
    land=blend(land,rgb(hues['mossShade'])[:3],vegetation*(1-dry)*.56)
    land=blend(land,np.maximum(sat,.015)**1.75,np.minimum(.24,np.maximum(elev,0)/2000))
    snowline=np.clip(2600-(lat-46)*68,480,3500)
    snow=np.clip((elev-snowline+230)/430,0,1)
    snow=np.maximum(snow,np.clip((abs(lat)-70)/9,0,1)*np.clip(elev/130,0,1))
    land=blend(land,rgb(hues['snow'])[:3],snow)
    ocean=palette(-elev,[(0,hues['shallowWater']),(65,'448fa0'),(260,'306f83'),(1500,hues['deepWater']),(5400,'23495b')])
    wet=np.clip((5-elev)/10,0,1)
    colors=blend(land,ocean,wet)
    inland=(lon>geo.w)&(lon<geo.e)&(lat>geo.s)&(lat<geo.n)&(elev>0)
    water=bilinear(geo.water,(lon[inland]-geo.w)/(geo.e-geo.w),(geo.n-lat[inland])/(geo.n-geo.s))/255.
    colors[inland]=blend(colors[inland],rgb('438795')[:3],water*.88)
    wet[inland]=np.maximum(wet[inland],water)
    rock=np.clip((elev-830)/1200,0,1)*(1-snow)
    paint(data,colors,wet,rock,'Marine shelf, moss and alpine limestone',carved=True)
    obj['visual_style']='Relief · geographic silhouette, mineral bedding, matte forest canopies'
    obj['projection']='Regional focus about 9 E, 60 N on an oblate display globe. Point attributes retain geographic degrees and source metres.'
    rng=np.random.default_rng(1824)
    # Plant in groves with irregular clearings; leave dry plains and summit rock open.
    groups=3400
    l=rng.uniform(-19,48,groups); p=rng.uniform(34,72,groups)
    count=rng.integers(6,24,groups)
    l=np.repeat(l,count)+rng.normal(0,.31,count.sum())
    p=np.repeat(p,count)+rng.normal(0,.18,count.sum())
    z=geo.elevation(l,p)
    patch=np.sin(l*.83+p*.64)+.7*np.cos(p*1.25-l*.47)
    keep=(z>38)&(z<1820)&(p<69)&(patch>-.64)&((p>41)|(z>320))
    # Keep the monument silhouettes clear.
    for x,y in [(2.2945,48.8583),(12.4923,41.8902)]:
        keep&=((l-x)**2/(1.62**2)+(p-y)**2/(1.30**2))>1
    l,p,z=l[keep],p[keep],z[keep]
    roots,up=geo.placement(geo.direction(l,p),z)
    roots-=up*.0035
    clear=np.ones(len(roots),bool)
    for xx,yy,margin in [(2.2945,48.8583,.22),(12.4923,41.8902,.21)]:
        site,_=geo.site(xx,yy)
        clear&=np.linalg.norm(roots[:,:2]-site[:2],axis=1)>margin
    roots,up,z,p=(v[clear] for v in (roots,up,z,p))
    types=rng.integers(0,3,len(z))+3*((z<720)&(p<57))
    forest(collection("Europe • woodland groves"),roots,up,rng.uniform(.018,.043,len(z)),types,rng)
    sites=collection("Europe • architectural landmarks")
    for maker,l,p in [(eiffel,2.2945,48.8583),(colosseum,12.4923,41.8902)]:
        point,_=geo.site(l,p)
        ob=maker(sites,point)
        ob['longitude_deg']=l; ob['latitude_deg']=p
    stage=collection("Europe • clouds and camera")
    atmosphere(stage,True)
    shot(stage,"Europe above the clouds",geo.eye,(0,0,.16),8.78)
    italy,_=geo.site(12.4923,41.8902)
    camera(stage,"Italy and the Roman amphitheatre",italy+[1.1,-2.9,1.95],italy+[0,.018,.006],.98)
    return obj


class Massif:
    def __init__(self):
        with np.load(ROOT/"data/raw/atlas-massif.npz") as f:
            self.dem=f['elevation']
            self.w,self.s,self.e,self.n=f['bounds']
        self.cover=np.fromfile(ASSETS/"alps-cover.u8",'u1').reshape(1184,1536)
        self.axis_lat=np.array([45.860,45.865,45.870,45.875,45.880,45.885,45.890,45.895,45.900,
                                45.905,45.910,45.915,45.920,45.925,45.930])
        self.axis_lon=np.array([6.924,6.927,6.929,6.934,6.936,6.939,6.940,6.944,6.946,
                                6.943,6.940,6.934,6.928,6.925,6.924])
        self.station_xy=self.xy(6.8875,45.8789)
        self.station_z=float(self.raw_height(6.8875,45.8789))

    def xy(self,lon,lat):
        return (6.907-lon)*39.4,(45.882-lat)*56.55

    def lonlat(self,x,y):
        return 6.907-x/39.4,45.882-y/56.55

    def survey(self,l,p):
        u=(l-6.105)/1.02; v=(46.235-p)/.545
        elev=bilinear(self.dem,(l-self.w)/(self.e-self.w),(self.n-p)/(self.n-self.s))
        cover=self.cover[np.clip((v*1184).astype(int),0,1183),np.clip((u*1536).astype(int),0,1535)]
        return elev,cover

    def ice(self,l,p):
        axis=np.interp(p,self.axis_lat,self.axis_lon)
        side=(l-axis)*39.4
        width=np.interp(p,[45.86,45.887,45.913,45.929],[.26,.31,.205,.040])
        mask=np.clip((1-abs(side)/width)*4,0,1)*np.clip((p-45.859)*800,0,1)*np.clip((45.930-p)*650,0,1)
        phase=(p-45.86)*1410+abs(side)*2+.12*np.sin(l*590+p*230)
        cracks=np.exp(-(np.sin(phase*pi)/.32)**2)*mask
        medial=np.exp(-((side/width+.26+.12*np.sin(180*p))/.15)**2)*mask
        return mask,cracks,medial

    def raw_height(self,l,p):
        e,cover=self.survey(np.asarray(l),np.asarray(p))
        ice,cracks,_=self.ice(l,p)
        x,y=self.xy(l,p)
        folds=.020*np.sin(21*x-7*y+np.sin(y*3))+.011*np.sin(39*x+22*y)
        broken=np.clip((e-1550)/1000,0,1)*np.where(cover==70,.16,1)
        return (e-900)*.00093+folds*broken+ice*.061-cracks*.039

    def needle(self,x,y,cx,cy):
        px=x-self.station_xy[0]-cx; py=y-self.station_xy[1]-cy
        az=np.arctan2(py,px)
        dist=np.hypot(px,py*1.15)*(1+.07*np.sin(5*az)+.055*np.cos(9*az))
        w=np.clip((.305-dist)/.215,0,1)
        return w*w*(3-2*w)

    def height(self,l,p):
        z=self.raw_height(l,p)
        x,y=self.xy(l,p)
        # Embed the common sculpt in the surveyed mountain, tapering under its skirt.
        px=x-self.station_xy[0]+.09; py=y-self.station_xy[1]
        w=np.clip((.66-np.hypot(px,py*1.14))/.31,0,1)
        z=z+(np.minimum(z,self.station_z-.60)-z)*w*w*(3-2*w)
        return z


def grid_mesh(folder,x,y,z):
    ny,nx=z.shape
    idx=np.arange(nx*ny,dtype=np.int32).reshape(ny,nx)
    quads=np.stack([idx[:-1,:-1],idx[:-1,1:],idx[1:,1:],idx[1:,:-1]],axis=-1).reshape(-1,4)
    m=bpy.data.meshes.new('GLO-30 • Chamonix massif')
    m.vertices.add(nx*ny)
    m.vertices.foreach_set('co',np.stack([x,y,z],axis=-1).astype(np.float32).ravel())
    m.loops.add(quads.size)
    m.loops.foreach_set('vertex_index',quads.ravel())
    m.polygons.add(len(quads))
    m.polygons.foreach_set('loop_start',np.arange(0,quads.size,4,dtype=np.int32))
    m.polygons.foreach_set('use_smooth',np.ones(len(quads),bool))
    m.update(calc_edges=True)
    return link("Mont Blanc massif • physical relief",m,folder)


def massif_scene():
    geo=Massif()
    x,y=np.meshgrid(np.linspace(-11.0,10.8,1082),np.linspace(-8.9,10.4,906))
    lon,lat=geo.lonlat(x,y)
    meters,cover=geo.survey(lon,lat)
    ice,cracks,medial=geo.ice(lon,lat)
    z=geo.height(lon,lat)
    # Roll the rear exhibit edge below the clouds, beyond the featured massif.
    z-=np.clip((y-6.2)/3.7,0,1)**2*2.7
    ob=grid_mesh(collection("Alps • surveyed terrain"),x,y,z)
    data=ob.data
    vertex_attribute(data,'source_elevation_m',meters)
    vertex_attribute(data,'ESA_WorldCover',cover)
    vertex_attribute(data,'Mer_de_Glace_visual_mask',ice)
    sy,sx=np.gradient(z,y[1,0]-y[0,0],x[0,1]-x[0,0])
    slope=np.hypot(sx,sy)
    hues=RELIEF_PALETTE
    grass=palette(meters,[(700,'92a66d'),(1560,'849959'),(2050,hues['mossLight']),(2680,'b3a779')])
    land=blend(grass,rgb(hues['mossShade'])[:3],(cover==10)*.79)
    mineral=np.clip((meters-1510)/970,0,1)*np.clip((slope+.2)/1.05,0,1)
    mineral=np.maximum(mineral,(cover==60)*.96)
    stone=palette(meters,[(1200,hues['graniteShade']),(2300,hues['graniteFace']),(3200,'a49b8f'),
                         (4300,hues['graniteEdge'])])
    land=blend(land,stone,mineral)
    snow=np.clip((meters-2680+150*np.clip(sy,-1,1))/590,0,1)*np.clip((2.75-slope)/1.33,0,1)
    snow=np.maximum(snow,(cover==70)*np.clip((2.6-slope)/.90,0,1))
    snow=np.maximum(snow,np.clip((meters-3730)/400,0,1)*np.clip((3.75-slope)/1.15,0,1))
    needles=np.maximum(geo.needle(x,y,.023,.017),geo.needle(x,y,-.229,-.035))
    snow*=1-needles*.96
    mineral=np.maximum(mineral,needles)
    land=blend(land,rgb('877d72')[:3],needles)
    land=blend(land,rgb(hues['snow'])[:3],snow)
    tongue=blend(rgb('bfd8de')[:3],rgb('719aab')[:3],cracks*.85)
    debris=np.clip((lat-45.908)/.022,0,1)*.68+medial*.75
    tongue=blend(tongue,rgb('9b9489')[:3],np.clip(debris,0,.95))
    land=blend(land,tongue,ice)
    water=(cover==80)
    land=blend(land,rgb('59868a')[:3],water*.98)
    paint(data,land,np.maximum(ice*.50,water),mineral*(1-snow)*(1-ice),
          'Alpine meadow, granite, moraine and firn',carved=True)
    ob['visual_style']='Relief · glacial channels, granite strata, planted treeline'
    rng=np.random.default_rng(1284)
    xx=rng.uniform(-10,10,84000); yy=rng.uniform(-7.2,7.9,len(xx))
    l,p=geo.lonlat(xx,yy); m,c=geo.survey(l,p)
    keep=(c==10)&(m<2290)
    xx,yy,l,p,m=(v[keep] for v in (xx,yy,l,p,m))
    roots=np.column_stack([xx,yy,geo.height(l,p)-.006-np.clip((yy-6.2)/3.7,0,1)**2*2.7])
    forest(collection("Alps • forest below tree line"),roots,np.tile([0,0,1.],(len(roots),1)),
           rng.uniform(.047,.112,len(m)),rng.integers(0,3,len(m))+3*((m<1500)&(rng.random(len(m))<.24)),rng)
    sites=collection("Alps • Aiguille du Midi")
    summit=midi(sites,geo.xy,geo.height,geo.station_z)
    stage=collection("Alps • alpine light and camera")
    atmosphere(stage,False)
    shot(stage,"Chamonix to the Mer de Glace",(4.15,-13.3,9.8),(-.2,.2,1.84),12.75)
    camera(stage,"Aiguille du Midi and its lift",summit+[2.45,-4.7,1.72],summit+[-.03,-.13,.008],2.40)
    return ob
