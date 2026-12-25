// 几何小工具：倒角盒、倒角挤出板、旋转体。每个面带“面内坐标”，着色器用它画板缝、螺栓、磨损。
import * as THREE from 'three';

// 材质预设：颜色在构建时给，m=[金属度, 粗糙度, 发光, 细节类型]
// 细节类型：0 素面 1 装甲板 2 机械骨架 3 警示条纹 4 散热栅 5 灯/发光 6 炮管(环纹)
export const MAT = {
  armor: [0.35, 0.42, 0, 1], armor2: [0.45, 0.40, 0, 1], frame: [0.85, 0.48, 0, 2], steel: [0.95, 0.28, 0, 0], dark: [0.6, 0.6, 0, 0],
  hazard: [0.3, 0.5, 0, 3], vent: [0.8, 0.5, 0, 4], glow: [0, 0.4, 1, 5], barrel: [0.95, 0.34, 0, 6], rubber: [0.0, 0.85, 0, 0], plain: [0.3, 0.45, 0, 0],
};
const V = (x, y, z) => new THREE.Vector3(x, y, z);

export class Builder {
  constructor(colors) { this.col = colors; this.p = []; this.n = []; this.c = []; this.m = []; this.f = []; this.st = [new THREE.Matrix4()]; this.flip = false; }
  get M() { return this.st[this.st.length - 1]; }
  push(x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, s = 1) {
    const m = new THREE.Matrix4().compose(V(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz, 'YXZ')), V(s, s, s));
    this.st.push(this.M.clone().multiply(m)); return this;
  }
  pop() { this.st.pop(); return this; }
  at(t, fn) { this.push(...t); fn(this); return this.pop(); }
  // 左右各做一份；fn(b, sign)
  mirror(fn) {
    fn(this, 1);
    this.st.push(this.M.clone().multiply(new THREE.Matrix4().makeScale(-1, 1, 1))); this.flip = !this.flip;
    fn(this, -1);
    this.st.pop(); this.flip = !this.flip; return this;
  }
  // 平面多边形（凸），带面内坐标
  poly(vs, mat, col, uvs, w, h, normals) {
    const M = this.M, P = vs.map(v => v.clone().applyMatrix4(M));
    if (this.flip) { P.reverse(); uvs = uvs && uvs.slice().reverse(); normals = normals && normals.slice().reverse(); }
    const N = new THREE.Vector3().crossVectors(P[1].clone().sub(P[0]), P[2].clone().sub(P[0]));
    if (P.length > 3 && N.lengthSq() < 1e-12) N.crossVectors(P[2].clone().sub(P[0]), P[3].clone().sub(P[0]));
    N.normalize();
    let ns = null;
    if (normals) { const nm = new THREE.Matrix3().getNormalMatrix(M); ns = normals.map(n => n.clone().applyMatrix3(nm).normalize()); }
    for (let i = 1; i < P.length - 1; i++) for (const k of [0, i, i + 1]) {
      const p = P[k], n = ns ? ns[k] : N; this.p.push(p.x, p.y, p.z); this.n.push(n.x, n.y, n.z);
      this.c.push(col.r, col.g, col.b); this.m.push(...mat);
      if (uvs) this.f.push(uvs[k][0], uvs[k][1], w, h); else this.f.push(0, 0, 0, 0);
    }
  }
  color(name) { return this.col[name] || this.col.frame; }
  // 倒角盒：o={c 倒角, t:[顶部x缩放, 顶部z缩放], s:[顶部x平移, 顶部z平移], m 材质, k 颜色, only}
  box(w, h, d, o = {}) {
    const c = Math.min(o.c ?? 0.07, w * 0.45, h * 0.45, d * 0.45), mt = MAT[o.m || 'armor'], col = this.color(o.k || 'main'), edge = this.color('edge');
    const t = o.t || [1, 1], s = o.s || [0, 0], X = w / 2, Y = h / 2, Z = d / 2;
    const def = v => { const u = (v.y + Y) / h; v.x = v.x * (1 + (t[0] - 1) * u) + s[0] * u; v.z = v.z * (1 + (t[1] - 1) * u) + s[1] * u; if (o.bend) v.z += o.bend * 4 * u * (1 - u); return v; };
    const q = (vs, mm, cc, a, b, iu, iv) => {
      const g = vs.map(v => def(v.clone()));
      const uv = vs.map(v => [v.getComponent(iu) + a / 2, v.getComponent(iv) + b / 2]);
      this.poly(g, mm, cc, uv, a, b);
    };
    const x = X - c, y = Y - c, z = Z - c;
    q([V(-x, -y, Z), V(x, -y, Z), V(x, y, Z), V(-x, y, Z)], mt, col, 2 * x, 2 * y, 0, 1);
    q([V(x, -y, -Z), V(-x, -y, -Z), V(-x, y, -Z), V(x, y, -Z)], mt, col, 2 * x, 2 * y, 0, 1);
    q([V(X, -y, z), V(X, -y, -z), V(X, y, -z), V(X, y, z)], mt, col, 2 * z, 2 * y, 2, 1);
    q([V(-X, -y, -z), V(-X, -y, z), V(-X, y, z), V(-X, y, -z)], mt, col, 2 * z, 2 * y, 2, 1);
    q([V(-x, Y, z), V(x, Y, z), V(x, Y, -z), V(-x, Y, -z)], mt, col, 2 * x, 2 * z, 0, 2);
    q([V(-x, -Y, -z), V(x, -Y, -z), V(x, -Y, z), V(-x, -Y, z)], mt, col, 2 * x, 2 * z, 0, 2);
    // 倒角：略亮、更光滑，抓高光
    const em = [mt[0], Math.max(0.22, mt[1] - 0.12), mt[2], mt[3] === 5 ? 5 : 0], ec = mt[3] === 5 ? col : col.clone().lerp(edge, 0.045);
    const e = (...vs) => this.poly(vs.map(v => def(v)), em, ec);
    for (const sx of [1, -1]) for (const sy of [1, -1]) {
      const a = [V(sx * X, sy * y, z), V(sx * X, sy * y, -z), V(sx * x, sy * Y, -z), V(sx * x, sy * Y, z)]; e(...(sx * sy > 0 ? a : a.reverse()));
    }
    for (const sz of [1, -1]) for (const sy of [1, -1]) {
      const a = [V(-x, sy * y, sz * Z), V(x, sy * y, sz * Z), V(x, sy * Y, sz * z), V(-x, sy * Y, sz * z)]; e(...(sz * sy > 0 ? a : a.reverse()));
    }
    for (const sx of [1, -1]) for (const sz of [1, -1]) {
      const a = [V(sx * X, -y, sz * z), V(sx * X, y, sz * z), V(sx * x, y, sz * Z), V(sx * x, -y, sz * Z)]; e(...(sx * sz > 0 ? a : a.reverse()));
    }
    for (const sx of [1, -1]) for (const sy of [1, -1]) for (const sz of [1, -1]) {
      const a = [V(sx * X, sy * y, sz * z), V(sx * x, sy * Y, sz * z), V(sx * x, sy * y, sz * Z)]; e(...(sx * sy * sz > 0 ? a : a.reverse()));
    }
    return this;
  }
  // 挤出板：轮廓在 XY（逆时针），沿 Z 厚 d，前后边倒角 c；taper 让正面整体内收，做出“凸起的甲片”
  plate(pts, d, o = {}) {
    const c = o.c ?? 0.06, inset = o.inset ?? c, mt = MAT[o.m || 'armor'], col = this.color(o.k || 'main'), edge = this.color('edge');
    let a = 0; for (let i = 0; i < pts.length; i++) { const p = pts[i], q = pts[(i + 1) % pts.length]; a += p[0] * q[1] - q[0] * p[1]; }
    if (a < 0) pts = pts.slice().reverse();
    const n = pts.length, ins = off => pts.map((p, i) => {
      const a = pts[(i + n - 1) % n], b = pts[(i + 1) % n];
      let e1 = [p[0] - a[0], p[1] - a[1]], e2 = [b[0] - p[0], b[1] - p[1]]; const l1 = Math.hypot(...e1), l2 = Math.hypot(...e2); e1 = [e1[0] / l1, e1[1] / l1]; e2 = [e2[0] / l2, e2[1] / l2];
      const n1 = [-e1[1], e1[0]], n2 = [-e2[1], e2[0]]; let bx = n1[0] + n2[0], by = n1[1] + n2[1]; const k = off / Math.max(0.25, (1 + n1[0] * n2[0] + n1[1] * n2[1])); return [p[0] + bx * k, p[1] + by * k];
    });
    const inF = ins(inset), inB = ins(o.insetB ?? c), Z = d / 2; const minx = Math.min(...pts.map(p => p[0])), miny = Math.min(...pts.map(p => p[1])), W = Math.max(...pts.map(p => p[0])) - minx, H = Math.max(...pts.map(p => p[1])) - miny;
    const tri = THREE.ShapeUtils.triangulateShape(inF.map(p => new THREE.Vector2(...p)), []);
    // 面内坐标用离边距离不好求，这里用包围盒坐标，板缝沿盒子走
    const uv = p => [p[0] - minx, p[1] - miny];
    const zf = p => Z + (o.dome ? o.dome(p) : 0);
    for (const t of tri) {
      this.poly(t.map(i => V(inF[i][0], inF[i][1], zf(inF[i]))), mt, col, t.map(i => uv(inF[i])), W, H);
      this.poly(t.slice().reverse().map(i => V(inB[i][0], inB[i][1], -Z)), mt, col, t.slice().reverse().map(i => uv(inB[i])), W, H);
    }
    const em = [mt[0], Math.max(0.22, mt[1] - 0.12), mt[2], mt[3] === 5 ? 5 : 0], ec = mt[3] === 5 ? col : col.clone().lerp(edge, 0.045), sm = [mt[0], mt[1], mt[2], mt[3] === 1 ? 0 : mt[3]];
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n, p = pts[i], q = pts[j], z1 = Z - c * (o.cz ?? 1), z0 = -Z + c;
      this.poly([V(p[0], p[1], z0), V(q[0], q[1], z0), V(q[0], q[1], z1), V(p[0], p[1], z1)], sm, col);
      this.poly([V(p[0], p[1], z1), V(q[0], q[1], z1), V(inF[j][0], inF[j][1], zf(inF[j])), V(inF[i][0], inF[i][1], zf(inF[i]))], em, ec);
      this.poly([V(inB[i][0], inB[i][1], -Z), V(inB[j][0], inB[j][1], -Z), V(q[0], q[1], z0), V(p[0], p[1], z0)], em, ec);
    }
    return this;
  }
  // 旋转体，轴 Y；prof=[[r,y],...] 从下到上；折角处硬边
  lathe(prof, seg = 20, o = {}) {
    const mt = MAT[o.m || 'steel'], col = this.color(o.k || 'steel');
    let L = 0;
    for (let i = 0; i < prof.length - 1; i++) {
      const [r0, y0] = prof[i], [r1, y1] = prof[i + 1], dl = Math.hypot(r1 - r0, y1 - y0); if (dl < 1e-6) continue;
      const nr = (y1 - y0) / dl, ny = -(r1 - r0) / dl, C = 2 * Math.PI * Math.max(r0, r1);
      for (let k = 0; k < seg; k++) {
        const a = k / seg * Math.PI * 2, b = (k + 1) / seg * Math.PI * 2, ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b);
        const vs = [V(r0 * ca, y0, -r0 * sa), V(r0 * cb, y0, -r0 * sb), V(r1 * cb, y1, -r1 * sb), V(r1 * ca, y1, -r1 * sa)];
        const ns = [V(nr * ca, ny, -nr * sa), V(nr * cb, ny, -nr * sb), V(nr * cb, ny, -nr * sb), V(nr * ca, ny, -nr * sa)];
        const uv = [[a / 6.2832 * C, L], [b / 6.2832 * C, L], [b / 6.2832 * C, L + dl], [a / 6.2832 * C, L + dl]];
        if (r0 < 1e-5) this.poly([vs[0], vs[2], vs[3]], mt, col, [uv[0], uv[2], uv[3]], C, dl, [ns[0], ns[2], ns[3]]);
        else if (r1 < 1e-5) this.poly([vs[0], vs[1], vs[2]], mt, col, [uv[0], uv[1], uv[2]], C, dl, [ns[0], ns[1], ns[2]]);
        else this.poly(vs, mt, col, uv, C, dl, ns);
      }
      L += dl;
    }
    return this;
  }
  cyl(r, h, o = {}) { const b = Math.min(o.b ?? 0.05, r * 0.4, h * 0.4), r1 = o.r1 ?? r; return this.lathe([[0, -h / 2], [r - b, -h / 2], [r, -h / 2 + b], [r1, h / 2 - b], [r1 - b, h / 2], [0, h / 2]], o.seg || 18, o); }
  tube(r, ri, h, o = {}) { const b = Math.min(0.04, (r - ri) * 0.4); return this.lathe([[ri, -h / 2], [r - b, -h / 2], [r, -h / 2 + b], [r, h / 2 - b], [r - b, h / 2], [ri, h / 2], [ri, -h / 2]], o.seg || 18, o); }
  sphere(r, o = {}) { const p = []; for (let i = 0; i <= 8; i++) { const a = -Math.PI / 2 + i / 8 * Math.PI; p.push([Math.max(0, r * Math.cos(a)), r * Math.sin(a)]); } return this.lathe(p, o.seg || 16, o); }
  // 两点之间的管/杆
  rod(a, b, r, o = {}) {
    const A = V(...a), B = V(...b), d = B.clone().sub(A), L = d.length(), q = new THREE.Quaternion().setFromUnitVectors(V(0, 1, 0), d.normalize());
    this.st.push(this.M.clone().multiply(new THREE.Matrix4().compose(A.add(B).multiplyScalar(0.5), q, V(1, 1, 1)))); this.cyl(r, L, { b: 0.02, seg: 10, ...o }); this.st.pop(); return this;
  }
  hose(pts, r, o = {}) { const c = new THREE.CatmullRomCurve3(pts.map(p => V(...p))), P = c.getPoints(o.n || 10); for (let i = 0; i < P.length - 1; i++) this.rod(P[i].toArray(), P[i + 1].toArray(), r, { m: 'rubber', k: 'rubber', seg: 7, b: 0, ...o }); return this; }
  geom() {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.p, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(this.n, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(this.c, 3)); g.setAttribute('aM', new THREE.Float32BufferAttribute(this.m, 4)); g.setAttribute('aF', new THREE.Float32BufferAttribute(this.f, 4));
    g.computeBoundingSphere(); return g;
  }
  get tris() { return this.p.length / 9; }
}

// 机甲/场景通用材质：顶点色 + 面内坐标程序化细节
const NOISE = `
float h21(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float h31(vec3 p){p=fract(p*vec3(.1031,.1030,.0973));p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);}
float n3(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z);}
`;
export { NOISE };
export function detailMaterial(opt = {}) {
  const mat = new THREE.MeshStandardMaterial({ vertexColors: true, metalness: 1, roughness: 1, envMapIntensity: opt.env ?? 1 });
  const U = mat.userData.U = { uGlow: { value: new THREE.Color(opt.glow ?? 0x40d0ff) }, uGlowK: { value: 1 }, uDmg: { value: 0 }, uHot: { value: 0 }, uFlash: { value: 0 }, uHide: { value: 0 } };
  if (opt.cut) Object.assign(U, { uCut: { value: [new THREE.Vector4(), new THREE.Vector4()] }, uCutC: { value: new THREE.Vector3() } });
  mat.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, U);
    sh.vertexShader = 'attribute vec4 aM;attribute vec4 aF;varying vec4 vM;varying vec4 vF;varying vec3 vO;\n' + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvM=aM;vF=aF;vO=position;');
    sh.fragmentShader = 'varying vec4 vM;varying vec4 vF;varying vec3 vO;uniform vec3 uGlow;uniform float uGlowK,uDmg,uHot,uFlash,uHide;\n' + NOISE + `
float gBump;float gEm;vec3 gEmC;float gRough;float gMetal;
float lin(float d,float w,float aa){return 1.-smoothstep(w,w+aa,abs(d));}
void detail(inout vec3 col){
 gBump=0.;gRough=vM.y;gMetal=vM.x;gEm=vM.z;gEmC=uGlow;
 float ty=vM.w;vec2 p=vF.xy,s=vF.zw;
 float px=max(length(fwidth(vO))*0.75,1e-4);
 float lod=clamp(1.-px/0.05,0.,1.);
 float nl=n3(vO*0.9),nm=n3(vO*4.1),nf=n3(vO*vec3(17.,15.,17.));
 if(ty<4.5||ty>5.5){
  float grime=smoothstep(.35,.85,nl*.6+nm*.4);col*=mix(1.06,.70,grime*.8);gRough+=grime*.16-(nf-.5)*.10;
 }
 if(s.x>0.){
  float e=min(min(p.x,s.x-p.x),min(p.y,s.y-p.y));
  if(ty>.5&&ty<1.5&&min(s.x,s.y)>.34){
   float g=lin(e-.085,.010,px)*lod;
   vec2 id=floor(s*13.7);float h1=h21(id),h2=h21(id+3.1);
   if(s.x>.95){float q=s.x*(.3+.4*h1);g=max(g,lin(p.x-q,.011,px)*step(.085,e)*lod);}
   if(s.y>.95){float q=s.y*(.3+.4*h2);float side=(s.x>.95&&h1>.5)?step(s.x*(.3+.4*h1),p.x):1.;g=max(g,lin(p.y-q,.011,px)*step(.085,e)*side*lod);
     if(h2>.45&&side>.5&&p.y<q&&p.y>q-.42&&p.x>s.x*.6&&p.x<s.x-.16){float v=abs(fract((p.y-q)*9.)-.5);float sl=smoothstep(.22,.30,v);col*=mix(1.,.25+.75*sl,lod);gBump-=(1.-sl)*.02*lod;}}
   vec2 c=min(p,s-p);float b=length(c-vec2(.17));float bolt=1.-smoothstep(.034,.034+px,b);
   col=mix(col,col*.45+.05,bolt*lod);gRough=mix(gRough,.35,bolt*lod);gBump+=bolt*.015*lod;
   col*=1.-.72*g;gBump-=g*.03;gRough+=g*.3;
   float wear=smoothstep(.62,.80,nf*.55+nm*.45+(.055-e)*4.5)*step(e,.12);
   col=mix(col,vec3(.42,.43,.45),wear*.75*lod);gMetal=mix(gMetal,.95,wear*.75);gRough=mix(gRough,.33,wear*.6);
   float str=smoothstep(.55,.9,n3(vec3(vO.x*5.,vO.y*.5,vO.z*5.)))*.35;col*=1.-str*.5;
  }else if(ty>1.5&&ty<2.5){
   float r=abs(fract(p.y*3.2+.5)-.5);float g=(1.-smoothstep(.04,.04+px*3.2,r))*lod;col*=1.-.6*g;gBump-=g*.02;
   float r2=lin(p.x-s.x*.5,.05,px)*step(.5,s.x)*lod;col*=1.-.35*r2;
  }else if(ty>2.5&&ty<3.5){
   float k=fract((p.x+p.y)*1.35);float aa=px*1.9+.01;float w=smoothstep(.5-aa,.5,k)-smoothstep(1.-aa,1.,k);
   col=mix(vec3(.025),vec3(.95,.50,.03),w);col*=mix(1.,.55,smoothstep(.45,.75,nf*.5+nm*.5));
  }else if(ty>3.5&&ty<4.5){
   float k=fract(p.y*5.);float sl=smoothstep(.30,.42,k)-smoothstep(.88,1.,k);float in_=step(.07,p.x)*step(p.x,s.x-.07);sl=mix(1.,sl,in_*lod);
   col*=mix(.10,1.,sl);gBump+=sl*.05;gEm=(1.-sl)*in_*uHot*1.5;gEmC=mix(vec3(1.,.28,.05),uGlow,.25);
  }else if(ty>5.5){float k=fract(p.y*2.1);float g=(1.-smoothstep(.06,.06+px*2.1,abs(k-.5)))*lod;col*=1.-.45*g;gBump-=g*.02;col*=mix(1.,.5,smoothstep(.0,.9,p.y/max(s.y,.01))*0.6);}
 }
 gBump*=clamp(1.3-px/.006,0.,1.);
 // 战损：烟熏、掉漆、滚烫的裂口
 if(uDmg>0.001&&(ty<4.5||ty>5.5)){
  float q=n3(vO*1.35+7.)*.62+n3(vO*3.7)*.38;float so=smoothstep(1.02-uDmg*.62,1.10-uDmg*.45,q+.22);
  col=mix(col,col*.13+vec3(.012,.011,.010),so*.93);gRough=mix(gRough,.86,so);gMetal=mix(gMetal,.35,so);
  float cr=1.-smoothstep(.0,.022,abs(n3(vO*2.3+3.)-.5));float hot=cr*smoothstep(.55,1.,uDmg)*so*smoothstep(.35,.6,n3(vO*.8+11.));gEm+=hot*1.3*(0.5+0.5*nm);gEmC=mix(gEmC,vec3(1.,.26,.04),step(.01,hot));
 }
}
` + sh.fragmentShader
      .replace('#include <clipping_planes_fragment>', `if(uHide>.01){ivec2 q=ivec2(gl_FragCoord.xy)&3;int b=((q.x^q.y)&1)*8+(q.y&1)*4+(((q.x^q.y)>>1)&1)*2+((q.y>>1)&1);if(uHide*.74>(float(b)+.5)/16.)discard;}
#include <clipping_planes_fragment>`)
      .replace('#include <color_fragment>', '#include <color_fragment>\ndetail(diffuseColor.rgb);')
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=clamp(gRough,.08,1.);')
      .replace('#include <metalnessmap_fragment>', 'float metalnessFactor=clamp(gMetal,0.,1.);')
      .replace('#include <normal_fragment_maps>', `
 {vec3 dpx=dFdx(-vViewPosition),dpy=dFdy(-vViewPosition);float hx=dFdx(gBump),hy=dFdy(gBump);vec3 r1=cross(dpy,normal),r2=cross(normal,dpx);float dt=dot(dpx,r1);
  vec3 gr=sign(dt)*(hx*r1+hy*r2);normal=normalize(abs(dt)*normal-gr*1.0);}`)
      .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance+=gEmC*gEm*uGlowK*4.0;totalEmissiveRadiance+=vec3(1.,.85,.7)*uFlash*.35*(.3+.7*pow(1.-abs(dot(normalize(vViewPosition),normal)),2.));totalEmissiveRadiance+=uGlow*uHide*1.6*pow(1.-abs(dot(normalize(vViewPosition),normal)),1.5);');
  };
  mat.customProgramCacheKey = () => 'detail1';
  if (opt.cut) { // 掩体挡在镜头和机甲中间时，挡住的那一块变成半透明的网点
    const f = mat.onBeforeCompile; mat.customProgramCacheKey = () => 'cut'; mat.onBeforeCompile = sh => { f(sh); sh.vertexShader = 'varying vec3 vCw;\n' + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvCw=(modelMatrix*vec4(position,1.)).xyz;'); sh.fragmentShader = 'varying vec3 vCw;uniform vec4 uCut[2];uniform vec3 uCutC;\n' + sh.fragmentShader.replace('#include <clipping_planes_fragment>', `{float k=0.;for(int i=0;i<2;i++){vec3 d=uCut[i].xyz-uCutC;float L=dot(d,d);float u=dot(vCw-uCutC,d)/L;vec3 e=uCutC+d*u-vCw;float r=length(e*vec3(1.,.72,1.))/max(u,.05);k=max(k,uCut[i].w*smoothstep(5.6,3.6,r)*step(0.,u)*smoothstep(1.-1.2/sqrt(L),1.-3.2/sqrt(L),u));}
ivec2 q=ivec2(gl_FragCoord.xy)&3;int b=((q.x^q.y)&1)*8+(q.y&1)*4+(((q.x^q.y)>>1)&1)*2+((q.y>>1)&1);if(k*.80>(float(b)+.5)/16.)discard;}
#include <clipping_planes_fragment>`); }; }
  return mat;
}
