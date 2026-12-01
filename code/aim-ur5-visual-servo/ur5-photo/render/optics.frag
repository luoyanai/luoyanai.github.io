#version 330
in vec2 uv;
out vec4 rgb;
uniform sampler2D picture;
uniform sampler2D zbuffer;
uniform sampler2D wallphoto;
uniform sampler2D benchVisibility;
uniform mat4 cameraToWorld;
uniform int industrialView;
uniform int useWallPhoto;
uniform vec2 dims;
uniform float focal;
uniform float focusDist;
uniform float apertureM;
uniform float phase;
uniform float nearClip;
uniform float farClip;

float depthAt(vec2 coords) {
    float z=2.0*texture(zbuffer,coords).r-1.0;
    return (2.0*nearClip*farClip)/(farClip+nearClip-z*(farClip-nearClip));
}
vec3 pointAt(vec2 u) {
    float d=depthAt(u);
    return vec3((u-.5)*dims*d/focal,-d);
}
vec3 normalAt(vec2 coord,vec3 p) {
    vec2 pix=1.0/dims;
    vec3 a=p-pointAt(coord-vec2(pix.x,0));
    vec3 b=pointAt(coord+vec2(pix.x,0))-p;
    vec3 c=p-pointAt(coord-vec2(0,pix.y));
    vec3 d=pointAt(coord+vec2(0,pix.y))-p;
    vec3 n=cross(length(a)<length(b)?a:b,length(c)<length(d)?c:d);
    return n*inversesqrt(max(dot(n,n),1e-20));
}
float ambientContact(vec2 coord,vec3 p,vec3 n) {
    float sum=0.0;
    for (int k=0;k<16;k++) {
        float i=float(k)+.5;
        float angle=i*2.39996323;
        float radius=.034*sqrt(i/16.0);
        vec2 du=vec2(cos(angle),sin(angle))*focal*radius/(dims*-p.z);
        vec3 delta=pointAt(clamp(coord+du,vec2(.001),vec2(.999)))-p;
        float l=length(delta);
        float ang=max((dot(delta,n)-.0011)/max(l,.001),0.);
        float w=1.-smoothstep(.012,.052,l);
        sum+=ang*w;
    }
    return clamp(1.0-0.90*sum/16.,.77,1.);
}
float rand(vec2 co){
    vec3 p3=fract(vec3(co.xyx)*.1031);
    p3+=dot(p3,p3.yzx+33.33);
    return fract((p3.x+p3.y)*p3.z);
}
void main() {
    vec3 p=pointAt(uv);
    float z=max(-p.z,.08);
    float contact=ambientContact(uv,p,normalAt(uv,p));
    float radius=.5*min(7.0,apertureM*focal*abs(1./focusDist-1./z));
    vec3 sum=2.*texture(picture,uv).rgb;
    float weight=2.;
    for(int k=0;k<13;k++) {
        float i=float(k)+.5;
        vec2 s=vec2(cos(i*2.39996),sin(i*2.39996))*sqrt(i/13.)*radius/dims;
        float zz=depthAt(uv+s);
        float w=1.-.90*smoothstep(.025,.105,max(0.,z-zz));
        sum+=w*texture(picture,uv+s).rgb;
        weight+=w;
    }
    vec3 color=sum/weight;
    // The camera faces world +Y. Only the distant, static laboratory wall is
    // drawn from the authors' plate. All moving geometry and its IDs are 3D.
    if(useWallPhoto==1 && industrialView==1 && z>1.8){
        color=texture(wallphoto,uv).rgb;
        contact=1.;
    }
    vec3 w=(cameraToWorld*vec4(p,1.)).xyz;
    vec3 wn=mat3(cameraToWorld)*normalAt(uv,p);
    if(industrialView==0 && w.z>-.05 && w.z<.007 && wn.z>.69) {
        vec2 tx=(w.xy-vec2(-.82,-.69))/vec2(1.78,1.35);
        if(all(greaterThan(tx,vec2(0)))&&all(lessThan(tx,vec2(1)))) {
            float vis=texture(benchVisibility,tx).r;
            color*=pow(vis,.42);
        }
    }
    float r2=dot((uv-.5)*1.55,(uv-.5)*1.55);
    color*=contact*(1.-.048*r2-.023*r2*r2);
    // Sub-LSB intensity noise shared between channels is visible chiefly in dark areas.
    float noise=(rand(gl_FragCoord.xy+vec2(.77*phase,.319*phase))-.5)/370.;
    rgb=vec4(clamp(color+noise,0.,1.),1.);
}
