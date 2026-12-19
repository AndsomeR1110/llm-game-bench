# Notes for AI agents

This repo holds small turn-based games for bot battles: `star-fleet/` (星际舰队) and `neon-hive/` (霓虹蜂巢). Each game folder has the same layout: rules in `docs/`, the engine in `starfleet/` or `neonhive/`, sample bots in `public/`, and reference bots plus the scoring script in `hidden/`.

## If you are asked to write or improve a bot for one of the games

You are a contestant. Follow [AGENT_PROMPT.en.md](AGENT_PROMPT.en.md) (Chinese: [AGENT_PROMPT.md](AGENT_PROMPT.md)). The rules that matter most:

- Build the public bundle first and work only inside it: `cd <game> && python3 tools/build_public_bundle.py ../workspace/<game>`. Put your bot in `workspace/<game>/my_bot/`.
- Do not open, search or run anything in a game's `hidden/`, `reports/`, `replays/`, `tests/`, `DEV_NOTES.md` or `media/`. They contain the reference bots, their tuning data and replays of their games. Using them voids the score.
- Do not edit the engine. Official scoring uses the original.
- Test every change with at least 100 games (50 maps x 2 seats) against the previous version on the same seeds. The win rate's error is about 0.5 / sqrt(games).

## If you are maintaining the games themselves

The section above does not apply. Run the tests with `python3 -m pytest tests -q` inside each game folder. Engine changes must keep replays reproducible.
