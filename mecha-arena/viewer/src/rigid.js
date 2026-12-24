// 很小的刚体：盒子八个角碰地面。只用来给掉落的零件、碎块预先算好轨迹。
import * as THREE from 'three';
const v = () => new THREE.Vector3();
export function bakeRigid({ p, q, vel, ang, half, off = [0, 0, 0], T, dt = 1 / 60, e = 0.28, mu = 0.55, g = 24, floor = 0, wall = 47 }) {
  // off：盒心相对基准点（pivot）的局部偏移；输出的是 pivot 的位姿
  const N = Math.max(2, Math.ceil(T / dt) + 1), out = new Float32Array(N * 7), hits = [];
  const Q = q.clone(), O = v().fromArray(off), c = O.clone().applyQuaternion(Q).add(p), V = vel.clone(), W = ang.clone();
  const [hx, hy, hz] = half, I = v().set(hy * hy + hz * hz, hx * hx + hz * hz, hx * hx + hy * hy).multiplyScalar(1 / 3), iq = new THREE.Quaternion();
  const cs = []; for (const a of [1, -1]) for (const b of [1, -1]) for (const d of [1, -1]) cs.push(v().set(a * hx, b * hy, d * hz));
  const invI = w => { iq.copy(Q).invert(); w.applyQuaternion(iq); w.set(w.x / I.x, w.y / I.y, w.z / I.z); return w.applyQuaternion(Q); };
  const r = v(), u = v(), J = v(), dq = new THREE.Quaternion(), sub = 4, h = dt / sub; let still = 0;
  for (let k = 0; k < N; k++) {
    const P = O.clone().applyQuaternion(Q).negate().add(c); out.set([P.x, P.y, P.z, Q.x, Q.y, Q.z, Q.w], k * 7);
    if (still > 20) continue;
    for (let s = 0; s < sub; s++) {
      V.y -= g * h; c.addScaledVector(V, h);
      const wl = W.length(); if (wl > 1e-5) { dq.setFromAxisAngle(u.copy(W).multiplyScalar(1 / wl), wl * h); Q.premultiply(dq).normalize(); }
      let deep = 0;
      for (const b of cs) {
        r.copy(b).applyQuaternion(Q); const y = c.y + r.y - floor; if (y >= 0) continue; deep = Math.min(deep, y);
        u.crossVectors(W, r).add(V); if (u.y >= 0) continue;
        const kn = 1 + v().crossVectors(invI(v().crossVectors(r, v().set(0, 1, 0))), r).y; const jn = -(1 + (u.y < -2.5 ? e : 0)) * u.y / kn * 0.6;
        const ut = v().set(u.x, 0, u.z), sp = ut.length(); J.set(0, jn, 0); if (sp > 1e-3) J.addScaledVector(ut, -Math.min(mu * jn, sp * 0.5) / sp);
        if (u.y < -5 && (!hits.length || k * dt - hits[hits.length - 1].t > 0.15)) hits.push({ t: k * dt, v: -u.y, x: c.x + r.x, z: c.z + r.z });
        V.add(J); W.add(invI(v().crossVectors(r, J)));
      }
      if (deep < 0) { c.y -= deep * 0.35; W.multiplyScalar(1 - 2.2 * h); V.multiplyScalar(1 - 0.8 * h); }
      const d = Math.hypot(c.x, c.z); if (d > wall) { const nx = c.x / d, nz = c.z / d, vn = V.x * nx + V.z * nz; if (vn > 0) { V.x -= 1.4 * vn * nx; V.z -= 1.4 * vn * nz; } c.x = nx * wall; c.z = nz * wall; }
    }
    if (V.length() < 0.35 && W.length() < 0.25) still++; else still = 0;
  }
  return { out, N, dt, hits };
}
export function sampleRigid(b, t, pos, quat) {
  const f = Math.max(0, Math.min(t / b.dt, b.N - 1.001)), k = Math.floor(f), u = f - k, A = b.out, i = k * 7, j = i + 7;
  pos.set(A[i] + (A[j] - A[i]) * u, A[i + 1] + (A[j + 1] - A[i + 1]) * u, A[i + 2] + (A[j + 2] - A[i + 2]) * u);
  let s = A[i + 3] * A[j + 3] + A[i + 4] * A[j + 4] + A[i + 5] * A[j + 5] + A[i + 6] * A[j + 6] < 0 ? -1 : 1;
  quat.set(A[i + 3] + (s * A[j + 3] - A[i + 3]) * u, A[i + 4] + (s * A[j + 4] - A[i + 4]) * u, A[i + 5] + (s * A[j + 5] - A[i + 5]) * u, A[i + 6] + (s * A[j + 6] - A[i + 6]) * u).normalize();
}
