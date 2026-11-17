set -e
cd /tmp/claude-0/-home-claude/365d7651-b10f-5680-9727-52e061d73b18/scratchpad/cc/ref
for v in layer3v2 layer3v3 layer3v4 layer3v5; do
  (python -W ignore $v.py middle > rr_${v}_middle.txt 2>&1 & python -W ignore $v.py calm > rr_${v}_calm.txt 2>&1 & wait)
  python -W ignore $v.py rough > rr_${v}_rough.txt 2>&1
  echo "$v done $(date +%H:%M)"
done
python -W ignore sweep.py > rr_sweep.txt 2>&1; echo "sweep done $(date +%H:%M)"
python -W ignore layer4c.py cal > rr_l4cal.txt 2>&1; echo "layer4 cal done $(date +%H:%M)"
python -W ignore layer4c.py test > rr_l4test.txt 2>&1; echo "layer4 test done $(date +%H:%M)"
python -W ignore l4_main_scores.py > rr_l4scores.txt 2>&1
python -W ignore l4_sweep.py > rr_l4sweep.txt 2>&1; echo "all done $(date +%H:%M)"
bash ../tests/run_tests.sh > tests_final.txt 2>&1 && echo "FINAL TESTS PASSED (incl. staleness)" || { echo "FINAL TESTS FAILED"; tail -15 tests_final.txt; }
