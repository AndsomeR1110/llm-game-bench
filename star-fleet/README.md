# 星际舰队（Star Fleet）

行星之间连着固定的航道，舰队只能沿航道从一颗星飞到相邻的星。舰队越大飞得越慢，出发时就知道哪一回合落地。行星上的船超过停泊上限会每回合流失一成，囤兵不划算。1 对 1 最多 250 回合。

![对局片段](media/preview.gif)

- **规则和通信协议**：[docs/题面_星际舰队.md](docs/题面_星际舰队.md)（这就是给被测 agent 看的题目，4.3 节有每回合结算的伪代码）
- **怎么算分**：和最强的参考 bot Ultra 打 200 局（100 张图，每张图两边各坐一次），胜率就是得分。胜率到 70% 再和更强的 Max 打 200 局，单独列出。
- **给参赛者的帮手**：起手模板 `public/starter/`、陪练 bot `public/sparring_bot/`（中等强度，对 Ultra 约两成）、可以直接复制进 bot 的 `starfleet/planetsim.py` 和 `starfleet/fleetmath.py`
- **示例视频**：[1 对 1 Ultra 对强档](media/duel_ultra_vs_strong_ko.mp4)（画面里的“顶级档”就是 Ultra）、[4 人混战](media/ffa_4_players.mp4)
- **看回放**：浏览器打开 [viewer/starfleet_viewer.html](viewer/starfleet_viewer.html)，把 `replays/` 里的文件拖进去。说明在 [viewer/README.md](viewer/README.md)。
- **参考 bot 和调参数据**：[DEV_NOTES.md](DEV_NOTES.md)、[reports/平衡测试报告.md](reports/平衡测试报告.md)

```bash
# 公开包（只给被测 agent 这个）
python3 tools/build_public_bundle.py

# 正式得分；到了 70% 线再加 --max
python3 hidden/official_score.py --candidate "python3 /绝对路径/bot.py" --jobs 2 --out results/bot.json

# 打一局，存回放
python3 -m starfleet.match --mode duel --seed 1 \
    --bot public/starter/starter_bot.py --bot public/sparring_bot/sparring_bot.py --replay out/seed1.jsonl.gz
```

完整的使用步骤见[根目录的说明](../README.md)。
