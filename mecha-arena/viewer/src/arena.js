// 擂台：黄昏露天钢铁擂台。天空、地面（带积水反射）、看台和观众、灯塔、大屏、可击碎的掩体。
import * as THREE from 'three';
import { Builder, detailMaterial, NOISE } from './kit.js';
import { hash } from './core.js';
import { GLOW } from './theme.js';
import { buildVenue } from './venue.js';
import { bakeRigid, sampleRigid } from './rigid.js';
const C = h => new THREE.Color(h);
export const SUN = new THREE.Vector3(-0.62, 0.285, -0.75).normalize();
export const SKY_GLSL = NOISE + `
uniform vec3 uSun;
vec3 skyCol(vec3 d,float clouds){
 float h=max(d.y,0.);float s=max(dot(d,uSun),0.);float az=pow(max(dot(normalize(d.xz+1e-5),normalize(uSun.xz)),0.),2.);
 vec3 zen=vec3(.115,.128,.118),mid=vec3(.41,.375,.305),hor=mix(vec3(.70,.50,.31),vec3(1.70,.86,.34),az);
 vec3 c=mix(hor,mid,smoothstep(0.,.22,h));c=mix(c,zen,smoothstep(.15,.75,h));
 if(clouds>0.){vec2 q=d.xz/(d.y+.16)*1.15;float n=n3(vec3(q*1.0,3.))*.5+n3(vec3(q*2.3,7.))*.27+n3(vec3(q*5.1,1.))*.15+n3(vec3(q*11.,5.))*.08;float m=smoothstep(.47,.74,n)*smoothstep(.015,.14,d.y);
  float lit=smoothstep(.45,.9,n3(vec3(q*2.3+uSun.xz*.35,7.))*.6+n*.4);vec3 cc=mix(vec3(1.25,.52,.28)*(.35+az*1.1)+.10*vec3(.60,.50,.38),vec3(.125,.118,.105),smoothstep(.25,.75,lit));c=mix(c,cc,m*.85);}
 c+=vec3(1.,.50,.20)*pow(s,7.)*.55+vec3(1.,.62,.32)*pow(s,60.)*1.4+vec3(1.,.80,.55)*smoothstep(.99915,.9996,s)*26.;
 return c;}
`;
export function makeSky() {
  const m = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, uniforms: { uSun: { value: SUN }, uClouds: { value: 1 } }, vertexShader: 'varying vec3 vD;void main(){vD=position;vec4 p=projectionMatrix*mat4(mat3(viewMatrix))*vec4(position,1.);gl_Position=p.xyww;}', fragmentShader: 'varying vec3 vD;uniform float uClouds;' + SKY_GLSL + 'void main(){vec3 d=normalize(vD);vec3 c=skyCol(vec3(d.x,abs(d.y),d.z),uClouds);if(d.y<0.)c*=.25;gl_FragColor=vec4(c,1.);}' });
  const s = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 24), m); s.frustumCulled = false; s.renderOrder = -10; return s;
}
const PAL = { main: C(0x6d6f73), second: C(0x33363b), accent: C(0xd98a1e), frame: C(0x24262a), steel: C(0x8f9398), edge: C(0xb9b9b4), rubber: C(0x111214), glow: C(0xffffff), dark: C(0x0b0c0e), concrete: C(0x7a746c) };

export class Arena {
  constructor(rep, opt = {}) {
    const R = rep.d.arena.radius, g = this.group = new THREE.Group(); this.rep = rep; this.R = R; this.t = 0;
    this.sky = makeSky(); g.add(this.sky);
    // ---- 地面 ----
    const U = this.floorU = { uRef: { value: null }, uRes: { value: new THREE.Vector2(1, 1) }, uRing: { value: R }, uTime: { value: 0 }, uA: { value: C(GLOW[0]) }, uB: { value: C(GLOW[1]) }, uRefOn: { value: 0 } };
    const fm = this.floorMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 1, metalness: 0 });
    fm.onBeforeCompile = sh => {
      Object.assign(sh.uniforms, U);
      sh.vertexShader = 'varying vec3 vW;\n' + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvW=(modelMatrix*vec4(position,1.)).xyz;');
      sh.fragmentShader = 'varying vec3 vW;uniform sampler2D uRef;uniform vec2 uRes;uniform float uRing,uTime,uRefOn;uniform vec3 uA,uB;float gR;float gB;vec3 gE;float gWet;\n' + NOISE + `
float ln(float d,float w){float a=fwidth(d)*.9+1e-4;return 1.-smoothstep(w,w+a,abs(d));}
void floorCol(inout vec3 c){
 vec2 p=vW.xz;float r=length(p);float px=length(fwidth(p));float a=atan(p.x,p.y);float lod=clamp(1.-px/.22,0.,1.),lod2=clamp(1.-px/.05,0.,1.);
 float n1=n3(vec3(p*.13,1.)),n2=n3(vec3(p*.7,2.)),n4=n3(vec3(p*3.7,4.)),n5=n3(vec3(p*15.,6.));
 // 钢板：外圈放射状，内圈方格
 float seg=r<16.?0.:1.;vec2 q;float gs;
 if(r<16.){q=p/4.;gs=4.;}else{float k=r<31.?24.:36.;q=vec2(a/6.28318*k,(r-16.)/5.);gs=5.;}
 vec2 id=floor(q),f=fract(q);float h=h21(id+seg*17.);vec2 e2=min(f,1.-f)*vec2(r<16.?4.:r*6.28318/(r<31.?24.:36.),gs);float e=min(e2.x,e2.y);
 float gap=ln(e,.035)*lod;
 c=mix(vec3(.105,.108,.115),vec3(.165,.158,.150),h)*(0.72+.5*n2*n4+.25*n1);
 vec3 rust=vec3(.17,.085,.042);c=mix(c,rust*(.6+.8*n4),smoothstep(.56,.80,n1*.55+n2*.45)*.62);
 gR=.62+.22*n4-.12*h;
 float scr=smoothstep(.80,.95,n3(vec3(p.x*.9+p.y*6.,p.y*.4,9.)))*lod;c+=scr*.05;gR-=scr*.12;
 // 防滑纹
 if(h>.62){vec2 t=p*2.6;vec2 tf=fract(t)-.5;float dd=mod(floor(t.x)+floor(t.y),2.);float s=dd>.5?smoothstep(.12,.06,abs(tf.x+tf.y))*step(abs(tf.x-tf.y),.55):smoothstep(.12,.06,abs(tf.x-tf.y))*step(abs(tf.x+tf.y),.55);c*=1.+s*.35*lod2;gB+=s*.02*lod2;}
 float bolt=0.;{vec2 b=e2-vec2(.28);bolt=(1.-smoothstep(.07,.07+px,length(b)))*lod2;c=mix(c,c*.5+.06,bolt);}
 c*=1.-.78*gap;gB-=gap*.05;gR+=gap*.2;
 // 涂装：中圈、边圈、阵营半场色
 float pw=smoothstep(.30,.62,n2*.45+n4*.35+n5*.35);
 vec3 paint=vec3(.62,.60,.56);float ringL=ln(r-9.,.16)+ln(r-9.7,.05)+ln(r-30.6,.10)+ln(r-43.6,.22);
 float cross_=(ln(p.x,.09)*step(9.7,r)*step(r,30.)+ln(p.x-0.,.09)*0.);
 float hz=step(44.2,r)*step(r,45.6);float st=step(.5,fract(a/6.28318*150.+r*.35));
 c=mix(c,paint,clamp(ringL+cross_,0.,1.)*pw*.80);c=mix(c,mix(vec3(.02),vec3(.72,.40,.03),st),hz*pw*.85);
 vec3 tc=p.x<0.?uA:uB;float arcM=ln(r-30.0,.32)*step(abs(abs(a)-1.5708),.55);c=mix(c,tc*.55,arcM*pw);
 float em=step(r,8.6)*step(abs(abs(p.x)+abs(p.y)-5.2),.55)+step(r,8.6)*ln(length(p)-2.0,.30);c=mix(c,vec3(.80,.36,.05),clamp(em,0.,1.)*pw*.75);
 // 积水
 float wet=smoothstep(.50,.62,n3(vec3(p*.075+3.,11.))*.62+n1*.25+n2*.13);gWet=wet;c*=mix(1.,.52,wet);gR=mix(gR,.07,wet);gB*=1.-wet;
 // 电网外的地板发红
 float o=smoothstep(uRing-.2,uRing+.6,r);vec2 gg=abs(fract(p*.5)-.5);float grid=max(smoothstep(.46,.49,gg.x),smoothstep(.46,.49,gg.y));
 gB*=clamp(1.3-px/.02,0.,1.);gE=vec3(1.,.13,.03)*o*(.10+.9*grid)*(.55+.45*sin(uTime*7.-r*.8))*1.1;c=mix(c,c*vec3(.7,.35,.3),o*.7);
}
` + sh.fragmentShader
          .replace('#include <color_fragment>', '#include <color_fragment>\ngB=0.;gE=vec3(0.);floorCol(diffuseColor.rgb);')
          .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=clamp(gR,.05,1.);')
          .replace('#include <normal_fragment_maps>', `{vec3 dpx=dFdx(-vViewPosition),dpy=dFdy(-vViewPosition);float hx=dFdx(gB),hy=dFdy(gB);vec3 r1=cross(dpy,normal),r2=cross(normal,dpx);float dt=dot(dpx,r1);normal=normalize(abs(dt)*normal-sign(dt)*(hx*r1+hy*r2));}`)
          .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance+=gE;')
          .replace('#include <opaque_fragment>', `
if(uRefOn>.5){vec2 uv=gl_FragCoord.xy/uRes;uv.x=1.-uv.x;float n=n3(vec3(vW.xz*2.1,uTime*.25))-.5;float n2=n3(vec3(vW.xz*7.3,3.))-.5;float k=mix(.030,.0035,gWet);n2*=1.-gWet;uv+=vec2(n*.6+n2*.4,n*1.0+n2*.5)*k;
 vec3 rf=texture(uRef,clamp(uv,.001,.999)).rgb;{rf=(rf+texture(uRef,clamp(uv+vec2(.0025,.007),.001,.999)).rgb+texture(uRef,clamp(uv-vec2(.0025,.007),.001,.999)).rgb)/3.;}
 vec3 V=normalize(vViewPosition);float fr=pow(1.-max(dot(V,normalize((viewMatrix*vec4(0.,1.,0.,0.)).xyz)),0.),4.);float ks=mix(.03+.30*fr,.10+.85*fr,gWet);outgoingLight=outgoingLight*(1.-ks*.6)+min(rf,vec3(2.4))*ks;}
#include <opaque_fragment>`);
    };
    const floor = this.floor = new THREE.Mesh(new THREE.CircleGeometry(R + 2.2, 96), fm); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; g.add(floor);
    // ---- 场馆 ----
    const vn = this.venue = buildVenue(g, R, rep, Math.atan2(SUN.x, SUN.z), opt); this.lamps = vn.lamps; this.lampMesh = vn.lampMesh; this.stands = vn.stands;
    this.makeCovers(rep, opt); this.makeRing(R);
  }
  makeRing(R) {
    const U = this.ringU = { uTime: { value: 0 }, uOn: { value: 0 } };
    const m = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: U, vertexShader: 'varying vec2 vU;varying vec3 vW;void main(){vU=uv;vec4 w=modelMatrix*vec4(position,1.);vW=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}', fragmentShader: NOISE + `varying vec2 vU;varying vec3 vW;uniform float uTime,uOn;
void main(){float y=vW.y;float a=atan(vW.x,vW.z)*length(vW.xz);vec2 p=vec2(a,y)*.8;vec2 s=vec2(1.,1.732);vec2 q1=mod(p,s)-s*.5,q2=mod(p-s*.5,s)-s*.5;vec2 q=dot(q1,q1)<dot(q2,q2)?q1:q2;q=abs(q);float hx=max(dot(q,vec2(.5,.866)),q.x);float e=smoothstep(.40,.49,hx);
float n=n3(vec3(a*.25,y*.4-uTime*1.6,uTime*.4));float fall=exp(-y*.26);float base=exp(-y*2.2)*2.2;float k=(e*.55+.07)*fall*(.35+1.3*n)+base;gl_FragColor=vec4(vec3(1.,.20,.05)*k*uOn*1.5,1.);}` });
    const r = this.ring = new THREE.Mesh(new THREE.CylinderGeometry(1, 1, 14, 96, 1, true), m); r.position.y = 7; r.renderOrder = 5; r.frustumCulled = false; this.ringMesh = r;
  }
  makeCovers(rep) {
    const mat = this.coverMat = detailMaterial({ glow: 0xffb23a, cut: true }); mat.userData.U.uGlowK.value = 1.2;
    this.covers = rep.d.covers.map((c, i) => {
      const b = new Builder(PAL); const o = { c, chunks: null, tb: Infinity };
      if (c.kind === 'pylon') {
        b.at([0, 0.4, 0], b => b.box(4.4, 0.8, 4.4, { k: 'second', c: 0.2, t: [0.9, 0.9] })); b.at([0, 5.2, 0], b => b.box(2.9, 8.8, 2.9, { k: 'main', c: 0.32, t: [0.86, 0.86] }));
        for (let k = 0; k < 4; k++) b.at([0, 0, 0, 0, k * Math.PI / 2, 0], b => { b.at([0, 3.2, 1.62, -0.08], b => b.box(1.5, 4.6, 0.36, { k: 'second', c: 0.09, t: [0.7, 1] })); b.at([0, 6.8, 1.36], b => b.box(1.2, 0.5, 0.16, { m: 'hazard', c: 0.03 })); b.at([0, 8.4, 1.30], b => b.box(0.9, 0.16, 0.12, { m: 'glow', k: 'accent', c: 0.03 })); b.at([1.42, 4.6, 1.42], b => b.rod([0, -4, 0], [-0.18, 4.2, -0.18], 0.16, { k: 'steel' })); });
        b.at([0, 9.9, 0], b => b.box(3.1, 0.8, 3.1, { k: 'second', c: 0.2, t: [0.8, 0.8] })); b.at([0, 10.4, 0], b => b.cyl(0.5, 0.4, { k: 'steel' }));
      } else {
        b.at([0, 2.0, 0], b => b.box(4.1, 3.9, 3.2, { k: 'main', c: 0.3, t: [0.84, 0.72] })); b.at([0, 0.35, 0], b => b.box(4.8, 0.7, 4.0, { k: 'second', c: 0.16, t: [0.94, 0.94] }));
        for (const s of [0, Math.PI]) b.at([0, 0, 0, 0, s, 0], b => { b.at([0, 2.2, 1.42, -0.115], b => b.box(2.6, 2.2, 0.24, { k: 'second', c: 0.08 })); b.at([0, 3.55, 1.24, -0.1], b => b.box(3.0, 0.3, 0.14, { m: 'hazard', c: 0.03 })); b.at([1.9, 2.0, 0.6], b => b.box(0.4, 3.0, 0.5, { m: 'frame', k: 'frame', c: 0.06 })); });
        b.at([0, 4.05, 0], b => b.box(2.8, 0.3, 1.6, { m: 'vent', k: 'frame', c: 0.06 }));
      }
      const m = o.mesh = new THREE.Mesh(b.geom(), mat); m.position.set(c.x, 0, c.z); m.rotation.y = Math.atan2(c.x, c.z); m.castShadow = m.receiveShadow = true; this.group.add(m);
      const e = rep.events.find(e => e.k === 'cover' && e.c === c.id);
      if (e) { // 碎成一堆大块，预先算好轨迹
        o.tb = e.t; o.chunks = []; const lv = c.kind === 'pylon' ? 5 : 2, w = c.kind === 'pylon' ? 1.45 : 1.5; let k = 0;
        for (let y = 0; y < lv; y++) for (let ix = 0; ix < 2; ix++) for (let iz = 0; iz < 2; iz++) {
          const q = i * 31 + k++, hs = [w * (0.34 + 0.22 * hash(q)), 0.95 * (0.75 + 0.4 * hash(q + 1)), w * (0.34 + 0.22 * hash(q + 2))], b2 = new Builder(PAL);
          b2.box(hs[0] * 2, hs[1] * 2, hs[2] * 2, { k: hash(q + 3) > 0.6 ? 'second' : 'main', c: 0.12, t: [0.55 + 0.6 * hash(q + 4), 0.6 + 0.5 * hash(q + 5)], s: [0.3 * (hash(q + 6) - 0.5), 0.3 * (hash(q + 7) - 0.5)] }); if (hash(q + 8) > 0.5) b2.rod([0, 0, 0], [hs[0] * 1.8 * (hash(q) - 0.5) * 2, hs[1] * 1.7, hs[2]], 0.07, { k: 'steel' });
          const ch = new THREE.Mesh(b2.geom(), mat); ch.castShadow = ch.receiveShadow = true; ch.frustumCulled = false; ch.visible = false; this.group.add(ch);
          const py = 1 + y * 1.95, dy = Math.exp(-Math.abs(py - 4) * 0.28), sp = (9 + 15 * hash(q + 9)) * (0.35 + 0.9 * dy), ox = (ix - 0.5) * w, oz = (iz - 0.5) * w, on = Math.hypot(ox, oz);
          const vel = new THREE.Vector3(e.dx * sp + ox / on * 5, 3 + 7 * hash(q + 10) * (0.4 + dy), e.dz * sp + oz / on * 5), ang = new THREE.Vector3(e.dz * 4 + 5 * (hash(q + 11) - 0.5), 4 * (hash(q + 12) - 0.5), -e.dx * 4 + 5 * (hash(q + 13) - 0.5));
          o.chunks.push({ mesh: ch, b: bakeRigid({ p: new THREE.Vector3(c.x + ox, py, c.z + oz), q: new THREE.Quaternion(), vel, ang, half: hs.map(x => x * 0.85), T: 6, e: 0.22 }) });
        }
      }
      return o;
    });
  }
  update(t, hype = 0) {
    this.floorU.uTime.value = t; for (const f of this.venue.upd) f(t, hype); this.ringU.uTime.value = t;
    const R = this.rep.ring(t), t0 = this.rep.d.arena.ring_t0; this.floorU.uRing.value = R >= this.R - 0.01 ? 99 : R; this.ring.scale.set(R, 1, R); this.ringU.uOn.value = Math.min(1, Math.max(0, (t - t0 + 1.5) / 1.5)); this.ring.visible = t > t0 - 1.5;
    for (const o of this.covers) { const br = t >= o.tb; o.mesh.visible = !br; if (o.chunks) for (const c of o.chunks) { c.mesh.visible = br; if (br) sampleRigid(c.b, t - o.tb, c.mesh.position, c.mesh.quaternion); } }
  }
}
