# 机甲擂台 · 3D 回放播放器

用电脑上的 Chrome 或 Edge 打开 `mecha_viewer.html` 就能看，不用联网。里面自带一场打满三局的示例，播完一局自动接下一局。自己打的回放（`.json.gz`）拖进窗口就能看，一场三局可以一起拖。

## 视角和操作

| 按键 | 作用 |
|---|---|
| 1 到 9、0，或下面一排按钮 | 切换视角：自动导播、两台机甲各自的跟随和第一人称、双人分屏、环绕、俯视、跟导弹、自由镜头 |
| 空格 | 播放 / 暂停 |
| J | 倒放 |
| , 和 . | 上一帧 / 下一帧 |
| ← → | 前后跳 1 秒（按住 Shift 跳 5 秒） |
| ↑ ↓ | 调速度 |
| H | 精彩时刻列表 |
| P | 拍照模式：调焦距、景深，存图 |
| M | 声音开关 |
| U | 隐藏全部界面 |
| F | 全屏 |

配乐、解说字幕和自动剪辑只在“自动导播”里有。别的视角只有音效和观众声。画面卡就把画质调低。

## 改完重新打包

要有 Node 20 以上。在这个文件夹里运行：

```bash
npm install
npm run build          # 用示例三局重新打包 mecha_viewer.html
```

换成自己的回放：`node tools/build.mjs 第一局.json.gz,第二局.json.gz 我的播放器.html`

改音效不用碰代码，见 [../docs/音效交接说明.md](../docs/音效交接说明.md)。

`npm install` 会顺便尝试装几个可选的库，只有离线截图、出视频和自动测试才用得到。它们在有的电脑上装不上，不影响打包和音效工具。

## 源码

| 文件 | 内容 |
|---|---|
| `src/core.js` | 读回放，算任意时刻的状态 |
| `src/mech.js` `src/kit.js` | 机甲外形 |
| `src/anim.js` `src/rigid.js` | 动作、残骸 |
| `src/arena.js` `src/fx.js` `src/post.js` | 擂台、特效、后期 |
| `src/cams.js` | 各种机位和自动导播 |
| `src/hud.js` | 画面上的比分、血条、字幕 |
| `src/sfx.js` `src/soundlist.js` | 声音和音效清单 |
| `src/app.js` `src/page.html` | 网页交互 |
| `src/audition.js` `src/audition.html` | 音效试听页 |
| `sounds/` | 外部音效文件，空着就全部用合成音 |
| `fonts/` | 画面上用到的字，来源和许可见 `fonts/LICENSE.md` |

| 工具 | 用途 | 要不要显卡环境 |
|---|---|---|
| `tools/build.mjs` | 打包播放器 | 不要 |
| `tools/sounds.mjs` | 音效检查、导出、试听页 | 不要 |
| `tools/audio.mjs` | 合成一局的整段声音 | 不要 |
| `tools/smoke.mjs` | 不开浏览器，把播放器的每个按钮点一遍 | Linux 加 Xvfb |
| `tools/render.mjs` `tools/stills.mjs` | 离线渲染画面、截图 | Linux 加 Xvfb |
| `tools/fonts.sh` | 画面上加了新的中文以后，重新挑字 | 不要，要 Python 的 fonttools |
