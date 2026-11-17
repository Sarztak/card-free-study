#!/usr/bin/env bash
# One refit + full chain, spread over the cores. Usage: bash run_pc.sh [max heavy jobs at once, default 5]
# Each 20,000-household job needs ~1.1 GB of memory: keep MAXJ x 1.1 GB well under free memory.
set -euo pipefail
MAXJ=${1:-5}; HERE=$(cd "$(dirname "$0")" && pwd); cd "$HERE/ref"
PY=${PY:-python}; export PYTHONWARNINGS=ignore OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
log(){ echo "$(date +%H:%M:%S) $*" | tee -a ../run_pc.log; }
$PY -c "import numpy, scipy; assert numpy.__version__=='2.5.3' and scipy.__version__=='1.18.1', (numpy.__version__, scipy.__version__)" \
  || { log "WRONG numpy/scipy versions (need 2.5.3 / 1.18.1)"; exit 1; }
log "start, $MAXJ heavy jobs at once"

# 1. refit the three worlds side by side (~0.3 GB each)
for w in calm middle rough; do $PY fit_joint.py $w > rf_$w.txt 2>&1 & done; wait
cp fit_l2d_rough.json fit_l2d_stress.json; grep -h FINAL rf_*.txt | tee -a ../run_pc.log; log "refit done"

# 2. gate: every test except the staleness ones must pass before anything is rerun
bash ../tests/run_tests.sh -q -k "not stale" > tests_after_refit.txt 2>&1 || { log "GATE TESTS FAILED"; tail -20 tests_after_refit.txt; exit 1; }
log "gate tests passed"

# 3. layer 3 and layer 4 jobs, longest first, MAXJ at a time
jobs=(); for w in rough middle calm; do for v in layer3v5 layer3v6; do jobs+=("$v.py $w"); done; done
jobs+=("layer4c.py cal" "layer4c.py test")
for w in rough middle calm; do for v in layer3v2 layer3v4 layer3v3; do jobs+=("$v.py $w"); done; done
printf '%s\n' "${jobs[@]}" | xargs -P "$MAXJ" -I{} bash -c 'set -e; j="{}"; o="rr_${j// /_}.txt"; o="${o//.py/}"; '"$PY"' $j > "$o" 2>&1 && echo "$(date +%H:%M:%S) ok $j" | tee -a ../run_pc.log || { echo "$(date +%H:%M:%S) FAILED $j" | tee -a ../run_pc.log; exit 255; }'
log "layer 3 + layer 4 runs done"

# 4. strategy sweep (MAXJ worker processes), then layer 4 scoring
WORKERS=$MAXJ $PY sweep.py > rr_sweep.txt 2>&1; log "sweep done"
$PY l4_main_scores.py > rr_l4scores.txt 2>&1 && $PY l4_sweep.py > rr_l4sweep.txt 2>&1; log "layer 4 scoring done"

# 5. full tests, including staleness of every result file
bash ../tests/run_tests.sh -q > tests_final.txt 2>&1 && log "FINAL TESTS PASSED" || { log "FINAL TESTS FAILED"; tail -20 tests_final.txt; exit 1; }
