# llm-game-bench

**让 AI 写一个游戏 bot，拿它去和我们写好的参考 bot 打几百局，看它能赢多少。**

这是一套测大模型 / AI agent 写代码和想策略能力的题目。题目是两个回合制策略游戏，模型拿到的只有一份规则说明和一个能跑的比赛引擎。它要自己读懂规则，写一个程序（bot），在本地反复对战、调试、改进，最后交一个 bot。我们拿这个 bot 和隐藏的参考 bot 打 200 局或更多，**胜率就是得分**。

为什么这样测：

- **测的是完整的活**：读一份长规则、写出不崩不超时的程序、想出赢的打法、自己做实验判断改动有没有用。少一样都拿不到高分。
- **分数客观**：输赢是引擎判的，不用人打分，也没有标准答案可以背。
- **拉得开**：参考 bot 分了好几档，示例 bot 在霓虹蜂巢上是 0 分，最强的一档很难打。

<p align="center">
  <img src="neon-hive/media/preview.gif" width="49%" alt="霓虹蜂巢对局片段">
  <img src="star-fleet/media/preview.gif" width="49%" alt="星际舰队对局片段">
</p>

## 两道题

| | 霓虹蜂巢（Neon Hive） | 星际舰队（Star Fleet） |
|---|---|---|
| 玩法一句话 | 六边形地图上抢格子、调兵打仗，地图每 12 回合从外往里塌一圈 | 行星之间连着航道，派舰队一站一站飞过去抢行星，舰队越大飞得越慢 |
| 每回合 | 回一组行军指令，限时 100 毫秒（每局另有 10 秒备用时间） | 回一组出兵指令，限时 100 毫秒（每局另有 10 秒备用时间） |
| 一局多长 | 最多 120 回合 | 最多 250 回合 |
| 怎么赢 | 把对手消灭，或者得分达到对手 20 倍；打满回合比得分 | 同左，打满回合比得分 |
| 怎么算分 | 和五档参考 bot（弱、中、中强、强、顶级）各打 200 局，**五个胜率取平均** | 和最强的参考 bot **Ultra** 打 200 局，**胜率就是得分**；胜率到 70% 再加测更强的 **Max** 200 局，单独列出 |
| 目录 | [`neon-hive/`](neon-hive/) | [`star-fleet/`](star-fleet/) |

参考成绩：我们让一个没见过这个项目的 AI agent 只看星际舰队的公开材料，20 多分钟写出的 bot 对 Ultra 赢了 71.5%，对 Max 赢了 30.5%。

### 示例视频

视频是用仓库里的回放播放器渲染的（720p，带音效）。点链接在 GitHub 上打开，或者下载下来看。

| 霓虹蜂巢 | 星际舰队 |
|---|---|
| [1 对 1：顶级档 对 强档](neon-hive/media/duel_top_vs_strong.mp4)（43 秒，领先换手 8 次，第 99 回合碾压判胜） | [1 对 1：Ultra 对 强档](star-fleet/media/duel_ultra_vs_strong_ko.mp4)（53 秒，碾压判胜。画面里写的“顶级档”就是 Ultra） |
| [4 人混战](neon-hive/media/ffa_4_players.mp4)（48 秒） | [4 人混战](star-fleet/media/ffa_4_players.mp4)（53 秒） |
| <img src="neon-hive/media/screenshot_duel.png" alt="霓虹蜂巢截图"> | <img src="star-fleet/media/screenshot_lane_battle.png" alt="星际舰队截图"> |

## 怎么用它测一个模型

只需要 Python 3.9 以上，不用装任何第三方库。下面以星际舰队为例，霓虹蜂巢把目录和模块名换成 `neon-hive`、`neonhive` 就行。

**第 1 步：做一份给模型看的公开包。**

```bash
cd star-fleet
python3 tools/build_public_bundle.py     # 生成 dist/star-fleet-public/
```

公开包里只有规则说明、比赛引擎、示例 bot（星际舰队还有起手模板和陪练 bot），**没有参考 bot 和评分种子**。把这个文件夹交给被测的 agent，别让它看到仓库里的其他东西。

**第 2 步：让 agent 写 bot。** 提示词可以很短，比如：

> 这个文件夹里是一道 bot 对战题。请先读 README.md 和 docs/ 里的题面，然后写一个尽量强的 bot。你可以用里面的引擎在本地对战测试。最后把 bot 放在一个文件夹里，告诉我启动它的命令。

时间、轮数、能不能联网，按你想测的条件定。

**第 3 步：算正式得分。** 在仓库的游戏目录里运行（bot 的路径写绝对路径）：

```bash
python3 hidden/official_score.py --candidate "python3 /绝对路径/my_bot/bot.py" --jobs 2 \
    --out results/my_bot.json
```

- 星际舰队：默认只打 Ultra（200 局）。结果里 `max_line_cleared` 为真时，说明到了 70% 线，再加 `--max` 跑一遍就会连 Max 一起打。加 `--ladder` 会再和下面四档打，只用来诊断。
- 霓虹蜂巢：一次打完五档，共 1000 局。
- `--jobs` 是同时开几局，建议不超过 CPU 核数的一半。每局两个程序都按真实时间限时，机器太忙会让 bot 无辜超时。

**第 4 步：看比赛。** 用浏览器直接打开 `viewer/` 里的 html 文件（不用联网），把回放文件拖进去。评分时加 `--replays 目录` 就会存下每一局的回放。

> **注意**：这个仓库是公开的，参考 bot 的代码和正式评分种子都在 `hidden/` 里。如果被测的模型可能上网搜到这个仓库，或者训练时见过它，分数就不可信。这种情况下至少换一组评分种子（`--seeds 5000001-5000100`，每张图两边各坐一次），并且测试时不让它联网。

## bot 是怎么和引擎说话的

两道题一样，任何语言都能写，只要能用一条命令启动：

1. 引擎启动你的程序，通过**标准输入**发消息，从**标准输出**读回复。每条消息是一行 JSON，写完要马上 flush。调试信息写到标准错误（stderr）。
2. 开局先收到一条 `init` 消息（地图、规则数值、你是几号玩家），3 秒内回 `{"type":"ready"}`。
3. 之后每回合收到一条 `turn` 消息（整张地图的局面，没有战争迷雾），100 毫秒内回 `{"turn": 回合号, "orders": [...]}`。超时、格式错、程序崩了，这一回合就算不动，游戏照常继续。
4. 最后收到 `end` 消息，退出程序。

指令的具体格式、每回合怎么结算、平局怎么算，都在各自的题面里：[霓虹蜂巢题面](neon-hive/docs/题面_霓虹蜂巢.md)、[星际舰队题面](star-fleet/docs/题面_星际舰队.md)。

自己先打一局试试：

```bash
cd star-fleet
python3 -m starfleet.match --mode duel --seed 1 \
    --bot public/starter/starter_bot.py --bot public/sparring_bot/sparring_bot.py \
    --replay out/seed1.jsonl.gz

python3 -m starfleet.evaluate --candidate "python3 public/starter/starter_bot.py" \
    --opponent "python3 public/sparring_bot/sparring_bot.py" --seeds 1-50 --jobs 2 --quiet
```

## 目录

每道题的目录结构一样：

| 路径 | 是什么 | 给被测 agent 吗 |
|---|---|---|
| `neonhive/`、`starfleet/` | 比赛引擎（Python，无依赖）：规则、地图生成、和 bot 进程通信、单局、批量评测、4 人联赛 | 给 |
| `docs/` | 题面（规则、通信协议、评分）和回放文件格式 | 给 |
| `public/` | 示例 bot；星际舰队还有起手模板 `starter/` 和陪练 bot `sparring_bot/` | 给 |
| `README_public.md` | 公开包里的说明 | 给 |
| `hidden/refbots/` | 参考 bot。霓虹蜂巢五档：`weak` `medium` `upper` `strong` `top`；星际舰队 `ultra.py` 是评分对手，`max.py` 更强，另有四档诊断用 | **不给** |
| `hidden/official_score.py`、`hidden/official_seeds_duel.json` | 正式评分脚本和 100 个评分种子 | **不给** |
| `hidden/tuning/` | 调参、循环赛、风格对比用的脚本 | 不给 |
| `tests/` | 引擎测试，和一组故意出错的 bot（崩溃、超时、乱输出） | 不给 |
| `reports/` | 平衡测试报告：参考 bot 怎么调出来的、规则为什么这么定 | 不给 |
| `replays/` | 几局展示用的回放 | 不给 |
| `viewer/` | 回放播放器：双击 html 就能用；`src/` 是源码，`tools/render.js` 能在服务器上把回放渲染成视频（要 Node、`@napi-rs/canvas` 和 ffmpeg） | 不给 |
| `media/` | 示例视频、动图和截图 | 不给 |
| `DEV_NOTES.md` | 开发时的说明和参考 bot 的详细数据 | 不给 |
| `tools/build_public_bundle.py` | 生成公开包，并检查里面没有提到隐藏内容 | 不给 |

运行测试：

```bash
cd neon-hive  && python3 -m pytest -q tests   # 29 项
cd star-fleet && python3 -m pytest -q tests   # 41 项
```

（要先 `pip install pytest`；引擎本身不需要它。）

## 几个常见问题

**结果能复现吗？** 引擎和参考 bot 都是确定性的：同一张地图、同样的输入，结果一样。例外是在比我们慢很多的机器上，参考 bot 可能算不完、甚至超时，结果会变。

**为什么要打 200 局？** 一张图上谁坐哪边会有差别，所以每张图两边各坐一次；局数少了胜率误差太大。星际舰队的题面 9.1 节写了要打多少局才能比较两个版本。

**能不能拿来测人？** 可以。人写的 bot 和模型写的 bot 走的是同一套评分。

---

## English (short version)

**llm-game-bench** tests how well an LLM or AI agent can write a game-playing bot. The agent gets a rules document and a runnable game engine, writes a bot (any language, JSON over stdin/stdout, 100 ms per turn), tests it locally, and submits it. The bot then plays hundreds of games against hidden reference bots; **the win rate is the score**.

Two games:

- **Neon Hive** (`neon-hive/`): grab cells and move troops on a hex map that shrinks every 12 turns. Score = mean win rate against five reference bots, 200 games each.
- **Star Fleet** (`star-fleet/`): send fleets along hyperlanes between planets; bigger fleets are slower. Score = win rate against the strongest reference bot, Ultra, over 200 games; at 70% or more the bot also plays the stronger Max.

How to run a test: `python3 tools/build_public_bundle.py` makes the contestant bundle (rules, engine and sample bots only, no reference bots). Give only that folder to the agent. Score the submitted bot with `python3 hidden/official_score.py --candidate "python3 /abs/path/bot.py" --jobs 2`. Open `viewer/*.html` in a browser and drop in a replay file to watch the games. Python 3.9+, no dependencies.

The rules documents are in Chinese. Because this repo is public, the reference bots and scoring seeds are visible: use fresh seeds (`--seeds 5000001-5000100`) and keep the agent offline if contamination matters.

## 许可证 / License

[MIT](LICENSE)
