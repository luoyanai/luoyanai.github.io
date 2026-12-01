"""Nominal classic UR5, image-feedback inverse dynamics and independent DH checks."""
import itertools
import json
import math
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

here = Path(__file__).resolve().parent
root = here.parent
source = ET.parse(root/'model/ur5.urdf').getroot()
inertias = json.loads((root/'validation/classic_ur5_legacy_inertia.json').read_text())
joints = [j for j in source.findall('joint') if j.get('type')=='revolute']
links = ['base_link']+[j.find('child').get('link') for j in joints]
tooljoint = source.find("joint[@name='wrist_3_link-tool0_fixed_joint']")
mount = np.array([0.,0.,.100])
normal = np.array([0.,-1.,0.])
neutral = np.array([[1.,0.,0.],[0.,0.,-1.],[0.,1.,0.]])
dt=1/600
fps=30
nframes=480
camera=np.array([.35,-1.05,.40])
focal=1618.
depth=-.210-camera[1]
limits=np.array([float(j.find('limit').get('effort')) for j in joints])
speedlimits=np.minimum(np.pi,[float(j.find('limit').get('velocity')) for j in joints])
joint_limits=np.array([[float(j.find('limit').get(k)) for k in ('lower','upper')] for j in joints])
V=lambda s: np.fromstring(s,sep=' ')
def asstr(x): return ' '.join('%.15g'%v for v in np.asarray(x).ravel())
def T(p=(0,0,0),r=None):
    t=np.eye(4); t[:3,3]=p
    if r is not None:t[:3,:3]=r
    return t
def origin(j):
    o=j.find('origin')
    return T(V(o.get('xyz')),Rotation.from_euler('xyz',V(o.get('rpy'))).as_matrix())
def quat(a):
    q=Rotation.from_matrix(a).as_quat();return asstr(np.r_[q[3],q[:3]])
def siteT(d,id):return T(d.site_xpos[id],d.site_xmat[id].reshape(3,3))
def task_pose(v):
    return T([v[0],-.21,v[1]],neutral@Rotation.from_euler('z',v[2]).as_matrix())
def goal3(x,z,angle):return np.array([x,z,np.deg2rad(angle)])
start=goal3(.280,.465,-34)
keyframes=[(0.,4.15,goal3(.430,.345,7)),(4.85,9.50,goal3(.351,.470,39)),(10.15,15.2,goal3(.480,.391,-20))]
def ref(t):
    p0=start
    for b,e,p1 in keyframes:
        if t<b:return p0,np.zeros(3),np.zeros(3),p0
        if t<=e:
            w=e-b; s=(t-b)/w; u=10*s**3-15*s**4+6*s**5
            v=30*s**2*(1-s)**2/w; a=60*s*(1-s)*(1-2*s)/w**2
            return p0+(p1-p0)*u,(p1-p0)*v,(p1-p0)*a,p1
        p0=p1
    return p0,np.zeros(3),np.zeros(3),p0
def mj_model():
    src=ET.Element('mujoco',model='classic_UR5_with_image_servo')
    def add(parent,tag,**kw):return ET.SubElement(parent,tag,{k:str(v) for k,v in kw.items()})
    add(src,'compiler',angle='radian',inertiafromgeom='false')
    add(src,'option',timestep=dt,gravity='0 0 -9.80665',integrator='implicitfast')
    assets=add(src,'asset'); world=add(src,'worldbody');act=add(src,'actuator')
    b=add(world,'body',name=links[0]);add(world,'geom',name='table',type='plane',size='3 3 .02',contype=0,conaffinity=0)
    for k,name in enumerate(links):
        if k:
            j=joints[k-1];o=origin(j)
            b=add(b,'body',name=name,pos=asstr(o[:3,3]),quat=quat(o[:3,:3]))
            add(b,'joint',type='hinge',name=j.get('name'),axis=j.find('axis').get('xyz'),range=asstr(joint_limits[k-1]),limited='true')
            f=inertias[name];I=np.array(f['inertia_at_com_in_link_frame_kg_m2'])
            add(b,'inertial',mass=f['mass_kg'],pos=asstr(f['com_xyz_m']),fullinertia=asstr(I[(0,1,2,0,0,1),(0,1,2,1,2,2)]))
            add(act,'motor',joint=j.get('name'),name='drive'+str(k),ctrllimited='true',ctrlrange=asstr([-limits[k-1],limits[k-1]]))
        stl=source.find("link[@name='%s']/collision/geometry/mesh"%name).get('filename').split('/')[-1]
        add(assets,'mesh',name=name,file=f'../model/collision/{stl}')
        add(b,'geom',type='mesh',mesh=name,name=name+'_geom',contype=0,conaffinity=0)
    flange=origin(tooljoint)
    tool=add(b,'body',name='flange_tool0',pos=asstr(flange[:3,3]),quat=quat(flange[:3,:3]))
    add(tool,'site',name='tool0',size='.002')
    # A rear aluminum tool holder with steel fasteners, approximated as a 0.42 kg rectangular solid.
    add(tool,'inertial',mass='.42',pos='0 0 .045',diaginertia=asstr((.42/12)*np.array([.055**2+.085**2,.055**2+.085**2,.055**2*2])))
    add(tool,'geom',type='box',size='.0275 .0275 .0425',pos='0 0 .045',name='holder_geom',contype=0,conaffinity=0)
    part=add(tool,'body',name='stamping',pos=asstr(mount))
    add(part,'inertial',mass='.18',pos='0 0 0',diaginertia=asstr((.18/12)*np.array([.165**2+.026**2,.115**2+.026**2,.115**2+.165**2])))
    add(part,'geom',type='box',size='.0575 .0825 .013',name='stamp_geom',contype=0,conaffinity=0)
    add(part,'site',name='workpiece',size='.002')
    path = here / 'ur5_sim.xml'
    ET.indent(src)
    path.write_text(ET.tostring(src, encoding='unicode') + '\n', encoding='utf-8')
    return mj.MjModel.from_xml_path(str(path))
def dh_frames(q):
    t=T(r=Rotation.from_euler('z',np.pi).as_matrix())
    tf=[]
    for qi,di,ai,al in zip(q,[.089159,0,0,.10915,.09465,.0823],[0,-.425,-.39225,0,0,0],[np.pi/2,0,0,np.pi/2,-np.pi/2,0]):
        t=t@T([0,0,di],Rotation.from_euler('z',qi).as_matrix())@T([ai,0,0],Rotation.from_euler('x',al).as_matrix());tf.append(t)
    return tf
def nameid(m,type,name):return mj.mj_name2id(m,type,name)
def qstart(m,d,tip):
    target=task_pose(start)
    def err(q):
        d.qpos[:]=q;mj.mj_kinematics(m,d);p=siteT(d,tip)
        return np.r_[p[:3,3]-target[:3,3],Rotation.from_matrix(target[:3,:3]@p[:3,:3].T).as_rotvec()*.4]
    seeds=[[0,-1.1,1.8,-1.4,-1.5,1.9],[-.4,-1.9,1.9,-1.2,-1.4,1],[-.5,-1.2,1.9,-.8,1.5,1],[-2,-1.9,-1.5,1,-1.6,0],[.9,-.9,-1.4,1.4,1.2,1]]
    solutions=[]
    for seed in seeds:
        sol=least_squares(err,seed,bounds=joint_limits.T,xtol=1e-12,gtol=1e-12,ftol=1e-12)
        if np.linalg.norm(err(sol.x))>.000001:continue
        d.qpos[:]=sol.x;mj.mj_forward(m,d)
        el=d.body('forearm_link').xpos.copy(); w=d.body('wrist_1_link').xpos.copy()
        solutions.append((el[2]+.2*w[2]-.03*np.linalg.norm(sol.x),sol.x.copy(),el,w))
    assert solutions
    solutions.sort(key=lambda r:r[0],reverse=True)
    print('IK',[(np.round(v[1],2),np.round(v[2],2)) for v in solutions],flush=True)
    return solutions[0][1]
def projected_pose(p):
    xyz=p[:3,3,None]+p[:3,:3]@np.array([[0,.045],[0,0],[0,0]])
    delta=xyz-camera[:,None]
    uv=np.vstack((640+focal*delta[0]/delta[1],360-focal*delta[2]/delta[1]))
    edge=uv[:,1]-uv[:,0]
    return np.array([camera[0]+(uv[0,0]-640)*depth/focal,camera[2]-(uv[1,0]-360)*depth/focal,np.arctan2(-edge[1],edge[0])]),uv.T
def main():
    model=mj_model();data=mj.MjData(model);tip=model.site('workpiece').id;flange=model.site('tool0').id
    data.qpos[:]=qstart(model,data,tip);mj.mj_forward(model,data)
    initial={name:T(data.body(name).xpos,data.body(name).xmat.reshape(3,3)) for name in links}
    print('initial link centers',[(k,np.round(v[:3,3],3)) for k,v in initial.items()],flush=True)
    q=data.qpos.copy()
    np.savez(here/'initial.npz',link_names=links,links=np.stack(list(initial.values())),part=siteT(data,tip),tool0=siteT(data,flange),goal=task_pose(ref(0)[3]))
    jpos=np.zeros((3,6));jrot=jpos.copy();previous_J=None
    allq=[];allv=[];allt=[];allacc=[];p=[];t0=[];l=[];g=[];r=[];uvs=[];mins=[];rotchecks=[];dhchecks=[];mountchecks=[];jmins=[]
    maxqvel=np.zeros(6);maxacc=np.zeros(6);maxtorque=np.zeros(6);minq=np.ones(6)*100;maxq=-minq.copy();min_distance=10.;closest=None
    setnames=[x+'_geom' for x in links]+['holder_geom','stamp_geom','table']
    pairs=[(a,b) for i,a in enumerate(setnames[:7]) for j,b in enumerate(setnames[i+1:],i+1) if j>i+1 and not(i==0 and j==9)]
    pairs += [('holder_geom','table'),('stamp_geom','table')]
    pair_ids=[(model.geom(a).id,model.geom(b).id) for a,b in pairs]
    min_singular=10.;M=np.empty((6,6))
    for step in range(nframes*20):
        t=step*dt
        mj.mj_forward(model,data)
        part=siteT(data,tip);f=siteT(data,flange)
        ref3,vref,aref,goal=ref(t);refpose=task_pose(ref3);observed,uv=projected_pose(part)
        # Orientation normal and depth come from proprioception. The three in-plane axes use camera features.
        err=ref3-observed
        raw_Rerr=Rotation.from_matrix(refpose[:3,:3]@part[:3,:3].T).as_rotvec()
        poserr=np.array([err[0],refpose[1,3]-part[1,3],err[1]])
        roterr=raw_Rerr-(raw_Rerr@normal)*normal+err[2]*normal
        mj.mj_jacSite(model,data,jpos,jrot,tip)
        J=np.vstack((jpos,jrot))
        twist=J@data.qvel
        drift=np.zeros(6) if previous_J is None else ((J-previous_J)/dt)@data.qvel
        refv=np.r_[vref[0],0.,vref[1],vref[2]*normal]
        refa=np.r_[aref[0],0.,aref[1],aref[2]*normal]
        desired=.90*refa+12.*(refv-twist)+36.*np.r_[poserr,roterr]
        qdd=np.linalg.solve(J,desired-drift)
        previous_J=J
        mj.mj_fullM(model,data,M)
        effort=M@qdd+data.qfrc_bias
        data.ctrl[:]=np.clip(effort,-limits,limits)
        maxtorque=np.maximum(maxtorque,np.abs(effort));maxacc=np.maximum(maxacc,np.abs(qdd));maxqvel=np.maximum(maxqvel,np.abs(data.qvel))
        minq=np.minimum(minq,data.qpos);maxq=np.maximum(maxq,data.qpos)
        if step%20==0:
            jmins.append(np.min(np.linalg.svd(J,compute_uv=False)))
            allq.append(data.qpos.copy());allv.append(data.qvel.copy());allt.append(data.ctrl.copy());allacc.append(qdd.copy())
            l.append([T(data.body(n).xpos,data.body(n).xmat.reshape(3,3)) for n in links]);p.append(part);t0.append(f);g.append(task_pose(goal));r.append(refpose);uvs.append(uv)
            dh=dh_frames(data.qpos)[-1];dhchecks.append((np.linalg.norm(f[:3,3]-dh[:3,3]),np.linalg.norm(Rotation.from_matrix(f[:3,:3]@dh[:3,:3].T).as_rotvec())))
            mountchecks.append(np.max(np.abs(np.linalg.inv(f)@part-T(mount))))
        # Check mesh hull and tool envelopes on every physics state.
        for pair,(ia,ib) in zip(pairs,pair_ids):
            ds=mj.mj_geomDistance(model,data,ia,ib,.15,None)
            if ds<min_distance:min_distance=ds;closest=(t,*pair)
        mj.mj_step(model,data)
    q=np.array(allq); p=np.array(p); r=np.array(r); g=np.array(g)
    angle=lambda a,b:np.linalg.norm(Rotation.from_matrix(a[:,:3,:3]@b[:,:3,:3].transpose(0,2,1)).as_rotvec(),axis=1)*180/np.pi
    pxerr=np.linalg.norm(p[:,:3,3]-r[:,:3,3],axis=1)
    dr=np.rad2deg(np.arccos(np.clip(p[:,:3,2]@normal,-1,1)))
    go_error=np.linalg.norm(p[:,:3,3]-g[:,:3,3],axis=1)*1000
    qa={
       'nframes':nframes,'fps':fps,'duration_s':nframes/fps,'dt':dt,'gravity_msec2':9.80665,
       'peak_abs_torque_Nm':maxtorque.tolist(),'effort_caps_Nm':limits.tolist(),'max_torque_fraction':float((maxtorque/limits).max()),
       'peak_abs_speed_rad_s':maxqvel.tolist(),'velocity_caps_rad_s':speedlimits.tolist(),'peak_abs_joint_acceleration_rad_s2':maxacc.tolist(),
       'qmin_rad':minq.tolist(),'qmax_rad':maxq.tolist(),'min_joint_position_margin_rad':float(np.minimum(minq-joint_limits[:,0],joint_limits[:,1]-maxq).min()),
       'closest_nonadjacent_geometry_m':min_distance,'closest_pair_time_and_names':closest,'collision_check_hz':600,
       'max_reference_translation_error_mm':float(np.max(pxerr)*1000),'max_reference_rotation_error_deg':float(np.max(angle(p,r))),
       'max_depth_drift_mm':float(np.max(np.abs(p[:,1,3]+.21))*1000),'max_out_of_plane_tilt_deg':float(np.max(dr)),
       'max_DH_FK_error_m_rad':np.amax(dhchecks,axis=0).tolist(),'max_mount_matrix_residual':float(max(mountchecks)),
       'min_jacobian_singular_si':float(min(jmins)),
       'settled_goal_time_position_mm_rotation_deg':[(i/fps,float(go_error[i]),float(angle(p[i:i+1],g[i:i+1])[0])) for i in [144,303,nframes-1]],
       'camera':{'origin_world_m':camera.tolist(),'fx_fy':focal,'cx_cy':[640,360],'feature_points_workpiece_m':[[0,0,0],[.045,0,0]]},
       'fixture_mass_kg':.42,'part_mass_kg':.18,'nominal_tool0_to_part_xyz_m':mount.tolist(),
    }
    (here/'metrics.json').write_text(json.dumps(qa,indent=2))
    np.savez_compressed(here/'trajectory.npz',times=np.arange(nframes)/fps,qpos=q,qvel=allv,torque=allt,qacc=allacc,link_names=links,links=l,tool0=t0,part=p,goal=g,reference=r,tool0_to_part=T(mount),observed_uv=uvs)
    print(json.dumps(qa,indent=2))
    assert min_distance>0 and max(np.amax(dhchecks,axis=0))<1e-8 and 0<qa['max_torque_fraction']<1 and np.all(maxqvel<speedlimits) and qa['min_joint_position_margin_rad']>.05
if __name__=='__main__':main()
