// 把一局回放变成任意时刻、任意机位的一帧画面。网页和离线出片用的是同一个 Stage。
import * as THREE from 'three';
import { Arena, SUN, makeSky } from './arena.js';
import { buildMech, TEAMS } from './mech.js';
import { bakeMech, boneAt, track } from './anim.js';
import { Post } from './post.js';
import { FX } from './fx.js';
import { FL, clamp, smooth } from './core.js';
const V = () => new THREE.Vector3();
export class Stage {
  constructor(renderer, rep, o = {}) {
    this.r = renderer; this.rep = rep; this.o = o; const r = renderer, q = o.shadow || 2048;
    if (!r) { this.scene = new THREE.Scene(); this.lights = []; this.build(rep, o); return; } // 不画画面，只算动作和事件（合成声音用），不需要显卡
    r.autoClear = false; r.toneMapping = THREE.NoToneMapping; r.outputColorSpace = THREE.LinearSRGBColorSpace; r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap; r.shadowMap.autoUpdate = false;
    const s = this.scene = new THREE.Scene();
    // 环境光：把天空烘成环境贴图
    const env = new THREE.Scene(), sky = makeSky(); sky.material = sky.material.clone(); sky.material.uniforms.uSun.value = SUN; sky.scale.setScalar(50); sky.material.vertexShader = 'varying vec3 vD;void main(){vD=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}'; env.add(sky);
    const pm = new THREE.PMREMGenerator(r); s.environment = pm.fromScene(env, 0.015, 0.1, 100).texture; s.environmentIntensity = 1.35; pm.dispose();
    const sun = this.sun = new THREE.DirectionalLight(0xffbd86, 7.4); sun.castShadow = true; sun.shadow.mapSize.set(q, q); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.05; sun.shadow.radius = 2.2; s.add(sun, sun.target);
    const key = this.key = new THREE.DirectionalLight(0xf2ecdc, 3.7); key.position.set(60, 58, 45); s.add(key); // 看台灯光补光
    this.lights = Array.from({ length: o.lights ?? 4 }, () => { const l = new THREE.PointLight(0xffffff, 0, 40, 1.6); l.position.set(0, -50, 0); s.add(l); return l; });
    this.build(rep, o); this.resize(o.w, o.h);
  }
  build(rep, o) {
    const s = this.scene; this.arena = new Arena(rep, o); s.add(this.arena.group);
    this.mechs = rep.d.mechs.map((m, i) => { const M = buildMech(m.build, i, { scale: m.scale }); M.B = bakeMech(rep, i, M); s.add(M.group); return M; });
    this.fx = new FX(rep, this.mechs, this.arena, o); s.add(this.fx.solid); this.cam = new THREE.PerspectiveCamera(40, 16 / 9, 0.25, 700); this.cam2 = new THREE.PerspectiveCamera(); this.prevVP = new THREE.Matrix4(); this.st = [{}, {}];
  }
  // 分屏时换用另一套画布尺寸
  usePost(p, w, h) { this.post = p; this.w = w; this.h = h; this.fx.setDepth(p.main.depthTexture); this.arena.floorU.uRef.value = p.refl.texture; this.arena.floorU.uRes.value.set(w, h); }
  resize(w, h) { this.w = w; this.h = h; if (this.post) this.post.dispose(); this.post = new Post(this.r, w, h, this.o); this.cam.aspect = w / h; this.fx.setDepth(this.post.main.depthTexture); this.arena.floorU.uRef.value = this.post.refl.texture; this.arena.floorU.uRes.value.set(w, h); }
  setCam(c, C) { c.aspect = this.w / this.h; c.fov = c.aspect < 1.77 && !C.keepFov ? 2 * Math.atan(Math.tan(C.fov * Math.PI / 360) * 1.778 / c.aspect) * 180 / Math.PI : C.fov; /* 画面偏方时按宽度取景，两边不丢人 */ c.near = C.near || 0.25; c.far = 700; c.position.copy(C.p); c.up.set(0, 1, 0); c.lookAt(C.q); if (C.roll) c.rotateZ(C.roll); c.updateProjectionMatrix(); c.updateMatrixWorld(true); }
  pose(t, asm) {
    this.mechs.forEach((M, i) => {
      const s = this.rep.state(i, t, this.st[i]), B = M.B, blown = t >= B.tBlow; for (const n in M.bones) { const m = M.bones[n].mesh; boneAt(B, n, t, m.position, m.quaternion); m.visible = true; }
      const hp0 = this.rep.d.mechs[i].hp0; this.rep.order.forEach((p, j) => { const u = M.mats[p].userData.U, h = s.hp[j] / hp0[p]; let d = clamp(1 - h, 0, 1); if (p !== 'core') d = Math.max(d * 0.9, clamp(1 - s.hp[0] / hp0.core, 0, 1) * 0.55); if (blown) d = 1; if (p !== 'core' && t >= (B.br[p] ?? 1e9)) d = 0.72; u.uDmg.value = d * 0.96; u.uGlowK.value = track(B, 'glow', t) * (t >= (B.br[p] ?? 1e9) ? 0.12 : 1) * (p === 'back' && M.build.back === 'rail' ? 0.6 + 3.2 * Math.pow(track(B, 'chg', t), 2) : 1); u.uHot.value = clamp(s.heat / this.rep.d.mechs[i].heatcap, 0, 1) ** 2 + (s.fl & FL.over ? 1 : 0); u.uFlash.value = 0; });
      { let h = 0; if (M.build.back === 'cloak') { const o = {}; for (const k of [-2, -1, 0, 1, 2]) h += this.rep.state(i, clamp(t + k * 0.05, 0, this.rep.T), o).fl & FL.hidden ? 0.2 : 0; } for (const p in M.mats) M.mats[p].userData.U.uHide.value = h; } const f = this.fx.hitFlash(i, t); for (const p in f) if (M.mats[p]) M.mats[p].userData.U.uFlash.value = f[p];
    });
    if (asm) { // 片头拼装：零件从外面飞进来，扣上时亮一下。u：没到 0 不显示，1 是刚好扣上
      const M = this.mechs[asm.i], B = M.bones, tq = B.torso.mesh.quaternion.clone(), D = { legs: V(0, 7, 0), core: V(0, 9, 0), right: V(-8, 1.5, 1), left: V(8, 1.5, 1), back: V(0, 3, -9) };
      for (const n in B) { const m = B[n].mesh, g = /^(hips|[tsmfp]\d)$/.test(n) ? 'legs' : /^r[UFHXY]$/.test(n) ? 'right' : /^l[UFHX]$/.test(n) ? 'left' : /^(back|bk2)$/.test(n) ? 'back' : 'core', u = asm.u[g] ?? 1; if (u <= 0) { m.visible = false; continue; } const k = u >= 1 ? 0 : Math.pow(1 - u, 2.2); if (k > 0) m.position.addScaledVector(D[g].clone().applyQuaternion(tq), k); }
      for (const [g, ps] of [['legs', ['legs']], ['core', ['core', 'head']], ['right', ['right']], ['left', ['left']], ['back', ['back']]]) { const u = asm.u[g] ?? 1, f = u < 1 ? 0 : Math.exp(-(u - 1) * 2.6); if (u < 60 && f > 0.02) for (const p of ps) if (M.mats[p]) { M.mats[p].userData.U.uFlash.value = f * 0.9; M.mats[p].userData.U.uGlowK.value *= 1 + 2 * f; } }
    }
  }
  // C: {p,q,fov,roll,dof,near,hide} ；Cp：快门打开时的机位（算运动模糊）；dtS：快门对应的比赛时间
  render(t, C, Cp = C, o = {}) {
    const { r, rep, post, arena } = this; t = clamp(t, 0, rep.T - 1e-4); this.pose(t, C.asm); const [a, b] = this.st;
    if (C.hide !== undefined && C.hide >= 0) { const M = this.mechs[C.hide]; for (const n of C.hideBones || ['head', 'torso', 'back', 'wL', 'wR', 'hips', 'rU', 'lU', 'bk2']) if (M.bones[n]) M.bones[n].mesh.visible = false; }
    this.setCam(this.cam2, Cp); this.prevVP.multiplyMatrices(this.cam2.projectionMatrix, this.cam2.matrixWorldInverse); this.setCam(this.cam, C); const cam = this.cam;
    // 影子跟着两台机甲的中点走
    const fx = clamp((a.x + b.x) / 2, -34, 34), fz = clamp((a.z + b.z) / 2, -34, 34), half = clamp(Math.hypot(a.x - b.x, a.z - b.z) / 2 + 15, 22, 44), sh = this.sun.shadow.camera, st = half * 2 / this.sun.shadow.mapSize.x;
    this.sun.target.position.set(Math.round(fx / st) * st, 3, Math.round(fz / st) * st); this.sun.position.copy(this.sun.target.position).addScaledVector(SUN, 120); sh.left = sh.bottom = -half; sh.right = sh.top = half; sh.near = 20; sh.far = 230; sh.updateProjectionMatrix(); r.shadowMap.needsUpdate = true;
    const fpv = C.fp !== undefined; this.fx.u.uFP.value = fpv ? 1 : 0; this.fx.update(t, cam, this.lights); if (fpv) for (const l of this.lights) l.intensity *= 0.35; arena.update(t, this.fx.hype(t)); arena.sky.position.copy(cam.position);
    { const cu = arena.coverMat.userData.U; cu.uCutC.value.copy(cam.position); [a, b].forEach((s, i) => cu.uCut.value[i].set(s.x, s.y + 4.8 * this.mechs[i].scale, s.z, (t >= this.mechs[i].B.tBlow || (fpv && C.fp === i)) ? 0 : 1)); }
    // 反射
    const U = arena.floorU; if (this.o.reflect !== false) {
      const m = this.mir || (this.mir = new THREE.PerspectiveCamera()); const p = cam.position, tgt = V().set(0, 0, -1).applyQuaternion(cam.quaternion), up = V().set(0, 1, 0).applyQuaternion(cam.quaternion); m.position.set(p.x, -p.y, p.z); m.up.set(up.x, -up.y, up.z); m.lookAt(p.x + tgt.x, -p.y - tgt.y, p.z + tgt.z); m.projectionMatrix.copy(cam.projectionMatrix); m.projectionMatrixInverse.copy(cam.projectionMatrixInverse); m.updateMatrixWorld(true); // 得到的画面左右相反，地面着色器里按 1-x 取
      const hd = [arena.floor, arena.lampMesh, this.fx.solid, arena.venue.outside, arena.venue.crowd[1], arena.venue.glass, arena.venue.beams].filter(Boolean); for (const q of hd) q.visible = false; r.setRenderTarget(post.refl); r.setClearColor(0, 1); r.clear(); r.render(this.scene, m); this.fx.render(r, m, true); for (const q of hd) q.visible = true; U.uRefOn.value = 1;
    } else U.uRefOn.value = 0;
    r.setRenderTarget(post.main); r.setClearColor(0, 1); r.clear(); r.render(this.scene, cam);
    const u = post.u; post.setCam(cam, this.prevVP, SUN); u.uTime.value = o.wall ?? t; u.uMbAmt.value = o.mb ?? 1; const ds = o.shutter || 0;
    [a, b].forEach((s, i) => { const h = 5 * this.mechs[i].scale; u.uMob.value[i].set(s.x, s.y + h, s.z, t >= this.mechs[i].B.tBlow ? 0.001 : 8.2); u.uMobV.value[i].set(s.vx * ds, s.vy * ds, s.vz * ds); });
    u.uDof.value.set(C.focus ?? cam.position.distanceTo(C.q), C.dof || 0, C.dofR ?? 3); u.uFade.value = o.fade || 0; u.uSat.value = o.sat ?? 1; const sf = clamp((V().subVectors(C.q, C.p).normalize().dot(SUN) - 0.76) / 0.2, 0, 1); C.sf = sf * sf * (3 - 2 * sf); u.uExp.value = (o.exp ?? 1.2) * (1 - 0.34 * C.sf); /* 对着太阳拍时收一点曝光，撞击才不会白成一片 */ u.uVig.value = o.vig ?? 1; if (o.tint) u.uTint.value.set(...o.tint); else u.uTint.value.set(0, 0, 0, 0);
    const sk = this.fx.shocks(t, cam); u.uShock.value.forEach((v, i) => sk[i] ? v.set(...sk[i]) : v.set(0, 0, 0, 0)); u.uCA.value = Math.min(1, this.fx.shake(t, cam.position) * 0.8 + (o.ca || 0));
    u.uRad.value = C.rad || 0; post.resolve(); r.setRenderTarget(post.hdr); this.fx.render(r, cam, false); if (o.vp) r.setViewport(...o.vp); post.finish(o.target || null);
  }
}
export { TEAMS };
