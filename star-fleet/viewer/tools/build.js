#!/usr/bin/env node
/* Inline src/core.js + src/sfx.js + src/render.js + src/app.js (+ optional demo replays) into one self-contained HTML file.
 * Usage: node tools/build.js [--duel path.jsonl.gz] [--ffa path.jsonl.gz]
 * Writes starfleet_viewer.html (with demos) and starfleet_viewer_lite.html (no demos). */
const fs = require('fs'), path = require('path');
const dir = path.join(__dirname, '..');
const a = process.argv.slice(2); const opt = {};
for (let i = 0; i < a.length; i += 2) opt[a[i].replace(/^--/, '')] = a[i + 1];
const page = fs.readFileSync(path.join(dir, 'src/page.html'), 'utf8');
const core = fs.readFileSync(path.join(dir, 'src/core.js'), 'utf8');
const app = fs.readFileSync(path.join(dir, 'src/app.js'), 'utf8');
const render = fs.readFileSync(path.join(dir, 'src/render.js'), 'utf8');
const sfx = fs.readFileSync(path.join(dir, 'src/sfx.js'), 'utf8');
for (const [n, s] of [['core', core], ['render', render], ['sfx', sfx], ['app', app]]) if (/<\/script/i.test(s)) throw new Error(n + ' contains </script');
function build(withDemo) {
  let out = page.replace('/*@@CORE@@*/', () => core).replace('/*@@SFX@@*/', () => sfx).replace('/*@@RENDER@@*/', () => render).replace('/*@@APP@@*/', () => app);
  for (const k of ['duel', 'ffa']) {
    const K = k.toUpperCase();
    const f = withDemo ? opt[k] : null;
    const b64 = f ? fs.readFileSync(f).toString('base64').replace(/(.{120})/g, '$1\n') : '';
    let name = '';
    if (f) {
      let who = path.basename(f).replace(/\.jsonl(\.gz)?$/, '');
      try {
        const buf = fs.readFileSync(f), txt = (buf[0] === 0x1f && buf[1] === 0x8b ? require('zlib').gunzipSync(buf) : buf).toString('utf8');
        const h = JSON.parse(txt.slice(0, txt.indexOf('\n')));
        const names = (h.players || []).map(p => typeof p === 'string' ? p : p.name);
        if (names.length) who = names.join(' vs ') + (h.seed != null ? ' · 地图 #' + h.seed : '');
      } catch (e) { /* keep the file name */ }
      name = '示例 · ' + (k === 'duel' ? '1 对 1 · ' : '4 人混战 · ') + who;
    }
    out = out.replace('@@DEMO_' + K + '_NAME@@', () => name).replace('@@DEMO_' + K + '@@', () => b64);
  }
  return out;
}
const full = build(true), lite = build(false);
fs.writeFileSync(path.join(dir, 'starfleet_viewer.html'), full);
fs.writeFileSync(path.join(dir, 'starfleet_viewer_lite.html'), lite);
console.log('starfleet_viewer.html', (full.length / 1024).toFixed(0) + ' KB;', 'starfleet_viewer_lite.html', (lite.length / 1024).toFixed(0) + ' KB');
