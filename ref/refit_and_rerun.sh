set -e
cd /tmp/claude-0/-home-claude/365d7651-b10f-5680-9727-52e061d73b18/scratchpad/cc/ref
(python -W ignore fit_joint.py middle > rf_middle.txt 2>&1 & python -W ignore fit_joint.py calm > rf_calm.txt 2>&1 & wait)
python -W ignore fit_joint.py rough > rf_rough.txt 2>&1
cp fit_l2d_rough.json fit_l2d_stress.json
echo "refit done $(date +%H:%M)"
bash ../tests/run_tests.sh -k "not stale" > tests_after_refit.txt 2>&1 || { echo "TESTS FAILED - stopping"; tail -15 tests_after_refit.txt; exit 1; }
echo "tests passed $(date +%H:%M)"
bash rerun_all.sh
