# 霓虹蜂巢（Neon Hive）

六边形地图上的 bot 对战题：抢格子、调兵打仗，兵力越集中损失越小（平方律），地图每 12 回合从最外圈塌掉一圈。1 对 1 最多 120 回合。

![对局片段](media/preview.gif)

- **规则和通信协议**：[docs/题面_霓虹蜂巢.md](docs/题面_霓虹蜂巢.md)（这就是给被测 agent 看的题目）
- **怎么算分**：和五档参考 bot（弱、中、中强、强、顶级）各打 200 局（100 张图，每张图两边各坐一次），五个胜率取平均，0 到 1 分。示例 bot 是 0 分。
- **示例视频**：[1 对 1 顶级档对强档](media/duel_top_vs_strong.mp4)、[4 人混战](media/ffa_4_players.mp4)
- **看回放**：浏览器打开 [viewer/neonhive_viewer.html](viewer/neonhive_viewer.html)，把 `replays/` 里的文件拖进去。说明在 [viewer/README.md](viewer/README.md)。
- **参考 bot 和调参数据**：[DEV_NOTES.md](DEV_NOTES.md)、[reports/测试报告.md](reports/测试报告.md)

```bash
# 公开包（只给被测 agent 这个）
python3 tools/build_public_bundle.py

# 正式得分
python3 hidden/official_score.py --candidate "python3 /绝对路径/bot.py" --jobs 2 --out results/bot.json

# 打一局，存回放
python3 -m neonhive.match --mode duel --seed 7 \
    --bot hidden/refbots/strong.py --bot public/sample_bot/sample_bot.py --replay out/seed7.jsonl.gz
```

完整的使用步骤见[根目录的说明](../README.md)。
