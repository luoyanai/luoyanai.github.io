"""Laboratory and tooling geometry. Tool and sheet coordinates are metric."""
from pathlib import Path
import numpy as np
import cv2
from scipy.spatial import Delaunay
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import CubicSpline


HERE = Path(__file__).resolve().parent
FIGURE = HERE.parent / "assets/figure-4.png"


def _finish(ar, rgb, metal, rough, kind=0):
    ar[:, 8:11] = rgb
    ar[:, 11:14] = (metal, rough, kind)
    return ar


def _custom_mesh(m, pos, normals, rgb, metal, rough, kind=0, uv=None):
    return _finish(m.matdata(np.asarray(pos), np.asarray(normals), uv, "alum", kind),
                   rgb, metal, rough, kind)


def _box(m, center, half, rgb, metal, rough, kind=0):
    return _finish(m.box(center, half, "alum"), rgb, metal, rough, kind)


def _shaped_prism(m, center, xy, depth, rgb, metal, rough):
    c=np.array(center); xy=np.array(xy)
    pts=[]; normals=[]
    for i,p in enumerate(xy):
        j=(i+1)%len(xy);q=xy[j]
        for z,nn in [(depth/2,[0,0,1]),(-depth/2,[0,0,-1])]:
            ring=[(0,0,z),(*p,z),(*q,z)]
            if z<0: ring=ring[::-1]
            pts.extend(ring);normals.extend([nn]*3)
        verts=np.array([[*p,-depth/2],[*q,-depth/2],[*q,depth/2],[*p,depth/2]])[[0,1,2,0,2,3]]
        nn=m.unit([q[1]-p[1],p[0]-q[0],0])
        pts.extend(verts);normals.extend([nn]*6)
    return _custom_mesh(m,c+np.array(pts),normals,rgb,metal,rough)


def _rounded_rectangle(half_x,half_y,r):
    pts=[]
    for x,y,start in [(half_x-r,half_y-r,0),(-half_x+r,half_y-r,90),
                      (-half_x+r,-half_y+r,180),(half_x-r,-half_y+r,270)]:
        a=np.deg2rad(np.arange(start,start+91,15))
        pts.extend(np.column_stack([x+r*np.cos(a),y+r*np.sin(a)]))
    return np.array(pts)


def _socket(m, x,y,z, head_r=.004, h=.0023):
    v=[_finish(m.cyl([x,y,z],[x,y,z+h],head_r,"brushed",32),(.41,.415,.41),.80,.25)]
    a=np.linspace(0,np.pi*2,7)
    verts=np.stack([x+head_r*.53*np.cos(a),y+head_r*.53*np.sin(a),np.full_like(a,z+h+.000045)],axis=1)
    fan=np.stack([verts[0].repeat(1).reshape(3)] + list(verts[1:]))
    poly=np.concatenate([fan[[0,j,j+1]] for j in range(1,5)])
    v.append(_custom_mesh(m,poly, np.tile([0,0,1],(len(poly),1)),(.064,.067,.075),.52,.46))
    return v


def _base_plate(m):
    # Each grid cell contains a recessed tapped blind hole. Top edge of the bore
    # transitions via a machined countersink, giving real depth and parallax.
    pitch=.05
    n=24
    a=np.arange(n)*2*np.pi/n+np.pi/4
    u=np.column_stack([np.cos(a),np.sin(a)])
    outer=.5*pitch*u/np.abs(u).max(axis=1)[:,None]
    edge=.00383*u
    bore=.00270*u
    nx,ny=30,22
    centers=np.array([[(i-(nx-1)/2)*pitch+.05,(j-(ny-1)/2)*pitch-.05]
                      for j in range(ny) for i in range(nx)])
    arrays=[]
    def annulus(out,inn,za,zb,normal,rgb,metal,rough,kind):
        zvec=lambda a,z:np.column_stack([a,np.full(n,z)])
        q=np.stack([zvec(out,za),zvec(np.roll(out,-1,axis=0),za),
                    zvec(np.roll(inn,-1,axis=0),zb),zvec(inn,zb)],axis=1)
        qp=q[:,[0,1,2,0,2,3]].reshape(-1,3)
        template=np.asarray(normal,dtype=float)
        if template.shape==(3,):template=np.tile(template,(n,1))
        normal6=np.repeat(template,6,axis=0)
        xyz=qp+np.pad(centers,((0,0),(0,1)))[:,None,:]
        ns=np.broadcast_to(normal6,xyz.shape)
        arrays.append(_custom_mesh(m,xyz.reshape(-1,3),ns.reshape(-1,3),rgb,metal,rough,kind))
    z=-.008
    annulus(outer,edge,z,z,[0,0,1],(.57,.565,.545),.79,.45,5)
    mid=m.unit(u+np.roll(u,-1,axis=0))
    annulus(edge,bore,z,z-.0010,np.column_stack([-mid*.62,np.full(n,.785)]),
            (.49,.49,.47),.85,.26,0)
    annulus(bore,bore,z-.001,z-.0048,np.column_stack([-mid,np.zeros(n)]),
            (.20,.19,.175),.7,.52,0)
    annulus(bore,np.zeros_like(bore),z-.0048,z-.0048,[0,0,1],(.102,.105,.106),.4,.62,0)
    return np.concatenate(arrays)


def _post(m, pos, size, span, horizontal=False):
    # T-slot extrusion and narrow insert lines, including an end cap.
    x,y,z=pos;w=size/2
    axis=(span/2,w,w) if horizontal else (w,w,span/2)
    a=[_box(m,pos,axis,(.44,.44,.44),.77,.29)]
    for s in [-1,1]:
        if horizontal:
            a.append(_box(m,(x,y-w-.00025,z+s*size*.21),(span/2-.001,.00038,.00145),(.1,.098,.097),.4,.55))
            a.append(_box(m,(x,y+w+.00025,z+s*size*.21),(span/2-.001,.00038,.00145),(.1,.098,.097),.4,.55))
        else:
            for side in [-1,1]:
                a.append(_box(m,(x+s*size*.21,y+side*(w+.00022),z),
                              (.0015,.00038,span/2-.001),(.11,.11,.11),.44,.52))
                a.append(_box(m,(x+side*(w+.00022),y+s*size*.21,z),
                              (.00038,.0015,span/2-.001),(.11,.11,.11),.44,.52))
    return a


def _panelwall(m, y, front):
    sheets=[]
    sign=-1 if front else 1
    # Real factory panel seams a few millimetres wide.
    for i in range(-7,8):
        for j in range(-2,5):
            x=i*.58+.143;z=j*.43+.12
            d=np.sin(i*18+j*5.27)*.009
            rgb=(.346+d,.332+d,.330+d) if front else (.413+d,.405+d,.394+d)
            sheets.append(_box(m,(x,y,z),(.289,.011,.214),rgb,.14,.72,3))
            # flush panel screws on alternate upper corners 
            if (i+j)%3==0 and abs(i)<4 and 0<=j<3:
                cy=y+sign*.011
                sheets.append(_finish(m.cyl([x-.257,cy,z+.183],[x-.257,cy+sign*.0007,z+.183],.0039,"steel",20),
                                      (.32,.316,.31),.56,.41))
    sheets.append(_box(m,(0,y-sign*.015,.6),(8,.005,3),(.14,.13,.13),.08,.87))
    return sheets


def get_scene(m):
    out=[_base_plate(m)]
    out.append(_box(m,(.05,-.05,-.0445),(.75,.55,.0308),(.29,.297,.303),.68,.44))
    for x,y,half in [(.05,-.601,(.75,.002,.016)),(.05,.501,(.75,.002,.016)),
                     (-.701,-.05,(.002,.55,.016)),(.801,-.05,(.002,.55,.016))]:
        out.append(_box(m,(x,y,-.047),half,(.265,.26,.249),.72,.33))
    # table rails, mount plate and working legs
    for side in (-1,1):
        out+=_post(m,(.05,-.05+.508*side,-.105),.053,1.42,horizontal=True)
        for sx in (-1,1):out+=_post(m,(.05+.668*sx,-.05+.497*side,-.47),.065,.75)
    out.append(_shaped_prism(m,[0,0,-.004],_rounded_rectangle(.088,.090,.009),.008,(.25,.247,.242),.72,.42))
    for x in [-.074,.074]:
        for y in [-.075,.075]:out+=_socket(m,x,y,.000004,.0053,.003)
    out+=_panelwall(m,1.185,True)
    out+=_panelwall(m,-2.20,False)
    out.append(_box(m,(3,0,1),(.044,6,3),(.357,.354,.347),.08,.78,3))
    out.append(_box(m,(-3,0,1),(.044,6,3),(.38,.377,.367),.08,.78,3))
    out.append(_box(m,(0,0,-.854),(6,6,.015),(.265,.267,.255),.13,.74))
    # Extruded test-cell frame present in the author photo, beyond entire moving envelope.
    for x0 in [.89,1.58]:
        out+=_post(m,(x0,.89,.30),.043,2.27)
        out+=_post(m,(x0,.99,-.23),.042,1.15)
    out+=_post(m,(1.235,.89,1.415),.043,.733,horizontal=True)
    out+=_post(m,(1.235,1.045,1.415),.043,.733,horizontal=True)
    for x0 in [.89,1.58]:
        out.append(_box(m,(x0,.963,1.415),(.0215,.094,.0215),(.40,.4,.4),.79,.30))
        out.append(_box(m,(x0,.867,1.366),(.024,.003,.065),(.345,.352,.353),.79,.34))
    # Machine-vision body with heatsink, knurled lens barrel, optical front and pedestal.
    x,y,z=m.SENSOR
    out+=_post(m,(x+.083,y-.105,-.218),.041,1.21)
    out.append(_shaped_prism(m,[x+.083,y-.105,-.833],_rounded_rectangle(.072,.072,.009),.012,(.225,.222,.218),.7,.42))
    out.append(_box(m,[x+.032,y-.103,z-.036], [.071,.024,.005],(.347,.347,.348),.74,.29))
    out.append(_box(m,[x+.064,y-.103,z-.055],[.007,.024,.025],(.294,.292,.29),.66,.39))
    out.append(_box(m,[x,y-.097,z],[.034,.050,.026],(.15,.157,.168),.62,.43))
    for j in range(11):
        for side in (-1,1):
            yp=y-.05-j*.0081
            out.append(_box(m,(x+side*.034,yp,z),(.002,.0019,.0258),(.125,.13,.14),.68,.38))
    for yl,yh,rr,color,rgh in [(-.049,-.043,.022,(.47,.47,.465),.27),(-.044,-.035,.025,(.20,.202,.21),.29),
                (-.036,-.018,.025,(.11,.113,.119),.32),(-.019,-.012,.029,(.22,.225,.227),.38),
                (-.013,-.002,.029,(.105,.108,.111),.32),(-.003,-.001,.024,(.065,.122,.155),.11)]:
        out.append(_finish(m.cyl([x,y+yl,z],[x,y+yh,z],rr,"steel",64),color,.76,rgh))
    out.append(_box(m,[x+.0363,y-.078,z+.008],[.0004,.003,.002],(.19,.55,.25),.08,.34,4))
    # Flexible rear cable with a gentle drop to the post, without polygonal elbows.
    route=np.array([[x,y-.144,z],[x,y-.181,z],[x+.030,y-.229,z-.018],[x+.080,y-.225,z-.068],
                    [x+.110,y-.142,z-.115],[x+.106,y-.124,z-.216],[x+.106,y-.124,-.63]])
    dense=CubicSpline(np.arange(len(route)),route,bc_type="natural")(np.linspace(0,len(route)-1,65))
    for a,b in zip(dense,dense[1:]):out.append(_finish(m.cyl(a,b,.0031,"rubber",10),(.088,.089,.089),.01,.54))
    return np.ascontiguousarray(np.concatenate(out))


def _bowl(x,y):
    # The paper's die is a rounded-rectangle drawn pocket with a centre pad.
    # Return surface height measured along the workpiece local positive z.
    power=3.45
    def radius(rx,ry):
        return (np.abs(x/rx)**power+np.abs(y/ry)**power+1e-13)**(1/power)
    def sigmoid(t):
        t=np.clip(t,0,1)
        return t*t*t*(10+t*(-15+t*6))
    # Rounded transition at both sides of a draw; longitudinal taper creates
    # different highlight bands as the actual world surface rotates.
    outer=radius(.0382,.0543)
    pad=radius(.0175,.0278)
    z=.01162-.0241*(1-sigmoid((outer-.61)/.43))+.01065*(1-sigmoid((pad-.58)/.49))
    # The broad edge lands carry shallow spring-back from forming. Smooth
    # metre-scale normal variation reflects real light across each flange.
    flange=sigmoid((outer-.92)/.27)
    z+=flange*(.00064*np.sin(1.45+44*y+12*x)+.00058*np.sin(42*x-64*y)
               +.00028*np.cos(160*x+12*y)*np.sin(26*y))
    z+=.00032*np.cos(3*np.arctan2(y+.00001,x+.00001))*np.exp(-((outer-.82)/.105)**2)
    return z


def _surface_geometry():
    if FIGURE.is_file():
        fig=cv2.imread(str(FIGURE))
        # Foreground mask aligned to the first raw view.
        src=fig[74:250,837:965].astype(int)
        fg=np.uint8((src[:,:,2]-src[:,:,1])>40)
        contour=max(cv2.findContours(fg,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0],key=cv2.contourArea)[:,0,:].astype(float)
        contour=gaussian_filter1d(contour,1.7,axis=0,mode="wrap")[::-1]
        lo,hi=contour.min(0),contour.max(0)
        boundary=(((contour-lo)/(hi-lo)-.5)*[.115,-.165])[::2]
    else:
        boundary=_rounded_rectangle(.0575,.0825,.012)
    xs=np.arange(-.0568,.057,.00122);ys=np.arange(-.082,.082,.00116)
    xx,yy=np.meshgrid(xs,ys)
    xx[::2]+=.00061
    points=np.column_stack([xx.ravel(),yy.ravel()])
    mask=boundary[:,None,:].astype("f4")
    points=points[[cv2.pointPolygonTest(mask,tuple(v),True)>.00060 for v in points]]
    points=np.vstack([boundary,points])
    faces=Delaunay(points).simplices
    centers=points[faces].mean(1)
    keep=[cv2.pointPolygonTest(mask,tuple(v),False)>=0 for v in centers]
    faces=faces[keep]
    z=_bowl(*points.T)
    h=.00002
    dx=(_bowl(points[:,0]+h,points[:,1])-_bowl(points[:,0]-h,points[:,1]))/(2*h)
    dy=(_bowl(points[:,0],points[:,1]+h)-_bowl(points[:,0],points[:,1]-h))/(2*h)
    normal=np.column_stack([-dx,-dy,np.ones_like(dy)])
    normal/=np.linalg.norm(normal,axis=1)[:,None]
    uv=points/np.array([.115,.165])+[.5,.5]
    front=np.c_[points,z]
    thickness=.00085
    rear=front-thickness*normal
    return boundary,front,rear,normal,faces,uv


def get_part(m):
    cache = HERE / ("sheet_v2.npy" if FIGURE.is_file() else "sheet-procedural.npy")
    if cache.is_file():
        return np.load(cache, allow_pickle=False)
    outer,front,rear,n,f,uv=_surface_geometry()
    ar=[]
    for v,ns,idx in [(front,n,f),(rear,-n,f[:,::-1])]:
        ar.append(_custom_mesh(m,v[idx].reshape(-1,3),ns[idx].reshape(-1,3),(.91,.90,.88),.92,.255,1,uv[idx].reshape(-1,2)))
    bound=np.arange(len(outer));j=np.roll(bound,-1)
    quat=np.stack([front[bound],rear[bound],rear[j],front[j]],axis=1)
    edir=front[j]-front[bound]
    norm=m.unit(np.column_stack([edir[:,1],-edir[:,0],np.zeros(len(outer))]))
    if np.mean((norm[:,:2]*outer).sum(1))<0:norm*=-1
    ar.append(_custom_mesh(m,quat[:,[0,1,2,0,2,3]].reshape(-1,3),np.repeat(norm,6,axis=0),(.63,.62,.59),.86,.32,1))
    out=np.ascontiguousarray(np.concatenate(ar))
    np.save(cache, out)
    return out


def get_fixture(m):
    # Mechanical assembly: flange seat, post, saddle, and a backing foot contacting
    # the sheet's central pad. tool0-to-part origin remains exactly 100 mm.
    out=[]
    for a,b,r,color,rough in [(0,.0065,.0315,(.56,.555,.54),.26),(.0065,.010,.0304,(.36,.363,.36),.32),
      (.010,.022,.0278,(.201,.205,.211),.38),(.022,.039,.0217,(.48,.481,.473),.29),
      (.039,.075,.0148,(.469,.47,.465),.30),(.075,.080,.0177,(.47,.47,.46),.30)]:
        out.append(_finish(m.cyl([0,0,a],[0,0,b],r,"alum",72),color,.83,rough))
    for t in [.014,.0175,.0202,.042,.045]:
        r=.02785 if t<.022 else .01485
        out.append(_finish(m.cyl([0,0,t],[0,0,t+.00036],r,"steel",64),(.196,.193,.188),.72,.37))
    for a in np.deg2rad([45,135,225,315]):
        out+=_socket(m,.025*np.cos(a),.025*np.sin(a),.00655,.0028,.0017)
    out.append(_shaped_prism(m,[0,0,.085],_rounded_rectangle(.0120,.019,.003),.01,(.385,.389,.393),.87,.31))
    # Centre-pad thickness is derived from the same surface as the visible draw.
    contact=.100+float(_bowl(0.,0.))-.00085
    out.append(_shaped_prism(m,[0,0,(.090+contact)/2],_rounded_rectangle(.009,.014,.0025),contact-.090,(.165,.17,.173),.43,.43))
    # Two small central clamp fasteners correspond to the visible marks on the photo.
    for x,y in [(-.005,.006),(.005,-.006)]:
        out+=_socket(m,x,y,float(.100+_bowl(x,y))-.00008,.0018,.00080)
    return np.ascontiguousarray(np.concatenate(out))
