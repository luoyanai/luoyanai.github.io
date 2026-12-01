#version 330
in vec3 p;in vec3 n;in vec2 uv;in vec3 col;in float metallic;in float rough;in float kind;
uniform mat4 model;uniform mat4 viewproj;out vec3 W;out vec3 N;out vec2 UV;out vec3 C;out float M;out float R;flat out int K;
void main(){vec4 pt=model*vec4(p,1);W=pt.xyz;N=mat3(model)*n;UV=uv;C=col;M=metallic;R=rough;K=int(kind+.1);gl_Position=viewproj*pt;}
