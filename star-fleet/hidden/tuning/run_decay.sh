#!/bin/sh
# Tuning under over-cap decay (rules v3 + decay): styles against the ace and each other, then the full bot
cd "$(dirname "$0")"
for s in rush expand turtle sniper; do
  opps=""
  for o in ace rush expand turtle sniper; do [ "$o" != "$s" ] && opps="$opps $o"; done
  python3 style_tune.py $s 40 '{}' d1 $opps > logs/style_d1_$s.log 2>&1
done
BASE_OVER="$(python3 -c "import sys,json; sys.path.insert(0,\"../refbots\"); import levels; print(json.dumps(levels.PARAMS[\"ace\"]))")" python3 style_tune.py full 50 "{}" d2 ace tuned:d1/rush tuned:d1/expand tuned:d1/turtle tuned:d1/sniper > logs/full_d2.log 2>&1
