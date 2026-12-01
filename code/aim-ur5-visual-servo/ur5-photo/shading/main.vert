#version 330
in vec3 p,n,col;
in vec2 uv;
in float metallic,rough,kind;
uniform mat4 model,viewproj;
out vec3 W,N,C,objectPosition,objectNormal,axisX,axisY,axisZ;
out vec2 UV;
out float M,R;
flat out int K;
void main(){
    vec4 point=model*vec4(p,1.);
    W=point.xyz;N=mat3(model)*n;C=col;UV=uv;M=metallic;R=rough;K=int(kind+.1);
    objectPosition=p;objectNormal=n;
    axisX=model[0].xyz;axisY=model[1].xyz;axisZ=model[2].xyz;
    gl_Position=viewproj*point;
}
