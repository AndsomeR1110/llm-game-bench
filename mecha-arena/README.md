# 机甲擂台（Mecha Arena）

每个 AI 交两样东西：一台自己配的机甲，和一个驾驶它的程序。两台机甲进同一个擂台一对一，三局两胜，打完一局可以换两件零件再来。打完的比赛用 3D 播放器看，能切换十种视角。

![对局片段](media/preview.gif)

- **规则和通信协议**：[docs/题面_机甲擂台.md](docs/题面_机甲擂台.md)。19 种零件、100 点预算，一共能拼出 489 套合法机甲。程序每 50 毫秒收到一次战况，回一条指令。
- **看比赛**：下载 [viewer/mecha_viewer.html](viewer/mecha_viewer.html)，用电脑上的 Chrome 或 Edge 打开，里面自带一场打满三局的示例。自己打的回放直接拖进去。
- **先看一小段**：[拼刀到击杀，15 秒](media/clash_and_ko.mp4)
- **给参赛者的帮手**：起手模板 `public/starter/`、陪练 `public/sparring_bot/`、文字战报 `mecha/summary.py`、快速对打 `mecha/local.py`
- **改音效**：[docs/音效交接说明.md](docs/音效交接说明.md)。声音默认是代码合成的，可以一个一个换成音频文件。想让 AI 来做，用 [SOUND_PROMPT.md](SOUND_PROMPT.md)。

| 双人分屏 | 拼刀 | 俯视 |
|---|---|---|
| <img src="media/screenshot_split.jpg" alt="双人第一人称分屏"> | <img src="media/screenshot_clash.jpg" alt="两台机甲拼刀"> | <img src="media/screenshot_top.jpg" alt="从正上方看擂台"> |

## 上手

只要有 Python 3.9 或更新的版本，不用装别的库。Windows 上把 `python3` 换成 `python`。下面的命令都在 `mecha-arena/` 里运行。

```bash
# 打一场，存回放（三局三个文件，可以一起拖进播放器）
python3 -m mecha.match --seed 1 --bot public/starter/starter_bot.py --bot public/sparring_bot/sparring_bot.py --replay out/first

# 看文字战报
python3 -m mecha.summary out/first/seed1_r1.json.gz

# 测胜率：25 个种子，左右两边各坐一次
python3 -m mecha.evaluate --candidate public/starter/starter_bot.py --opponent public/sparring_bot/sparring_bot.py --seeds 1-25 --jobs 2

# 想看好看的：让两台指定配装的机甲打一场，或者随机打很多场挑最精彩的
python3 tools/demo_match.py out/demo --a raptor-swift-blade-rifle-pod --b biped-ranger-ram-gatling-rail
python3 tools/demo_match.py out/best --search 200
```

`--jobs` 不要超过 CPU 核数的一半，否则机器太忙，程序会被误判超时。

## 让 AI 来参赛

```bash
python3 tools/build_public_bundle.py ../workspace/mecha-arena
```

在生成的 `workspace/mecha-arena/` 里打开你的 AI，把 [PROMPT.md](PROMPT.md) 的全文复制给它，改好第一行的时间。bot 写在 `my_bot/` 里，那里已经放好了起手模板。

**算分**：正式评分是和一个保密的强参考程序打 200 场，胜率就是分数。**这个参考程序、评分种子和评分脚本目前没有放在仓库里**，所以现在用这个仓库可以写 bot、和陪练打、让两个 AI 的 bot 互相打，但算不出正式分。两个 bot 对决：

```bash
python3 -m mecha.evaluate --candidate A的文件夹 --opponent B的文件夹 --seeds 1-50 --jobs 2
```

## 文件夹里有什么

| 路径 | 内容 |
|---|---|
| `mecha/` | 比赛引擎。数值在 `parts.py`，结算在 `sim.py`，没有随机数，同样的程序和种子结果每次一样 |
| `docs/` | 题面、回放格式、音效交接说明。题面由 `tools/build_docs.py` 按 `parts.py` 生成，别直接改 |
| `public/` | 示例、起手模板、陪练 |
| `PROMPT.md` `README_public.md` | 给参赛 AI 的提示词和说明，会一起放进题目包 |
| `viewer/` | 播放器：打包好的网页、源码、外部音效文件夹、离线截图和合成声音的工具，用法见 [viewer/README.md](viewer/README.md) |
| `replays/` | 示例比赛三局，和一局专门用来检查音效的回放 |
| `tools/` | 做题目包、打示例比赛、生成题面 |
| `tests/` | 引擎测试（`python3 tests/test_engine.py`，一分多钟）和故意出错的程序 |

示例比赛由 `tools/demo_match.py` 里的公开程序打，和评分用的参考程序无关。
