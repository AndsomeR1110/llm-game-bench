// 找到 sounds/ 里的音频文件，读 sounds/sounds.json 里的设置
import fs from 'fs'; import path from 'path'; import { fileURLToPath } from 'url'; import { EXT, nameOf } from '../src/soundlist.js'; import { readAudio } from './audiofile.mjs';
export const ROOT = fileURLToPath(new URL('..', import.meta.url)), DIR = path.join(ROOT, 'sounds');
export function scan(dir = DIR) {
  const out = {}, bad = []; let cfg = {}; if (!fs.existsSync(dir)) return { out, bad, cfg }; const cf = path.join(dir, 'sounds.json'); if (fs.existsSync(cf)) { try { cfg = JSON.parse(fs.readFileSync(cf, 'utf8').replace(/^\uFEFF/, '')); } catch (e) { throw new Error('sounds.json 写错了：' + e.message); } }
  for (const f of fs.readdirSync(dir).sort()) { if (!EXT.test(f)) continue; const n = nameOf(f); if (!n) { bad.push(`${f}：名字对不上清单里的任何音效`); continue; } if (out[n]) { bad.push(`${f}：和 ${path.basename(out[n].file)} 重名，只用后者`); continue; } const { gain, start, raw } = cfg[n] || {}; out[n] = { file: path.join(dir, f), o: { ...(gain !== undefined && { gain }), ...(start && { start }), ...(raw && { raw }) } }; }
  for (const k of Object.keys(cfg)) if (!k.startsWith('_') && !out[k]) bad.push(`sounds.json 里写了 ${k}，但没有对应的音频文件`); return { out, bad, cfg };
}
export function loadInto(S, dir) { const { out, bad } = scan(dir); for (const n in out) S.use(n, readAudio(out[n].file, S.sr), out[n].o); return { used: Object.keys(out), bad }; }
