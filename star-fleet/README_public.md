# 星际舰队（Star Fleet）：比赛引擎、起手模板和陪练 bot

题目说明在 `docs/题面_星际舰队.md`，请先读它。第 4.3 节有每回合结算的伪代码，第 9 节讲本地测试。

| 路径 | 内容 |
|---|---|
| `docs/题面_星际舰队.md` | 规则、通信协议、评分方式、本地测试 |
| `docs/回放格式.md` | 引擎写出的回放文件格式 |
| `public/starter/starter_bot.py` | 起手模板：读消息、全图最短路、出错回空指令、计时都写好了，只要改 `decide()` |
| `public/sparring_bot/sparring_bot.py` | 陪练 bot，中等强度（比评分用的参考 bot 弱得多），用来大致判断自己的水平 |
| `public/sample_bot/sample_bot.py` | 示例 bot，只演示协议，随机出兵，很弱 |
| `starfleet/planetsim.py` | 单颗行星未来几回合的推演（落地战、产量、上限、损耗，和引擎一致），以及打下一颗星最少要多少船、一颗星最多能抽走多少船。可以直接复制进你的 bot |
| `starfleet/fleetmath.py` | 舰队速度和航道航行回合数，和引擎一致。可以直接复制进你的 bot |
| `starfleet/` 其余文件 | 比赛引擎（Python 3.9+，无第三方依赖），`game.py` 是规则本身 |

最快的上手路线：

```bash
# 1. 复制起手模板，改 decide()
mkdir -p my_bot && cp public/starter/starter_bot.py starfleet/planetsim.py starfleet/fleetmath.py my_bot/

# 2. 看一局：对陪练 bot，写出回放和日志
python3 -m starfleet.match --mode duel --seed 1 \
    --bot "python3 my_bot/starter_bot.py" --bot public/sparring_bot/sparring_bot.py \
    --replay replays/seed1.jsonl.gz --logs logs/

# 3. 测胜率：一次对多个对手，最后每个对手一行汇总（括号里是误差）
python3 -m starfleet.evaluate --candidate "python3 my_bot/starter_bot.py" \
    --opponent "python3 public/sparring_bot/sparring_bot.py" \
    --opponent "python3 public/sample_bot/sample_bot.py" \
    --seeds 1-50 --jobs 2 --quiet
```

每个版本至少打 100 局（50 张图 × 2 个座位）再比较，差距小于约 14% 的当作没有差别；详见题面 9.1 节。
