"""CAD motion film; metres throughout. Each articulation uses its solved world pose."""
import argparse
import json
import math
import os
import subprocess
from pathlib import Path

os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
import cv2
import moderngl as gl
import numpy as np
from scipy.spatial.transform import Rotation
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
MODEL = HERE.parent / "model"
ARCHIVE = HERE.parents[1] / "ur5-photo/assets/legacy"
DYNAMICS = HERE.parent / "dynamics"
W, H = 1280, 720
I = np.eye(4)
DL = np.diag([1., -1., -1., 1.])
SENSOR = np.array([.35, -1.05, .40])
NAMES = ["base_link","shoulder_link","upper_arm_link","forearm_link","wrist_1_link","wrist_2_link","wrist_3_link"]
MATERIALS = {
    "body": (.67,.675,.68,.48,.42), "alum": (.68,.69,.70,.64,.40),
    "blue": (.42,.69,.82,.12,.36), "black": (.11,.13,.145,.48,.34),
    "rubber": (.07,.081,.085,.02,.69), "steel": (.38,.40,.415,.72,.32),
    "brushed": (.76,.78,.79,.85,.30), "table": (.48,.50,.51,.59,.42),
    "wall": (.43,.445,.45,.025,.80), "led": (.09,.72,.40,.05,.37),
    "optic": (.13,.24,.32,.64,.11), "part": (.87,.88,.89,.57,.31),
    "orange": (.90,.59,.16,.19,.34), "bolt": (.27,.29,.30,.70,.36),
}
def unit(p):
    a=np.asarray(p,dtype=float)
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-14)
def camera(eye,target,up=(0,0,1)):
    e=np.asarray(eye)
    d=unit(e-target); x=unit(np.cross(up,d)); y=np.cross(d,x)
    return np.array([[*x,-x@e],[*y,-y@e],[*d,-d@e],[0,0,0,1]])
def persp(fov,aspect,near,far):
    s=1/np.tan(np.deg2rad(fov)*.5)
    return np.array([[s/aspect,0,0,0],[0,s,0,0],[0,0,(far+near)/(near-far),2*near*far/(near-far)],[0,0,-1,0]])
def wmat(p,name,m):
    p[name].write(np.ascontiguousarray(m.T,dtype="f4").tobytes())
def matdata(p,n,tex,m,kind):
    if not isinstance(m,np.ndarray):
        m=np.broadcast_to(MATERIALS[m],(len(p),5))
    t=np.zeros((len(p),2)) if tex is None else tex
    return np.column_stack([p,n,t,m,np.broadcast_to(kind,len(p))]).astype("f4")
def frame(z):
    z=unit(z); x=unit(np.cross([0,0,1] if abs(z[2])<.95 else [0,1,0],z));return np.column_stack([x,np.cross(z,x),z])
def box(center,half,material,rot=None,kind=0):
    v=[]; n=[]
    for k in range(3):
        e=np.eye(3);u=e[(k+1)%3];t=e[(k+2)%3]
        for side in (-1,1):
            pts=[side*e[k]+a*u+b*t*side for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            for j in (0,1,2,0,2,3):v.append(pts[j]);n.append(side*e[k])
    rot=np.eye(3) if rot is None else rot
    return matdata((np.array(v)*half)@rot.T+center,np.array(n)@rot.T,None,material,kind)
def lathe(a,b,profile,material,segments=48):
    """Revolve local metre-radius profile. Each point may set its own hard/soft normal."""
    a=np.asarray(a);b=np.asarray(b);orient=frame(b-a);dl=np.linalg.norm(b-a)
    verts=[];norms=[]
    rings=[]
    ang=np.arange(segments+1)*2*np.pi/segments
    for t,r,rad,ax in profile:
        verts0=np.column_stack((r*np.cos(ang),r*np.sin(ang),np.full_like(ang,t*dl)))
        norms0=np.column_stack((rad*np.cos(ang),rad*np.sin(ang),np.full_like(ang,ax)))
        rings.append((verts0,norms0))
    for i in range(len(profile)-1):
        for j in (0,1,2,0,2,3):
            k,off=((i,0),(i,1),(i+1,1),(i+1,0))[j]
            verts.append(rings[k][0][off:off+segments]); norms.append(rings[k][1][off:off+segments])
    positions=np.stack(verts).reshape(-1,6,segments,3).transpose(0,2,1,3).reshape(-1,3)
    normals=np.stack(norms).reshape(-1,6,segments,3).transpose(0,2,1,3).reshape(-1,3)
    return matdata(positions@orient.T+a,normals@orient.T,None,material,0)
def cyl(a,b,r,material,n=52):
    return lathe(a,b,[(0,0,0,-1),(0,r*.97,0,-1),(.025,r,1,0),(.975,r,1,0),(1,r*.97,0,1),(1,0,0,1)],material,n)
def taper(a,b,r1,r2,material):
    return lathe(a,b,[(0,0,0,-1),(0,r1,0,-1),(.02,r1,1,0),(.98,r2,1,0),(1,r2,0,1),(1,0,0,1)],material)
def stud(pt,rad,height,ax=(0,0,1)):
    p=np.asarray(pt);d=unit(ax)
    return [cyl(p,p+d*height,rad,"brushed",28),cyl(p+d*height,p+d*(height+.0002),rad*.47,"black",6)]
def workcell():
    items=[]
    def push(*geoms):items.extend(geoms)
    push(box([.05,-.05,-.044],[.78,.59,.036],"table",kind=5),box([.05,-.05,-.087],[.776,.585,.008],"black"))
    push(box([.05,-.05,-.10],[.776,.585,.007],"alum"))
    push(box([0,0,-.0055],[.108,.108,.0055],"steel"))
    for i in [-1,1]:
        for j in [-1,1]:
            items+=stud([.091*i,.091*j,-.0002],.0055,.004)
            push(box([.05+.65*i,-.05+.48*j,-.43],[.03,.03,.33],"steel"))
    # Beyond the robot's working envelope a neutral tiled laboratory wall fills both views.
    push(box([0,1.22,1.0],[10.0,.055,6.0],"wall",kind=3))
    push(box([0,-2.18,1.0],[10.0,.045,6.0],"wall",kind=3))
    push(box([0,0,-.85],[16,16,.055],"wall"),box([-3,0,1.0],[.04,12,6],"wall",kind=3),box([3,0,1.0],[.04,12,6],"wall",kind=3))
    for j in [-1,1]:
        x=.05+j*.757
        push(box([x,-.048,-.066],[.008,.572,.0035],"steel"))
    # Stationary camera: front lens vertex is the pinhole reference, +Y is its view axis.
    x,y,z=SENSOR
    push(box([x,y-.102,z],[.035,.057,.030],"black"))
    for i in range(9):
        yy=y-.048-i*.0097
        for side in (-1,1):
            push(box([x+side*.0356,yy,z],[.0018,.0026,.031],"steel"))
    for y1,y2,r,mat in [(-.052,-.038,.030,"brushed"),(-.040,-.028,.028,"black"),(-.030,-.012,.028,"bolt"),(-.014,-.003,.030,"black"),(-.003,-.001,.0264,"optic")]:
        push(cyl([x,y+y1,z],[x,y+y2,z],r,mat))
    push(box([x+.0375,y-.102,z+.006],[.0007,.005,.0028],"led",kind=4))
    # Floor-mounted camera pedestal outside the metrology table.
    push(box([x+.078,y-.11,-.21],[.018,.019,.60],"alum"),box([x+.078,y-.11,-.818],[.10,.10,.012],"steel"))
    push(box([x+.038,y-.11,z-.037],[.061,.025,.006],"steel"))
    for side in (-1,1):
        push(box([x+.078+side*.010,y-.130,-.21],[.002,.001,.595],"black"))
    # Neat strain-relief cable along the support, entirely outside the acquired image.
    control=np.array([[x,y-.16,z],[x+.01,y-.195,z-.012],[x+.035,y-.200,z-.03],[x+.070,y-.175,z-.055],[x+.084,y-.14,z-.100],[x+.095,y-.126,z-.17],[x+.096,y-.125,-.75]])
    for a,b in zip(control,control[1:]):push(cyl(a,b,.003,"rubber",16))
    return np.concatenate(items)
def fixture():
    # Flange reference at zero; front of central chuck studs seats at the rear of the stamping.
    v=[cyl([0,0,0],[0,0,.012],.03145,"brushed"),cyl([0,0,.010],[0,0,.025],.0299,"black"),
       taper([0,0,.024],[0,0,.046],.028,.0186,"alum"),cyl([0,0,.044],[0,0,.080],.0175,"steel"),
       box([0,0,.082],[.030,.015,.005],"alum"),
       cyl([0,0,.084],[0,0,.0875],.0185,"rubber")]
    for s in [-1,1]:
        v.append(box([s*.0255,0,.086],[.004,.012,.004],"steel"))
    for a in np.deg2rad([45,135,225,315]):
        x=.025*np.cos(a);y=.025*np.sin(a)
        v+=stud([x,y,.012],.0035,.002)
    return np.concatenate(v)
def load_part():
    data=(ARCHIVE/"part.obj").read_text().splitlines()
    verts=np.array([[float(n) for n in l[2:].split()] for l in data if l.startswith("v ")])
    uv=np.array([[float(n) for n in l[3:].split()] for l in data if l.startswith("vt ")])
    faces=np.array([[int(n.split("/")[0])-1 for n in l[2:].split()] for l in data if l.startswith("f ")])
    verts=verts[:,[0,2,1]]*[1,1,-1]
    verts=(verts-(verts.max(0)+verts.min(0))*.5)/np.ptp(verts,axis=0)*np.array([.115,.165,.026])
    normals=vertex_normals(verts,faces,70)
    return matdata(verts[faces].reshape(-1,3),normals,uv[faces].reshape(-1,2),"part",1)
def vertex_normals(v,faces,crease=45):
    from scipy.spatial import cKDTree
    unique,idx=np.unique(np.round(v,7),axis=0,return_inverse=True);idx=idx.reshape(-1)
    pts=v[faces]
    cross=np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0]); fn=unit(cross)
    vinds=idx[faces];sharing=[[] for _ in unique]
    for fi,ids in enumerate(vinds):
        for a in ids:sharing[a].append(fi)
    out=np.zeros_like(pts); ca=np.cos(np.radians(crease))
    for i,flist in enumerate(sharing):
        if not flist:continue
        fl=np.array(flist); nrm=fn[fl]
        acc=unit((nrm@nrm.T>ca)@cross[fl])
        for j,fi in enumerate(fl):
            out[fi,np.where(vinds[fi]==i)[0]]=acc[j]
    return out.reshape(-1,3)
def load_arm(name):
    colored=MODEL/"visual"/(name+".npz")
    if colored.is_file():
        a=np.load(colored);p=a["vertices"];f=a["faces"].astype(int)
        # Original manufacturer submesh materials are applied to all its unmodified vertices.
        ids=a["material_ids"];palette=a["palette"]
        table=np.array([MATERIALS["body"] if max(col)-min(col)<.12 else MATERIALS["blue"] for col in palette[:,:3]])
        params=table[ids.reshape(-1)].repeat(3,axis=0)
        normals=vertex_normals(p,f,42)
        return matdata(p[f].reshape(-1,3),normals,None,params,0)
    a=np.load(MODEL/"meshes"/(name+".npz"));p=a["vertices"];f=a["faces"].astype(int)
    normals=vertex_normals(p,f,39)
    tri=p[f];c=tri.mean(1);n=unit(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]))
    body=np.tile(MATERIALS["alum"],(len(f),1)); cond=np.zeros(len(f),dtype=bool)
    pmin=p.min(0);pmax=p.max(0)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    g=coo_matrix((np.ones(f.size),(f.flatten(),np.roll(f,-1,axis=1).flatten())),shape=(len(p),len(p)))
    components=connected_components(g,directed=False)[1][f[:,0]]
    body[:]=MATERIALS["body"]
    if name=="upper_arm_link":
        cond=np.isin(components,[0,3]) & (c[:,1]>.046)
        body[components==1]=MATERIALS["alum"]
    if name=="forearm_link":
        cond=((components==0) & (c[:,1]>.037))|((components==5)&(c[:,1]<-.039))
        body[components==4]=MATERIALS["alum"]
    if name=="shoulder_link":cond=(components==0)&(c[:,2]>.044)
    if name=="wrist_1_link":cond=(components==0)&(c[:,2]<-.036)
    if name=="wrist_2_link":cond=(components==0)&(c[:,1]<-.036)
    if name=="wrist_3_link":body[:]=MATERIALS["black"]
    if name=="base_link":body[:]=MATERIALS["steel"]
    body[cond]=MATERIALS["blue"]
    return matdata(tri.reshape(-1,3),normals,None,body.repeat(3,axis=0),0)
def worldpoints(v,m):return v@m[:3,:3].T+m[:3,3]
def build_bench():
    return workcell()
def trial_pose():
    from scipy.optimize import least_squares
    from xml.etree.ElementTree import parse
    root=parse(MODEL/"ur5.urdf").getroot()
    joints=[j for j in root.findall("joint") if j.get("type")=="revolute"]
    def hom(rot=None,xyz=None):
        T=np.eye(4)
        if rot is not None:T[:3,:3]=rot
        if xyz is not None:T[:3,3]=xyz
        return T
    def attr(j,n,d):
        return np.fromstring(j.find("origin").get(n,d),sep=" ")
    def fk(q):
        Ts=[np.eye(4)]; t=Ts[0]
        for j,angle in zip(joints,q):
            t=t@hom(Rotation.from_euler("xyz",attr(j,"rpy","0 0 0")).as_matrix(),attr(j,"xyz","0 0 0"))@hom(Rotation.from_rotvec(np.fromstring(j.find("axis").get("xyz"),sep=" ")*angle).as_matrix())
            Ts.append(t)
        t=t@hom(Rotation.from_euler("x",-math.pi/2).as_matrix(),[0,.0823,0])
        return np.array(Ts),t,t@hom(None,[0,0,.100])
    goal=hom(np.column_stack(([1,0,0],[0,0,1],[0,-1,0])),[.4,-.21,.39])
    def solve(target,q0):
        def obj(q):
            l,t,p=fk(q)
            return np.r_[4*(p[:3,3]-target[:3,3]),Rotation.from_matrix(p[:3,:3].T@target[:3,:3]).as_rotvec()]
        ans=least_squares(obj,q0,max_nfev=120)
        return ans.x
    q=solve(goal,[0,-1.8,1.0,-.82,-1.6,.45]); result=fk(q)
    return dict(links=np.tile(result[0][None,...],(16,1,1,1)), tool0=np.tile(result[1][None,...],(16,1,1)),part=np.tile(result[2][None,...],(16,1,1)),goal=np.tile(goal[None,...],(16,1,1)),link_names=np.array(NAMES),times=np.arange(16)/30)
class Studio:
    def __init__(self, data, preview=False):
        self.data=data
        self.ctx=gl.create_standalone_context(require=330); self.ctx.enable(gl.DEPTH_TEST)
        self.program=self.ctx.program(vertex_shader=(HERE/"main.vert").read_text(),fragment_shader=(HERE/"main.frag").read_text())
        self.shadow_program=self.ctx.program(vertex_shader="#version 330\nin vec3 p;uniform mat4 model,viewproj;void main(){gl_Position=viewproj*model*vec4(p,1.);}",fragment_shader="#version 330\nvoid main(){}")
        self.meshes={}
        geo={"world":build_bench(),"fixture":fixture(),"part":load_part()}
        for n in NAMES:geo[n]=load_arm(n)
        self.geom=geo
        for n,ar in geo.items():
            buf=self.ctx.buffer(ar.tobytes())
            va=self.ctx.vertex_array(self.program,[(buf,"3f 3f 2f 3f 1f 1f 1f","p","n","uv","col","metallic","rough","kind")])
            sv=self.ctx.vertex_array(self.shadow_program,[(buf,"3f 44x","p")])
            self.meshes[n]=(va,sv)
        env=cv2.imread(str(ARCHIVE.parent/"studio-lights/studio.exr"),cv2.IMREAD_UNCHANGED)
        assert env is not None
        env=cv2.resize(env,(1024,512)).astype("f2")[:,:,2::-1].copy()
        self.env=self.ctx.texture((1024,512),3,env.tobytes(),dtype="f2");self.env.build_mipmaps();self.env.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR)
        im=cv2.imread(str(ARCHIVE/"stamping.png"))[::-1, :, ::-1].copy()
        self.tex=self.ctx.texture((im.shape[1],im.shape[0]),3,im.tobytes());self.tex.build_mipmaps()
        self.depth=self.ctx.depth_texture((2048,2048));self.depth.repeat_x=self.depth.repeat_y=False;self.depth.filter=(gl.LINEAR,gl.LINEAR)
        self.sbuf=self.ctx.framebuffer(depth_attachment=self.depth)
        shadow_eye=np.array([-1.15,-1.52,2.12]);shadow_aim=np.array([.19,-.1,.25])
        lightvp=np.diag([1/1.42,1/1.15,-2/5.,1]);lightvp[2,3]=-1;lightvp=lightvp@camera(shadow_eye,shadow_aim)
        wmat(self.program,"lightvp",lightvp);wmat(self.shadow_program,"viewproj",lightvp)
        for n,i in [("envmap",0),("objecttex",1),("shadowmap",2)]:self.program[n].value=i
        self.dims=(1920,1080)
        self.fb=self.ctx.framebuffer([self.ctx.renderbuffer(self.dims,3),self.ctx.renderbuffer(self.dims,1)],self.ctx.depth_renderbuffer(self.dims))
        self.views={
            "wide": (np.array([1.00,.67,.69]),np.array([.165,-.145,.32]),36.),
            "sensor":(SENSOR,np.array([SENSOR[0],0,SENSOR[2]]),np.degrees(2*np.arctan(360/1618))),
            "side":(np.array([.84,-.82,.62]),np.array([.24,-.14,.385]),31.5)}
        self.vp={key:persp(fov,16/9,.025,9)@camera(eye,target) for key,(eye,target,fov) in self.views.items()}
        self.local_part=self.geom["part"][:,:3].reshape(-1,3,3)
        self.legend=self.make_legend()
    @staticmethod
    def make_legend():
        im=Image.new("RGBA",(270,43));d=ImageDraw.Draw(im)
        try:
            ft=ImageFont.truetype("segoeui.ttf",19)
        except OSError:
            ft=ImageFont.load_default(size=19)
        d.rounded_rectangle([0,0,261,41],radius=7,fill=(14,22,29,135))
        for x,label,c in [(13,"Target",(255,206,102)),(136,"Current",(106,222,194))]:
            if label=="Target":
                for l in [0,10]:d.line((x+l,21,x+l+6,21),fill=c,width=2)
            else:d.line((x,21,x+19,21),fill=c,width=2)
            d.text((x+27,21),label,font=ft,fill=(248,249,248),anchor="lm")
        return np.array(im)
    def models(self,i):
        d=self.data
        out={"world":I, "fixture":d["tool0"][i], "part":d["part"][i]}
        for name,tf in zip(d["link_names"],d["links"][i]):
            name=name.decode() if isinstance(name,bytes) else str(name);out[name]=tf
        return out
    def projected_outline(self,parttf,vp):
        pts=worldpoints(self.local_part.reshape(-1,3),parttf)
        c=pts@vp[:,:3].T+vp[:,3]
        nd=c[:,:2]/c[:,3:4]
        canvas=np.array([((nd[:,0]+1)*.5*W),((1-nd[:,1])*.5*H)]).T
        im=np.zeros((H,W),np.uint8)
        polys=np.rint(canvas).astype(np.int32).reshape(-1,3,2)
        cv2.fillPoly(im,list(polys),255)
        # All sewing lines and nearly touching joins are internal to the closed projected solid.
        im=cv2.morphologyEx(im,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
        return max(cv2.findContours(im,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0],key=cv2.contourArea)
    @staticmethod
    def dashed(im,contour):
        p=contour.reshape(-1,2);line=np.concatenate([p,p[:1]])
        dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(line,axis=0),axis=1))]
        for q in np.arange(0,dist[-1],15):
            s=np.linspace(q,min(q+8,dist[-1]),5)
            pts=np.stack([np.interp(s,dist,line[:,j]) for j in (0,1)],axis=1)
            arr=np.rint(pts*16).astype(np.int32)
            cv2.polylines(im,[arr],False,(86,61,33),3,cv2.LINE_AA,4)
            cv2.polylines(im,[arr],False,(255,206,102),2,cv2.LINE_AA,4)
    def draw(self,i,view,mark=True):
        tf=self.models(i)
        self.sbuf.use();self.sbuf.clear(depth=1)
        for n,(_,sv) in self.meshes.items():
            wmat(self.shadow_program,"model",tf[n]);sv.render()
        self.fb.use();self.fb.clear(.28,.30,.31,1,depth=1)
        self.depth.use(2);self.env.use(0);self.tex.use(1)
        wmat(self.program,"viewproj",self.vp[view]);self.program["eye"].value=tuple(self.views[view][0])
        for n,(va,_) in self.meshes.items():
            if view=="sensor" and n=="world":
                # The camera and lead are behind the image plane; its open lens is safely inside the 25mm clipping distance.
                pass
            wmat(self.program,"model",tf[n]);va.render()
        sw,sh=self.dims
        im=np.frombuffer(self.fb.read(components=3,alignment=1,attachment=0),np.uint8).reshape(sh,sw,3)[::-1]
        im=cv2.resize(im,(W,H),interpolation=cv2.INTER_AREA)
        if view=="sensor" and mark:
            mask=np.frombuffer(self.fb.read(components=1,alignment=1,attachment=1),np.uint8).reshape(sh,sw)[::-1]
            m=cv2.resize(mask,(W,H),interpolation=cv2.INTER_AREA)>209
            outlines=cv2.findContours(m.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
            if not outlines:raise ValueError(f"Part is not visible at frame {i}")
            current=max(outlines,key=cv2.contourArea)
            target=self.projected_outline(self.data["goal"][i],self.vp[view])
            cv2.polylines(im,[current],True,(38,96,86),3,cv2.LINE_AA)
            cv2.polylines(im,[current],True,(106,222,194),1,cv2.LINE_AA)
            self.dashed(im,target)
            mark=self.legend
            y,x=H-67,28;a=mark[:,:,3:4]/255
            box=im[y:y+mark.shape[0],x:x+mark.shape[1]]
            box[:]=np.rint(box*(1-a)+mark[:,:,:3]*a)
        return im
def sample_sheet(frames):
    chips=[cv2.resize(x,(416,234),interpolation=cv2.INTER_AREA) for x in frames]
    while len(chips)%2:chips.append(np.full_like(chips[0],242))
    return np.vstack([np.hstack(chips[i:i+2]) for i in range(0,len(chips),2)])
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--test",action="store_true")
    parser.add_argument("--movie",action="store_true")
    parser.add_argument("--input",type=Path,default=DYNAMICS/"trajectory.npz")
    args=parser.parse_args()
    data=np.load(args.input) if args.input.exists() else trial_pose()
    assert not args.movie or args.input.is_file()
    studio=Studio(data)
    if args.test:
        allframes=[]
        for view in studio.views:
            im=studio.draw(0,view)
            cv2.imwrite(str(HERE/("pre-"+view+".jpg")),im[:,:,::-1],[cv2.IMWRITE_JPEG_QUALITY,93]);allframes.append(im)
        cv2.imwrite(str(HERE/"pre-check.jpg"),sample_sheet(allframes)[:,:,::-1])
    if not args.movie:return
    samples=len(data["times"])
    # Continuous, one film frame per dynamic simulation sample across straight camera cuts.
    def view_at(i):
        t=i/30
        if t<3.1:return "wide"
        if t<7.70:return "sensor"
        if t<10.50:return "side"
        return "sensor"
    frames=[]
    pngids=set(int((samples-1)*k) for k in [.03,.24,.39,.52,.66,.87,.99])
    ff=subprocess.Popen(["ffmpeg","-nostdin","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","pipe:0","-an","-c:v","libx264","-crf","17","-preset","fast","-threads","4","-pix_fmt","yuv420p","-movflags","+faststart","-metadata","title=UR5 visual servoing for workpiece alignment","-metadata","comment=Model-based project reconstruction of the classic UR5 and a rigidly mounted stamping from Luo et al., AIM 2023. Pose and imagery share one six-joint dynamics trajectory. Tooling, payload and camera placement are nominal reconstruction parameters.",str(HERE/"AIM-UR5.mp4")],stdin=subprocess.PIPE)
    views=[]
    for i in range(samples):
        view=view_at(i); views.append(view);im=studio.draw(i,view);ff.stdin.write(im.tobytes())
        if i in pngids:frames.append(im)
        if i==round(3.4*30):cv2.imwrite(str(HERE/"poster.webp"),im[:,:,::-1],[cv2.IMWRITE_WEBP_QUALITY,94])
    ff.stdin.close()
    if ff.wait(): raise ValueError("Encoder exited without completing.")
    cv2.imwrite(str(HERE/"contact.jpg"),sample_sheet(frames)[:,:,::-1],[cv2.IMWRITE_JPEG_QUALITY,94])
    manifest={"output_frames":samples,"frame_rate":30,"source":str(args.input),"trajectory_sample":[0,samples-1],"mapping":"output index i comes from trajectory index i for the entire cut","views":{n:{"eye":e.tolist(),"target":t.tolist(),"up":[0,0,1],"vertical_fov_deg":f,"view_projection_matrix":studio.vp[n].tolist()} for n,(e,t,f) in studio.views.items()},"cuts":[[i,v] for i,v in enumerate(views) if i==0 or views[i-1]!=v],"label_source":"Current = visible silhouette in depth-tested second render target. Target = closed projection of the same mesh at the goal transform."}
    (HERE/"edit.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")
if __name__=="__main__":
    main()
