"""Original miniature architecture. Coordinates are local to each surveyed site."""
from math import cos, pi, sin

import numpy as np

from scene_tools import MeshParts, bump, connect, link, material, mesh, mix_color, noise, ramp, rgb, texture_coords
from summit_granite import summit_rock


class Model(MeshParts):
    def box(self, center, size, slot):
        x, y, z = center
        a, b, c = (n / 2 for n in size)
        points = [(x+i*a, y+j*b, z+k*c) for k in (-1, 1)
                  for i, j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        self.add(points, [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)], slot)

    def object(self, name, materials, folder, position, scale=1):
        data = mesh(name, self.vertices, self.faces, materials, self.slots, smooth=False)
        ob = link(name, data, folder, position)
        ob.scale = (scale,)*3
        return ob


def finishes(palette):
    materials = []
    for name, color, roughness in palette:
        mat, shader = material(name, color, roughness)
        if roughness > .68:
            at = texture_coords(mat)
            grain = noise(mat, at, 34, 3, .67)
            patina = ramp(mat, grain, [(.20, 'afa69a'), (.51, 'e8ddc7'), (.79, 'fff7e8')])
            connect(mat, mix_color(mat, .42, rgb(color), patina, 'MULTIPLY'), shader.inputs['Base Color'])
            bump(mat, shader, noise(mat, at, 150, 2, .62), .20, .002)
        materials.append(mat)
    return materials


def terrace(folder,name,point,extent,oval):
    n=40 if oval else 4
    rings=[]
    top=point[2]+.0045
    for level in (0,1):
        ring=[]
        for j in range(n):
            a=2*pi*j/n+(0 if oval else pi/4)
            x,y=extent[0]*cos(a),extent[1]*sin(a)
            ring.append((point[0]+x,point[1]+y,top if level else top-.012))
        rings+=ring
    m=Model()
    m.add(rings,[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)],0)
    m.add(rings[n:],[tuple(range(n))],1)
    m.object(name,finishes([("Terrace ashlar","a39479",.88),("Gravel paths","b6ab8c",.9)]),folder,(0,0,0))
    return (point[0],point[1],top)


def eiffel(folder, point):
    mats = finishes([("Puddled iron", "85543a", .47), ("Sunlit ironwork","b98a56",.48),
                     ("Paris limestone","cec3aa",.82)])
    m = Model()
    levels = [(0,.252),(.13,.194),(.27,.143),(.44,.102),(.55,.079),(.7,.048),(.88,.026),(.96,.024)]
    corners = [(-1,-1),(1,-1),(1,1),(-1,1)]
    for i,(rx,ry) in enumerate(corners):
        sx,sy = corners[(i+1)%4]
        m.box((rx*.245,ry*.245,.006),(.094,.094,.043),2)
        for j,((z,a),(zz,b)) in enumerate(zip(levels,levels[1:])):
            m.branch((rx*a,ry*a,z),(rx*b,ry*b,zz),.023/(1+j*.24),.019/(1+j*.24),0)
            if j:
                for t0,t1 in [(0,.5),(.5,1)]:
                    for f,g in [(t0,t1),(t1,t0)]:
                        m.branch(((rx+(sx-rx)*f)*a,(ry+(sy-ry)*f)*a,z),
                                 ((rx+(sx-rx)*g)*b,(ry+(sy-ry)*g)*b,zz),.0053,.0045,1)
        arch=[]
        for t in np.linspace(0,1,17):
            arch.append(((rx+(sx-rx)*t)*.228,(ry+(sy-ry)*t)*.228,
                         .035+.19*sin(pi*t)**.70))
        for a,b in zip(arch,arch[1:]):
            m.branch(a,b,.010,.010,0)
    for h,w in [(.275,.344),(.555,.197),(.958,.080)]:
        m.box((0,0,h),(w,w,.018),1)
        m.box((0,0,h-.013),(w*.94,w*.94,.022),0)
    m.branch((0,0,.95),(0,0,1.085),.016,.002,1)
    support=terrace(folder,"Paris • Champ de Mars terrace",point,(.181,.181),False)
    ob=m.object("Paris • Eiffel Tower lattice and observation decks",mats,folder,support,.45)
    ob.rotation_euler.z=.10
    return ob


def colosseum(folder,point):
    mats=finishes([("Travertine light","d4ae7a",.85),("Travertine shadow","a78359",.88),
                   ("Roman brick bands","b68864",.84),("Arena sand","d5b374",.97)])
    m=Model()
    def ring(angle,r,z):
        return (cos(angle)*.53*r,sin(angle)*.398*r,z)
    def wall(a,b,inside,outside,z0,z1,slot):
        p=[ring(angle,r,z) for z in (z0,z1)
           for angle,r in [(a,inside),(a,outside),(b,outside),(b,inside)]]
        m.add(p,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],slot)
    bays=48
    for j in range(bays):
        a,b=2*pi*j/bays,2*pi*(j+1)/bays
        wall(a,b,.001,.68,-.02,.019,3)
        for step in range(6):
            wall(a,b,.57+step*.052,.626+step*.052,.019,.027+step*.015,step%2)
        tiers=3 if sin(a+.55)>.00 else (2 if sin(a+.55)>-.32 else 1)
        for tier in range(tiers):
            z=tier*.087
            wall(a,b,.875,1.013,z,z+.012,2)
            wall(a,a+(b-a)*.16,.88,1,z+.012,z+.086,0)
            # Masonry spandrel above the true open arch.
            for k in range(8):
                fa,fb=k/8,(k+1)/8
                angles=[a+(b-a)*(.16+.84*f) for f in (fa,fb)]
                low=[z+.047+.028*sin(pi*f)**.65 for f in (fa,fb)]
                p=[ring(t,r,h) for t,h0 in zip(angles,low) for h in (h0,z+.087) for r in (.88,1)]
                m.add(p,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(1,5,7,3),(0,2,6,4)],0)
        wall(a,b,.87,1.025,tiers*.087,tiers*.087+.013,0)
    support=terrace(folder,"Rome • travertine forecourt",point,(.069,.055),True)
    ob=m.object("Rome • Colosseum open arcades and cavea",mats,folder,support,.126)
    ob.rotation_euler.z=1.06
    return ob


def midi(folder,xy,height,z):
    mats=finishes([("Aiguille granite","85786b",.92),("Summit masonry","e7d6af",.83),
                   ("Slate and cable steel","475057",.46),("Mountain glazing","6c9ba6",.30),
                   ("Cabin vermilion enamel","bb3728",.38)])
    x,y=xy(6.8875,45.8789)
    base=np.array([x,y,z])
    summit_rock(folder,base)
    m=Model()
    for px,py,floor,w,d in [(.023,.017,.21,.145,.108),(-.229,-.035,.095,.163,.11)]:
        m.box((px,py,floor+.035),(w,d,.085),1)
        m.box((px,py,floor+.081),(w*1.10,d*1.10,.011),2)
        for i in range(5):
            m.box((px+(i-2)*w*.182,py-d*.505,floor+.044),(w*.117,.006,.036),3)
        m.box((px,py,floor-.011),(w*1.19,d*1.26,.036),0)
        for j in range(3):
            m.box((px+w*.501,py+(j-1)*d*.26,floor+.045),(.005,.017,.036),3)
        m.box((px-w*.21,py+d*.10,floor+.093),(w*.52,d*.67,.024),1)
        m.box((px-w*.21,py+d*.10,floor+.107),(w*.55,d*.70,.005),2)
        for k in range(9):
            xx=px+(k-4)*w*.14
            m.branch((xx,py-d*.72,floor+.005),(xx,py-d*.72,floor+.025),.0017,.0017,2)
        m.branch((px-w*.58,py-d*.72,floor+.026),(px+w*.58,py-d*.72,floor+.026),.002,.002,2)
        m.box((px,py-d*.65,floor+.003),(w*1.18,d*.23,.008),2)
        # Stone plinth, projecting steel deck brackets and glazed window sills.
        m.box((px,py,floor-.032),(w*1.03,d*1.12,.034),0)
        for side in (-1,1):
            xx=px+side*w*.41
            m.branch((xx,py-d*.46,floor-.036),(xx,py-d*.73,floor+.001),.0035,.003,2)
        for i in range(5):
            xx=px+(i-2)*w*.182
            m.box((xx,py-d*.545,floor+.045),(w*.012,.003,.036),2)
            m.box((xx,py-d*.544,floor+.024),(w*.14,.007,.004),0)
        # Standing seams, snow-retention rail, chimney and leeward snow strip.
        for i in range(10):
            m.box((px+(i-4.5)*w*.104,py,floor+.0873),(.0013,d*1.08,.0020),2)
        m.box((px+w*.30,py+d*.22,floor+.102),(.012,.013,.037),0)
        m.box((px+w*.30,py+d*.22,floor+.123),(.016,.017,.005),2)
        m.box((px,py+d*.46,floor+.087),(w*.98,d*.10,.004),1)
    for i in range(8):
        m.branch((.023,.017,.29+i*.025),(.023,.017,.315+i*.025),
                 .0080-i*.00083,.0072-i*.00083,4 if i%2==0 else 1)
    for px,py in [(-.015,-.015),(.059,-.012),(.025,.051)]:
        m.branch((px,py,.294),(.023,.017,.362),.0016,.0016,2)
    m.box((-.229,-.091,.138),(.064,.015,.046),2)
    start=np.array([-.036,.004,.232]); end=np.array([-.164,-.035,.166])
    for side in (-.018,.018):
        offset=np.array([0,side,0])
        for dh,rad in [(0,.009),(.035,.003)]:
            a=start+offset+[0,0,dh]; b=end+offset+[0,0,dh]
            m.branch(a,b,rad,rad,2)
        for t in np.linspace(0,1,7):
            p=start*(1-t)+end*t+offset
            m.branch(p,p+[0,0,.035],.002,.002,2)
    for t in np.linspace(0,1,24):
        p=start*(1-t)+end*t
        m.branch(p+[0,-.02,0],p+[0,.02,0],.008,.008,1)
    for side in (-.018,.018):
        for t in np.linspace(0,.8,5):
            a=start*(1-t)+end*t+[0,side,-.009]
            b=start*(1-t-.2)+end*(t+.2)+[0,side,.023]
            m.branch(a,b,.0018,.0018,2)
    m.object("Aiguille du Midi • station, skybridge and summit antenna",mats,folder,base)
    sx,sy=xy(6.884,45.901)
    lower=np.array([sx,sy,float(height(6.884,45.901))+.065])
    upper=base+[-.229,-.106,.150]
    def on_line(t):
        return upper*(1-t)+lower*t-[0,0,.105*4*t*(1-t)]
    lines=Model()
    for off in (-.012,.012):
        points=[on_line(t)+[off,0,0] for t in np.linspace(0,1,31)]
        for a,b in zip(points,points[1:]):
            lines.branch(a,b,.0019,.0019,2)
    lines.box(lower, (.12,.10,.10),1)
    lines.object("Lift • twin suspended cables and lower terminal",mats,folder,(0,0,0))
    cabin=Model()
    contour=[(-.046,-.035),(-.033,-.043),(.033,-.043),(.046,-.035),(.046,.035),(.033,.043),(-.033,.043),(-.046,.035)]
    for a,b,sa,sb,slot in [(-.176,-.16,.77,1,4),(-.16,-.137,1,1.07,4),
                            (-.137,-.088,1.07,.96,3),(-.088,-.083,.96,.96,4),(-.083,-.077,.98,.87,2)]:
        pts=[(xx*s,yy*s,h) for h,s in [(a,sa),(b,sb)] for xx,yy in contour]
        cabin.add(pts,[(j,(j+1)%8,(j+1)%8+8,j+8) for j in range(8)]+[tuple(range(8,16)),tuple(range(7,-1,-1))],slot)
    for xx,yy in contour+[(-.046,0),(.046,0),(0,.043),(0,-.043)]:
        cabin.branch((xx*1.07,yy*1.07,-.137),(xx*.96,yy*.96,-.086),.0024,.0021,2)
    cabin.branch((-.035,0,-.077),(-.006,0,-.018),.0038,.0035,2)
    cabin.branch((.035,0,-.077),(-.006,0,-.018),.0038,.0035,2)
    cabin.box((0,0,-.008),(.039,.030,.017),2)
    car=cabin.object("Lift • red gondola",mats,folder,on_line(.38))
    for frame in list(range(1,112,4))+[56,112]:
        t=.38+.21*(1-cos(2*pi*(frame-1)/111))
        car.location=on_line(t)
        car.keyframe_insert(data_path='location',frame=frame)
    return base
