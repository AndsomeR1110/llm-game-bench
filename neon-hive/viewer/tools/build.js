#!/usr/bin/env node
/* Inline src/core.js + src/sfx.js + src/paper.js + src/app.js (+ optional demo replays) into one self-contained HTML file.
 * Usage: node tools/build.js [--duel path.jsonl.gz] [--ffa path.jsonl.gz]
 * Writes neonhive_viewer.html (with demos) and neonhive_viewer_lite.html (no demos). */
const fs = require('fs'), path = require('path');
const dir = path.join(__dirname, '..');
const a = process.argv.slice(2); const opt = {};
for (let i = 0; i < a.length; i += 2) opt[a[i].replace(/^--/, '')] = a[i + 1];
const page = fs.readFileSync(path.join(dir, 'src/page.html'), 'utf8');
const core = fs.readFileSync(path.join(dir, 'src/core.js'), 'utf8');
const app = fs.readFileSync(path.join(dir, 'src/app.js'), 'utf8');
const paper = fs.readFileSync(path.join(dir, 'src/paper.js'), 'utf8');
const sfx = fs.readFileSync(path.join(dir, 'src/sfx.js'), 'utf8');
for (const [n, s] of [['core', core], ['paper', paper], ['sfx', sfx], ['app', app]]) if (/<\/script/i.test(s)) throw new Error(n + ' contains </script');
function build(withDemo) {
  let out = page.replace('/*@@CORE@@*/', () => core).replace('/*@@SFX@@*/', () => sfx).replace('/*@@PAPER@@*/', () => paper).replace('/*@@APP@@*/', () => app);
  for (const k of ['duel', 'ffa']) {
    const K = k.toUpperCase();
    const f = withDemo ? opt[k] : null;
    const b64 = f ? fs.readFileSync(f).toString('base64').replace(/(.{120})/g, '$1\n') : '';
    const name = f ? '示例 · ' + (k === 'duel' ? '1 对 1 · ' : '4 人混战 · ') + path.basename(f).replace(/\.jsonl(\.gz)?$/, '') : '';
    out = out.replace('@@DEMO_' + K + '_NAME@@', () => name).replace('@@DEMO_' + K + '@@', () => b64);
  }
  return out;
}
const full = build(true), lite = build(false);
fs.writeFileSync(path.join(dir, 'neonhive_viewer.html'), full);
fs.writeFileSync(path.join(dir, 'neonhive_viewer_lite.html'), lite);
console.log('neonhive_viewer.html', (full.length / 1024).toFixed(0) + ' KB;', 'neonhive_viewer_lite.html', (lite.length / 1024).toFixed(0) + ' KB');
