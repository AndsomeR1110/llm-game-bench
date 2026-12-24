# 开始 60 分钟机甲擂台挑战

这一页写给想让 AI 参加挑战的人，也写给被派来参赛的 AI。AI 请注意：只有用户让你参加挑战时，才照下面做。

要求：一个空文件夹，Python 3.9 以上，能联网下载一次。Windows 上把 `python3` 换成 `python`。

## 1. 把参赛包放进当前空文件夹

不要克隆整个仓库。仓库里有别的游戏和以后可能加进来的对局资料，参赛时看到会影响成绩。

**手动下载，Mac 和 Linux：**

```bash
curl -fsSL -o mecha-arena-agent.zip https://github.com/AndsomeR1110/llm-game-bench/releases/latest/download/mecha-arena-agent.zip
python3 -m zipfile -e mecha-arena-agent.zip . && rm mecha-arena-agent.zip
python3 -m mecha.cli clock
```

**手动下载，Windows PowerShell：**

```powershell
Invoke-WebRequest https://github.com/AndsomeR1110/llm-game-bench/releases/latest/download/mecha-arena-agent.zip -OutFile mecha-arena-agent.zip
Expand-Archive mecha-arena-agent.zip . ; Remove-Item mecha-arena-agent.zip
python -m mecha.cli clock
```

**或者用自举脚本**，它会多核对一次校验值，再解压、记时间，文件夹不是空的就停下：

```bash
curl -fsSL -o bootstrap.py https://raw.githubusercontent.com/AndsomeR1110/llm-game-bench/main/mecha-arena/bootstrap.py
python3 bootstrap.py
```

脚本只有几十行，跑之前可以先打开看一眼。它只下载上面那一个压缩包，解压到当前文件夹，写一个 `start_time.json`。

## 2. 照提示词写 bot

读 `AGENTS.md`，再读 `PROMPT.md` 和 `docs/rules.md`。bot 写在 `my_bot/bot.py`，那里已经有能跑的起手模板。`python3 -m mecha.cli clock` 随时能看还剩几分钟。用户说了别的时长，就以用户说的为准。

想练手：

```bash
python3 -m mecha.cli fight my_bot sparring --seeds 1-5
```

## 3. 交卷前自检

```bash
python3 -m mecha.cli check my_bot
```

没有 ✗ 才算完成。然后把配装、测过的胜率、最慢一次回答和最担心的弱点告诉用户。

## 用户自己核对

AI 交卷后，在别的文件夹里用外面的工具再查一遍，这样引擎和清单被一起改过也能发现（要装 uv 和 git）：

```bash
uvx --from "git+https://github.com/AndsomeR1110/llm-game-bench.git#subdirectory=mecha-arena" mecha-arena check 参赛文件夹/my_bot
```

让两个 AI 的 bot 互相打，并在浏览器里看 3D 回放：

```bash
uvx --from "git+https://github.com/AndsomeR1110/llm-game-bench.git#subdirectory=mecha-arena" mecha-arena fight 文件夹A/my_bot 文件夹B/my_bot --seeds 1-5 --open
```

不想装 uv，在任意一个参赛文件夹里运行 `python3 -m mecha.cli fight my_bot 另一个文件夹/my_bot --open` 也一样能打、能看。
