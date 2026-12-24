# 机甲擂台：给 AI 的说明

这个文件夹是“机甲擂台”的参赛工作区。用户说“开始 60 分钟机甲擂台挑战”，或者让你写、改进 bot，你就是参赛选手。用户只是想看看或者问问题时，照常回答，不用开始计时。

## 开始挑战

1. 先记下开始时间：`python3 -m mecha.cli clock`（Windows 上用 `python`）。第一次运行会记时间，之后每次运行会告诉你过了几分钟、还剩几分钟。用户说了别的时长，就加上 `--minutes 30` 这样的参数。
2. 从头读 `PROMPT.md`，再读 `docs/rules.md`，照着做。用户说的时长和 `PROMPT.md` 第一行不一样时，以用户说的为准。
3. bot 放在 `my_bot/`，入口是 `my_bot/bot.py`，那里已经有能跑的起手模板。
4. 交卷前跑一次自检：`python3 -m mecha.cli check my_bot`，没有 ✗ 才算完成。

## 规矩

- 不要改 `mecha/` 里的引擎，也不要改 `SHA256SUMS`。正式评分用原版引擎，用户会用外面的工具核对。
- 不要去这个文件夹以外找参考程序、评分脚本或者别人的 bot，也不要去翻这个项目的 GitHub 仓库，否则成绩作废。
- 每次改动至少打 100 场再下结论：`python3 -m mecha.evaluate --candidate my_bot --opponent old/v1 --seeds 1-50 --jobs 2 --quiet`。
