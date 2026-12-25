# 音频许可说明 · 音效 elevenlabs.io · 配乐 Google Lyria

**这里的音频不适用本仓库的 MIT 许可证，只能非商用。**

This audio is **not** covered by the repository's MIT license. Non-commercial use only. Sound effects: elevenlabs.io (free plan). Music: Google AI Studio / Lyria.

## 哪些东西算在内

- 本文件夹里的全部 `.wav` 和 `.mp3`，包括 `bgm_library/`。
- 打包进 `viewer/mecha_viewer.html` 的同一批音频，以及下载包里的 `viewer.html`。
- `media/clash_and_ko.mp4` 的声音。

代码不在此列，仍按 [MIT](../../../LICENSE) 授权。字体见 [../fonts/LICENSE.md](../fonts/LICENSE.md)。

## 从哪里来，能怎么用

| 音频 | 来源 | 使用条件 |
|---|---|---|
| 53 个音效（`.wav`） | ElevenLabs Sound Effects v2，免费档生成 | 不能用于任何商业用途。非商用分享时要署名，标题里写上 `elevenlabs.io` |
| 7 首配乐（`music_*.mp3`）和 `bgm_library/` 曲库 | Google AI Studio / Lyria 生成，带 SynthID 水印 | 按 Google 的条款使用，本仓库不转授任何权利 |

每个文件的提示词、后期和日期登记在 [CREDITS.md](CREDITS.md)。

以上只是说明来源和限制，不是授权书。具体能不能用、怎么用，以 ElevenLabs 和 Google 现行条款为准。

## 想商用，或者想要一份干净的 MIT 版本

不带音频文件重新打包就行，声音全部换成代码现场合成，不含这里的任何文件：

```bash
cd viewer
npm install
node tools/build.mjs ../replays/demo_r1.json.gz,../replays/demo_r2.json.gz,../replays/demo_r3.json.gz mecha_viewer.html --synth
```
