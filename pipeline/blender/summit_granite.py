"""An exposed granite ridge with two building seats, clefts and wind-packed snow."""
import numpy as np

from scene_tools import bump, connect, link, material, mesh, mix_color, node, noise, rgb, texture_coords
from scans import triplanar


def summit_rock(folder, base):
    # Model units match the station. Each shoulder has its own joint orientation.
    x, y = np.meshgrid(np.linspace(-.96, .77, 134), np.linspace(-.81, .78, 116))
    peaks = [
        (.023,.017,.196,.087,.064,.20,1.65), (-.229,-.035,.079,.091,.064,-.26,1.72),
        (.17,.05,.119,.031,.048,.38,1.88), (.22,-.12,-.094,.045,.030,.73,1.72),
        (-.38,.035,-.020,.032,.049,-.43,1.65), (-.19,-.20,-.19,.045,.026,.24,1.68),
        (.00,.22,-.058,.040,.055,-.60,1.75)]
    field = np.full_like(x,-4.)
    for px,py,top,a,b,angle,grade in peaks:
        dx,dy=x-px,y-py
        u=dx*np.cos(angle)+dy*np.sin(angle)
        v=-dx*np.sin(angle)+dy*np.cos(angle)
        distance=np.maximum.reduce([abs(u)-a,abs(v)-b,(abs(.68*u+.79*v)-.90*(a+b)*.64)])
        fall=np.maximum(distance,0)
        field=np.maximum(field,top-grade*fall-.77*fall**1.35)
    # Outcrops incline across the crest. Break a seam before it crosses either building seat.
    vein=x*17.6-y*8.1+.84*np.sin(y*14+x*3)+.27*np.sin(x*27+y*19)
    joint=np.exp(-((np.sin(vein*np.pi/2)/.30)**2))
    grain=np.sin(58*x-31*y+np.sin(25*y))*np.cos(37*y+2*x)
    deck=np.maximum(np.clip((.129-np.hypot(x-.023,(y-.017)*1.17))/.055,0,1),
                    np.clip((.142-np.hypot(x+.229,(y+.035)*1.18))/.065,0,1))
    exposed=1-deck
    field+=exposed*(.017*np.sin(vein*2.7)+.007*grain-.025*joint)
    # Narrow wind-packed shelves accumulate in discontinuous lee channels.
    channel=np.exp(-((y+.18-.22*x-.028*np.sin(16*x))/.037)**2)
    channel+=.88*np.exp(-((x-.21-.33*y-.027*np.sin(21*y))/.030)**2)
    shelter=np.clip(.74+.24*np.sin(12*x+5*y)+.18*np.cos(19*y-3*x),.30,1)
    snow=np.clip((channel-.29)*1.55,0,1)*exposed*shelter
    field+=snow*.022
    # The twin ropes leave the north portal above a cleft in the shoulder.
    run=np.maximum(0,-y-.10)
    lateral=abs(x-(-.229+.40*run))
    mouth=np.clip((.13-lateral)/.068,0,1)*np.clip((-.083-y)/.046,0,1)
    field+=mouth*(np.minimum(field,.006-1.98*run)-field)
    margin=np.maximum(abs((x+.095)/.865),abs((y+.015)/.795))
    field-=np.clip((margin-.73)/.27,0,1)**2*2.5
    ny,nx=x.shape
    idx=np.arange(nx*ny).reshape(ny,nx)
    triangles=np.concatenate([np.stack([idx[:-1,:-1],idx[:-1,1:],idx[1:,:-1]],-1).reshape(-1,3),
                              np.stack([idx[:-1,1:],idx[1:,1:],idx[1:,:-1]],-1).reshape(-1,3)])
    pts=np.stack([x,y,field],axis=-1).reshape(-1,3)
    tint=np.clip(.47+.13*np.sin(vein)+.14*np.sin(10*x+16*y)+.07*grain-.24*joint,0,1)
    stops=[0,.32,.57,.81,1]
    tones=np.array([rgb(h)[:3] for h in ('535859','747674','928c80','a89e8a','c2b7a3')])
    pigment=np.stack([np.interp(tint,stops,col) for col in tones.T],axis=-1)
    ice=np.array(rgb('abc0c6')[:3])
    firn=ice+(np.array(rgb('f0efe5')[:3])-ice)*snow[...,None]
    pigment+=(firn-pigment)*snow[...,None]**1.2
    mat,bsdf=material("Summit granite, veins and wind-packed snow",'928c80',.87)
    data=mesh("Jointed granite and snow shelves",pts.tolist(),triangles.tolist(),[mat],smooth=True)
    attr=data.color_attributes.new(name='Summit pigment',type='FLOAT_COLOR',domain='POINT')
    rgba=np.ones((len(pts),4),np.float32)
    rgba[:,:3]=pigment.reshape(-1,3)
    attr.data.foreach_set('color',rgba.ravel())
    base_color=node(mat,'ShaderNodeVertexColor','Rock and snow')
    base_color.layer_name=attr.name
    at=texture_coords(mat)
    stone,grain,_=triplanar(mat,"rock_face_03",at,1.12)
    lithology=mix_color(mat,.48,base_color.outputs['Color'],stone,'MULTIPLY')
    connect(mat,lithology,bsdf.inputs['Base Color'])
    bump(mat,bsdf,grain,.34,.006)
    ob=link("Summit granite • split shoulders and snow gullies",data,folder,base)
    ob['role']='Artistic ground detail over Copernicus DEM'
    return ob
