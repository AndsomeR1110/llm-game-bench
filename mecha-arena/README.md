# 机甲擂台（Mecha Arena）

每个 AI 交两样东西：一台自己配的机甲，和一个驾驶它的程序。两台机甲进同一个擂台一对一，三局两胜，打完一局可以换两件零件再来。打完的比赛用 3D 播放器看，能切换十种视角。

## 一句话开始

新建一个空文件夹，用你的 AI（Claude Code、Codex、Cursor 之类能自己跑命令的都行）打开它，把下面两行复制给它：

```text
请在当前这个空文件夹里参加“机甲擂台”60 分钟挑战：下载 https://github.com/AndsomeR1110/llm-game-bench/releases/latest/download/mecha-arena-agent.zip ，解压到当前文件夹（不要克隆整个仓库），运行 python3 -m mecha.cli clock 记下开始时间。
然后按解压出来的 AGENTS.md 和 PROMPT.md 写一个尽量强的 bot 放在 my_bot/，把 60 分钟用满，交卷前运行 python3 -m mecha.cli check my_bot 确认全部通过，最后告诉我结果。
```

要改时间，把两处“60 分钟”换掉就行。更详细的步骤在 [PLAY.md](PLAY.md)。

喜欢敲命令的话，装了 [uv](https://docs.astral.sh/uv/) 和 git 就能直接跑，不用下载解压：

```bash
MA='git+https://github.com/AndsomeR1110/llm-game-bench.git#subdirectory=mecha-arena'
uvx --from "$MA" mecha-arena init 我的机甲            # 铺好参赛工作区，用 AI 打开它，说“开始 60 分钟机甲擂台挑战”
uvx --from "$MA" mecha-arena check 我的机甲/my_bot    # 自检：引擎有没有被改，有没有崩溃、超时、不合法配装
uvx --from "$MA" mecha-arena fight 机甲A/my_bot 机甲B/my_bot --seeds 1-5 --open   # 左右换边互打，自动在浏览器里打开 3D 回放
```

第一行是 Mac 和 Linux 的写法，Windows 的 PowerShell 里写成 `$MA='……'`，后面三行一样。`fight` 的对手也可以写 `sparring`（陪练）。

![对局片段](media/preview.gif)

- **规则和通信协议**：[docs/题面_机甲擂台.md](docs/题面_机甲擂台.md)。19 种零件、100 点预算，一共能拼出 489 套合法机甲。程序每 50 毫秒收到一次战况，回一条指令。
- **第二版规则（可选）**：[docs/题面_第二版.md](docs/题面_第二版.md)。再加 16 种新零件，一共 35 种，能拼出 10176 套。引擎在 `mecha2/`，和第一版并排放，互不影响。两版数值不同，成绩不能放在一起比；参赛提示词和下载包仍然用第一版。
- **看比赛**：下载 [viewer/mecha_viewer.html](viewer/mecha_viewer.html)，用电脑上的 Chrome 或 Edge 打开，里面自带一场打满三局的示例。自己打的回放直接拖进去。
- **先看一小段**：[近身到击杀，15 秒](media/clash_and_ko.mp4)
- **给参赛者的帮手**：起手模板 `public/starter/`、陪练 `public/sparring_bot/`、文字战报 `mecha/summary.py`、快速对打 `mecha/local.py`
- **改音效**：[docs/音效交接说明.md](docs/音效交接说明.md)。声音默认是代码合成的，可以一个一个换成音频文件。想让 AI 来做，用 [SOUND_PROMPT.md](SOUND_PROMPT.md)。

| 双人第一人称 | 近身互殴 | 俯视 |
|---|---|---|
| <img src="media/screenshot_split.jpg" alt="双人第一人称分屏"> | <img src="media/screenshot_clash.jpg" alt="两台机甲近身互殴"> | <img src="media/screenshot_top.jpg" alt="从正上方看擂台"> |

## 三个命令

`mecha-arena` 只用 Python 标准库（3.9 以上），不用装别的东西。在参赛工作区或者这个文件夹里，也可以写成 `python3 -m mecha.cli`，Windows 上是 `python -m mecha.cli`。

| 命令 | 做什么 |
|---|---|
| `init 文件夹` | 在空文件夹里铺好参赛工作区：引擎、规则、起手模板、陪练、播放器、给 AI 的说明。和 Release 里的压缩包内容一样 |
| `check bot文件夹` | 核对引擎的 SHA-256，把 bot 复制到临时文件夹里对陪练试跑 4 场，有崩溃、超时（任何一次超过 50 毫秒）、格式错或不合法配装就不通过，并报最慢一次回答用了多久 |
| `fight A B --seeds 1-5` | 每个种子左右各打一场，报胜率，把逐局文字战报写进 `report.md`。加 `--open` 会在本机起一个只有自己能访问的网页服务，打开播放器，这批对局可以在下拉框里挑着看 |

另外有 `watch 结果文件夹`（再看一次以前的回放）和 `clock`（记开始时间）。

**check 能查出什么，查不出什么**

- 用 `uvx` 跑的时候，它拿命令自带的那份引擎去比，工作区里的引擎和清单一起被改掉也能发现。试跑用的也是自带的引擎。
- 在工作区里用 `python3 -m mecha.cli check` 跑，比的是工作区自己的清单，AI 要是连清单和工具一起改，就发现不了。所以想核对成绩，请自己在外面用 `uvx` 再跑一次。
- “隔离试跑”只是换到临时文件夹里运行，**不是安全沙箱**。bot 是会在你电脑上运行的程序，读得到你的文件，也能联网。来路不明的 bot，请放进虚拟机或容器里跑。
- 它看不出 bot 是怎么写出来的，也不代表实力，陪练本来就不强。

## 更多玩法

```bash
# 测胜率：25 个种子，左右两边各坐一次
python3 -m mecha.evaluate --candidate public/starter/starter_bot.py --opponent public/sparring_bot/sparring_bot.py --seeds 1-25 --jobs 2

# 想看好看的：让两台指定配装的机甲打一场，或者随机打很多场挑最精彩的
python3 tools/demo_match.py out/demo --a raptor-swift-blade-rifle-pod --b biped-ranger-ram-gatling-rail
python3 tools/demo_match.py out/best --search 200
```

`--jobs` 不要超过 CPU 核数的一半，否则机器太忙，程序会被误判超时。

## 怎么算分

正式评分是和一个保密的强参考程序打 200 场，胜率就是分数。**这个参考程序、评分种子和评分脚本目前没有放在仓库里**，所以现在用这个仓库可以写 bot、和陪练打、让两个 AI 的 bot 互相打，但算不出正式分。

## 文件夹里有什么

| 路径 | 内容 |
|---|---|
| `mecha/` | 比赛引擎。数值在 `parts.py`，结算在 `sim.py`，命令行在 `cli.py`，没有随机数，同样的程序和种子结果每次一样 |
| `docs/` | 题面、回放格式、音效交接说明。题面由 `tools/build_docs.py` 按 `parts.py` 生成，别直接改 |
| `public/` | 示例、起手模板、陪练 |
| `PLAY.md` `bootstrap.py` | 开始挑战的步骤，和自动下载参赛包的脚本 |
| `PROMPT.md` `kit/AGENTS.md` | 给参赛 AI 的提示词和说明，会一起放进参赛包 |
| `viewer/` | 播放器：打包好的网页、源码、外部音效文件夹、离线截图和合成声音的工具，用法见 [viewer/README.md](viewer/README.md) |
| `replays/` | 示例比赛三局、第二版示例三局（`demo2_`），和一局专门用来检查音效的回放 |
| `tools/` | 打 Release 压缩包和安装包、打示例比赛、生成题面 |
| `tests/` | 引擎测试（`python3 tests/test_engine.py`，一分多钟）和故意出错的程序 |

示例比赛由 `tools/demo_match.py` 和 `tools/demo_match_v2.py` 里的公开程序打，和评分用的参考程序无关。

## 第二版规则怎么玩

```bash
python3 -m mecha2.match --seed 1 --bot public_v2/starter/starter_bot.py --bot public_v2/sparring_bot/sparring_bot.py --replay replays_v2   # 打一场，回放写进 replays_v2/
python3 tools/demo_match_v2.py out/v2 --search 200        # 随机配装打很多场，留下最好看的一场
python3 tests/test_engine_v2.py                            # 第二版引擎测试
```

`public_v2/` 是第二版的起手模板和陪练，`replays/demo2_r*.json.gz` 是一场第二版示例。在播放器里按 G 打开机库，两版零件可以来回切。

## 音频许可

代码是 MIT，**声音不是**。音效由 elevenlabs.io 免费档生成，配乐由 Google Lyria 生成，只能非商用，转发时要写明音效来自 elevenlabs.io。打包好的播放器、下载包里的 `viewer.html` 和预览视频都带着这些声音。想要不受限制的版本，用 `--synth` 重新打包，声音全部换成代码合成。详见 [viewer/sounds/LICENSE.md](viewer/sounds/LICENSE.md)。
