"""Finite-width indoor lighting and offline GGX radiance convolution for the UR5 film."""
import os
from pathlib import Path

os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
import cv2
import moderngl
import numpy as np


HERE = Path(__file__).resolve().parent
ENV = HERE.parent / "assets/studio-lights"
LEVELS = 8
ATLAS_WIDTH, ATLAS_HEIGHT = 512, 256


def normalize(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12)


def white_balance(img, weights):
    img = img * weights
    lum = img @ np.array([.2126,.7152,.0722], np.float32)
    return .67 * img + .33 * lum[..., None]


def environment():
    w,h = 1024,512
    theta = ((np.arange(w)+.5)/w-.5)*2*np.pi
    phi = (.5-(np.arange(h)+.5)/h)*np.pi
    v = np.stack([np.cos(phi)[:,None]*np.cos(theta)[None,:],
                  np.cos(phi)[:,None]*np.sin(theta)[None,:],
                  np.broadcast_to(np.sin(phi)[:,None],(h,w))],axis=-1)
    def read(name, angle):
        im = cv2.imread(str(ENV/name),cv2.IMREAD_UNCHANGED)[...,::-1]
        return np.roll(cv2.resize(im, (w, h)), round(w*angle/360), axis=1)
    if (ENV/"interior.exr").is_file() and (ENV/"studio.exr").is_file():
        interior = white_balance(read("interior.exr", 165), [0.90,1.,1.16])
        studio = white_balance(read("studio.exr", 35), [1.05,1.,.92])
        img = .40*interior + .12*studio
    else:
        ceiling = .10 + .12*np.maximum(v[..., 2], 0)
        img = ceiling[..., None]*np.array([.98, 1., 1.04])
    def panel(direction, width, height, kelvin, power, feather=.075):
        direction=normalize(np.asarray(direction,float))
        right=normalize(np.cross(direction,[0.,0.,1.]))
        up=np.cross(right,direction)
        z=v@direction
        x=np.abs(v@right)/np.maximum(z,1e-7)
        y=np.abs(v@up)/np.maximum(z,1e-7)
        def edge(x, extent):
            s=np.clip((extent+feather-x)/(2*feather),0,1);return s*s*(3-2*s)
        weights=edge(x,width)*edge(y,height)*(z>.02)
        return weights[...,None]*np.array(kelvin)*power
    img+=panel([-.50,-1.1,.66],.69,.46,[1,.97,.94],2.8,.08)
    img+=panel([.88,-.29,.50],.115,.70,[.90,.956,1.],2.8,.035)
    img+=panel([-.13,.60,1.],.72,.08,[1,.986,.947],3.2,.023)
    # A frontal bank illuminates the broad, flat flange visible from the sensor.
    img+=panel([.32,-1,.09],.54,.27,[1.,.98,.965],1.06,.16)
    return np.ascontiguousarray(np.maximum(img,0).astype("f2"))


VERT = """#version 330
in vec2 xy;void main(){gl_Position=vec4(xy,0,1);}"""
FRAG = """#version 330
uniform sampler2D panorama;uniform int layer;out vec3 frag;
const float pi=3.14159265359;
float reversebits(uint bits) {
 bits=(bits<<16u)|(bits>>16u);
 bits=((bits&0x55555555u)<<1u)|((bits&0xAAAAAAAAu)>>1u);
 bits=((bits&0x33333333u)<<2u)|((bits&0xCCCCCCCCu)>>2u);
 bits=((bits&0x0F0F0F0Fu)<<4u)|((bits&0xF0F0F0F0u)>>4u);
 bits=((bits&0x00FF00FFu)<<8u)|((bits&0xFF00FF00u)>>8u);
 return float(bits)*2.3283064365386963e-10;
}
vec2 coordinates(vec3 n){return vec2(.5+atan(n.y,n.x)/(2.*pi),.5-asin(clamp(n.z,-1.,1.))/pi);}
void main(){
 vec2 st=(gl_FragCoord.xy-vec2(0.,float(layer)*256.))/vec2(512.,256.);
 float ph=(st.x-.5)*2.*pi,th=(.5-st.y)*pi;
 vec3 N=vec3(cos(th)*cos(ph),cos(th)*sin(ph),sin(th));
 vec3 T=normalize(cross(abs(N.z)<.999?vec3(0,0,1):vec3(1,0,0),N)),B=cross(N,T);
 if(layer==0){frag=textureLod(panorama,st,1.).rgb;return;}
 const int count=192;
 float a=pow(float(layer)/7.,2.);float a2=a*a;
 vec3 acc=vec3(0);float total=0.;
 for(int i=0;i<count;i++){
  float u=(float(i)+.5)/float(count),v=reversebits(uint(i));
  float cosH=sqrt((1.-v)/(1.+(a2-1.)*v));
  float sinH=sqrt(max(0.,1.-cosH*cosH)),az=2.*pi*u;
  vec3 H=cosH*N+sinH*(T*cos(az)+B*sin(az));vec3 L=reflect(-N,H);
  float nl=dot(N,L);
  if(nl>0.){
     float d=(a2-1.)*cosH*cosH+1.;
     float pdf=a2/(4.*pi*d*d);
     float solidPixel=2.*pi*pi*max(.12,sqrt(max(0.,1.-L.z*L.z)))/(1024.*512.);
     float lod=.5*log2(1./max(float(count)*pdf*solidPixel,1e-5));
     acc+=min(textureLod(panorama,coordinates(L),clamp(lod,0.,8.)).rgb,vec3(75))*nl;
     total+=nl;
  }
 }
 frag=acc/max(total,1e-6);
}"""


def bind_lighting(ctx, program):
    radiance = environment()
    tex=ctx.texture((radiance.shape[1],radiance.shape[0]),3,radiance.tobytes(),dtype="f2")
    tex.build_mipmaps();tex.filter=(moderngl.LINEAR_MIPMAP_LINEAR,moderngl.LINEAR)
    tex.repeat_x=True;tex.repeat_y=False
    use_hdr = (ENV/"interior.exr").is_file() and (ENV/"studio.exr").is_file()
    cache = HERE / ("convolved-v4.npy" if use_hdr else "convolved-procedural.npy")
    shape=(ATLAS_WIDTH,ATLAS_HEIGHT*LEVELS)
    if cache.is_file():
        atlas=ctx.texture(shape,3,np.load(cache,allow_pickle=False).tobytes(),dtype="f2")
    else:
        prog=ctx.program(vertex_shader=VERT,fragment_shader=FRAG)
        vertices=np.array([[-1,-1],[3,-1],[-1,3]],dtype="f4")
        buf=ctx.buffer(vertices.tobytes());quad=ctx.simple_vertex_array(prog,buf,"xy")
        atlas=ctx.texture(shape,3,dtype="f2")
        fb=ctx.framebuffer([atlas]);fb.use();tex.use(0);prog["panorama"].value=0
        ctx.disable(moderngl.DEPTH_TEST)
        for i in range(LEVELS):
            fb.viewport=(0,i*ATLAS_HEIGHT,ATLAS_WIDTH,ATLAS_HEIGHT)
            prog["layer"].value=i;quad.render(moderngl.TRIANGLES)
        raw=np.frombuffer(atlas.read(),np.float16).reshape(shape[1],shape[0],3)
        candidate=cache.with_name(f"{cache.stem}-{os.getpid()}.npy")
        np.save(candidate,raw);os.replace(candidate,cache)
        ctx.enable(moderngl.DEPTH_TEST)
        fb.release();quad.release();buf.release();prog.release()
    atlas.repeat_x=True;atlas.repeat_y=False;atlas.filter=(moderngl.LINEAR,moderngl.LINEAR)
    tex.use(0);atlas.use(3);program["envmap"].value=0;program["iblAtlas"].value=3
    return tex,atlas
