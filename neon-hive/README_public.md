# 霓虹蜂巢（Neon Hive）

六边形地图上的 bot 对战题。

- 题面（规则、协议、评分）：`docs/题面_霓虹蜂巢.md`
- 回放文件格式：`docs/回放格式.md`
- 比赛引擎：`neonhive/`（Python 3.9+，无第三方依赖）
- 公开示例 bot：`public/sample_bot/sample_bot.py`

快速开始：

```bash
python3 -m neonhive.match --mode duel --seed 7 \
    --bot "python3 public/sample_bot/sample_bot.py" \
    --bot "python3 public/sample_bot/sample_bot.py" \
    --replay replays/seed7.jsonl.gz

python3 -m neonhive.evaluate --candidate "python3 my_bot.py" \
    --opponent "python3 public/sample_bot/sample_bot.py" --seeds 1-20 --jobs 2
```
