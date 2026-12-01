#version 330
in vec3 W,N,C,objectPosition,objectNormal,axisX,axisY,axisZ;
in vec2 UV;
in float M,R;
flat in int K;
uniform vec3 eye;
uniform sampler2D envmap,objecttex,iblAtlas;
uniform sampler2DShadow shadowmap;
uniform mat4 lightvp;
layout(location=0) out vec4 frag;
layout(location=1) out float mask;

const float PI=3.1415926536;
vec3 toLinear(vec3 srgb){
    return mix(srgb/12.92,pow((srgb+.055)/1.055,vec3(2.4)),step(vec3(.04045),srgb));
}
vec3 toSrgb(vec3 value){
    value=max(value,vec3(0));
    return mix(value*12.92,1.055*pow(value,vec3(1./2.4))-.055,step(vec3(.0031308),value));
}
float hash(vec3 p){
    p=fract(p*.1031);p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);
}
float noise(vec3 p){
    vec3 a=floor(p),f=fract(p);f=f*f*(3.-2.*f);
    return mix(mix(mix(hash(a),hash(a+vec3(1,0,0)),f.x),
                   mix(hash(a+vec3(0,1,0)),hash(a+vec3(1,1,0)),f.x),f.y),
               mix(mix(hash(a+vec3(0,0,1)),hash(a+vec3(1,0,1)),f.x),
                   mix(hash(a+vec3(0,1,1)),hash(a+vec3(1,1,1)),f.x),f.y),f.z);
}
// Footprint attenuation leaves fine texture on nearby faces without crawling
// across the image as the six rigid links move between samples.
float filtered(vec3 p){
    float attenuation=1.-smoothstep(.42,1.3,max(length(dFdx(p)),length(dFdy(p))));
    return (noise(p)-.5)*attenuation;
}
vec2 envUV(vec3 d){return vec2(.5+atan(d.y,d.x)/(2.*PI),.5-asin(clamp(d.z,-1.,1.))/PI);}
vec3 lookup(vec3 d,float roughness){
    float level=clamp(roughness,0.,1.)*7.;float a=floor(level),b=min(7.,a+1.);
    vec2 u=envUV(normalize(d));u.y=clamp(u.y,.5/256.,1.-.5/256.);
    vec3 blurred=mix(texture(iblAtlas,vec2(u.x,(u.y+a)/8.)).rgb,
                     texture(iblAtlas,vec2(u.x,(u.y+b)/8.)).rgb,fract(level));
    return mix(textureLod(envmap,u,max(.0,roughness*13.-1.)).rgb,blurred,smoothstep(.02,.14,roughness));
}
vec3 fresnel(vec3 f0,float angle){return f0+(1.-f0)*pow(clamp(1.-angle,0.,1.),5.);}
vec3 environmentBRDF(vec3 f0,float r,float nv){
    // Analytic split-sum approximation (Karis); LUT-free, energy preserving
    // at the rolled edges where longitudinal brushing is seen at grazing angle.
    vec4 c=r*vec4(-1.,-.0275,-.572,.022)+vec4(1.,.0425,1.04,-.04);
    float a004=min(c.x*c.x,exp2(-9.28*nv))*c.x+c.y;
    vec2 ab=vec2(-1.04,1.04)*a004+c.zw;
    return max(f0*ab.x+ab.y,vec3(.0));
}
float visibility(vec3 position,vec3 normal,vec3 lightDirection){
    vec4 c=lightvp*vec4(position+normal*.00055,1);vec3 q=c.xyz/c.w*.5+.5;
    if(any(lessThan(q,vec3(.004)))||any(greaterThan(q,vec3(.996))))return 1.;
    float bias=mix(.00063,.00019,clamp(dot(normal,lightDirection),0.,1.));
    float result=0.;
    for(int k=0;k<24;k++){
        float a=(float(k)+.5)*2.399963;
        vec2 delta=vec2(cos(a),sin(a))*sqrt((float(k)+.5)/24.)*.005;
        result+=texture(shadowmap,vec3(q.xy+delta,q.z-bias));
    }
    return result/24.;
}
vec3 lambert(vec3 l,vec3 n,vec3 rgb){return max(dot(l,n),0.)*rgb/PI;}
vec3 film(vec3 c){
    // Channel-coupled shoulder for a neutral alloy highlight and soft, open
    // shadows. It preserves the warm metal/cool enamel separation.
    c=max(c,vec3(0.));vec3 t=c/(c+vec3(.55));
    return toSrgb(t);
}
void main(){
    mask=float(K==1);
    vec3 n=normalize(N),v=normalize(eye-W);
    if(dot(n,v)<0.)n=-n;
    vec3 local=objectPosition,localN=normalize(objectNormal);
    float r=R,met=M,brush=0.,textureGain=1.;
    vec3 base=toLinear(C);bool plastic=(K==12 || (K==0&&C.b-C.r>.13&&M<.32));
    bool alloy=(K==10 || (K==0&&C.r>.58&&M>.55&&max(C.b,C.r)-min(C.b,C.r)<.14));
    bool cast=(K==11 || (K==0&&C.r>.50&&M>.32&&M<.58&&abs(C.r-C.b)<.15));
    vec3 grainAxis=axisZ;
    float broad=filtered(local*48.), fine=filtered(local*1040.);
    if(alloy){
        float line=filtered(local*vec3(1900.,1900.,14.));
        float finer=filtered(local*vec3(3500.,3500.,46.));
        r=clamp(.31+line*.09+broad*.04+finer*.04,.20,.42);
        textureGain=1.+.050*line+.018*finer+.035*broad;
        base=mix(base,vec3(.65,.652,.64),.45);met=.88;brush=.75;
    }
    if(cast){
        r=.42+.075*fine+.042*broad;textureGain=1.+.042*fine+.020*broad;
        base=mix(base,vec3(.49,.475,.46),.35);met=.64;
    }
    if(plastic){
        r=.315+.04*fine+.024*broad;met=.06;textureGain=.995+.024*fine;
        base*=vec3(.87,.915,1.025);
    }
    if(K==13||K==15||(K==0&&C.r<.22)){r=K==13?.55:clamp(r,.30,.48);textureGain=1.+.10*fine+.045*broad;}
    if(K==14){met=.93;r=.265+.03*broad;brush=.35;}
    if(K==1){
        vec3 tex=texture(objecttex,UV).rgb;
        float lum=dot(tex,vec3(.2126,.7152,.0722));
        // The workpiece is a single cold-drawn sheet. Broad light variations
        // follow the pressed normals; the texture influences only reflectance.
        // In-plane residual strain bends the long flange by a fraction of a
        // millimetre. Vary only its normal; keep the reference CAD outline.
        float flange=smoothstep(.004,.012,local.z)*smoothstep(.68,.99,abs(localN.z));
        float along=local.y*44.+local.x*21.;
        float s1=.052*sin(along+.77)+.046*local.y/.0825;
        float s2=.048*cos(local.x*45.-local.y*17.)+.035*sin(local.y*69.);
        float toolmark=filtered(local*vec3(240.,700.,16.));
        n=normalize(n+(s1*axisX+s2*axisY)*flange+(.017*axisY+.010*axisX)*toolmark);
        base=vec3(.69,.665,.647);met=.93;
        float satin=filtered(local*vec3(39.,1020.,52.));
        textureGain=(.87+.14*lum)*(1.+.080*broad+.033*fine+.075*satin);
        r=.283+.080*broad+.039*fine+.04*satin+(1.-abs(localN.z))*.075+
          flange*(.105+.065*sin(local.y*32.+.3));
        grainAxis=axisX;brush=.38;
    }
    if(K==3){
        r=.83;met=.015;
        textureGain=.63+.11*filtered(local*8.)+.033*filtered(local*130.)+.068*fine;
        base*=vec3(.86,.85,.875);
    }
    if(K==5){
        r=.49+.12*filtered(local*16.)+.052*broad+.098*filtered(local*vec3(19.,1250.,12.));
        met=.64;grainAxis=axisX;brush=.44;
        textureGain=.85+.16*filtered(local*12.)+.13*broad+.055*fine;
    }
    base*=textureGain;
    vec3 refl=reflect(-v,n);
    float ndv=max(dot(n,v),.002);
    vec3 tangent=grainAxis-n*dot(n,grainAxis);
    if(dot(tangent,tangent)<.0001)tangent=axisY-n*dot(n,axisY);
    tangent=normalize(tangent+vec3(1e-6));
    vec3 spec=lookup(refl,r);
    if(brush>0.){
        vec3 spread=normalize(cross(n,tangent)+vec3(1e-6))*r*brush*.53;
        spec=.5*spec+.25*(lookup(refl+spread,r*.88)+lookup(refl-spread,r*.88));
    }
    vec3 l=normalize(vec3(-1.3,-1.6,2.8)-W);
    float sh=K==3?1.:visibility(W,n,l);
    vec3 F0=mix(vec3(.042),base,met);
    vec3 irradiance=lookup(n,.995)*.89+
                    lambert(l,n,vec3(2.1,1.98,1.90))*sh+
                    lambert(normalize(vec3(1.4,-.3,1.)-W),n,vec3(.52,.57,.61));
    if(K==3){
        float pool=exp(-.62*pow(W.x-.30,2.)-.57*pow(W.z-.48,2.));
        irradiance*=.62+.24*pool;
    }
    vec3 diff=base*(1.-met)*(1.-fresnel(F0,ndv))*irradiance;
    float specOcc=mix(1.,sh,.185);
    vec3 color=diff+spec*environmentBRDF(F0,r,ndv)*specOcc;
    // The bench receives both the broad ceiling panel and nearby bounced
    // light. Occlude the room reflectance as well as the analytic key light.
    if(K==5)color*=mix(.53,1.,sh);
    if(K==4)color+=vec3(.035,.46,.12);
    frag=vec4(film(color),1.);
}
