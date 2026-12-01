from pathlib import Path
import sys, importlib.util, argparse, json, math, os, subprocess, time, hashlib
os.environ["OPENCV_IO_ENABLE_OPENEXR"]="1"
import cv2
import numpy as np
import moderngl as gl
from PIL import Image, ImageDraw, ImageFont

P=Path(__file__).resolve().parent
PHOTO=P.parent
ASSETS=PHOTO/'assets'
WORK=PHOTO.parent
BASE=WORK/'ur5-revision'
W,H=1920,1080
NORM_W,NORM_H=1280,720
CAMERA=np.array([.35,-1.05,.40])
DYN=BASE/'dynamics/trajectory.npz'
ID=np.eye(4)

def module(name,file):
    spec=importlib.util.spec_from_file_location(name,file)
    m=importlib.util.module_from_spec(spec); sys.modules[name]=m;spec.loader.exec_module(m);return m

old=module('ur5_legacy_look',BASE/'render/film.py')
old.W,old.H=W,H

def rgb_texture(ctx,img):
    if img is None:raise ValueError("Texture not loaded")
    arr=np.ascontiguousarray(img[::-1,:,::-1])
    tex=ctx.texture((arr.shape[1],arr.shape[0]),3,arr.tobytes())
    tex.build_mipmaps();tex.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR)
    tex.repeat_x=tex.repeat_y=False
    return tex

def metal_texture(path):
    if path.is_file():
        return cv2.imread(str(path))
    rng = np.random.default_rng(0)
    bands = rng.normal(0, 8, (256, 1))
    grain = rng.normal(0, 2, (256, 256))
    gray = np.clip(180 + bands + grain, 0, 255).astype(np.uint8)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

def guides(i,view):
    # Clean entry to camera view, then keep contour comparisons only while informative.
    return view=='sensor' and (i>=122 and i<226 or i>=337 and i<456)

def view_for(i):
    if i<91:return 'wide'
    if i<229:return 'sensor'
    if i<312:return 'side'
    return 'sensor'

class Studio(old.Studio):
    def __init__(self,data,draft=False,shaders=None,quiet=False):
        self.data=data
        backend = os.environ.get('UR5_GL_BACKEND')
        options = {'backend': backend} if backend else {}
        self.ctx=gl.create_standalone_context(require=330, **options)
        self.ctx.enable(gl.DEPTH_TEST)
        self.features={}
        target=PHOTO/'shading'
        integrated = shaders!='legacy' and (target/'main.frag').exists() and (target/'main.vert').exists() and (target/'lighting.py').exists()
        self.features['material']=integrated
        shade=target if integrated else BASE/'render'
        self.program=self.ctx.program(vertex_shader=(shade/'main.vert').read_text(),fragment_shader=(shade/'main.frag').read_text())
        self.shadow_program=self.ctx.program(vertex_shader="#version 330\nin vec3 p;uniform mat4 model,viewproj;void main(){gl_Position=viewproj*model*vec4(p,1.);}", fragment_shader="#version 330\nvoid main(){}")
        geomod=PHOTO/'geometry/arm_surfaces.py'
        usegeo=geomod.is_file()
        self.features['ur5_geometry']=usegeo
        sgeo=module('ur5_pbr_arm',geomod) if usegeo else None
        labfile=PHOTO/'lab/lab.py'
        uselab=labfile.is_file()
        self.features['workcell_geometry']=uselab
        lab=module('ur5_pbr_lab',labfile) if uselab else None
        geo={}
        if lab:
            geo['world']=lab.get_scene(old);geo['fixture']=lab.get_fixture(old);geo['part']=lab.get_part(old)
        else:
            geo.update(world=old.build_bench(),fixture=old.fixture(),part=old.load_part())
        for name in old.NAMES:
            geo[name]=sgeo.load_arm(name) if sgeo else old.load_arm(name)
        self.geom=geo
        from bench_shadows import BenchLight
        self.bench=BenchLight(geo)
        self.bench_shadow=self.ctx.texture(self.bench.size,1)
        self.bench_shadow.repeat_x=self.bench_shadow.repeat_y=False
        self.bench_shadow.filter=(gl.LINEAR,gl.LINEAR)
        self.meshes={}
        for name,ar in geo.items():
            ar=np.ascontiguousarray(ar,'f4')
            assert ar.ndim==2 and ar.shape[1]==14 and np.isfinite(ar).all(),(name,ar.shape)
            buf=self.ctx.buffer(ar.tobytes())
            va=self.ctx.vertex_array(self.program,[(buf,"3f 3f 2f 3f 1f 1f 1f","p","n","uv","col","metallic","rough","kind")])
            sv=self.ctx.vertex_array(self.shadow_program,[(buf,"3f 44x","p")])
            self.meshes[name]=(va,sv)
        lighting=module('ur5_pbr_radiance',target/'lighting.py')
        if integrated:
            self.env,self.atlas=lighting.bind_lighting(self.ctx,self.program)
        else:
            hdr=lighting.environment()
            self.env=self.ctx.texture((hdr.shape[1],hdr.shape[0]),3,hdr.tobytes(),dtype='f2')
            self.env.build_mipmaps()
            self.env.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR)
            self.atlas=None
        self.tex=rgb_texture(self.ctx, metal_texture(ASSETS/'metal.png'))
        plate = ASSETS/'background.png'
        self.has_wall_photo = plate.is_file()
        backdrop = cv2.imread(str(plate)) if self.has_wall_photo else np.zeros((1,1,3),dtype=np.uint8)
        self.phototex=rgb_texture(self.ctx, backdrop)
        self.depth=self.ctx.depth_texture((3072,3072));self.depth.repeat_x=self.depth.repeat_y=False;self.depth.filter=(gl.LINEAR,gl.LINEAR)
        self.sbuf=self.ctx.framebuffer(depth_attachment=self.depth)
        eye=np.array([-1.15,-1.52,2.12]);targetpt=np.array([.19,-.1,.25])
        lightvp=np.diag([1/1.52,1/1.22,-2/5.5,1]);lightvp[2,3]=-1
        lightvp=lightvp@old.camera(eye,targetpt)
        old.wmat(self.program,'lightvp',lightvp);old.wmat(self.shadow_program,'viewproj',lightvp)
        for k,i in [('envmap',0),('objecttex',1),('shadowmap',2),('iblAtlas',3)]:
            if k in self.program:self.program[k].value=i
        self.dims=(1920,1080) if draft else (2880,1620)
        self.scene_rgb=self.ctx.texture(self.dims,3,dtype='f1')
        self.ids_rgb=self.ctx.texture(self.dims,1,dtype='f1')
        self.scene_depth=self.ctx.depth_texture(self.dims)
        for tex in (self.scene_rgb,self.ids_rgb,self.scene_depth):tex.repeat_x=tex.repeat_y=False
        self.scene_depth.compare_func='';self.scene_depth.filter=(gl.NEAREST,gl.NEAREST)
        self.fb=self.ctx.framebuffer([self.scene_rgb,self.ids_rgb],self.scene_depth)
        self.post=self.ctx.program(vertex_shader=(P/'optics.vert').read_text(),fragment_shader=(P/'optics.frag').read_text())
        self.quad=self.ctx.vertex_array(self.post,[])
        self.out=self.ctx.framebuffer([self.ctx.renderbuffer(self.dims,3)])
        for name,i in [('picture',4),('zbuffer',5),('wallphoto',6),('benchVisibility',7)]:
            self.post[name].value=i
        self.post['useWallPhoto'].value=int(self.has_wall_photo)
        self.post['dims'].value=self.dims;self.post['nearClip'].value=.025;self.post['farClip'].value=9
        self.views={
            'wide':(np.array([1.05,.70,.64]),np.array([.16,-.18,.315]),38.5),
            'sensor':(CAMERA,np.array([CAMERA[0],0.,CAMERA[2]]),np.degrees(2*np.arctan(360/1618))),
            'side':(np.array([.87,-.75,.57]),np.array([.275,-.12,.36]),36.3)
        }
        self.vp={k:old.persp(f,16/9,.025,9)@old.camera(e,t) for k,(e,t,f) in self.views.items()}
        # Rasterize the target only once per distinct pose; the measured outline is rendered every frame.
        self.local_part=self.geom['part'][:,:3].reshape(-1,3,3)
        self.contour_cache={}
        self.legend=self.make_legend()
        if not quiet:print("Renderer",self.ctx.info['GL_RENDERER'],self.features,self.dims,flush=True)
    @staticmethod
    def make_legend():
        im=Image.new("RGBA",(325,55))
        d=ImageDraw.Draw(im)
        try:
            f=ImageFont.truetype('segoeui.ttf',24)
        except OSError:
            f=ImageFont.load_default(size=24)
        d.rounded_rectangle((0,0,321,54),radius=8,fill=(16,21,24,152))
        for x,text,color in [(16,'Target',(255,216,129)),(174,'Current',(112,229,199))]:
            if text=='Target':
                d.line((x,28,x+9,28),fill=color,width=3);d.line((x+13,28,x+22,28),fill=color,width=3)
            else:d.line((x,28,x+22,28),fill=color,width=3)
            d.text((x+33,27),text,font=f,fill=(244,244,242),anchor='lm')
        return np.asarray(im)
    def draw(self,i,view,mark=True):
        ctx=self.ctx;tf=self.models(i)
        ctx.enable(gl.DEPTH_TEST)
        self.sbuf.use();self.sbuf.clear(depth=1)
        for n,(_,sv) in self.meshes.items():
            old.wmat(self.shadow_program,'model',tf[n]);sv.render()
        self.fb.use();self.fb.clear(.22,.23,.24,1,depth=1)
        self.depth.use(2);self.env.use(0);self.tex.use(1)
        if self.atlas:self.atlas.use(3)
        old.wmat(self.program,'viewproj',self.vp[view]);self.program['eye'].value=tuple(self.views[view][0])
        for n,(va,_) in self.meshes.items():
            old.wmat(self.program,'model',tf[n]);va.render()
        self.out.use()
        ctx.disable(gl.DEPTH_TEST)
        self.scene_rgb.use(4);self.scene_depth.use(5);self.phototex.use(6)
        if view!='sensor':
            self.bench_shadow.write(self.bench.shadow(tf).tobytes())
        self.bench_shadow.use(7)
        old.wmat(self.post,'cameraToWorld',np.linalg.inv(old.camera(*self.views[view][:2])))
        focal=self.dims[1]/(2*np.tan(np.deg2rad(self.views[view][2])/2))
        focus={'sensor':.84,'wide':1.24,'side':.87}[view]
        self.post['focusDist'].value=focus
        self.post['focal'].value=float(focal);self.post['apertureM'].value=.0021 if view=='sensor' else .0033
        self.post['phase'].value=float(i)
        self.post['industrialView'].value=int(view=='sensor')
        self.quad.render(mode=gl.TRIANGLES,vertices=3)
        sw,sh=self.dims
        raw=np.frombuffer(self.out.read(components=3,alignment=1),np.uint8).reshape(sh,sw,3)[::-1]
        im=cv2.resize(raw,(W,H),interpolation=cv2.INTER_AREA) if (W,H)!=self.dims else raw.copy()
        if view=='sensor' and mark:
            m=np.frombuffer(self.fb.read(components=1,alignment=1,attachment=1),np.uint8).reshape(sh,sw)[::-1]
            visible=cv2.resize(m,(W,H),interpolation=cv2.INTER_AREA)>200
            outlines=cv2.findContours(visible.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
            if not outlines:raise ValueError(f'Empty workpiece mask at frame {i}')
            current=max(outlines,key=cv2.contourArea)
            goal=self.data['goal'][i]
            key=goal.tobytes()
            if key not in self.contour_cache:self.contour_cache[key]=self.projected_outline(goal,self.vp[view])
            goal_cont=self.contour_cache[key]
            cv2.polylines(im,[current],True,(24,75,64),3,cv2.LINE_AA)
            cv2.polylines(im,[current],True,(112,225,196),2,cv2.LINE_AA)
            self.dashed(im,goal_cont)
            y,x=H-91,40
            mark=self.legend;a=mark[:,:,3:4]/255
            region=im[y:y+mark.shape[0],x:x+mark.shape[1]]
            region[:]=np.rint(region*(1-a)+mark[:,:,:3]*a)
        return im

def save(n,im):
    return cv2.imwrite(str(P/n),im[:,:,::-1],[cv2.IMWRITE_WEBP_QUALITY,94] if n.endswith('webp') else [cv2.IMWRITE_JPEG_QUALITY,94])
def main():
    a=argparse.ArgumentParser()
    a.add_argument('--preview',action='store_true');a.add_argument('--movie',action='store_true')
    a.add_argument('--shader');a.add_argument('--prefix',default='look')
    args=a.parse_args()
    if not (args.preview or args.movie):
        a.error('choose --preview or --movie')
    if not DYN.is_file():
        a.error('run ur5-revision/dynamics/simulate.py to generate the trajectory first')
    data=np.load(DYN, allow_pickle=False);start=time.monotonic()
    studio=Studio(data,draft=args.preview,shaders=args.shader)
    if args.preview:
        pics=[]
        for v,i in [('wide',19),('side',257),('sensor',167),('sensor',329)]:
            im=studio.draw(i,v,mark=v=='sensor' and i!=329);save(f'{args.prefix}-{v}-{i}.jpg',im);pics.append(im)
        save(f'{args.prefix}-sheet.jpg',old.sample_sheet(pics))
        print('Preview',time.monotonic()-start,flush=True)
    if not args.movie:return
    assert all(studio.features.values()),studio.features
    count=len(data['times']);assert count==480
    cmd=['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-framerate','30','-i','pipe:0','-an','-c:v','libx264','-preset','fast','-crf','17','-threads','5','-pix_fmt','yuv420p','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-movflags','+faststart','-metadata','title=Workpiece alignment with the UR5','-metadata','comment=Rendered reconstruction of motion with the nominal classic UR5 six-axis model. Tool mounting, payload and camera extrinsics are reconstructed. Demo follows the Aim 2023 visual-servoing study by Luo et al.',str(P/'AIM-UR5-photoreal.mp4')]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    stills=[];views=[]
    for i in range(count):
        view=view_for(i);im=studio.draw(i,view,guides(i,view));views.append(view)
        proc.stdin.write(im.tobytes())
        if i in (20,97,170,203,254,325,380,477):stills.append(im)
        if i==20:save('poster.webp',im)
        if i in (20,170,254,325):save(f'frame-{i}.jpg',im)
        if not i%90:print('Frame',i,'elapsed',round(time.monotonic()-start,2),flush=True)
    proc.stdin.close();assert proc.wait()==0
    save('contact.jpg',old.sample_sheet(stills))
    manifest={'output_frames':count,'fps':30,'size':[W,H],'render_sample_size':studio.dims,'cuts':[[i,v] for i,v in enumerate(views) if i==0 or views[i-1]!=v], 'sample_mapping':'video frame i uses integrated dynamics row i, for all 480 frames',
              'trajectory':hashlib.sha256(DYN.read_bytes()).hexdigest(),'features':studio.features,
              'views':{k:{'eye':e.tolist(),'target':t.tolist(),'vfov':float(f),'vp':studio.vp[k].tolist()} for k,(e,t,f) in studio.views.items()},
              'sensor_plate':'optional camera background' if studio.has_wall_photo else 'rendered 3D workcell'}
    (P/'edit.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print('Completed',time.monotonic()-start,flush=True)
if __name__=='__main__':main()
