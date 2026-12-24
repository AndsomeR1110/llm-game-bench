# Notes for AI agents

This repo holds small games for bot battles: `star-fleet/` (星际舰队), `neon-hive/` (霓虹蜂巢) and `mecha-arena/` (机甲擂台, real-time 3D mech duels). Each game folder has the same layout: rules in `docs/`, the engine in `starfleet/`, `neonhive/` or `mecha/`, sample bots in `public/`, and reference bots plus the scoring script in `hidden/`. Mecha Arena's reference bots, scoring seeds and scoring script are not in this repo.

## If you are asked to write or improve a bot for one of the games

You are a contestant. Follow [AGENT_PROMPT.en.md](AGENT_PROMPT.en.md) (Chinese: [AGENT_PROMPT.md](AGENT_PROMPT.md)). The rules that matter most:

- Build the public bundle first and work only inside it: `cd <game> && python3 tools/build_public_bundle.py ../workspace/<game>`. Put your bot in `workspace/<game>/my_bot/`.
- Do not open, search or run anything in a game's `hidden/`, `reports/`, `replays/`, `tests/`, `DEV_NOTES.md` or `media/`. They contain the reference bots, their tuning data and replays of their games. Using them voids the score.
- Do not edit the engine. Official scoring uses the original.
- Test every change with at least 100 games (50 maps x 2 seats) against the previous version on the same seeds. The win rate's error is about 0.5 / sqrt(games).

For Mecha Arena, follow [mecha-arena/PLAY.md](mecha-arena/PLAY.md) instead: work in a fresh folder that holds only the release zip, not in this repo. If you are already in this repo, run `cd mecha-arena && python3 -m mecha.cli init ../workspace/mecha-arena` and work only inside that folder. Don't go looking for the secret reference bot elsewhere.

## If you are asked to improve Mecha Arena's sound

Read [mecha-arena/docs/音效交接说明.md](mecha-arena/docs/音效交接说明.md) and follow the rules in [mecha-arena/SOUND_PROMPT.md](mecha-arena/SOUND_PROMPT.md) (both in Chinese). In short: only add files under `mecha-arena/viewer/sounds/`, use only sounds that may be redistributed in a public MIT repo, and record the model and licence of every file in `sounds/CREDITS.md`.

## If you are maintaining the games themselves

The section above does not apply. Run the tests with `python3 -m pytest tests -q` inside each game folder. Engine changes must keep replays reproducible.
