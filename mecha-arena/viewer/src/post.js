// 后期：环境光遮蔽、雾、太阳光束、运动模糊、泛光、景深、调色
import * as THREE from 'three';
import { NOISE } from './kit.js';
const VS = 'varying vec2 vU;void main(){vU=uv;gl_Position=vec4(position.xy,0.,1.);}';
const HDR = { type: THREE.HalfFloatType, format: THREE.RGBAFormat, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false, generateMipmaps: false };
const DEP = 'uniform sampler2D tD;uniform mat4 uIP;uniform vec2 uNF;float linZ(float d){float z=d*2.-1.;return 2.*uNF.x*uNF.y/(uNF.y+uNF.x-z*(uNF.y-uNF.x));}vec3 vpos(vec2 u,float d){vec4 p=uIP*vec4(u*2.-1.,d*2.-1.,1.);return p.xyz/p.w;}\n';
export class Post {
  constructor(r, w, h, o = {}) {
    this.r = r; this.w = w; this.h = h; this.o = o; const rt = (s, e = {}) => new THREE.WebGLRenderTarget(Math.max(1, Math.round(w / s)), Math.max(1, Math.round(h / s)), { ...HDR, ...e });
    this.main = rt(1, { depthBuffer: true, samples: o.samples ?? 4 }); this.main.depthTexture = new THREE.DepthTexture(w, h, THREE.UnsignedIntType);
    this.hdr = rt(1); this.tmp = rt(1); this.ao = rt(2, { type: THREE.UnsignedByteType }); this.ao2 = rt(2, { type: THREE.UnsignedByteType }); this.ray = rt(4); this.ray2 = rt(4);
    this.mips = [2, 4, 8, 16, 32, 64].map(s => rt(s)); this.ups = [2, 4, 8, 16, 32].map(s => rt(s)); this.refl = rt(2, { depthBuffer: true });
    this.scene = new THREE.Scene(); this.cam = new THREE.Camera(); this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); this.quad.frustumCulled = false; this.scene.add(this.quad);
    const u = this.u = { tD: { value: this.main.depthTexture }, uIP: { value: new THREE.Matrix4() }, uP: { value: new THREE.Matrix4() }, uNF: { value: new THREE.Vector2() }, uIV: { value: new THREE.Matrix4() }, uPrevVP: { value: new THREE.Matrix4() }, uPx: { value: new THREE.Vector2(1 / w, 1 / h) }, uTime: { value: 0 }, uSunS: { value: new THREE.Vector3() }, uSun: { value: new THREE.Vector3() }, uCam: { value: new THREE.Vector3() },
      uMob: { value: [new THREE.Vector4(), new THREE.Vector4()] }, uMobV: { value: [new THREE.Vector3(), new THREE.Vector3()] }, uDof: { value: new THREE.Vector3(20, 0, 0) }, uFade: { value: 0 }, uShock: { value: Array.from({ length: 6 }, () => new THREE.Vector4()) }, uCA: { value: 0 }, uRad: { value: 0 }, uExp: { value: 1 }, uSat: { value: 1 }, uAsp: { value: w / h }, uMbAmt: { value: 1 }, uVig: { value: 1 }, uTint: { value: new THREE.Vector4(0, 0, 0, 0) } };
    const M = (fs, ex = {}) => new THREE.ShaderMaterial({ uniforms: { ...u, ...ex }, vertexShader: VS, fragmentShader: 'varying vec2 vU;uniform vec2 uPx;' + fs, depthTest: false, depthWrite: false });
    const T = () => ({ value: null });
    this.mAO = M(DEP + `uniform mat4 uP;float ign(vec2 p){return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715))));}
void main(){float d=texture(tD,vU).r;if(d>=1.){gl_FragColor=vec4(1.);return;}vec3 p=vpos(vU,d);vec2 e=uPx*1.5;vec3 px1=vpos(vU+vec2(e.x,0.),texture(tD,vU+vec2(e.x,0.)).r)-p,px2=p-vpos(vU-vec2(e.x,0.),texture(tD,vU-vec2(e.x,0.)).r),py1=vpos(vU+vec2(0.,e.y),texture(tD,vU+vec2(0.,e.y)).r)-p,py2=p-vpos(vU-vec2(0.,e.y),texture(tD,vU-vec2(0.,e.y)).r);
vec3 dx=abs(px1.z)<abs(px2.z)?px1:px2,dy=abs(py1.z)<abs(py2.z)?py1:py2;vec3 n=normalize(cross(dx,dy));float R=1.25;float a0=ign(gl_FragCoord.xy)*6.2832;float occ=0.;float rs=R*uP[1][1]*.5/max(-p.z,.1);rs=min(rs,.16);
for(int i=0;i<10;i++){float f=(float(i)+.5)/10.;float an=a0+f*6.2832*2.4;vec2 o=vec2(cos(an),sin(an))*rs*f;o.x*=uPx.x/uPx.y;vec2 u=vU+o;float dd=texture(tD,u).r;vec3 q=vpos(u,dd)-p;float l2=dot(q,q);occ+=max(0.,dot(q,n)-.03-.004*-p.z)/(l2+.12)*smoothstep(R*R*1.4,0.,l2);}
float ao=clamp(1.-occ*.42,0.,1.);gl_FragColor=vec4(vec3(ao),1.);}`);
    this.mBl = M(DEP + 'uniform sampler2D tA;uniform vec2 uDir;void main(){float z=linZ(texture(tD,vU).r);float s=0.,w=0.;for(int i=-3;i<=3;i++){vec2 u=vU+uDir*float(i);float q=linZ(texture(tD,u).r);float k=exp(-float(i*i)*.12)*max(0.,1.-abs(q-z)*1.2);s+=texture(tA,u).r*k;w+=k;}gl_FragColor=vec4(vec3(w>0.?s/w:1.),1.);}', { tA: T(), uDir: { value: new THREE.Vector2() } });
    // 合成：AO + 雾
    this.mCmp = M(DEP + `uniform sampler2D tA,tC;uniform mat4 uIV;uniform vec3 uCam,uSun;void main(){vec3 c=texture(tC,vU).rgb;float d=texture(tD,vU).r;if(d<1.){float ao=texture(tA,vU).r;float lum=dot(c,vec3(.3,.6,.1));c*=mix(ao,1.,clamp(lum*.55-.25,0.,.85));
vec3 v=vpos(vU,d);vec3 w=(uIV*vec4(v,1.)).xyz;float L=length(w-uCam);vec3 rd=(w-uCam)/max(L,.001);float hs=exp(-max(w.y,0.)*.045);float f=1.-exp(-max(L-14.,0.)*.0042*(.35+.9*hs));float s=pow(max(dot(rd,uSun),0.),5.);float rr=length(w.xz);c*=mix(1.,mix(.66,1.13,smoothstep(60.,45.5,rr)),smoothstep(112.,84.,rr));vec3 fc=mix(vec3(.150,.152,.146),vec3(1.0,.56,.28),s*.80);c=mix(c,fc,clamp(f,0.,.94));}gl_FragColor=vec4(c,1.);}`, { tA: T(), tC: T() });
    this.mRay0 = M('uniform sampler2D tC,tD;void main(){float d=texture(tD,vU).r;vec3 c=texture(tC,vU).rgb;gl_FragColor=vec4(d>=1.?min(c,vec3(6.))*smoothstep(.45,1.8,max(c.r,c.g)):vec3(0.),1.);}', { tC: T() });
    this.mRay = M('uniform sampler2D tC;uniform vec3 uSunS;float ign(vec2 p){return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715))));}void main(){vec2 d=(uSunS.xy-vU)*.72/24.;vec2 u=vU+d*ign(gl_FragCoord.xy);vec3 s=vec3(0.);float k=1.;for(int i=0;i<24;i++){s+=texture(tC,u).rgb*k*step(0.,u.x)*step(u.x,1.)*step(0.,u.y)*step(u.y,1.);k*=.955;u+=d;}gl_FragColor=vec4(s/24.*uSunS.z,1.);}', { tC: T() });
    // 运动模糊：摄像机位移 + 两台机甲各自的位移
    this.mMB = M(DEP + `uniform sampler2D tC,tR;uniform mat4 uIV,uPrevVP;uniform vec4 uMob[2];uniform vec3 uMobV[2];uniform vec3 uCam;uniform float uMbAmt,uRad;float ign(vec2 p){return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715))));}
void main(){float d=texture(tD,vU).r;vec3 w=(uIV*vec4(vpos(vU,min(d,.99999)),1.)).xyz;if(d<1.)for(int i=0;i<2;i++){float q=smoothstep(uMob[i].w,uMob[i].w*.8,length(w-uMob[i].xyz));if(w.y<.12)q=0.;w-=uMobV[i]*q;}
vec4 p=uPrevVP*vec4(w,1.);vec2 v=(vU-(p.xy/p.w*.5+.5))*uMbAmt;vec2 cr=vU-.5;v+=cr*uRad*.11*smoothstep(.12,.6,length(cr));float l=length(v);if(l>.07)v*=.07/l;vec3 s=texture(tC,vU).rgb;if(l>.0006&&p.w>0.){float j=ign(gl_FragCoord.xy)-.5;float n=1.;for(int i=0;i<10;i++){float f=(float(i)+.5+j)/10.-.5;s+=min(texture(tC,vU+v*f).rgb,vec3(24.));n+=1.;}s/=n;}s+=texture(tR,vU).rgb;gl_FragColor=vec4(s,1.);}`, { tC: T(), tR: T() });
    this.mDof = M(DEP + `uniform sampler2D tC;uniform vec3 uDof;uniform float uAsp;float coc(vec2 u){float z=linZ(texture(tD,u).r);float c=abs(z-uDof.x)-uDof.z;return clamp(c/max(z,1.)*uDof.y,0.,1.);}
void main(){float c0=coc(vU);vec3 s=texture(tC,vU).rgb;float w=1.;float a=0.;for(int i=1;i<30;i++){a+=2.39996;float r=sqrt(float(i)/30.)*.0125;vec2 u=vU+vec2(cos(a),sin(a)*uAsp)*r;float c=coc(u);float z=linZ(texture(tD,u).r),z0=linZ(texture(tD,vU).r);float cc=z>z0?min(c,c0*2.):c;float k=smoothstep(r*.7,r*1.05,cc*.0125+.0004);s+=min(texture(tC,u).rgb,vec3(18.))*k;w+=k;}gl_FragColor=vec4(s/w,1.);}`, { tC: T() });
    this.mDn = M('uniform sampler2D tC;uniform vec2 uS;uniform float uTh;void main(){vec3 s=vec3(0.);vec2 e=uS;s+=texture(tC,vU).rgb*.25;s+=(texture(tC,vU+vec2(e.x,e.y)).rgb+texture(tC,vU+vec2(-e.x,e.y)).rgb+texture(tC,vU+vec2(e.x,-e.y)).rgb+texture(tC,vU-e).rgb)*.125;s+=(texture(tC,vU+vec2(2.*e.x,0.)).rgb+texture(tC,vU-vec2(2.*e.x,0.)).rgb+texture(tC,vU+vec2(0.,2.*e.y)).rgb+texture(tC,vU-vec2(0.,2.*e.y)).rgb)*.0625;if(uTh>0.){s=min(s,vec3(22.));float l=max(s.r,max(s.g,s.b));s*=max(0.,l-uTh)/max(l,1e-4);}gl_FragColor=vec4(s,1.);}', { tC: T(), uS: { value: new THREE.Vector2() }, uTh: { value: 0 } });
    this.mUp = M('uniform sampler2D tC,tB;uniform vec2 uS;uniform float uK;void main(){vec3 s=vec3(0.);vec2 e=uS;for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++){float k=(x==0?2.:1.)*(y==0?2.:1.)/16.;s+=texture(tC,vU+vec2(float(x),float(y))*e).rgb*k;}gl_FragColor=vec4(texture(tB,vU).rgb+s*uK,1.);}', { tC: T(), tB: T(), uS: { value: new THREE.Vector2() }, uK: { value: 1 } });
    this.mFin = M(NOISE + `uniform sampler2D tC,tB;uniform float uTime,uCA,uExp,uSat,uAsp,uFade,uVig;uniform vec4 uShock[6];uniform vec4 uTint;
vec3 aces(vec3 v){const mat3 a=mat3(.59719,.07600,.02840,.35458,.90834,.13383,.04823,.01566,.83777),b=mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602);v=a*v;v=(v*(v+.0245786)-.000090537)/(v*(.983729*v+.4329510)+.238081);return clamp(b*v,0.,1.);}
void main(){vec2 u=vU;for(int i=0;i<6;i++){vec4 s=uShock[i];if(s.w<=0.)continue;vec2 d=(u-s.xy)*vec2(uAsp,1.);float r=length(d);float k=(r-s.z)/(.022+s.z*.12);float q=exp(-k*k)*s.w;u-=d/max(r,1e-3)*q*.020/vec2(uAsp,1.);}
vec2 c=u-.5;float r2=dot(c,c);float ca=(.0012+uCA*.010)*r2*4.;vec3 h=vec3(texture(tC,u+c*ca).r,texture(tC,u).g,texture(tC,u-c*ca).b);vec3 bl=texture(tB,u).rgb;h=h+bl*.062;h*=uExp;
h*=mix(1.,smoothstep(1.05,.22,length(c*vec2(1.05,1.15))),.62*uVig);vec3 l=aces(h*.96);float y=dot(l,vec3(.3,.59,.11));l=mix(vec3(y),l,1.10*uSat);l=mix(l,l*l*(3.-2.*l),.40);l=mix(l+vec3(.010,.011,.008)*(1.-y),l,.4);l*=mix(vec3(.93,1.005,1.045),vec3(1.02,1.,.965),smoothstep(.12,.72,y));l=mix(l,uTint.rgb,uTint.a);
l=pow(max(l,0.),vec3(1./2.2));l+=(h21(gl_FragCoord.xy+fract(uTime)*91.7)-.5)*.018;l*=1.-uFade;gl_FragColor=vec4(l,1.);}`, { tC: T(), tB: T() });
  }
  pass(m, target) { this.quad.material = m; this.r.setRenderTarget(target); this.r.render(this.scene, this.cam); }
  setCam(c, prevVP, sunDir) {
    const u = this.u; u.uP.value.copy(c.projectionMatrix); u.uIP.value.copy(c.projectionMatrixInverse); u.uNF.value.set(c.near, c.far); u.uIV.value.copy(c.matrixWorld); u.uPrevVP.value.copy(prevVP); u.uCam.value.setFromMatrixPosition(c.matrixWorld); u.uSun.value.copy(sunDir);
    const s = u.uCam.value.clone().addScaledVector(sunDir, 500).project(c), f = new THREE.Vector3(0, 0, -1).transformDirection(c.matrixWorld).dot(sunDir); u.uSunS.value.set(s.x * 0.5 + 0.5, s.y * 0.5 + 0.5, Math.max(0, Math.min(1, (f - 0.35) * 2.2)));
  }
  // 不透明画完以后：AO、雾 → hdr；然后外面把特效画进 hdr
  resolve() {
    const { r } = this; if (this.o.ao !== false) { this.pass(this.mAO, this.ao); const b = this.mBl.uniforms; b.tA.value = this.ao.texture; b.uDir.value.set(2 / this.w, 0); this.pass(this.mBl, this.ao2); b.tA.value = this.ao2.texture; b.uDir.value.set(0, 2 / this.h); this.pass(this.mBl, this.ao); } else { r.setRenderTarget(this.ao); r.setClearColor(0xffffff, 1); r.clear(); }
    this.mCmp.uniforms.tA.value = this.ao.texture; this.mCmp.uniforms.tC.value = this.main.texture; this.pass(this.mCmp, this.hdr);
  }
  finish(target = null) {
    const { r } = this; const sun = this.u.uSunS.value.z > 0.01;
    if (sun) { this.mRay0.uniforms.tC.value = this.main.texture; this.pass(this.mRay0, this.ray2); this.mRay.uniforms.tC.value = this.ray2.texture; this.pass(this.mRay, this.ray); } else { r.setRenderTarget(this.ray); r.setClearColor(0, 1); r.clear(); }
    let src = this.hdr, dst = this.tmp;
    this.mMB.uniforms.tC.value = src.texture; this.mMB.uniforms.tR.value = this.ray.texture; this.pass(this.mMB, dst); [src, dst] = [dst, src];
    if (this.u.uDof.value.y > 0.01) { this.mDof.uniforms.tC.value = src.texture; this.pass(this.mDof, dst); [src, dst] = [dst, src]; }
    let s = src; this.mips.forEach((m, i) => { const u = this.mDn.uniforms; u.tC.value = s.texture; u.uS.value.set(1 / s.width, 1 / s.height); u.uTh.value = i ? 0 : 0.75; this.pass(this.mDn, m); s = m; });
    s = this.mips[5]; for (let i = 4; i >= 0; i--) { const u = this.mUp.uniforms; u.tC.value = s.texture; u.tB.value = this.mips[i].texture; u.uS.value.set(1 / s.width, 1 / s.height); u.uK.value = [0.85, 0.9, 1, 1, 0.9][i]; this.pass(this.mUp, this.ups[i]); s = this.ups[i]; }
    this.mFin.uniforms.tC.value = src.texture; this.mFin.uniforms.tB.value = this.ups[0].texture; this.pass(this.mFin, target);
  }
  dispose() { for (const k of ['main', 'hdr', 'tmp', 'ao', 'ao2', 'ray', 'ray2', 'refl']) this[k].dispose(); this.main.depthTexture.dispose(); [...this.mips, ...this.ups].forEach(x => x.dispose()); }
}
