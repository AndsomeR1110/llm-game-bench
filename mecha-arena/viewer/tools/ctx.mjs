import { createCanvas } from 'gl'; import * as THREE from 'three'; import * as NC from '@napi-rs/canvas'; import fs from 'fs';
export function makeRenderer(W, H, backend = process.env.GLB || 'opengl') {
  const canvas = createCanvas(W, H, { backend }); const gl = canvas.getContext('webgl2', { antialias: false, alpha: false }); canvas.addEventListener ??= () => {}; canvas.removeEventListener ??= () => {};
  return { gl, renderer: new THREE.WebGLRenderer({ canvas, context: gl }) };
}
export function readPixels(gl, W, H, buf) { gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, buf); return buf; }
export function flip(buf, W, H, out) { const r = W * 4; for (let y = 0; y < H; y++) out.set(buf.subarray((H - 1 - y) * r, (H - y) * r), y * r); return out; }
export function savePNG(gl, W, H, file) { const a = new Uint8Array(W * H * 4); readPixels(gl, W, H, a); for (let i = 3; i < a.length; i += 4) a[i] = 255; const k = NC.createCanvas(W, H), x = k.getContext('2d'), d = x.createImageData(W, H); flip(a, W, H, d.data); x.putImageData(d, 0, 0); fs.writeFileSync(file, k.toBuffer(file.endsWith('jpg') ? 'image/jpeg' : 'image/png')); }
export { NC };
