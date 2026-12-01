#version 330
in vec3 W,N,C;in vec2 UV;in float M,R;flat in int K;uniform vec3 eye;uniform sampler2D envmap;uniform sampler2D objecttex;
uniform sampler2DShadow shadowmap;uniform mat4 lightvp;layout(location=0) out vec4 frag;layout(location=1) out float mask;
const float PI=3.14159265;
vec3 reflection(vec3 dir,float level){vec2 u=vec2(.5+atan(dir.y,dir.x)/(2.*PI),.5-asin(clamp(dir.z,-1.,1.))/PI);return min(textureLod(envmap,u,level).rgb,vec3(9));}
float shadow(vec3 p,vec3 n){vec4 t=lightvp*vec4(p+n*.0013,1);vec3 u=t.xyz/t.w*.5+.5;
 if(any(lessThan(u,vec3(.008))) || any(greaterThan(u,vec3(.992)))) return 1.; float val=0.;for(int i=0;i<20;i++){float a=float(i)*2.39996;vec2 off=vec2(cos(a),sin(a))*sqrt((float(i)+.5)/20.)*.0065;val+=texture(shadowmap,vec3(u.xy+off,u.z-.00055));}return val/20.;}
vec3 fres(float x,vec3 f){return f+(1.-f)*pow(1.-x,5.);}
vec3 lit(vec3 l,vec3 v,vec3 nn,vec3 base,vec3 F0,float rough,vec3 energy,float radius){
 vec3 h=normalize(v+l);float nl=max(dot(nn,l),0.),nv=max(dot(nn,v),.015),nh=max(dot(nn,h),.001),vh=max(dot(v,h),0.);
 float al=rough*rough+radius;float a2=al*al;float denom=nh*nh*(a2-1.)+1.;float D=a2/(PI*denom*denom);float k=pow(rough+1.,2.)/8.;float g=nv/(nv*(1.-k)+k)*nl/(nl*(1.-k)+k);
 vec3 F=fres(vh,F0);return nl*energy*((vec3(1)-F)*(1.-M)*base/PI+D*g*F/max(4.*nv*nl,.001));}
vec3 tone(vec3 c){return clamp((c*(2.51*c+.03))/(c*(2.43*c+.59)+.14),0.,1.);}
void main(){mask=float(K==1);vec3 nn=normalize(N),view=normalize(eye-W); if(dot(nn,view)<0.)nn=-nn;
 vec3 base=pow(C,vec3(2.2));float rr=R;
 if(K==1){vec3 cam=texture(objecttex,UV).rgb;base=pow(clamp((cam-vec3(.43))/.57,vec3(.16),vec3(1.)),vec3(1.38))*.86;rr=.30;}
 if(K==5&&nn.z>.7){vec2 rep=(W.xy-vec2(-.99,-.44))/.095;vec2 d=(rep-round(rep))*.095;float h=1.-smoothstep(.0025,.0044,length(d));base*=mix(1.,.15,h);}
 if(K==3 && abs(nn.y)>.8){
 vec2 cell=vec2(W.x/.51,W.z/.36);vec2 dist=abs(fract(cell)-.5)*vec2(.51,.36);
 float dd=min(dist.x,dist.y);float aa=max(fwidth(dd),.00045);float grout=1.-smoothstep(.0006-aa,.00115+aa,dd);
 float tile=fract(sin(dot(floor(cell+.5),vec2(15.4,68.2)))*487.63);
 base*=.75+.012*tile+.007*sin(W.x*57.)*sin(W.z*74.);base=mix(base,base*.28,grout);}
 vec3 f0=mix(vec3(.045),base,M);vec3 L1=normalize(vec3(-1.3,-1.6,2.8)-W), L2=normalize(vec3(1.6,-.4,1.9)-W),L3=normalize(vec3(-.6,.65,2.5)-W);
 float sh=K==3 ? 1. : shadow(W,nn);vec3 color=base*(.165+.085*max(nn.z,0.))*(1.-M*.75);
 color+=lit(L1,view,nn,base,f0,rr,vec3(3.45,3.22,3.01),.22)*(.29+.71*sh);
 color+=lit(L2,view,nn,base,f0,rr,vec3(1.36,1.48,1.63),.16);
 color+=lit(L3,view,nn,base,f0,rr,vec3(1.28,1.39,1.46),.18);
 vec3 refl=reflect(-view,nn);color+=reflection(refl,2.+rr*5.)*fres(max(0.,dot(nn,view)),f0)*(.40+.60*sh)*.83;
 if(K==3&&abs(nn.y)>.8)color*=.77; if(K==4)color+=vec3(.03,.48,.12);
 frag=vec4(pow(tone(color),vec3(1/2.2)),1);}
