#!/bin/sh
# v3 style tuning: each style against the ace and the other three base styles
cd "$(dirname "$0")"
for s in rush expand turtle sniper; do
  opps=""
  for o in ace rush expand turtle sniper; do [ "$o" != "$s" ] && opps="$opps $o"; done
  python3 style_tune.py $s 40 '{}' r1 $opps > logs/style_r1_$s.log 2>&1
done
BASE_OVER="$(python3 -c "import sys,json; sys.path.insert(0,\"../refbots\"); import levels; print(json.dumps({k:v for k,v in levels.PARAMS[\"ace\"].items()}))")" python3 style_tune.py full 50 "{}" r2 ace tuned:r1/rush tuned:r1/expand tuned:r1/turtle tuned:r1/sniper > logs/full_r2.log 2>&1
