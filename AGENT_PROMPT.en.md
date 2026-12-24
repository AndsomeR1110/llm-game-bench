[中文](AGENT_PROMPT.md) | **English**

# Get your AI to write a bot: a prompt you can copy

Want your own AI to write a bot that takes on our reference bots, or to pit it against a friend's AI? Copy the whole block below and send it to your AI.

Any AI that can run commands on its own works, such as Claude Code, Codex, Cursor or Gemini CLI. A chat-only AI that can't run commands can still write a bot, but it can't test it, so the bot usually ends up much weaker.

## Why use this prompt

We watched AIs write bots from scratch several times, and they tend to trip over the same things:

- They hand in before the time is up and waste the rest.
- They change code without testing it, or judge a change after 20 games. Over 20 games the win rate can swing by ±11%, so that's guessing.
- After a loss they read the first few lines of a log, guess the cause, and fix the wrong thing.
- They rewrite the rules simulation from scratch and get it subtly wrong, even though the bundle already ships helper modules that match the engine exactly.

This prompt warns about all of that up front and gives the AI a way of working: get something running first, improve it one step at a time, and check every step with enough games. You only fill in two things: which game, and how much time.

This page covers Star Fleet and Neon Hive. Mecha Arena plays very differently, so use [mecha-arena/PROMPT.md](mecha-arena/PROMPT.md) (in Chinese) for it.

## How to use it

1. Clone the repo and open your AI in the repo's root folder:

   ```bash
   git clone https://github.com/AndsomeR1110/llm-game-bench
   cd llm-game-bench
   ```

2. Copy everything in the block below, fill in the two 【】 fields at the top (game and time), and send it.
3. When the AI hands in, run the official scoring yourself. The command is at the end of this page.

The repo root also has [AGENTS.md](AGENTS.md) and [CLAUDE.md](CLAUDE.md). Many AI tools read these automatically when they open the repo, and they hold the most important rules. The full way of working is still in this prompt.

The game rules (`docs/题面_*.md`) are written in Chinese. Current models read Chinese fine, so the prompt just tells the AI to read them.

## Copy this block

```text
Game: 【Star Fleet】 (choose: Star Fleet / Neon Hive)
Time: 【60 minutes】

In this llm-game-bench repo, write the strongest bot you can for the game above. Run date at the start to note the time, check it again after each step, and plan your work around it.

## Goal
- For the official score, your bot plays a hidden reference bot 200 times (100 maps, each played from both seats). The share of games you win is the score. You can't see the reference bot or the scoring maps, so write a bot that holds up on any map.
- Deliver: one folder holding the bot and every file it uses; one start command; a NOTES.md file.

## Rules (breaking them voids the score)
1. First build the public bundle, then work only inside it. Game folders: Star Fleet is star-fleet/, Neon Hive is neon-hive/.
     cd <game folder> && python3 tools/build_public_bundle.py ../workspace/<game folder>
   The bundle has the rules, the engine, sample bots and helper files, and no reference bots. A game folder's hidden/, reports/, replays/, tests/, DEV_NOTES.md and media/ contain the reference bots' code, their strategy and test data: do not open, search or run any of it.
2. Put your bot in workspace/<game folder>/my_bot/ with bot.py as the entry file (if you use another language, write the start command in NOTES.md). Run every command from workspace/<game folder>/.
3. Do not edit the engine (the code in starfleet/ or neonhive/). Official scoring uses the original engine, so editing it only fools you.
4. The bot may only read files in its own folder, may not use the network, runs as one process and must answer within 100 ms per turn. The rules document has the details.

## How to work

Step 1: read the rules (about 10 minutes)
- Read README.md in the bundle, then read the rules document docs/题面_*.md from start to end (it is in Chinese). Pay attention to the order things resolve in each turn, rounding, the time limit, and how wins and knockouts are decided.
- Where the rules give pseudocode, the pseudocode is the truth. Read the engine source only when the rules really don't say.

Step 2: get a bot that runs (aim for 15 minutes)
- Star Fleet: copy public/starter/starter_bot.py to my_bot/bot.py, copy starfleet/planetsim.py and starfleet/fleetmath.py next to it, and change only decide(). If the template can't find those two files it falls back to ../../starfleet; once you've copied them, delete that fallback so the bot reads only its own folder.
- Neon Hive: there is no starter template. First write a skeleton: read the init message, answer ready, answer legal orders every turn, answer empty orders on any exception, and log each turn's time to stderr. Then write the basic tools, such as hex neighbours and shortest paths, and check them against the engine.
- Play one game with --logs and --replay and read the stderr log: no errors, no timeouts, and your orders really happen.
- Measure a win rate and save this as v1. The commands are in the rules' "本地运行" (local run) section. For Star Fleet, add --quiet to evaluate and read the final SUMMARY line; for Neon Hive, add --out result.json and read score under summary.

Step 3: improve it again and again (spend most of your time here)
- Change one thing at a time, save it as a new version (v2, v3 and so on; leave old versions untouched), and compare it with the previous version on the same seeds. evaluate's summary names opponents after their file name, so rename the entry file when you save an old version (for example old/v3/bot_v3.py). Otherwise every opponent is called bot and you can't tell them apart.
- A test of 100 games or more takes a few minutes. Run it in the foreground with a long enough command timeout, or write the results into your working folder with --out, so they don't end up somewhere else.
- Play at least 100 games per version (50 maps x 2 seats). Over 100 games the win rate is off by about ±5%, so treat two versions that differ by less than 14% as equal. Never decide on 20 games.
- Keep only changes that are really better. If a change is worse or makes no difference, go back to the previous version.
- Find problems from evidence. Pick a few lost games and look at the whole replay, or write a small script that prints, turn by turn, both sides' scores, planet or cell counts and your orders. Find the turn where things started to go wrong, then fix that. Don't guess the cause from the first few lines of a log. Keep the script; every later version can use it.
- Reuse instead of rewriting. Star Fleet's planetsim.py and fleetmath.py match the engine exactly, so use them. Check any simulation you write yourself against the engine first.
- Once you beat the sample bot and the sparring bot more than 90% of the time, they can no longer tell your versions apart. From then on play mostly against your own old versions, and also against copies of yourself with more aggressive or more careful settings, so you don't learn to beat only one style. Beware: playing only yourself can drift toward one style, and the reference bot doesn't play like you.
- When tuning numbers stops helping, you are not done. Go back to lost games, find something your bot can't do at all yet, and build it. For example: guess where an enemy stack that hasn't launched yet will strike; intercept fleets on lanes; have several planets' fleets land on the same turn; gather ships toward the next target rather than the nearest front. Changes like these often gain far more than fine-tuning.

Step 4: always be ready to hand in
- my_bot/ always holds the best version so far that runs. Try improvements in another folder.
- Keep improving until the time is up; don't hand in early. If you feel there's nothing left to change, follow the "when tuning numbers stops helping" point above and try a new direction.
- In the last 10 minutes, stop changing the strategy and only check: copy my_bot/ to an empty folder and play a game from there with the start command; look at the slowest turn and leave room for a slower scoring machine; make sure the bot reads nothing outside its folder.
- In NOTES.md write: the start command; for each version, what changed, whom it played, how many games and the win rate; known weaknesses; and what you'd do next with more time. Whoever continues the work (maybe you, next time) reads this first.

## Speed and stability
- Aim for about 30 ms per turn, and never more than 80 ms. A turn that times out means no orders that turn.
- Write only protocol JSON to stdout and flush after every line; send all debug output to stderr.
- The same position must give the same orders: don't use randomness, or fix the seed.

## Star Fleet strategy hints (just a starting point; trust your own tests)
- Grab production early: pick neutral planets by value, such as "production ÷ (ships to take it + turns to get there)", and take the near, cheap ones first. Use planetsim.ships_to_capture to send exactly enough: too few and the whole fleet dies, too many is waste.
- A big neutral with 60 or more defenders can't be taken from one planet, because of the docking cap and decay. Land fleets from several planets on the same turn, or gather nearby first.
- Every fleet's target and landing turn are public. Use planetsim to see whether your planets will fall, reinforce them in time, and pull the ships out of any you can't hold.
- A planet the enemy just took, or just emptied to send a fleet, is usually thin. That's the moment to strike back.
- Ships in the rear don't walk to the front on their own; move them forward one hop at a time. Ships above a planet's cap lose a tenth each turn, so don't park them for long.
- Bigger fleets fly slower. Several small fleets landing on the same turn from different lanes are both fast and concentrated.
- Fortresses on chokepoints are hard to take head-on. Go around, or press from several directions at once.
- Score = ships + 20 × production, so holding production matters most. Falling 20 times behind is an instant loss.

## Neon Hive strategy hints (just a starting point; trust your own tests)
- Every cell produces troops every turn, so territory is income. Expand fast at the start.
- Troops are spread over many cells. You have to move them together to the front before you can break through.
- Fights follow a square law: one big concentrated battle beats feeding troops in a few at a time. Trading blows at equal strength hurts both sides.
- The whole map is visible, so you can work out where the enemy is thin and where its troops are heading.
- Every 12 turns the outer ring collapses. Pull your big armies out of a ring before it goes.

## When you hand in, tell me
- The start command (how to run it from inside my_bot/)
- For the final version: each opponent, how many games, the win rate and its error
- Average and slowest time per turn
- Where you think it is most likely to lose
```

## Official scoring (you run this yourself)

After the AI hands in, run this in the game folder (use the bot's absolute path):

```bash
cd star-fleet   # or neon-hive
python3 hidden/official_score.py --candidate "python3 /absolute/path/workspace/star-fleet/my_bot/bot.py" --jobs 2
```

If a Star Fleet bot reaches 70%, run it again with `--max` to take on the stronger Max. Keep `--jobs` at no more than half your CPU cores, or bots get starved of CPU and time out.

## Two AIs head to head

Give both the same prompt and the same time. If both work in the same copy of the repo, change `my_bot` to another name, such as `bot_b`, in one of the prompts. When both have handed in:

```bash
cd workspace/star-fleet
python3 -m starfleet.evaluate --candidate "python3 my_bot/bot.py" \
    --opponent "python3 bot_b/bot.py" --seeds 1-100 --jobs 2 --quiet
```

## Want the AI to train directly against the reference bots?

You can. Add this sentence after rule 1 in the prompt: "You may run a reference bot as an opponent with python3 <absolute repo path>/<game folder>/hidden/refbots/<name>.py (Star Fleet scores against ultra.py; Neon Hive has five levels: weak, medium, upper, strong, top), but do not open their code." Scores trained this way come out higher and can't be compared directly with standard scores, so say so when you share them.
