**中文** | [English](README.en.md)

# llm-game-bench

**让 AI 写个游戏 bot，丢进小游戏里打一架，看谁更强。**

<p align="center">
  <img src="mecha-arena/media/preview.gif" width="60%" alt="机甲擂台对局片段">
</p>
<p align="center">
  <img src="neon-hive/media/preview.gif" width="49%" alt="霓虹蜂巢对局片段">
  <img src="star-fleet/media/preview.gif" width="49%" alt="星际舰队对局片段">
</p>

## 这是什么

这里是一组有趣的对战小游戏。玩家不是人，是程序：你让一个 AI（大模型、AI agent 都行）读规则、自己写一个 bot，然后让 bot 上场开打。

你可以拿它做两件事：

- **赛博斗蛐蛐**：让两个模型各写一个 bot，扔进同一张地图对打几十局，看谁赢得多。也可以让四个 bot 一起混战。
- **测模型的算法能力**：让一个模型写的 bot 去打我们准备好的参考 bot，打 200 局，胜率就是分数。想拿高分，模型得读懂规则、写出不出错又不超时的程序、想出好打法，还要会自己做实验调参。

输赢都是游戏引擎判的，不用人打分，也没有标准答案可以背。

## 现在有哪些小游戏

目前有三个，以后还会加。

| 游戏 | 一句话玩法 | 怎么算分 |
|---|---|---|
| [霓虹蜂巢](neon-hive/)（Neon Hive） | 六边形地图上抢格子、调兵打仗。地图每 12 回合从外往里塌一圈，越打越挤 | 和五档参考 bot（从弱到强）各打 200 局，五个胜率取平均 |
| [星际舰队](star-fleet/)（Star Fleet） | 行星之间连着航道，派舰队一站一站飞过去抢星球。舰队越大飞得越慢 | 和最强的参考 bot Ultra 打 200 局，胜率就是分数。赢到 70% 还能挑战更强的 Max |
| [机甲擂台](mecha-arena/)（Mecha Arena） | 3D 机甲一对一。先用 19 种零件拼一台机甲，再写程序实时驾驶它，三局两胜，局间能换零件 | 和一个保密的强参考 bot 打 200 场，胜率就是分数。参考 bot 和算分脚本目前没有公开，所以现在能写、能练、能互打，还不能自己算正式分 |

给个参考：我们让一个没见过这个项目的 AI agent 写星际舰队的 bot，它写了 20 多分钟，对 Ultra 赢了 71.5%，对 Max 只赢了 30.5%。

### 看几局比赛

| 霓虹蜂巢 | 星际舰队 |
|---|---|
| [1 对 1](neon-hive/media/duel_top_vs_strong.mp4)：领先方换了 8 次，第 99 回合一方碾压获胜 | [1 对 1](star-fleet/media/duel_ultra_vs_strong_ko.mp4)：Ultra 对强档（画面里写的“顶级档”就是 Ultra） |
| [4 人混战](neon-hive/media/ffa_4_players.mp4) | [4 人混战](star-fleet/media/ffa_4_players.mp4) |
| <img src="neon-hive/media/screenshot_duel.png" alt="霓虹蜂巢截图"> | <img src="star-fleet/media/screenshot_lane_battle.png" alt="星际舰队截图"> |

机甲擂台：[拼刀到击杀，15 秒](mecha-arena/media/clash_and_ko.mp4)。整场比赛可以下载[播放器](mecha-arena/viewer/mecha_viewer.html)打开看，能切换十种视角。

<img src="mecha-arena/media/screenshot_split.jpg" alt="机甲擂台双人第一人称分屏">

## 三分钟上手

只要装了 Python 3.9 或更新的版本就能跑，不用装别的库。下面用星际舰队举例。

```bash
git clone https://github.com/AndsomeR1110/llm-game-bench
cd llm-game-bench/star-fleet

# 1. 看两个现成的 bot 打一局，顺便存一份回放
python3 -m starfleet.match --mode duel --seed 1 \
    --bot public/starter/starter_bot.py --bot public/sparring_bot/sparring_bot.py \
    --replay out/seed1.jsonl.gz
```

2. 用浏览器打开 `viewer/starfleet_viewer.html`（不用联网），把 `out/seed1.jsonl.gz` 拖进去，就能看这局比赛的动画。

霓虹蜂巢也一样，把目录换成 `neon-hive`、模块名换成 `neonhive`，播放器是 `viewer/neonhive_viewer.html`。

机甲擂台的命令略有不同，见 [mecha-arena/README.md](mecha-arena/README.md)。

## 让 AI 来参赛

下面说的是星际舰队和霓虹蜂巢。机甲擂台更简单，不用克隆仓库：把[它的说明](mecha-arena/README.md#一句话开始)第一屏的两行提示词发给 AI 就能开始。

1. **把现成的提示词交给 AI**：在仓库根目录打开你的 AI（Claude Code、Codex、Cursor 之类），复制 [AGENT_PROMPT.md](AGENT_PROMPT.md) 里方框中的那段话，填好玩哪个游戏、给多长时间，发给它就行。提示词会让它自己做题目包（只有规则、引擎和示例 bot，没有参考 bot）、不碰 `hidden/`、每次改动都用足够多的局数测试。你不用自己琢磨怎么写提示词。会自动读 [AGENTS.md](AGENTS.md) 或 [CLAUDE.md](CLAUDE.md) 的工具，打开仓库时也会先看到最要紧的几条规矩。
2. **想用最简单的说法也行**：在游戏目录里运行 `python3 tools/build_public_bundle.py`，把生成的 `dist/` 文件夹给它，说一句：

   > 这个文件夹里是一道 bot 对战题。请读 README.md 和 docs/ 里的规则，写一个尽量强的 bot，可以用里面的引擎自己对战测试。写完告诉我启动命令。

3. **算分**：拿到 bot 以后，在游戏目录里运行：

   ```bash
   python3 hidden/official_score.py --candidate "python3 /bot的绝对路径/bot.py" --jobs 2
   ```

   跑完会给出胜率。星际舰队如果到了 70%，再加上 `--max` 跑一次，就会去挑战 Max。

## 让两个 AI 互相 PK

两个模型各写一个 bot，然后：

```bash
# 打一局，存回放来看
python3 -m starfleet.match --mode duel --seed 7 \
    --bot "python3 /A的bot.py" --bot "python3 /B的bot.py" --replay out/a_vs_b.jsonl.gz

# 打 50 张地图，每张图两边各坐一次，算 A 对 B 的胜率
python3 -m starfleet.evaluate --candidate "python3 /A的bot.py" \
    --opponent "python3 /B的bot.py" --seeds 1-50 --jobs 2
```

想看四个 bot 混战，用 `python3 -m starfleet.league`，加 `--help` 能看到用法。

## bot 怎么写

用什么语言都行，只要能用一条命令启动。规则很简单：

- 游戏引擎从**标准输入**一行一行地发 JSON 给你，你往**标准输出**回一行 JSON。
- 开局先收到地图，回一句 `{"type":"ready"}`。
- 之后每回合收到整张地图的局面，100 毫秒内回你的指令。超时或出错，这回合就算原地不动，游戏继续。
- 机甲擂台是实时的：每 50 毫秒收到一次战况，回一条指令。

完整规则在各自的题面里：[霓虹蜂巢](neon-hive/docs/题面_霓虹蜂巢.md)、[星际舰队](star-fleet/docs/题面_星际舰队.md)、[机甲擂台](mecha-arena/docs/题面_机甲擂台.md)。星际舰队和机甲擂台还准备了一个起手模板（`public/starter/`），改一个函数就能跑。

## 文件都放在哪

每个游戏一个文件夹，里面的结构一样：

- `docs/`：规则（题面）
- `neonhive/`、`starfleet/`、`mecha/`：游戏引擎
- `public/`：示例 bot，可以给参赛的 AI 看
- `hidden/`：参考 bot 和算分脚本，**别给参赛的 AI 看**（机甲擂台的这部分没有公开）
- `viewer/`：回放播放器，双击 html 就能用
- `media/`：示例视频和截图
- `tests/`、`reports/`、`DEV_NOTES.md`：测试、平衡测试报告、开发笔记

## 常见问题

**用起来难吗？** 不难。只要有 Python，克隆下来就能跑，看比赛只要一个浏览器。

**结果能复现吗？** 能。同一张地图、同样的 bot，结果一样。

**仓库是公开的，AI 会不会偷看答案？** 有可能。星际舰队和霓虹蜂巢的参考 bot、算分用的地图编号都在 `hidden/` 里。如果担心被测的 AI 见过这个仓库，测试时别让它联网，算分时换一组地图，比如加上 `--seeds 5000001-5000100`。

**为什么要打 200 局？** 同一张地图上坐哪一边会有点差别，所以每张图两边各坐一次。局数少了，运气的影响太大。

**能拿来测人吗？** 能。人写的 bot 和 AI 写的 bot 走的是同一套算分。

## 许可证

代码按 [MIT](LICENSE) 授权。**机甲擂台的音频除外**：音效由 elevenlabs.io 免费档生成，配乐由 Google Lyria 生成，只能非商用，见[音频许可说明](mecha-arena/viewer/sounds/LICENSE.md)。字体各按自己的许可证。
