// 程序化动作：把整局每 1/60 秒的骨架姿势一次算好存下来。之后任何时刻都是查表插值，
// 所以倒放、慢放、跳转、击杀镜头看到的都是同一场打斗。
import * as THREE from 'three';
import { FL, wrap, clamp, lerp, smooth, hash } from './core.js';
import { bakeRigid, sampleRigid } from './rigid.js';
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), Q = () => new THREE.Quaternion(), Y = V(0, 1, 0);
const eul = (x, y, z) => Q().setFromEuler(new THREE.Euler(x, y, z, 'YXZ'));
class Sp { constructor(k, d, x = 0) { this.k = k; this.d = d; this.x = x; this.v = 0; } step(to, h) { this.v += ((to - this.x) * this.k - this.v * this.d) * h; this.x += this.v * h; return this.x; } }
// 让 -Y 指向 dir，+Z 尽量朝 hint
function aimDown(dir, hint, q = Q()) { const y = dir.clone().normalize().negate(), z = hint.clone().addScaledVector(y, -hint.dot(y)); if (z.lengthSq() < 1e-6) z.set(y.y, -y.x, 0.01); z.normalize(); const x = V().crossVectors(y, z); return q.setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z)); }
function ik(A, B, l1, l2, pole) { // 返回中间关节位置
  const d = B.clone().sub(A); let L = d.length(); const mx = (l1 + l2) * 0.999; if (L > mx) { B.copy(A).addScaledVector(d, mx / L); d.copy(B).sub(A); L = mx; } const mn = Math.abs(l1 - l2) * 1.02 + 0.05; if (L < mn) L = mn;
  const a = (l1 * l1 - l2 * l2 + L * L) / (2 * L), h = Math.sqrt(Math.max(0, l1 * l1 - a * a)); d.normalize(); const p = pole.clone().addScaledVector(d, -pole.dot(d)).normalize(); return A.clone().addScaledVector(d, a).addScaledVector(p, h);
}
const ease = u => u * u * (3 - 2 * u), eo = u => 1 - Math.pow(1 - u, 3), ei = u => u * u * u;

// 近战姿势：P 手腕（躯干坐标），D 武器指向，E 刃朝向，tw 躯干扭转，cr 下蹲，ln 前倾
const K = (P, D, E, tw = 0, cr = 0, ln = 0) => ({ P: V(...P), D: V(...D).normalize(), E: V(...E).normalize(), tw, cr, ln });
const mixK = (a, b, u) => ({ P: a.P.clone().lerp(b.P, u), D: a.D.clone().lerp(b.D, u).normalize(), E: a.E.clone().lerp(b.E, u).normalize(), tw: lerp(a.tw, b.tw, u), cr: lerp(a.cr, b.cr, u), ln: lerp(a.ln, b.ln, u) });
const arc = (a, m, b, u) => u < 0.5 ? mixK(a, m, u * 2) : mixK(m, b, u * 2 - 1);
const BLADE = {
  idle: K([-2.25, -0.35, 0.9], [-0.35, -0.72, 0.62], [0.2, 0.5, 0.8]), run: K([-2.35, 0.0, -0.7], [-0.45, -0.30, -0.85], [-0.2, -0.9, 0.3]), droop: K([-1.9, -0.9, 1.0], [-0.2, -0.95, 0.3], [0, 0.2, 1]),
  cut: [
    { a: K([-3.0, 2.3, -0.9], [-0.75, 0.45, -0.5], [0.5, 0, 0.8], -0.95, 0.5, 0.05), m: K([-1.1, 1.7, 3.1], [-0.15, 0.05, 1], [1, 0, 0.1], 0.0, 0.7, 0.35), b: K([1.7, 0.9, 1.7], [0.9, -0.25, 0.25], [0.3, -0.2, -0.9], 0.85, 0.6, 0.3) },
    { a: K([1.7, 0.2, 1.2], [0.75, -0.65, 0.0], [-0.6, 0.2, 0.6], 0.95, 0.9, 0.35), m: K([-0.6, 1.5, 3.2], [0.1, 0.1, 1], [-0.8, 0.6, 0], 0.1, 0.4, 0.15), b: K([-2.6, 3.0, 0.8], [-0.62, 0.75, 0.0], [-0.5, 0.3, -0.7], -0.75, 0.1, -0.1) },
    { a: K([-1.3, 4.0, -0.7], [0.05, 0.62, -0.78], [0, 0.7, 0.6], -0.35, -0.4, -0.25), m: K([-0.9, 3.0, 2.7], [0, 0.35, 0.95], [0, -0.95, 0.35], 0.0, 0.3, 0.25), b: K([-0.3, -0.3, 2.5], [0.1, -0.72, 0.68], [0, -0.68, -0.7], 0.3, 1.25, 0.6) },
  ],
};
const RAM = {
  idle: K([-2.75, -0.35, 1.25], [0.05, -0.45, 0.88], [0, 0.8, 0.5]), run: K([-2.9, -0.3, 0.5], [-0.05, -0.75, 0.6], [0, 0.6, 0.7]), droop: K([-2.2, -1.1, 1.0], [0, -0.95, 0.3], [0, 0.2, 1]),
  cut: [{ a: K([-3.2, 1.3, -1.1], [0.10, 0.12, 0.98], [0, 1, 0], -0.95, 0.95, 0.12), m: K([-2.0, 1.3, 2.4], [0.12, 0.02, 1], [0, 1, 0], 0.15, 0.7, 0.35), b: K([-0.7, 1.15, 3.3], [0.12, -0.03, 1], [0, 1, 0], 0.85, 0.75, 0.42) }],
};
const LANCE = {
  idle: K([-2.35, -0.1, 0.7], [0.08, 0.10, 0.99], [0, 1, 0]), run: K([-2.5, 0.05, 0.0], [0.06, 0.16, 0.98], [0, 1, 0]), droop: K([-2.0, -0.9, 0.9], [0.1, -0.75, 0.6], [0, 0.6, 0.7]),
  cut: [
    { a: K([-2.5, 1.0, -1.5], [0.12, -0.02, 1], [0, 1, 0], -0.85, 0.8, 0.05), m: K([-1.4, 1.2, 1.8], [0.05, -0.02, 1], [0, 1, 0], 0.1, 0.8, 0.35), b: K([-0.5, 1.25, 3.2], [0.02, -0.03, 1], [0, 1, 0], 0.85, 0.85, 0.5) },
    { a: K([-2.2, 2.6, -1.0], [0.05, -0.16, 0.98], [0, 1, 0.1], -0.7, -0.1, -0.12), m: K([-1.2, 2.1, 1.9], [0.05, -0.15, 0.98], [0, 1, 0.1], 0.1, 0.4, 0.3), b: K([-0.4, 1.1, 3.3], [0.05, -0.2, 0.98], [0, 1, 0.1], 0.95, 1.1, 0.6) },
  ],
};
const SHIELD = {
  idle: K([-2.55, -0.2, 1.0], [0, -1, 0.06], [-0.72, 0, 0.7]), run: K([-2.6, 0.0, 0.4], [0, -0.98, 0.2], [-0.9, 0, 0.45]), droop: K([-2.3, -0.9, 0.7], [0.1, -0.95, 0.2], [-0.8, 0, 0.5]),
  guard: K([-0.85, 0.35, 2.35], [0.05, -1, 0.02], [0.05, 0, 1], 0.42, 0.55, 0.18), bash: K([-0.45, 0.55, 3.35], [0.02, -0.98, 0.16], [0.0, 0.1, 1], 0.75, 0.75, 0.55), cut: [],
};
const FLAIL = {
  idle: K([-2.5, 0.3, 1.2], [-0.1, -0.55, 0.8], [0, 0.8, 0.5]), run: K([-2.6, 0.6, 0.2], [-0.2, -0.75, 0.5], [0, 0.6, 0.7]), droop: K([-2.0, -0.9, 0.9], [0, -0.95, 0.3], [0, 0.2, 1]),
  cut: [
    { a: K([-1.7, 3.9, -0.3], [-0.35, 0.85, -0.2], [0, 0.4, 0.9], -0.85, 0.35, -0.12), m: K([-0.8, 2.5, 2.9], [0, 0.0, 1], [0, 1, 0], 0.1, 0.8, 0.3), b: K([0.9, 1.1, 2.6], [0.75, -0.2, 0.6], [0, 1, 0], 0.95, 0.8, 0.3) },
    { a: K([0.6, 3.6, 0.6], [0.4, 0.85, -0.1], [0, 0.4, 0.9], 0.8, 0.2, -0.1), m: K([-0.9, 2.3, 2.9], [0, 0.0, 1], [0, 1, 0], 0, 0.8, 0.3), b: K([-2.7, 1.3, 1.7], [-0.8, -0.2, 0.5], [0, 1, 0], -0.9, 0.9, 0.35) },
  ],
};
const SAW = {
  idle: K([-2.3, 0.1, 1.1], [0.05, -0.35, 0.93], [0, 0.9, 0.35]), run: K([-2.6, 0.2, 0.3], [-0.05, -0.55, 0.8], [0, 0.8, 0.5]), droop: K([-2.0, -0.9, 0.9], [0.1, -0.85, 0.5], [0, 0.5, 0.8]), cut: [],
  on: K([-1.7, 0.9, 2.0], [0.14, 0.08, 0.98], [0, 1, 0], 0.25, 0.45, 0.22), bite: K([-0.9, 1.0, 2.75], [0.16, 0.05, 0.98], [0, 1, 0], 0.5, 0.75, 0.45),
};
const CLAW = {
  idle: K([-2.5, -0.1, 1.2], [0.05, -0.30, 0.95], [0, 0.9, 0.3]), run: K([-2.8, 0.0, 0.2], [-0.1, -0.6, 0.75], [0, 0.7, 0.6]), droop: K([-2.1, -1.0, 0.9], [0, -0.95, 0.3], [0, 0.2, 1]),
  hold: K([-0.75, 2.1, 2.75], [0.12, 0.30, 0.95], [0, 0.95, -0.3], 0.35, 0.35, -0.12), fling: K([-0.5, 1.7, 3.35], [0.1, 0.02, 1], [0, 1, 0], 0.9, 0.8, 0.45),
  cut: [{ a: K([-3.3, 1.7, -0.7], [-0.35, 0.15, 0.92], [0, 1, 0], -0.95, 0.75, 0.05), m: K([-1.6, 1.4, 2.4], [0.0, 0.02, 1], [0, 1, 0], 0.1, 0.7, 0.35), b: K([-0.6, 1.3, 3.3], [0.12, 0.0, 1], [0, 1, 0], 0.7, 0.8, 0.42) }],
};
const POSES = { blade: BLADE, ram: RAM, lance: LANCE, shield: SHIELD, flail: FLAIL, saw: SAW, claw: CLAW };
export const DT = 1 / 60;
export const KO_BLOW = 0.95; // 核心击穿到大爆炸的间隔

export function bakeMech(rep, i, M, tail = 0) {
  const T = rep.T, N = Math.floor(T / DT) + 1, L = M.leg, S = M.cs, sc = M.scale, names = Object.keys(M.bones), tr = {}; for (const n of names) tr[n] = new Float32Array(N * 7);
  const X = { thr: new Float32Array(N), spin: new Float32Array(N), pist: new Float32Array(N), chg: new Float32Array(N), glow: new Float32Array(N), slide: new Float32Array(N) };
  const ev = rep.events, steps = [], nl = L.legs.length, blade = M.build.right === 'blade', ram = M.build.right === 'ram', PO = POSES[M.build.right], heavy = L.kind !== 'raptor', wheel = L.kind === 'wheel', hov = L.kind === 'hover', tank = L.kind === 'tank', RW = M.build.right, BW = M.build.back, mine = k => ev.filter(e => e.k === k && e.m === i), grabs = mine('grab'), throws = mine('throw'), blinks = mine('blink'), leaps = mine('leap'), kicks = ev.filter(e => e.m === i && ['mine', 'emp', 'cloak', 'leap'].includes(e.k)), lobs = rep.shots.filter(s => s.o === i && (s.w === 'mortar' || s.w === 'disc')), LW = M.build.left, bashes = ev.filter(e => (e.k === 'bash' || e.k === 'parry') && e.m === i), hookShots = rep.shots.filter(s => s.w === 'hook' && s.o === i);
  const longW = M.build.right !== 'ram', rHalf = { blade: [0.4, 3.4, 0.5], ram: [0.5, 2.3, 0.6], lance: [0.4, 4.6, 0.4], shield: [1.1, 2.9, 0.5] }[M.build.right] || [0.6, 2.7, 0.7], rOff = { blade: [0, -3.6, 0.3], ram: [0, -2.4, 0.2], lance: [0, -4.4, 0], shield: [0, -3.0, 0.8] }[M.build.right] || [0, -2.6, 0.2], bHalf = { rail: [0.6, 0.6, 3.2] }[M.build.back] || [1.5, 0.45, 0.7], bOff = { rail: [0, 0.18, 1.2] }[M.build.back] || [0, 0.4, 0]; let roll = 0, ringA = 0, ringV = 0, sawA = 0, sawV = 0, jaw = 0.15, spade = 0, lbi = 0, wx = rep.state(i, 0).x, wz = rep.state(i, 0).z; const bal = { p: null, v: V(), q: Q() }, br0 = new Sp(120, 16);
  const myKo = rep.koOf(i), tKo = myKo ? myKo.t : Infinity, tBlow = tKo + KO_BLOW;
  const br = { right: rep.brokeAt(i, 'right'), left: rep.brokeAt(i, 'left'), back: rep.brokeAt(i, 'back'), head: rep.brokeAt(i, 'head'), legs: rep.brokeAt(i, 'legs') };
  const mels = ev.filter(e => e.k === 'melee' && e.m === i), rails = ev.filter(e => e.k === 'charge' && e.m === i), railF = ev.filter(e => e.k === 'rail' && e.m === i), hits = ev.filter(e => e.k === 'hit' && e.m === i);
  const interrupts = ev.filter(e => (e.k === 'stagger' && e.m === i) || e.k === 'clash' || (e.k === 'dash' && e.m === i) || (e.k === 'parry' && e.m === 1 - i) || (e.k === 'hooked' && e.m === i && e.ok) || (e.k === 'bash' && e.m === 1 - i) || (e.k === 'break' && e.m === i && e.p === 'right'));
  const lands = ev.filter(e => e.k === 'land' && e.m === i), slashes = ev.filter(e => e.k === 'slash' && e.m === 1 - i);
  const shots = rep.shots.filter(s => s.o === i && !s.path && s.w !== 'drones'), salvos = ev.filter(e => e.k === 'salvo' && e.m === i), booms = ev.filter(e => e.k === 'boom');
  let hi = 0, si = 0, li = 0, bi = 0, sli = 0;
  const s0 = rep.state(i, 0), e = {}, s = {}, f2 = {};
  const drop = new Sp(170, 20), px = new Sp(110, 15), rz = new Sp(110, 15), tp = new Sp(150, 15), ty = new Sp(150, 15), trl = new Sp(150, 15), rec = new Sp(320, 26), wing = new Sp(140, 17), wingS = new Sp(120, 16), rail = new Sp(90, 16, 1), railR = new Sp(60, 15), pod = new Sp(120, 16), hx = new Sp(180, 20), hy = new Sp(180, 20), sway = new Sp(90, 16), bob = new Sp(200, 20);
  let ax = 0, az = 0, pvx = s0.vx, pvz = s0.vz, pose = PO.idle, spin = 0, spv = 0, air = 0, run = 0, aimW = 1;
  const Ry = a => (x, z) => [x * Math.cos(a) + z * Math.sin(a), -x * Math.sin(a) + z * Math.cos(a)];
  const homeAt = (st, k, lead) => { const [sx, sz] = L.legs[k], r = Ry(st.yaw)(sx * L.stance * sc, (sz || 0) * (L.stanceZ || 0) * sc + (sz ? 0 : (k ? 0.35 : -0.35))); return V(st.x + r[0] + st.vx * lead, 0, st.z + r[1] + st.vz * lead); };
  const feet = L.legs.map((_, k) => { const h = homeAt(s0, k, 0); return { p: h.clone(), pl: h.clone(), sw: null, pitch: 0, last: -9 }; });
  let slideW = 0;
  const debris = [], fr0 = q => (q % 2 ? 1 : -1) * (q > 1 ? 1 : 0.6);
  const cur = {}; // 当前帧世界位姿
  const setB = (n, p, q) => { cur[n] = { p: p.clone(), q: q.clone() }; };
  for (let k = 0; k < N; k++) {
    const t = k * DT, dead = t >= tKo; rep.state(i, t, s); rep.state(1 - i, t, e);
    const held = s.fl & FL.held, stag = (s.fl & FL.stag) || dead || held, dash = s.fl & FL.dash, leapN = s.fl & FL.leap, boost = (s.fl & FL.boost) || leapN, gnd = s.y < 0.06 || hov, spd = Math.hypot(s.vx, s.vz);
    if (Math.hypot(s.x - wx, s.z - wz) > 5) for (const f of feet) { const dx = s.x - wx, dz = s.z - wz; for (const q of [f.p, f.pl]) { q.x += dx; q.z += dz; } f.sw = null; if (f.bx !== undefined) { f.bx += dx; f.bz += dz; } if (bal.p) { bal.p.x += dx / feet.length; bal.p.z += dz / feet.length; } } wx = s.x; wz = s.z;
    ax = lerp(ax, clamp((s.vx - pvx) / DT, -160, 160), 0.18); az = lerp(az, clamp((s.vz - pvz) / DT, -160, 160), 0.18); pvx = s.vx; pvz = s.vz;
    const cy = Math.cos(s.yaw), sy = Math.sin(s.yaw), af = ax * sy + az * cy, al = ax * cy - az * sy, vf = s.vx * sy + s.vz * cy, vl = s.vx * cy - s.vz * sy; // 前/左
    air = lerp(air, gnd ? 0 : 1, 0.16); run = lerp(run, clamp(spd / 14, 0, 1), 0.1);
    // 受击、后坐
    while (hi < hits.length && hits[hi].t <= t) { const h = hits[hi++], o = rep.state(1 - i, h.t, f2), dx = s.x - o.x, dz = s.z - o.z, n = Math.hypot(dx, dz) + 1e-6, kx = dx / n, kz = dz / n, m = Math.min(1.6, h.d / 70) * (heavy ? 0.65 : 1), ct = Math.cos(s.tyaw), st = Math.sin(s.tyaw), f = kx * st + kz * ct, l = kx * ct - kz * st; tp.v += f * m * 5.5; trl.v -= l * m * 5; ty.v += (hash(h.t * 9) - 0.5) * m * 7; if (h.d > 60) { drop.v += m * 4; hx.v += 6 * m; } }
    while (si < shots.length && shots[si].t0 <= t) { si++; const g = LW === 'gatling'; rec.v += g ? 1.6 : LW === 'shotgun' ? 1.5 : 6; if (LW === 'shotgun') trl.v += 0.18; ty.v += g ? 0.12 * (si % 2 ? 1 : -0.6) : 0.5; if (g) tp.v -= 0.1; }
    while (lbi < lobs.length && lobs[lbi].t0 <= t) { rec.v += lobs[lbi].w === 'mortar' ? 13 : 4; if (lobs[lbi].w === 'mortar') { tp.v -= 1.6; drop.v += 3; } lbi++; } if (s.fl & (FL.flame | FL.beam)) { rec.v += (hash(k) - 0.35) * 1.4; }
    while (li < lands.length && lands[li].t <= t) { const v = lands[li++].v; drop.v += Math.min(22, v * 0.75) * (heavy ? 1.1 : 1); tp.v += v * 0.12; steps.push({ t, x: s.x, z: s.z, k: 1.6 + v / 12, land: true, m: i }); }
    while (bi < booms.length && booms[bi].t <= t) { const b = booms[bi++], d = Math.hypot(b.x - s.x, b.z - s.z); if (d < 9) { tp.v += (hash(b.t * 7) - 0.4) * 2.4; trl.v += (hash(b.t * 3) - 0.5) * 3; } }
    // 正在做的近战动作
    let mel = null; for (const m of mels) if (m.t <= t && t < m.t + m.wu + m.ac + m.rc + 0.25) mel = m;
    if (mel) { const cut = interrupts.find(x => x.t > mel.t + 0.01 && x.t <= t); if (cut) mel = null; }
    let tgt, sharp = 0.16, pist = 0, extraTw = 0, crouch = 0, lean = 0;
    const gr = grabs.length && (s.fl & FL.grab) ? grabs.filter(g => g.t <= t + 0.02).pop() : null, th = throws.find(g => t >= g.t && t < g.t + 0.45); let jawT = 0.12;
    if (stag) tgt = PO.droop;
    else if ((gr || th) && t < br.right) { if (gr) { const u = (t - gr.t) / gr.d; tgt = mixK(PO.hold, PO.fling, ei(clamp((u - 0.75) / 0.25, 0, 1))); jawT = 0.42; } else { tgt = PO.fling; jawT = 1.0; } sharp = 0.35; }
    else if (RW === 'saw' && (s.fl & FL.saw) && t < br.right) { const bt = e.fl & FL.bitten; tgt = bt ? PO.bite : PO.on; sharp = 0.22; if (bt) { trl.v += (hash(k * 1.3) - 0.5) * 0.9; tp.v += (hash(k * 2.1) - 0.5) * 0.9; } }
    else if (PO.guard) { let bs = null; for (const b of bashes) if (b.t - 0.10 <= t && t < b.t + 0.35) bs = b; if (bs && t < br.right) { const u = t - bs.t; tgt = u < 0 ? mixK(PO.guard, PO.bash, ei((u + 0.10) / 0.10)) : mixK(PO.bash, PO.guard, ease(clamp((u - 0.08) / 0.27, 0, 1))); sharp = 0.6; } else if (s.fl & FL.guard) { tgt = PO.guard; sharp = 0.28; } else tgt = mixK(PO.idle, PO.run, clamp(run * 0.9 + (dash ? 0.6 : 0) + air * 0.3, 0, 1)); }
    else if (mel && t < br.right) {
      const c = PO.cut[mel.n], u = t - mel.t; sharp = 1;
      if (u < mel.wu) { const w = u / mel.wu; jawT = 0.95 * ease(clamp(w * 1.4, 0, 1)); tgt = mixK(pose, c.a, clamp(ease(clamp(w * 1.5, 0, 1)) * 0.45 + 0.05, 0, 1)); sharp = 1; if (w > 0.93) tgt = arc(c.a, c.m, c.b, (w - 0.93) / 0.07 * 0.12); }
      else if (u < mel.wu + mel.ac) { const w = (u - mel.wu) / mel.ac; jawT = 0.95 * (1 - ei(clamp(w, 0, 1))); tgt = arc(c.a, c.m, c.b, 0.12 + 0.88 * eo(w)); pist = !ram ? 0 : eo(clamp(w * 1.6, 0, 1)); }
      else { const w = (u - mel.wu - mel.ac) / (mel.rc + 0.25); tgt = mixK(c.b, PO.idle, ease(clamp((w - 0.35) / 0.65, 0, 1))); pist = !ram ? 0 : 1 - ease(clamp((w - 0.45) / 0.4, 0, 1)); sharp = 0.5; }
    } else tgt = mixK(PO.idle, PO.run, clamp(run * 0.9 + (dash ? 0.6 : 0) + air * 0.3, 0, 1));
    jaw = lerp(jaw, jawT, 0.3); pose = sharp >= 1 ? tgt : mixK(pose, tgt, sharp); X.pist[k] = pist;
    extraTw = pose.tw; crouch = pose.cr; lean = pose.ln;
    // 重心
    const koU = dead ? clamp((t - tKo) / KO_BLOW, 0, 1) : 0;
    const legsDead = t > br.legs ? 0.35 : 0;
    drop.step((stag ? (dead ? 0.9 : 1.35) : 0) + crouch * 0.75 + (dash && gnd ? 0.75 : 0) + run * 0.22 + (tank ? legsDead * 0.4 : legsDead) - air * 0.25 + (hov && s.y < 0.8 ? 1.9 * (1 - s.y / 0.8) : 0) + (s.fl & FL.siege ? 0.5 : 0) + (tank ? -0.4 * (stag ? 1 : 0) : 0), DT);
    const jit = dead ? (hash(k * 1.7) - 0.5) * 0.10 : stag ? (hash(k * 1.7) - 0.5) * 0.02 : 0;
    px.step(clamp(af * 0.0030 + vf * 0.0085, -0.42, 0.5) + (dash ? clamp(vf * 0.006, -0.28, 0.34) : 0) + air * 0.10 + lean * 0.35, DT); rz.step(clamp(al * 0.0030 + vl * 0.009, -0.42, 0.42) + (dash ? clamp(vl * 0.006, -0.3, 0.3) : 0), DT);
    tp.step((stag ? 0.42 : 0.05) + lean * 0.55 + clamp(-s.pitch, -0.5, 0.5) * 0.45, DT); ty.step(0, DT); trl.step(0, DT); rec.step(0, DT);
    // 腿：脚钉在地上走，冲刺时滑行，空中收腿
    const skid = (gnd && (dash || (spd > 21 && !wheel))) || (stag && spd > 6) || ((wheel || tank) && gnd && Math.hypot(ax, az) > 26 && spd > 8) ? 1 : 0, slide = skid || (wheel && gnd) || hov || tank ? 1 : 0; slideW = lerp(slideW, slide, 0.25); X.slide[k] = hov ? 0 : skid * clamp(spd / 30, 0, 1); if ((wheel || tank) && gnd) roll += vf * DT / (L.wr * sc);
    const flying = !gnd; let nsw = 0, stance = 0;
    for (const f of feet) if (f.sw) nsw++;
    feet.forEach((f, q) => {
      const [sx, sz] = L.legs[q], fr = sz ? sz : (q ? 1 : -1);
      if (flying || slide) {
        f.sw = null; let gx, gy, gz;
        if (flying) { const fall = clamp(-s.vy / 14, -1, 1), h = s.y; gx = sx * L.stance * 0.8 * sc; gz = (sz || 0) * (L.stanceZ || 0) * 0.8 * sc + (fr * 0.75 - 0.9 - vf * 0.03) * sc * (0.6 + 0.4 * (1 - Math.max(0, fall))); gy = s.y + (fall > 0 ? 0.05 : 0.35) * sc + (fr > 0 && fall < 0.3 ? 0.55 * sc : 0); gy = Math.min(gy, s.y + 1.0); f.pitch = lerp(f.pitch, 0.55 - 0.45 * Math.max(0, fall), 0.12); }
        else { const n = Math.max(spd, 1), dx = s.vx / n, dz = s.vz / n, lx = dx * cy - dz * sy, lz = dx * sy + dz * cy; if (wheel) { gx = sx * (L.stance + 0.25 * X.slide[k]) * sc; gz = (sx * 0.42 * clamp(vl / 12, -1, 1) + 0.15) * sc; } else { gx = sx * L.stance * 1.25 * sc + lx * fr * 0.5; gz = (sz || 0) * (L.stanceZ || 0) * 1.1 * sc + lz * fr * 1.15 * sc + 0.1; } gy = 0; f.pitch = lerp(f.pitch, fr > 0 ? -0.12 : 0.22, 0.2); }
        const r = Ry(s.yaw)(gx, gz), g = V(s.x + r[0], gy, s.z + r[1]); // 目标跟着身体走，所以先把脚随身体平移
        if (f.bx !== undefined) { f.p.x += s.x - f.bx; f.p.z += s.z - f.bz; f.p.y += s.y - f.by; }
        f.p.lerp(g, wheel ? 0.4 : 0.22); if (f.p.y < 0) f.p.y = 0; f.free = true;
      } else {
        if (f.free) { f.free = false; f.pl.copy(f.p).setY(0); f.sw = { t0: t, d: 0.12, a: f.p.clone(), b: homeAt(s, q, 0.05), h: 0 }; }
        if (f.sw) { const u = clamp((t - f.sw.t0) / f.sw.d, 0, 1), w = ease(u); f.p.lerpVectors(f.sw.a, f.sw.b, w); f.p.y = lerp(f.sw.a.y, 0, w) + f.sw.h * Math.sin(Math.PI * Math.pow(u, 0.85)); f.pitch = 0.75 * Math.sin(Math.PI * clamp(u * 1.5, 0, 1)) * (f.sw.h > 0 ? 1 : 0) - 0.28 * Math.sin(Math.PI * clamp((u - 0.55) / 0.45, 0, 1)) * (f.sw.h > 0 ? 1 : 0);
          if (u >= 1) { if (f.sw.h > 0.15) { steps.push({ t, x: f.sw.b.x, z: f.sw.b.z, k: (heavy ? 1 : 0.45) * (0.6 + 0.6 * clamp(spd / 12, 0, 1)), m: i }); bob.v += heavy ? 3.4 : 1.5; } f.pl.copy(f.sw.b); f.sw = null; f.last = t; f.pitch = 0; } }
        else {
          f.p.copy(f.pl); f.pitch = lerp(f.pitch, 0, 0.3); const d = clamp((heavy ? 0.50 : 0.36) - spd * (heavy ? 0.017 : 0.0115), heavy ? 0.27 : 0.17, 0.5), h = homeAt(s, q, 0), err = Math.hypot(h.x - f.pl.x, h.z - f.pl.z), lim = spd > 2 ? L.stride * 0.30 * sc : 0.75;
          const pair = nl === 4 ? feet[3 - q] : null, maxsw = nl === 4 ? 2 : 1, okp = nl === 4 ? feet.every((g, j) => !g.sw || j === 3 - q) : nsw === 0;
          if (err > lim && okp && nsw < maxsw && t - f.last > 0.02 && !dead) { const fu = rep.state(i, Math.min(T, t + d), f2), b = homeAt(fu, q, d * 0.42); f.sw = { t0: t, d, a: f.pl.clone(), b, h: (heavy ? 0.75 : 1.05) * sc * clamp(0.45 + spd / 14, 0, 1.15) }; nsw++; }
        }
      }
      f.bx = s.x; f.by = s.y; f.bz = s.z; stance += f.sw ? 0 : L.legs[q][0];
    });
    bob.step(0, DT); sway.step(nl === 2 && !flying && !slide ? stance * 0.16 * sc : 0, DT);
    const yq = Q().setFromAxisAngle(Y, s.yaw), hipQ = yq.clone().multiply(eul(px.x * 0.75 + jit, 0, -rz.x * 0.75 + jit));
    const hipP = V(s.x, s.y + (L.hipY - drop.x - bob.x * 0.10) * sc + (gnd ? 0 : 0.1), s.z).add(V(sway.x, 0, 0).applyQuaternion(yq)).add(V(rz.x * 0.4, 0, -px.x * 0.8 + 0.1).applyQuaternion(yq));
    if (dead) hipP.add(V(jit, 0, -jit)); if (hipP.y < 1.4 * sc) hipP.y = 1.4 * sc;
    setB('hips', hipP, hipQ);
    if (hov) L.legs.forEach(([sx, sz], q) => { // 悬浮：四个涵道吊在身下，加速时一起偏
      const H = V(sx * L.hip[0], L.hip[1], sz * L.hip[2]).multiplyScalar(sc).applyQuaternion(hipQ).add(hipP), wob = Math.sin(t * 5.1 + q * 1.9) * 0.05, low = s.y < 0.8 ? 0.8 * (1 - s.y / 0.8) : 0, pd = V(sx * L.stance, L.podY - L.hipY + wob + low, sz * L.stanceZ).multiplyScalar(sc).applyQuaternion(hipQ).add(hipP), out = V(sx, 0.9, sz * 0.8).applyQuaternion(yq), kn = ik(H, pd.clone(), L.thigh * sc, L.shin * sc, out), hint = V(0, 0, 1).applyQuaternion(yq);
      setB('t' + q, H, aimDown(kn.clone().sub(H), hint)); setB('s' + q, kn, aimDown(pd.clone().sub(kn), hint)); setB('m' + q, pd, hipQ); spin += 0;
      setB('f' + q, pd, yq.clone().multiply(eul(clamp(px.x * 1.7, -0.6, 0.6) + (stag ? 0.25 * fr0(q) : 0), 0, clamp(-rz.x * 1.7, -0.6, 0.6))));
    });
    else if (tank) L.legs.forEach(([sx], q) => { // 履带：两条履带贴地，前后主动轮跟着滚
      const H = V(sx * L.hip[0], L.hip[1], 0).multiplyScalar(sc).applyQuaternion(hipQ).add(hipP), g = V(sx * L.stance, 0, 0).multiplyScalar(sc).applyQuaternion(yq).add(V(s.x, s.y, s.z)), tl = yq.clone().multiply(eul(clamp(px.x * 0.25, -0.1, 0.1), 0, 0)), hub = g.clone().add(V(0, 1.5 * sc, 0)), at = (y, z) => V(0, y, z).multiplyScalar(sc).applyQuaternion(tl).add(g), rq = tl.clone().multiply(Q().setFromAxisAngle(V(1, 0, 0), roll));
      setB('t' + q, H, aimDown(hub.sub(H), V(0, 0, 1).applyQuaternion(yq))); setB('f' + q, g, tl); setB('s' + q, at(1.02, 2.45), rq); setB('m' + q, at(1.0, -2.35), rq);
      spade = lerp(spade, s.fl & FL.siege ? 1 : 0, 0.11); for (const [j, z] of [[0, 2.0], [1, -1.9]]) setB('p' + (q * 2 + j), at(lerp(2.75, 1.85, spade), z).add(V(sx * lerp(0.75, 1.35, spade) * sc, 0, 0).applyQuaternion(tl)), tl.clone().multiply(eul(0, 0, sx * lerp(-2.75, 0.32, spade))));
    });
    else // 腿 IK
    feet.forEach((f, q) => {
      const [sx, sz] = L.legs[q], H = V(sx * L.hip[0], L.hip[1], (sz || 0) * (L.hip[2] || 0)).multiplyScalar(sc).applyQuaternion(hipQ).add(hipP), quad = nl === 4;
      const oyaw = quad ? Math.atan2(sx, sz) * 1 : sx * 0.16, fq = yq.clone().multiply(eul(0, oyaw, 0)), fw = V(0, 0, 1).applyQuaternion(fq); // 脚朝向
      let ank, toe = f.p.clone(); const pt = f.pitch;
      if (L.kind === 'raptor') { const a = 0.72 + pt * 0.75 + (flying ? 0.25 : 0); toe.y += 0.2 * sc; ank = toe.clone().add(V(0, Math.cos(a), -Math.sin(a)).multiplyScalar(L.meta * sc).applyQuaternion(fq)); }
      else if (wheel) { toe.y += L.wr * sc; ank = toe.clone().add(V(0, Math.cos(0.45), -Math.sin(0.45)).multiplyScalar(L.meta * sc).applyQuaternion(fq)); }
      else ank = toe.clone().add(V(0, Math.cos(pt), -Math.sin(pt)).multiplyScalar(L.meta * sc).applyQuaternion(fq));
      const a0 = ank.clone(), pole = quad ? fw.clone().multiplyScalar(0.8).add(V(0, 1.4, 0)) : fw.clone().add(V(sx * 0.12, 0.15, 0).applyQuaternion(yq));
      const kn = ik(H, ank, L.thigh * sc, L.shin * sc, pole); if (ank.distanceTo(a0) > 1e-4) toe.add(ank.clone().sub(a0));
      const hint = quad ? fw : fw;
      setB('t' + q, H, aimDown(kn.clone().sub(H), hint.clone().add(V(0, 0.4, 0)))); setB('s' + q, kn, aimDown(ank.clone().sub(kn), hint.clone().add(V(0, 0.2, 0)))); setB('m' + q, ank, aimDown(toe.clone().sub(ank), hint));
      setB('f' + q, toe.clone().add(V(0, L.kind === 'raptor' ? -0.2 * sc : 0, 0)), fq.clone().multiply(wheel ? eul(0, 0, 0).setFromAxisAngle(V(1, 0, 0), roll) : eul(pt * 0.8, 0, 0)));
    });
    // 躯干
    const rel = wrap(s.tyaw - s.yaw) + extraTw * 0.75 + ty.x, toQ = yq.clone().multiply(eul(px.x * 0.35 + tp.x + jit, rel, 0)).multiply(eul(0, 0, -rz.x * 0.3 + trl.x)), toP = V(0, S.torsoY * sc, 0).applyQuaternion(hipQ).add(hipP);
    const br_ = Math.sin(t * 2.1 + i) * 0.03 * (1 - run); toP.y += br_;
    setB('torso', toP, toQ); const inT = (x, y, z) => V(x, y, z).multiplyScalar(sc).applyQuaternion(toQ).add(toP), toI = toQ.clone().invert();
    const tgtW = V(e.x, e.y + 5.6 * (i ? 1 : 1.1), e.z), look = tgtW.clone().sub(inT(...S.head)).applyQuaternion(toI).normalize();
    hx.step(stag ? 0.5 : clamp(-Math.asin(clamp(look.y, -1, 1)), -0.6, 0.6), DT); hy.step(stag ? 0 : clamp(Math.atan2(look.x, look.z), -1.0, 1.0), DT);
    setB('head', inT(...S.head), toQ.clone().multiply(eul(hx.x, hy.x, 0)));
    if (S.wing) { const o = clamp((dash ? 1 : 0) + (boost ? 0.75 : 0) + run * 0.25 + (s.fl & FL.od ? 0.25 : 0), 0, 1.15); wing.step(stag ? 0.05 : 0.30 + o * 0.95, DT); wingS.step(stag ? 0.15 : 0.32 + o * 0.95, DT); setB('wL', inT(...S.wing), toQ.clone().multiply(eul(wing.x, 0, wingS.x))); setB('wR', inT(-S.wing[0], S.wing[1], S.wing[2]), toQ.clone().multiply(eul(wing.x, 0, -wingS.x))); }
    // 右臂
    const arm = (p, sg, P, D, E, pole) => {
      const A = inT(sg * S.sh[0], S.sh[1], S.sh[2]), B = inT(P.x, P.y, P.z), el = ik(A, B, S.up * sc, S.fore * sc, pole.clone().applyQuaternion(toQ)), out = V(sg * 1, 0, 0).applyQuaternion(toQ);
      const f1 = V().crossVectors(out, el.clone().sub(A)).multiplyScalar(sg).negate(), f2_ = V().crossVectors(out, B.clone().sub(el)).multiplyScalar(sg).negate();
      setB(p + 'U', A, aimDown(el.clone().sub(A), f1)); setB(p + 'F', el, aimDown(B.clone().sub(el), f2_)); const hq = aimDown(D.clone().applyQuaternion(toQ), E.clone().applyQuaternion(toQ)); setB(p + 'H', B, hq); return hq;
    };
    const hq = arm('r', -1, pose.P, pose.D, pose.E, V(-0.75, -0.5, -0.55));
    if (RW === 'saw') { sawV = lerp(sawV, (s.fl & FL.saw) && !stag ? 46 : t < br.right && !stag ? 1.2 : 0, 0.08); sawA += sawV * DT; setB('rX', cur.rH.p.clone().add(V(0, M.W.right.hub * sc, 0).applyQuaternion(hq)), hq.clone().multiply(eul(sawA, 0, 0))); }
    else if (RW === 'claw') { const hb = cur.rH.p.clone().add(V(0, M.W.right.hub * sc, 0).applyQuaternion(hq)); setB('rX', hb, hq.clone().multiply(eul(jaw * 0.75, 0, 0))); setB('rY', hb, hq.clone().multiply(eul(-jaw * 0.75, 0, 0))); }
    else if (RW === 'flail') { // 链锤：平时像摆锤一样垂着，出手时整圈甩出去
      const A = cur.rH.p.clone().add(V(0, -1.55 * sc, 0).applyQuaternion(hq)), LC = 2.5 * sc, R0 = 1.0 * sc; if (!bal.p) bal.p = A.clone().add(V(0, -LC, 0)); const old = bal.p.clone(); let kin = null;
      if (mel && !stag && t < br.right) { const u = t - mel.t, dir = mel.n ? -1 : 1, aim = Math.atan2(e.x - s.x, e.z - s.z), U = u / mel.wu, tt = mel.wu + 0.03; let th, r, y; if (u < mel.wu) { r = lerp(LC * 1.15, 5.2, ei(U)); th = aim - dir * (tt - u) * (11 + 5 * U); y = lerp(A.y + 0.4, s.y + 7.2 * sc, Math.sin(U * Math.PI)); y = lerp(y, s.y + 5.4 * sc, ei(U)); } else { const w = u - tt, W = clamp((u - mel.wu) / mel.ac, 0, 1); th = aim + dir * w * 19 * (W < 1 ? 1 : Math.exp(-(u - mel.wu - mel.ac) * 5)); r = lerp(5.2, 8.6, Math.sin(Math.min(1, W * 1.3) * Math.PI / 2)); y = s.y + (5.4 - 0.8 * W) * sc; if (u > mel.wu + mel.ac) r = -1; } if (r > 0) kin = V(s.x + Math.sin(th) * r, y, s.z + Math.cos(th) * r).lerp(bal.p, u < 0.12 ? 1 - u / 0.12 : 0); }
      if (kin) { bal.v.copy(kin).sub(bal.p).divideScalar(DT); bal.p.copy(kin); } else { bal.v.y -= 34 * DT; bal.v.multiplyScalar(1 - 0.9 * DT); bal.p.addScaledVector(bal.v, DT); const len = t < br.right && t < tBlow ? bal.p.distanceTo(A) : 0, want = Math.max(LC, lerp(len, LC, 0.10)); if (len > want) { const d = bal.p.clone().sub(A).divideScalar(len); bal.p.copy(A).addScaledVector(d, want); const vn = bal.v.dot(d); if (vn > 0) bal.v.addScaledVector(d, -vn); } if (bal.p.y < R0) { bal.p.y = R0; if (bal.v.y < 0) bal.v.y *= -0.25; bal.v.x *= 0.9; bal.v.z *= 0.9; } }
      const mv = bal.p.clone().sub(old), ax_ = V(mv.z, 0, -mv.x), sp = ax_.length(); if (sp > 1e-4) bal.q.premultiply(Q().setFromAxisAngle(ax_.divideScalar(sp), Math.min(0.5, sp / R0 * 0.35))); setB('rX', bal.p, bal.q);
    } else if (M.bones.rX) setB('rX', cur.rH.p.clone().add(V(0, (0.35 - 1.75 * pist) * sc, 0).applyQuaternion(hq)), hq);
    // 左臂枪：指向目标；近战、过热时放低
    const od = s.fl & FL.over, lowT = stag ? 0 : od ? 0.25 : mel ? 0.45 : 1; aimW = lerp(aimW, lowT, 0.12);
    const LS = inT(S.sh[0], S.sh[1] - 1.0, S.sh[2] + 1), dir = tgtW.clone().sub(LS).applyQuaternion(toI).normalize(); dir.x = clamp(dir.x, -0.7, 0.8); dir.z = Math.max(0.35, dir.z); if (LW === 'mortar') dir.set(dir.x * 0.6, 0.72, dir.z * 0.72).normalize(); dir.lerp(V(0.12, -0.75, 0.55), 1 - aimW).normalize();
    const wide = M.build.core === 'bulwark' || M.build.core === 'furnace', gP = V(wide ? 2.75 : 2.25, (wide ? 0.05 : 0.3) - 0.8 * (1 - aimW), (wide ? 1.35 : 1.55)).addScaledVector(dir, -rec.x * 0.20);
    const lq = arm('l', 1, gP, dir, V(0, 1, 0), V(0.7, -0.75, -0.2));
    if (LW === 'disc') { spin += (3 + 22 * clamp(s.discs, 0, 1)) * DT; setB('lX', cur.lH.p.clone().add(V(...M.W.left.spinAt).multiplyScalar(sc).applyQuaternion(lq)), lq.clone().multiply(eul(0, 0, 0).setFromAxisAngle(V(0, 0, 1), spin))); }
    else if (M.bones.lX) { spv = lerp(spv, s.fl & FL.spin ? 34 : 0, 0.07); spin += spv * DT; setB('lX', cur.lH.p, lq.clone().multiply(Q().setFromAxisAngle(Y, spin))); } X.spin[k] = spv / 34;
    // 背部
    const bP = inT(...S.back); setB('back', bP, toQ);
    if (M.build.back === 'rail') {
      const ch = s.fl & FL.charge, rf = railF.length ? railF.filter(r => r.t <= t).pop() : null, since = rf ? t - rf.t : 9; if (rf && since < DT * 1.01) railR.v -= 26; railR.step(0, DT);
      const c = rails.filter(r => r.t <= t).pop(); X.chg[k] = ch && c ? clamp((t - c.t) / c.d, 0, 1) : 0;
      rail.step(ch || since < 0.9 ? 0 : 1, DT); const mp = bP.clone().add(V(...M.W.back.mount).multiplyScalar(sc).applyQuaternion(toQ)), d = tgtW.clone().sub(mp).applyQuaternion(toI).normalize(), pit = -Math.asin(clamp(d.y, -0.9, 0.9)), yw = clamp(Math.atan2(d.x, d.z), -0.6, 0.6), w = clamp(rail.x, 0, 1.1);
      const bq = toQ.clone().multiply(eul(lerp(pit, -0.98, w), yw * (1 - w), 0)); setB('bk2', mp.add(V(0, 0, railR.x * 0.62 * sc).applyQuaternion(bq)), bq);
    } else if (M.build.back === 'barrier') { ringV = lerp(ringV, s.fl & FL.barrier ? 13 : stag ? 0 : 1.1, 0.05); ringA += ringV * DT; setB('bk2', bP.clone().add(V(0, (0.75 + 0.02 * ringV) * sc, 0.05).applyQuaternion(toQ)), toQ.clone().multiply(Q().setFromAxisAngle(Y, ringA))); }
    else if (BW === 'leap') { br0.step(leapN ? 1 : 0, DT); const u = leapN ? 1 : 0; setB('bk2', bP.clone().add(V(0, 0.45 * sc, -0.05).applyQuaternion(toQ)), toQ.clone().multiply(eul(0.12 + 0.55 * br0.x + (u ? (hash(k) - 0.5) * 0.05 : 0), 0, 0))); }
    else if (BW === 'emp' || BW === 'cloak' || BW === 'mine') { const K_ = kicks.filter(v => v.t <= t && t < v.t + 0.5).length ? 1 : 0, hid = s.fl & FL.hidden ? 1 : 0; pod.step(K_ + hid * 0.8, DT); ringV = lerp(ringV, BW === 'emp' ? (K_ ? 26 : stag ? 0 : 1.6) : 0, 0.06); ringA += ringV * DT; setB('bk2', bP.clone().add(V(0, (0.55 + 0.25 * pod.x) * sc, 0).applyQuaternion(toQ)), toQ.clone().multiply(eul(BW === 'mine' ? -0.05 + 0.5 * pod.x : -0.1 - 0.18 * pod.x, BW === 'emp' ? ringA : 0, 0))); }
    else { const sv = salvos.find(v => v.t <= t && t < v.t + 0.85); pod.step(sv ? 1 : 0, DT); if (sv && k % 5 === 0) pod.v -= 2.2; setB('bk2', bP.clone().add(V(0, 0.9 * sc, 0.05).applyQuaternion(toQ)), toQ.clone().multiply(eul(-0.12 - 0.62 * pod.x, 0, 0))); }
    X.thr[k] = clamp((dash ? 1 : 0) + (leapN ? 1 : 0) + (boost ? 0.7 : 0) + (mel && t - mel.t < mel.wu + 0.05 && spd > 10 ? 0.9 : 0) + run * 0.12, 0, 1.2); X.glow[k] = dead ? (t > tBlow ? 0 : 0.4 + 0.6 * hash(k)) : (s.fl & FL.od ? 2.4 : 1) * (stag ? 0.35 + 0.4 * hash(k >> 2) : 1);
    // 掉落的零件：从断裂那一刻起变成刚体
    for (const n of names) { const c = cur[n]; tr[n].set([c.p.x, c.p.y, c.p.z, c.q.x, c.q.y, c.q.z, c.q.w], k * 7); }
    const detach = (grp, tag, vel, ang, half, off) => {
      const root = cur[grp[0]], rq = root.q.clone().invert(), relp = {}; for (const n of grp) if (cur[n]) relp[n] = { p: cur[n].p.clone().sub(root.p).applyQuaternion(rq), q: rq.clone().multiply(cur[n].q) };
      const b = bakeRigid({ p: root.p, q: root.q, vel, ang, half: half.map(x => x * sc), off: off.map(x => x * sc), T: T - t + tail }); debris.push({ t, tag, grp: Object.keys(relp), relp, b, m: i });
    };
    const D_ = ev.find(x => x.k === 'break' && x.m === i && Math.abs(x.t - t) < DT * 0.51);
    if (D_ && D_.p !== 'legs' && t < tBlow) {
      const kx = D_.dx || 0, kz = D_.dz || 0, sg = D_.p === 'right' ? -1 : 1, o = V(sg * Math.cos(s.tyaw), 0, -sg * Math.sin(s.tyaw)), h = hash(D_.t * 13), big = 1.0;
      if (D_.p === 'right') detach(['rU', 'rF', 'rH', ...(RW === 'flail' ? [] : ['rX']), 'rY'], 'right', V(o.x * 7 + kx * 11 * big, 11 + 4 * h, o.z * 7 + kz * 11 * big), V(5 * (h - 0.5) + 2, 4, 7 * sg), rHalf, rOff);
      if (D_.p === 'left') detach(['lU', 'lF', 'lH', 'lX'], 'left', V(o.x * 7 + kx * 11 * big, 11 + 4 * h, o.z * 7 + kz * 11 * big), V(5 * (h - 0.5), -4, 7 * sg), [0.45, 2.3, 0.6], [0.1, -2.2, 0.5]);
      if (D_.p === 'back') detach(['bk2'], 'back', V(kx * 9 - Math.sin(s.tyaw) * 6, 13, kz * 9 - Math.cos(s.tyaw) * 6), V(-6, 2, 3), bHalf, bOff);
      if (D_.p === 'head') detach(['head'], 'head', V(kx * 9, 14, kz * 9), V(-9, 3, 2), [0.5, 0.4, 0.6], [0, 0.2, 0]);
    }
    if (t >= tBlow && t - DT < tBlow) {
      const kx = myKo.dx || 0, kz = myKo.dz || 0, a = (n, sg) => V(sg * Math.cos(s.tyaw) * 12 + kx * 7, 13 + 5 * hash(sg + 3), -sg * Math.sin(s.tyaw) * 12 + kz * 7);
      if (br.right > t) detach(['rU', 'rF', 'rH', ...(RW === 'flail' ? [] : ['rX']), 'rY'], 'right', a('r', -1), V(6, 5, -9), rHalf, rOff);
      if (br.left > t) detach(['lU', 'lF', 'lH', 'lX'], 'left', a('l', 1), V(-6, 4, 8), [0.45, 2.3, 0.6], [0.1, -2.2, 0.5]);
      if (br.back > t) detach(['bk2'], 'back', V(-kx * 4 + 3, 19, -kz * 4), V(-7, 3, 2), bHalf, [0, 0.2, 0.5]);
      if (br.head > t) detach(['head'], 'head', V(kx * 5, 22, kz * 5), V(-11, 4, 3), [0.5, 0.4, 0.6], [0, 0.2, 0]);
      if (S.wing) { detach(['wL'], 'wL', a('w', 1).multiplyScalar(0.8), V(8, 9, 2), [0.15, 1.5, 0.5], [0, -1.1, 0]); detach(['wR'], 'wR', a('w', -1).multiplyScalar(0.8), V(-8, 9, 2), [0.15, 1.5, 0.5], [0, -1.1, 0]); }
      detach(['torso', 'back'], 'torso', V(kx * 7, 7.5, kz * 7), V(kz * 2.6 + 0.4, 0.8, -kx * 2.6), wide ? [1.5, 1.2, 1.2] : [1.1, 1.0, 0.95], [0, 1.4, 0]);
    }
  }
  // 大爆炸之后：腿慢慢跪下去
  if (tBlow < T) { const k0 = Math.ceil(tBlow / DT); for (const n of names) if (/^(hips|[tsmf]\d)$/.test(n)) { /* 继续用上面的 IK，dead 状态 drop 会变大 */ } }
  // 用刚体轨迹覆盖
  const P = V(), R = Q(), p2 = V(), r2 = Q();
  for (const d of debris) for (const n of d.grp) { const A = tr[n], rp = d.relp[n]; for (let k = Math.ceil(d.t / DT); k < N; k++) { sampleRigid(d.b, k * DT - d.t, P, R); p2.copy(rp.p).applyQuaternion(R).add(P); r2.copy(R).multiply(rp.q); A.set([p2.x, p2.y, p2.z, r2.x, r2.y, r2.z, r2.w], k * 7); } }
  return { N, tr, X, steps, debris, tKo, tBlow, br, names };
}
export function boneAt(B, n, t, pos, quat) {
  const f = clamp(t / DT, 0, B.N - 1.001), k = Math.floor(f), u = f - k, A = B.tr[n], i = k * 7, j = i + 7;
  pos.set(A[i] + (A[j] - A[i]) * u, A[i + 1] + (A[j + 1] - A[i + 1]) * u, A[i + 2] + (A[j + 2] - A[i + 2]) * u);
  const g = A[i + 3] * A[j + 3] + A[i + 4] * A[j + 4] + A[i + 5] * A[j + 5] + A[i + 6] * A[j + 6] < 0 ? -1 : 1;
  quat.set(A[i + 3] + (g * A[j + 3] - A[i + 3]) * u, A[i + 4] + (g * A[j + 4] - A[i + 4]) * u, A[i + 5] + (g * A[j + 5] - A[i + 5]) * u, A[i + 6] + (g * A[j + 6] - A[i + 6]) * u).normalize(); return pos;
}
export const track = (B, n, t) => { const f = clamp(t / DT, 0, B.N - 1.001), k = Math.floor(f), A = B.X[n]; return A[k] + (A[k + 1] - A[k]) * (f - k); };
const _q = Q();
export function socket(B, n, t, off, out = V()) { boneAt(B, n, t, out, _q); return out.add(V(...off).applyQuaternion(_q)); }
