"""Display surfaces in the link frames of the classic UR5. Dimensions below are metres."""
from pathlib import Path
import json

import cv2
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components


HERE = Path(__file__).resolve().parent
MODEL = HERE.parents[1] / "ur5-revision/model"
PHOTO = HERE.parent / "assets/fig3b.jpg"
NAMES = ("base_link","shoulder_link","upper_arm_link","forearm_link","wrist_1_link","wrist_2_link","wrist_3_link")
PALETTE = {
    10:(.77,.775,.78,.86,.34), 11:(.69,.685,.68,.58,.40),
    12:(.55,.72,.82,.015,.38), 13:(.125,.13,.132,.06,.51),
    14:(.74,.745,.74,.87,.31), 15:(.27,.275,.274,.70,.36),
}


def norm(a):
    return a / np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-14)


def pack(p,n,kind,uv=None,gain=1.):
    p=np.asarray(p).reshape(-1,3)
    n=norm(np.asarray(n).reshape(-1,3))
    m=np.broadcast_to(PALETTE[kind],(len(p),5)).copy()
    m[:,:3]*=gain
    uv=np.zeros((len(p),2)) if uv is None else uv.reshape(-1,2)
    return np.column_stack((p,n,uv,m,np.full(len(p),kind))).astype('f4')


def basis(axis):
    w=norm(np.asarray(axis,float))
    u=norm(np.cross(w,[0,0,1] if abs(w[2])<.8 else [0,1,0]))
    return np.column_stack((u,np.cross(w,u),w))


def lathe(center,axis,profile,kind,sides=84):
    """The profile describes the exterior from the base outward to the top, in (radius,depth)."""
    center=np.asarray(center,float); frame=basis(axis)
    pairs=np.array(profile); theta=np.linspace(0,2*np.pi,sides+1)
    circle=np.column_stack((np.cos(theta),np.sin(theta)))
    rings=np.empty((len(pairs),sides+1,3));rings[:,:,:2]=pairs[:,0,None,None]*circle
    rings[:,:,2]=pairs[:,1,None]
    segments=np.diff(pairs,axis=0)
    edges=norm(np.column_stack((segments[:,1],-segments[:,0])))
    tang=np.vstack((edges[0],norm(edges[1:]+edges[:-1]),edges[-1]))
    normals=np.empty_like(rings);normals[:,:,:2]=tang[:,0,None,None]*circle;normals[:,:,2]=tang[:,1,None]
    idx=np.arange((sides+1)*len(pairs)).reshape(len(pairs),sides+1)
    triangles=np.stack((idx[:-1,:-1],idx[:-1,1:],idx[1:,1:],idx[:-1,:-1],idx[1:,1:],idx[1:,:-1]),axis=-1).reshape(-1)
    vs=rings.reshape(-1,3)[triangles]@frame.T+center
    ns=normals.reshape(-1,3)[triangles]@frame.T
    return pack(vs,ns,kind)


def socket_screw(center,axis,r):
    """Inset stainless screw with machined perimeter and dark hexagonal recess."""
    mm=.001
    ring=lathe(center,axis,[(r*1.16,-.55*mm),(r*1.16,-.23*mm),(r*1.11,-.09*mm),(r*.89,-.09*mm)],13,32)
    head=lathe(center,axis,[(r,-.39*mm),(r,-.15*mm),(r*.94,.13*mm),(r*.76,.22*mm),(r*.42,.22*mm)],14,32)
    # The escape between the circular annulus and the socket is a ring with a circular
    # outside and hexagonal opening, rather than a black hexagon applied to a flat disk.
    frame=basis(axis);center=np.asarray(center);out=[]
    for k in range(6):
        a,b=np.pi*k/3,np.pi*(k+1)/3
        pin=r*.43*np.array([np.cos(a),np.sin(a)])
        pend=r*.43*np.array([np.cos(b),np.sin(b)])
        xy=r*.49*np.stack((np.cos(np.linspace(a,b,7)),np.sin(np.linspace(a,b,7))),axis=-1)
        inxy=np.linspace(pin,pend,7)
        def p(x,z):return np.r_[x,z]@frame.T+center
        for i in range(6):
            v=[p(inxy[i],.22*mm),p(xy[i],.22*mm),p(xy[i+1],.22*mm),p(inxy[i],.22*mm),p(xy[i+1],.22*mm),p(inxy[i+1],.22*mm)]
            out.append(pack(v,np.tile(axis,(6,1)),14))
        v0,v1=p(pin,.22*mm),p(pend,.22*mm)
        w0,w1=p(pin*.87,-.48*mm),p(pend*.87,-.48*mm)
        v=np.array([v0,v1,w0,v1,w1,w0]);n=norm(np.cross(v[1]-v[0],v[2]-v[0]))
        out.append(pack(v,np.tile(n,(6,1)),15))
        out.append(pack([w0,w1,p([0,0],-.49*mm)],np.tile(axis,(3,1)),13))
    return [ring,head,*out]


def cover_residual():
    """Extract the soft moulded tooling mark from the photographed wrist cap, without its lighting gradient."""
    im=cv2.imread(str(PHOTO)); gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype('f4')
    # Observed screw centres in Fig.3b give a planar affine map to the circular cap.
    th=np.deg2rad([210,330,90])
    pose=cv2.getAffineTransform(np.float32(np.c_[np.cos(th),np.sin(th)]*.87),
                              np.float32([[600.7,477.8],[677.9,474.1],[647.1,540.0]]))
    band=cv2.GaussianBlur(gray,(0,0),.95)-cv2.GaussianBlur(gray,(0,0),3.1)
    return pose,band


_photo=None


def cover(center,axis,large):
    # The six centre lines, diameters and endpoints are extracted from the vendor
    # link meshes. Profiled end covers replace their coarsely triangulated counterparts.
    global _photo
    if _photo is None and PHOTO.is_file():
        _photo = cover_residual()
    if large:
        radius=.05958; last=.06855; seam=.0478; cap_side=.060
    else:
        radius=.03895; last=.05718; seam=.0384; cap_side=.0475
    profile=[(radius*.990,.00592),(radius,.0067),(radius,.0094),
             (radius*.994,seam-.005),(radius*.990,seam-.0016),(radius*.973,seam-.0003)]
    out=[lathe(center,axis,profile,11)]
    out.append(lathe(center,axis,[(radius*.973,seam-.0005),(radius*.977,seam-.00025),
                         (radius*.977,seam+.00065),(radius*.965,seam+.00088)],13))
    radius*=.985
    color_start=seam+.00065
    # A raised rounded lip turns into a shallow dome, as on the photographed blue cover.
    face_edge=.79
    cap=[(.975*radius,color_start),(.992*radius,color_start+.0006),(1.0*radius,color_start+.0015),
         (1.0*radius,cap_side-.0010),(.997*radius,cap_side+.0002),
         (.989*radius,cap_side+.0015),(.969*radius,cap_side+.0031),
         (.938*radius,last-.0031),(.900*radius,last-.0018),(.86*radius,last-.0010),
         (.82*radius,last-.00070),(face_edge*radius,last-.00063)]
    out.append(lathe(center,axis,cap,12,108))
    face=lathe(center,axis,[(radius*s,last-.00063*(s/face_edge)**2) for s in np.linspace(face_edge,0,33)],12,108)
    if _photo is not None:
        local=(face[:,:3]-np.asarray(center))@basis(axis); uv=local[:,:2]/radius
        pose,band=_photo; pix=uv@pose[:,:2].T+pose[:,2]
        # Apply the high-pass residual only, leaving the 3D geometry in place.
        px=np.clip(np.rint(pix).astype(int),0,[band.shape[1]-1,band.shape[0]-1])
        mask=1-np.clip((np.hypot(uv[:,0],uv[:,1])-.49)/.17,0,1)
        mult=1+.85*mask*np.clip(band[px[:,1],px[:,0]]/125,-.06,.06)
        face[:,8:11]*=mult[:,None]
    out.append(face)
    for ang in np.deg2rad([210,330,90]):
        r=.865*radius; point=np.array([r*np.cos(ang),r*np.sin(ang),last-.00065])
        out.extend(socket_screw(np.asarray(center)+basis(axis)@point,axis,radius*.058))
    return out


def long_tube(large):
    if large:
        # Upper arm has two short tapered ends which the low-poly STL approximates.
        rad=np.array([.05763,.05763,.05735,.05458,.05055,.05030,.05030,.05055,.05458,.05735,.05763,.05763])
        z=[.0704,.0714,.0734,.0764,.0813,.0830,.3420,.3437,.3486,.3516,.3535,.3546]
    else:
        rad=np.array([.03780,.03791,.03791,.03791,.03791,.03780]);z=[.0739,.0750,.0791,.3418,.3459,.3470]
    return [lathe([0,0,0],[0,0,1],list(zip(rad,z)),10,96)]

def rotary_seal(center,axis,radius,depth,width):
    # A captive graphite wiper closes the circumference between adjacent machined
    # shells. Its back and front edges disappear into those shells by <0.5 mm.
    shape=[(radius*.958,depth-width*.6),(radius*.988,depth-width*.52),
           (radius,depth-width*.36),(radius,depth+width*.36),
           (radius*.988,depth+width*.50),(radius*.958,depth+width*.60)]
    return lathe(center,axis,shape,13,96)


def smooth_original(p,f,kind,div=3):
    """PN-triangle refinement with creases and boundaries held on the source CAD edges."""
    coords,inv=np.unique(np.round(p,7),axis=0,return_inverse=True)
    f=inv.reshape(-1)[f]
    tri=coords[f];cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    valid=np.linalg.norm(cross,axis=1)>1e-13;f=f[valid];tri=tri[valid];cross=cross[valid];fn=norm(cross)
    sharing=[[] for _ in coords]
    for i,face in enumerate(f):
        for v in face:sharing[v].append(i)
    vn=np.empty_like(tri)
    for j,group in enumerate(sharing):
        if not group:continue
        fr=np.asarray(group);n=fn[fr]; avg=norm(((n@n.T)>.57)@cross[fr])
        fi,corner=np.nonzero(f[fr]==j);vn[fr[fi],corner]=avg[fi]
    adj={}
    for i,t in enumerate(f):
        for j,k in [(0,1),(1,2),(2,0)]:
            adj.setdefault(tuple(sorted((t[j],t[k]))),[]).append(i)
    E={}
    for j,k in ((0,1),(1,0),(2,1),(1,2),(0,2),(2,0)):
        v=tri[:,k]-tri[:,j]
        offsets=-np.sum(v*vn[:,j],axis=1)[:,None]*vn[:,j]/3
        for i in range(len(f)):
            neighboring=adj[tuple(sorted((f[i,j],f[i,k])))]
            if len(neighboring)!=2 or fn[neighboring[0]]@fn[neighboring[1]]<.57:offsets[i]=0.
        E[j,k]=(2*tri[:,j]+tri[:,k])/3+offsets
    B=sum(E.values())/6;B=B+(B-tri.mean(1))/2
    bary=[]
    for i in range(div):
        for j in range(div-i):
            at=lambda a,b:np.array([a,b,div-a-b])/div
            bary.extend([at(i,j),at(i+1,j),at(i,j+1)])
            if i+j<div-1:bary.extend([at(i+1,j),at(i+1,j+1),at(i,j+1)])
    positions=[];normals=[]
    for w in bary:
        pt=sum(w[j]**3*tri[:,j] for j in range(3))+6*np.prod(w)*B
        for (i,j),x in E.items():pt+=3*w[i]**2*w[j]*x
        positions.append(pt);normals.append(np.einsum('i,tij->tj',w,vn))
    pos=np.stack(positions,axis=1);ns=np.stack(normals,axis=1)
    return pack(pos,ns,kind)


def build(name):
    original=np.load(MODEL/'meshes'/f'{name}.npz')
    if name=="base_link":
        visual = MODEL / "visual/base_link.npz"
        if not visual.is_file():
            return smooth_original(original["vertices"], original["faces"], 14)
        a=np.load(visual);faces=a["faces"];per=a["material_ids"]
        return np.concatenate([pack(a["vertices"][faces[per==i]],a["normals"][a["face_normals"][per==i]],k)
                               for i,k in enumerate([14,13])])
    p=original['vertices'];f=original['faces'];g=coo_matrix((np.ones(f.size),(f.flatten(),np.roll(f,-1,axis=1).flatten())),shape=(len(p),len(p)))
    ids=connected_components(g,directed=False)[1][f[:,0]]
    exclusions={"shoulder_link":[0],"upper_arm_link":[0,1,3],"forearm_link":[4,5],
                "wrist_1_link":[0],"wrist_2_link":[0],"wrist_3_link":[]}[name]
    out=[smooth_original(p,f[~np.isin(ids,exclusions)],13 if name=="wrist_3_link" else 11)]
    covers={"shoulder_link":[([0,0,0],[0,0,1],True)],
            "upper_arm_link":[([0,0,0],[0,1,0],True),([0,0,.425],[0,1,0],True)],
            "forearm_link":[([0,0,.39225],[0,-1,0],False)],
            "wrist_1_link":[([0,.093,0],[0,0,-1],False)],
            "wrist_2_link":[([0,0,.09465],[0,-1,0],False)],
            "wrist_3_link":[]}
    for c,a,size in covers[name]:out+=cover(c,a,size)
    if name in ("upper_arm_link","forearm_link"):out+=long_tube(name=="upper_arm_link")
    # Locations come from the bearing face levels of the source meshes in each
    # moving link frame, including the wrist offsets.
    seals={
        "shoulder_link":([0,0,0],[0,0,-1],.0545,.0664,.0042),
        "upper_arm_link":([0,0,0],[0,-1,0],.0564,.0646,.0035),
        "forearm_link":([0,0,0],[0,1,0],.0588,.0532,.0034),
        "wrist_1_link":([0,0,0],[0,1,0],.0377,.0473,.0029),
        "wrist_2_link":([0,0,0],[0,0,1],.0377,.0480,.0030),
        "wrist_3_link":([0,0,0],[0,1,0],.0377,.0474,.0030),
    }
    out.append(rotary_seal(*seals[name]))
    return np.concatenate(out)


def load_arm(name):
    f=HERE/'baked'/f'{name}.npy'
    return np.load(f) if f.is_file() else build(name)


if __name__=="__main__":
    dest=HERE/'baked';dest.mkdir(exist_ok=True);report={}
    for name in NAMES:
        a=build(name);ref=np.load(MODEL/'meshes'/f'{name}.npz')['vertices']
        assert np.isfinite(a).all() and a.shape[1]==14 and len(a)%3==0
        bounds=np.stack([a[:,:3].min(0)-ref.min(0),a[:,:3].max(0)-ref.max(0)])*1000
        report[name]={"triangles":len(a)//3,"aabb_difference_mm":bounds.tolist(),"materials":np.unique(a[:,-1]).tolist()}
        np.save(dest/f'{name}.npy',a)
    (HERE/'surface-audit.json').write_text(json.dumps(report,indent=2))
    print([(k,v["triangles"]) for k,v in report.items()])
