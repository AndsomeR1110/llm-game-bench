> 这是开发过程中写的说明，原样保留，里面有参考 bot 的详细数据。文中提到的原始日志、旧版本的存档和试跑记录没有收进这个仓库；展示回放现在在 `replays/`。目录和用法以本目录的 [README.md](README.md) 和根目录的说明为准。

# 星际舰队（Star Fleet）：比赛引擎、参考 bot 和平衡测试

benchmark “赛博斗蛐蛐”的第二道题：行星之间连着固定的航道（像群星的超空间航道），舰队只能沿航道一站一站飞，派兵抢行星。这是第三版规则加超额损耗（引擎 2.1.0）。第二版（行星公转、舰队直飞任意行星）整份留档在 `archive/v2-orbits/`，不再使用。结构和霓虹蜂巢一样（bot 进程协议、限时和备用时间、评测、回放），但评分只和最强的参考 bot（Ultra）打，霓虹蜂巢的文件没有改动。画面（播放器）在 `viewer/`，由另一个任务负责，按 `docs/回放格式.md` 读回放。

## 目录

| 路径 | 内容 | 给参赛 agent？ |
|---|---|---|
| `starfleet/` | 引擎（Python 3.9+，无第三方依赖）：规则 `game.py`、数值 `config.py`、公式 `fleetmath.py`、单颗行星推演 `planetsim.py`（可直接复制进 bot）、地图和航道生成 `mapgen.py`、bot 进程通信 `bots.py`、单局 `match.py`、1 对 1 评测 `evaluate.py`、4 人联赛 `league.py` | 给 |
| `docs/题面_星际舰队.md` | 给参赛 agent 的中文题面 | 给 |
| `docs/回放格式.md` | 回放文件格式（`starfleet-replay/2`，带航道图） | 给 |
| `public/sample_bot/` | 示例 bot（随机往相邻星出兵，很弱） | 给 |
| `public/starter/` | 起手模板：读消息、全图最短路、出错回空指令、计时；示例策略故意很弱 | 给 |
| `public/sparring_bot/` | 陪练 bot：基于 `planetsim.py` 的贪心打法，强度在中档和中强档之间，对 Ultra 约两成 | 给 |
| `README_public.md` | 公开包里的 README | 给 |
| `hidden/refbots/` | **隐藏**：参考 bot。`ultra.py` 是正式评分的对手（和 `top.py` 相同），`max.py` 是更强的 Max；`weak.py` … `strong.py` 是下面四档，只做诊断。参数在 `levels.py`；`trial_core.py` 是试跑时新的 AI agent 写的 bot，Max 用了它的打法 | 不给 |
| `hidden/official_score.py`、`hidden/official_seeds_duel.json` | **隐藏**：正式评分脚本和 100 个正式种子 | 不给 |
| `hidden/tuning/` | **隐藏**：进程内快速对战、调参、风格矩阵、阶梯测试脚本和日志 | 不给 |
| `tests/` | 41 项测试（引擎 38 项，`planetsim.py` 和引擎逐回合对照 3 项）和一组故意出错的 bot | 不给 |
| `reports/平衡测试报告.md` | 平衡测试报告（第三版 + 超额损耗），原始日志在 `reports/raw_decay/`，加损耗前的在 `reports/raw_v3/` | 不给 |
| `tools/build_public_bundle.py` | 只拷公开部分到 `dist/star-fleet-public/`，并检查里面没有提到隐藏内容 | 不给 |
| `archive/v2-orbits/` | 第二版的全部文件（引擎、文档、报告、bot、测试） | 不给 |

## 常用命令（在本目录下）

```bash
# 单局，写回放
python3 -m starfleet.match --mode duel --seed 7 \
    --bot hidden/refbots/strong.py --bot "python3 path/to/agent_bot.py" \
    --replay replays/duel7.jsonl.gz --logs logs/

# 正式得分：对 Ultra，100 张隐藏种子地图 x 2 个座位 = 200 局，得分 = 胜率
# 对 Ultra 胜率 ≥ 70% 时加 --max，再和 Max 打 200 局（单独列出）；加 --ladder 再和下面四档打（只做诊断）
python3 hidden/official_score.py --candidate "python3 path/to/agent_bot.py" --jobs 2 \
    --out results/agent_official.json

# 进程内快速对战（不计时，调参用）：五档循环赛，100 张图
python3 hidden/tuning/matrix.py 100 --start 7001 weak medium upper strong top

# 四种风格互相打、再对中强档和强档
python3 hidden/tuning/matrix.py 50 --start 8001 rush expand turtle sniper upper strong

# 引擎测试、公开包
python3 -m pytest -q tests
python3 tools/build_public_bundle.py
```

`--jobs` 建议不超过 CPU 核数的一半：每局两个 bot 进程，100 毫秒限时按墙钟计。在本项目的共享盘上跑真实进程评测时，当前目录可能在中途失效，导致后面的对局双方都起不来（全是 100:100 平局）；先 `cd` 到本地目录、用绝对路径和 `PYTHONPATH` 就没问题。

## 参考 bot

| 档位 | 打法 | 赢下一档（100 张图 x 2） |
|---|---|---|
| 1 弱 | 贪心：往相邻的、打得过的星派船，多余的船往前线挪 | – |
| 2 中 | 完整 bot（未调参），每回合最多 2 条指令 | 赢弱 98% |
| 3 中强 | 完整 bot，加损耗以后调过参数（`levels.py` 的 `ace`）：算落地兵力和损耗、防守、多星合击、沿航道送兵 | 赢中 78% |
| 4 强 | 中强档加 2 回合前瞻（试 3 套打法） | 赢中强 68.5% |
| 5 顶级 | 中强档加 10 回合前瞻（试 3 套打法），真实进程每回合中位约 27 毫秒 | 赢强 66% |

**正式评分只用 Ultra**（就是上表的顶级）。**Max** 是更强的一档，只有参赛 bot 对 Ultra 的胜率达到 70%（200 局得 140 分及以上）时才拿它测，`official_score.py` 会在结果里标出 `max_line_cleared`：Max 在 Ultra 的前瞻里多加一套方案，即试跑时新的 AI agent 写的 bot 这回合的出兵（`trial_core.py`），和 Ultra 原来的 3 套方案一起往后推 10 回合，选得分差最好的。正式 100 张隐藏图、真实进程：Max 赢 Ultra 92%、赢试跑 bot 89%，0 超时，每回合中位约 43 毫秒。下面四档只用来诊断。

加了超额损耗以后，零交火、长时间不打的局基本没有了，但高两档之间仍有约 77% 的局打满 250 回合按得分定胜负：现在是一直在打、谁也打不垮谁，不是僵持。详见报告第 3、6 节。

都是确定性的，同一局面同一输出。详细数据和取舍见 `reports/平衡测试报告.md`。

## 规则数值

全部在 `starfleet/config.py`。相对第二版：去掉公转和直线飞行，加航道网（每星 2–4 条、不交叉、中心对称、两家母星之间至少 3 条不共用行星的路、要塞偏向咽喉）；舰队只能飞到相邻星，航行回合 = 航道长度 ÷ 速度向上取整；同一条航道上迎面相遇的敌对舰队交战；舰队最高速度 5 → 6；每回合指令上限 8 → 12；加超额损耗（造船之后，行星上超过停泊上限的船每回合损失一成，向上取整；中立星和飞行中的舰队不损耗）。行星种类、中立守军（12/28/48）、产量、上限、登陆结算、得分和碾压判胜不变。理由见报告。
