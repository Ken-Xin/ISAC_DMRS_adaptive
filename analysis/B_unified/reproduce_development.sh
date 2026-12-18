#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p development
for speed in 40 100
do
    python rounds.py "$speed"
    if [ "$speed" = 40 ]; then python explore.py "$speed"; fi
    python refine_test.py "$speed"
    python challenge.py "$speed"
    python decision.py "$speed"
done
python targets.py 40 100
python test_gate.py
python motion.py 40
python bridge.py
python rail_model.py
mv dev*.csv development/
