// 读音频文件，返回 [左, 右] 或 [单声道]。wav 自己读；别的格式要电脑上有 ffmpeg。
import fs from 'fs'; import { spawnSync } from 'child_process';
export function readWav(file) {
  const b = fs.readFileSync(file), v = new DataView(b.buffer, b.byteOffset, b.byteLength), id = o => b.toString('latin1', o, o + 4); if (id(0) !== 'RIFF' || id(8) !== 'WAVE') throw new Error(file + ' 不是 wav'); let o = 12, f = null, d = null;
  while (o + 8 <= b.length) { const n = v.getUint32(o + 4, true), p = o + 8; if (id(o) === 'fmt ') { f = { t: v.getUint16(p, true), c: v.getUint16(p + 2, true), sr: v.getUint32(p + 4, true), bits: v.getUint16(p + 14, true) }; if (f.t === 0xFFFE) f.t = v.getUint16(p + 24, true); } if (id(o) === 'data') { d = [p, Math.min(n, b.length - p)]; } o = p + n + (n & 1); }
  if (!f || !d) throw new Error(file + ' 里没有声音数据'); const S = f.bits >> 3, n = Math.floor(d[1] / (S * f.c)), k = f.t + ':' + f.bits, g = { '1:16': p => v.getInt16(p, true) / 32768, '1:24': p => (v.getUint16(p, true) | v.getInt8(p + 2) << 16) / 8388608, '1:32': p => v.getInt32(p, true) / 2147483648, '1:8': p => (v.getUint8(p) - 128) / 128, '3:32': p => v.getFloat32(p, true), '3:64': p => v.getFloat64(p, true) }[k]; if (!g) return null;
  const ch = Array.from({ length: Math.min(2, f.c) }, () => new Float32Array(n)); for (let i = 0; i < n; i++) for (let c = 0; c < ch.length; c++) ch[c][i] = g(d[0] + (i * f.c + c) * S); return { sr: f.sr, ch };
}
export function resample(x, a, b) { if (a === b) return x; const r = a / b, n = Math.floor(x.length / r), o = new Float32Array(n), fc = Math.min(1, b / a) * 0.97, H = Math.ceil(16 / fc); for (let i = 0; i < n; i++) { const c = i * r, k = Math.floor(c); let s = 0; for (let j = Math.max(0, k - H + 1); j <= Math.min(x.length - 1, k + H); j++) { const d = c - j, z = Math.PI * d * fc; s += x[j] * (Math.abs(z) < 1e-9 ? 1 : Math.sin(z) / z) * (0.5 + 0.5 * Math.cos(Math.PI * d / H)) * fc; } o[i] = s; } return o; }
let ff; const hasFF = () => ff ??= spawnSync('ffmpeg', ['-version']).status === 0;
export function readAudio(file, sr = 48000) {
  if (/\.wav$/i.test(file)) { const w = readWav(file); if (w) return w.ch.map(c => resample(c, w.sr, sr)); }
  if (!hasFF()) throw new Error(`${file}：没有 ffmpeg，这里只能读 wav（16/24/32 位）。装好 ffmpeg，或者先转成 wav 检查，网页播放器不受影响`);
  const p = spawnSync('ffprobe', ['-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=channels', '-of', 'csv=p=0', file]).stdout?.toString(), c = Math.min(2, parseInt(p) || 1), r = spawnSync('ffmpeg', ['-v', 'error', '-i', file, '-f', 'f32le', '-ac', String(c), '-ar', String(sr), '-'], { maxBuffer: 1 << 30 }); if (r.status !== 0) throw new Error(`${file} 读不了：${r.stderr}`);
  const f = new Float32Array(r.stdout.buffer.slice(r.stdout.byteOffset, r.stdout.byteOffset + (r.stdout.length & ~3))), n = Math.floor(f.length / c); return Array.from({ length: c }, (_, k) => { const o = new Float32Array(n); for (let i = 0; i < n; i++) o[i] = f[i * c + k]; return o; });
}
// 响度（LUFS，按 ITU-R BS.1770 的门限算法）
export function lufs(ch, sr) {
  const bq = (x, [b0, b1, b2, a1, a2]) => { const o = new Float64Array(x.length); let x1 = 0, x2 = 0, y1 = 0, y2 = 0; for (let i = 0; i < x.length; i++) { const y = b0 * x[i] + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2; x2 = x1; x1 = x[i]; y2 = y1; y1 = y; o[i] = y; } return o; };
  const sh = (() => { const f0 = 1681.974450955533, G = 3.999843853973347, Q = 0.7071752369554196, K = Math.tan(Math.PI * f0 / sr), Vh = 10 ** (G / 20), Vb = Vh ** 0.4996667741545416, a0 = 1 + K / Q + K * K; return [(Vh + Vb * K / Q + K * K) / a0, 2 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0]; })(), hp = (() => { const f0 = 38.13547087602444, Q = 0.5003270373238773, K = Math.tan(Math.PI * f0 / sr), a0 = 1 + K / Q + K * K; return [1, -2, 1, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0]; })();
  const y = ch.map(c => bq(bq(c, sh), hp)), w = Math.round(0.4 * sr), h = Math.round(0.1 * sr), B = []; for (let i = 0; i + w <= y[0].length; i += h) { let e = 0; for (const c of y) for (let j = i; j < i + w; j++) e += c[j] * c[j]; B.push(e / w); } const L = e => -0.691 + 10 * Math.log10(e || 1e-12), av = a => a.reduce((s, v) => s + v, 0) / (a.length || 1), g1 = B.filter(e => L(e) > -70); if (!g1.length) return -Infinity; const t = L(av(g1)) - 10; return L(av(g1.filter(e => L(e) > t)));
}
