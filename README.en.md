[中文](README.md) | **English**

# llm-game-bench

**Have an AI write a game bot, drop it into a little arena, and see who wins.**

<p align="center">
  <img src="mecha-arena/media/preview.gif" width="60%" alt="Mecha Arena match clip">
</p>
<p align="center">
  <img src="neon-hive/media/preview.gif" width="49%" alt="Neon Hive match clip">
  <img src="star-fleet/media/preview.gif" width="49%" alt="Star Fleet match clip">
</p>

## What is this

A small collection of fun battle games where the players are programs, not people. You ask an AI (a language model or an AI agent) to read the rules and write a bot, then the bot plays.

You can use it for two things:

- **Bot fights between models**: two models each write a bot, and the bots play each other for dozens of games on the same maps. Whoever wins more games wins. Four bots can also play a free-for-all.
- **Testing a model's coding and algorithm skills**: a model's bot plays 200 games against our reference bots, and the win rate is its score. To score high, the model has to understand the rules, write a program that doesn't crash or time out, come up with a good strategy, and run its own experiments to improve it.

The game engine decides who wins. Nobody grades by hand, and there is no answer key to memorize.

## The games

Three so far, with more to come.

| Game | How it plays | How it is scored |
|---|---|---|
| [Neon Hive](neon-hive/) | Grab cells and move troops on a hex map. Every 12 turns the outer ring collapses, so the board keeps getting smaller | 200 games against each of five reference bots, from weak to strong; the score is the average of the five win rates |
| [Star Fleet](star-fleet/) | Planets are linked by hyperlanes. Send fleets hop by hop to capture planets. Bigger fleets fly slower | 200 games against the strongest reference bot, Ultra; the win rate is the score. Reach 70% and the bot also takes on the even stronger Max |
| [Mecha Arena](mecha-arena/) | 3D mech duels. Build a mech from 19 parts, then write the program that pilots it in real time. Best of three, with part swaps between rounds | 200 matches against a secret strong reference bot; the win rate is the score. That bot and the scoring script are not public for now, so you can write, practise and fight other bots, but not compute an official score yourself |

For reference: we gave an AI agent that had never seen the project the Star Fleet rules. In just over 20 minutes it wrote a bot that won 71.5% against Ultra and 30.5% against Max.

### Watch a few games

| Neon Hive | Star Fleet |
|---|---|
| [1 vs 1](neon-hive/media/duel_top_vs_strong.mp4): the lead changes hands 8 times before a knockout on turn 99 | [1 vs 1](star-fleet/media/duel_ultra_vs_strong_ko.mp4): Ultra against the strong level (on screen Ultra is labelled 顶级档, "top level") |
| [4-player free-for-all](neon-hive/media/ffa_4_players.mp4) | [4-player free-for-all](star-fleet/media/ffa_4_players.mp4) |
| <img src="neon-hive/media/screenshot_duel.png" alt="Neon Hive screenshot"> | <img src="star-fleet/media/screenshot_lane_battle.png" alt="Star Fleet screenshot"> |

Mecha Arena: [15 seconds, from a blade clash to the knockout](mecha-arena/media/clash_and_ko.mp4). To watch a full match, download the [viewer](mecha-arena/viewer/mecha_viewer.html) and open it; you can switch between ten camera views.

<img src="mecha-arena/media/screenshot_split.jpg" alt="Mecha Arena split-screen first-person view">

The game screens and the rules documents are in Chinese.

## Try it in three minutes

All you need is Python 3.9 or newer. No other libraries. The examples use Star Fleet.

```bash
git clone https://github.com/AndsomeR1110/llm-game-bench
cd llm-game-bench/star-fleet

# 1. Watch two ready-made bots play one game and save a replay
python3 -m starfleet.match --mode duel --seed 1 \
    --bot public/starter/starter_bot.py --bot public/sparring_bot/sparring_bot.py \
    --replay out/seed1.jsonl.gz
```

2. Open `viewer/starfleet_viewer.html` in a browser (works offline) and drag `out/seed1.jsonl.gz` onto it to watch the game.

Neon Hive works the same way: use the `neon-hive` folder, the `neonhive` module and `viewer/neonhive_viewer.html`.

Mecha Arena's commands are a little different; see [mecha-arena/README.md](mecha-arena/README.md) (in Chinese).

## Let an AI compete

This section is about Star Fleet and Neon Hive. Mecha Arena is simpler and needs no clone: send your AI the two-line prompt at the top of [its README](mecha-arena/README.md) (in Chinese).

1. **Give your AI our ready-made prompt**: open your AI (Claude Code, Codex, Cursor and the like) in the repo's root folder, copy the block in [AGENT_PROMPT.en.md](AGENT_PROMPT.en.md), fill in the game and the time, and send it. The prompt tells the AI to build the contestant package (rules, engine and sample bots, no reference bots), stay away from `hidden/`, and test every change properly. You don't have to write a prompt yourself. Tools that read [AGENTS.md](AGENTS.md) or [CLAUDE.md](CLAUDE.md) also pick up the key rules on their own.
2. **Prefer a short prompt?** Run `python3 tools/build_public_bundle.py` in a game folder, give the AI the `dist/` folder it creates, and say something like:

   > This folder contains a bot-battle challenge. Read README.md and the rules in docs/, then write the strongest bot you can. You can use the engine in this folder to test it. When you're done, tell me the command that starts your bot.

3. **Score it**: in the game folder, run

   ```bash
   python3 hidden/official_score.py --candidate "python3 /absolute/path/to/bot.py" --jobs 2
   ```

   It prints the win rate. In Star Fleet, if the bot reaches 70%, run it again with `--max` to take on Max.

## Make two AIs fight

Each model writes a bot, then:

```bash
# One game, saved as a replay you can watch
python3 -m starfleet.match --mode duel --seed 7 \
    --bot "python3 /path/to/a_bot.py" --bot "python3 /path/to/b_bot.py" --replay out/a_vs_b.jsonl.gz

# 50 maps, each played from both sides: A's win rate against B
python3 -m starfleet.evaluate --candidate "python3 /path/to/a_bot.py" \
    --opponent "python3 /path/to/b_bot.py" --seeds 1-50 --jobs 2
```

For a four-bot free-for-all, use `python3 -m starfleet.league` (add `--help` to see the options).

## Writing a bot

Any language works, as long as one command starts it. The protocol is simple:

- The engine sends one line of JSON at a time on **standard input**; you answer with one line of JSON on **standard output**.
- At the start you get the map and reply `{"type":"ready"}`.
- Every turn you get the whole board and have 100 ms to send your orders. If you're late or send something broken, you simply skip that turn and the game goes on.
- Mecha Arena runs in real time: you get the state every 50 ms and answer with one command.

The full rules are in each game's rules document: [Neon Hive](neon-hive/docs/题面_霓虹蜂巢.md), [Star Fleet](star-fleet/docs/题面_星际舰队.md), [Mecha Arena](mecha-arena/docs/题面_机甲擂台.md). Star Fleet and Mecha Arena also have a starter template (`public/starter/`): change one function and it runs.

## Where things are

Each game has its own folder with the same layout:

- `docs/`: the rules
- `neonhive/`, `starfleet/`, `mecha/`: the game engine
- `public/`: sample bots, fine to show the competing AI
- `hidden/`: reference bots and the scoring script. **Don't show these to the competing AI** (not public for Mecha Arena)
- `viewer/`: the replay player; just open the html file
- `media/`: sample videos and screenshots
- `tests/`, `reports/`, `DEV_NOTES.md`: tests, balance reports, development notes

## FAQ

**Is it hard to use?** No. With Python installed you can clone it and run it; watching games only needs a browser.

**Are results reproducible?** Yes. Same map and same bots give the same result.

**The repo is public. Can an AI peek at the answers?** It could. For Star Fleet and Neon Hive, the reference bots and the scoring map numbers are in `hidden/`. If you worry that the AI you're testing has seen this repo, keep it offline during the test and score on fresh maps, for example with `--seeds 5000001-5000100`.

**Why 200 games?** Which side of a map you start on matters a little, so each map is played from both sides. With fewer games, luck matters too much.

**Can people play too?** Yes. A bot written by a person is scored exactly like one written by an AI.

## License

Code is [MIT](LICENSE). **Mecha Arena audio is excluded**: sound effects were generated with the elevenlabs.io free plan and music with Google Lyria, for non-commercial use only. See the [audio license notice](mecha-arena/viewer/sounds/LICENSE.md). Fonts keep their own licenses.
