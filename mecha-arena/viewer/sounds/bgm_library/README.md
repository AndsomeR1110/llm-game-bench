# 机甲擂台 BGM 原始母带与扩展曲库（Google AI Studio / Lyria）

本目录保存通过 Google AI Studio（Lyria）生成的全部 **7 首完整原轨**，用于项目内归档、后期重新裁切及未来新场景扩展（`tools/soundset.mjs` 仅扫描上一级 `sounds/` 目录，本子目录不会打进 `mecha_viewer.html` 体积，也不会干扰 `sounds:check`）。

| 原始文件 | 时长 | BPM / 风格 | 当前用途 |
|---|---:|---|---|
| `Apex Arena.mp3` | 131.5s | 140 BPM，史诗竞技场渐强与爆发 | 已裁取 `70.70s–82.75s` 作为 **`music_intro.mp3`**（12.05s 战前递进） |
| `Chrome Vanguard.mp3` | 110.0s | 140 BPM，干净工业机甲脉冲（高频留空） | 已裁取 `0.065s` 起 32 小节无缝循环作为 **`music_fight.mp3`**（54.86s） |
| `Titan Down.mp3` | 110.1s | 70 BPM 半速重型心跳与空旷金属混响 | 已裁取 `0.00s–6.86s` 4 小节纯低鼓心跳无缝循环作为 **`music_replay.mp3`**（6.86s） |
| `Victory Fanfare.mp3` | 30.1s | D 大调英雄铜管与合成胜利和弦 | 已裁取 `20.88s–27.60s` 作为 **`music_result.mp3`**（6.72s 结算定音） |
| `Steel Vanguard.mp3` | 137.9s | 140 BPM，高燃决胜局/Boss 战主旋律 | **备用扩展 #1**（后续决胜局 / 残血高潮 / 替代主战 BGM） |
| `Tactical Briefing.mp3` | 162.9s | 95 BPM，冷静科幻机库与战术简报脉冲 | **备用扩展 #2**（后续选人 / 配装 / 机库界面 BGM） |
| `Reactor Shutdown.mp3` | 18.9s | 阴沉失电、反应堆熄火低频收尾 | **备用扩展 #3**（后续败北 / 平局 / 损毁结算收尾） |
