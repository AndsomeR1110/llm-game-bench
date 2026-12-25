// 读回放，按任意时刻插值出双方状态。这里只有“引擎说了什么”，不含任何画面加工。
export const FL = { ground: 1, dash: 2, boost: 4, stag: 8, od: 16, over: 32, charge: 64, melee: 128, dead: 256, spin: 512, guard: 1024, barrier: 2048, pulled: 4096, siege: 8192, saw: 16384, flame: 32768, beam: 65536, hidden: 131072, burning: 262144, leap: 524288, jam: 1048576, held: 2097152, grab: 4194304, bitten: 8388608, disc: 16777216 };
const F = { x: 0, y: 1, z: 2, vx: 3, vy: 4, vz: 5, yaw: 6, tyaw: 7, pitch: 8, fl: 9, hp: 10, en: 16, heat: 17, poise: 18, od: 19 };
export const wrap = a => { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; };
export const clamp = (x, a, b) => x < a ? a : x > b ? b : x;
export const lerp = (a, b, u) => a + (b - a) * u;
export const smooth = (a, b, x) => { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };
export const hash = n => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };

export class Replay {
  constructor(d) {
    if (!/^mecha-replay\/[12]$/.test(d.format)) throw new Error('不认识的回放格式：' + d.format);
    for (const m of d.mechs) { m.build.en ??= ''; m.build.name ??= m.pilot; } this.v2 = /2$/.test(d.format); this.d = d; this.dt = d.dt; this.n = d.frames.length; this.T = (this.n - 1) * d.dt; this.events = d.events; this.shots = d.shots; this.order = d.order;
    this.ko = d.events.find(e => e.k === 'ko') || null; this.dbl = d.events.find(e => e.k === 'double') || null; this.tEnd = d.result.t; this.winner = d.result.winner;
    this.by = k => this.events.filter(e => e.k === k);
    this.wide = d.frames[0][0].length > 22; this.rules = d.rules || 1;
    for (const s of this.shots) if (s.path) { s.dtp = 0.05; }
  }
  state(i, t, o = {}) {
    const f = clamp(t / this.dt, 0, this.n - 1), k = Math.min(Math.floor(f), this.n - 2), u = f - k, a = this.d.frames[k][i], b = this.d.frames[k + 1][i], h = this.dt, far = Math.hypot(b[0] - a[0], b[2] - a[2]) > 5; // 一帧里挪出去好几米就是闪跃，不插值
    for (const [c, v] of [['x', 3], ['y', 4], ['z', 5]]) {
      const j = F[c], u2 = u * u, u3 = u2 * u; let p = (2 * u3 - 3 * u2 + 1) * a[j] + (-2 * u3 + 3 * u2) * b[j], q = (u3 - 2 * u2 + u) * h * a[v] + (u3 - u2) * h * b[v];
      if (Math.abs(b[v] - a[v]) > 14) { p = lerp(a[j], b[j], u); q = 0; } if (far) { p = u < 0.5 ? a[j] : b[j]; q = 0; } // 冲刺起止时速度突变，直接线性
      o[c] = p + q; o['v' + c] = lerp(a[v], b[v], u);
    }
    if (o.y < 0) o.y = 0;
    o.yaw = a[6] + wrap(b[6] - a[6]) * u; o.tyaw = a[7] + wrap(b[7] - a[7]) * u; o.pitch = lerp(a[8], b[8], u); o.fl = u < 0.5 ? a[9] : b[9];
    o.hp = o.hp || []; for (let j = 0; j < 6; j++) o.hp[j] = lerp(a[10 + j], b[10 + j], u);
    o.en = lerp(a[16], b[16], u); o.heat = lerp(a[17], b[17], u); o.poise = lerp(a[18], b[18], u); o.od = lerp(a[19], b[19], u); o.sh = this.v2 ? lerp(a[20], b[20], u) : 0; o.ba = this.v2 ? lerp(a[21], b[21], u) : 0; const w = this.wide; o.ramp = w ? lerp(a[22], b[22], u) : 0; o.lives = w ? a[23] : 0; o.bl = w ? (u < 0.5 ? a[24] : b[24]) : 0; o.discs = w ? a[25] : 0;
    return o;
  }
  ring(t) { const f = clamp(t / this.dt, 0, this.n - 1), k = Math.min(Math.floor(f), this.n - 2); return lerp(this.d.frames[k][2], this.d.frames[k + 1][2], f - k); }
  // 某一方被打爆的时刻和方向；同归于尽时两边都有
  koOf(i) { return this.ko && this.ko.m === i ? this.ko : this.dbl ? { t: this.dbl.t, m: i, dx: i ? 1 : -1, dz: 0 } : null; }
  // 某部件被打掉的时刻
  brokeAt(i, p) { const e = this.events.find(e => e.k === 'break' && e.m === i && e.p === p); return e ? e.t : Infinity; }
}
