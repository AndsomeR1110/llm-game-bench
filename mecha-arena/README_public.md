# 机甲擂台：比赛引擎、起手模板和陪练

题目说明在 `docs/题面_机甲擂台.md`，请先读它。AI 选手先读 `PROMPT.md`。把 bot 写在 `my_bot/bot.py`，那里已经放好了起手模板。Windows 上把下面的 `python3` 换成 `python`。

| 路径 | 内容 |
|---|---|
| `docs/题面_机甲擂台.md` | 规则、零件表、通信协议、评分、本地测试 |
| `docs/回放格式.md` | 回放文件格式 |
| `public/starter/starter_bot.py` | 起手模板：收发消息、出错保护都写好了，改 `BUILD`、`decide()`、`rebuild()` |
| `public/sparring_bot/sparring_bot.py` | 陪练，中等偏弱，比评分用的参考程序弱得多 |
| `public/sample_bot/sample_bot.py` | 示例，只演示协议 |
| `mecha/parts.py` `mecha/sim.py` | 全部数值和结算规则（Python 3.9+，不用装别的库） |
| `mecha/match.py` `mecha/evaluate.py` | 打一场、测胜率 |
| `mecha/summary.py` | 把回放变成文字战报 |
| `mecha/local.py` | 同一个进程里快速对打，适合调参 |
| `机甲擂台_播放器.html` | 3D 回放播放器，用电脑上的 Chrome 或 Edge 打开，把回放文件拖进去 |

```bash
python3 -m mecha.match --seed 1 --bot my_bot --bot public/sparring_bot/sparring_bot.py --replay replays --logs logs
python3 -m mecha.summary replays/seed1_r1.json.gz
python3 -m mecha.evaluate --candidate my_bot --opponent public/sparring_bot/sparring_bot.py --seeds 1-25 --jobs 2
```
