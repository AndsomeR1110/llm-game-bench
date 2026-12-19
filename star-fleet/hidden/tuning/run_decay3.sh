#!/bin/sh
# second round of style tuning under decay, against the d1 styles (now in levels.PARAMS) and the new ace
cd "$(dirname "$0")"
for s in expand rush sniper; do
  opps=""
  for o in ace rush expand turtle sniper; do [ "$o" != "$s" ] && opps="$opps $o"; done
  python3 style_tune.py $s 40 '{}' d3 $opps > logs/style_d3_$s.log 2>&1
done
