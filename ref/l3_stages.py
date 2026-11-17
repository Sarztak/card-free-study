# Layer 3 base case under each stage of today's changes (Middle). Same seed and N for all.
import sys, json, importlib.util
def load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); sys.modules[name] = m; s.loader.exec_module(m); return m
l1f, l2f, P, label, N = sys.argv[1], sys.argv[2], json.loads(sys.argv[3]), sys.argv[4], int(sys.argv[5])
w = sys.argv[6] if len(sys.argv) > 6 else 'middle'
load('layer1c', l1f); l2 = load('l2', l2f)
out = []
for name, c in [('no app', dict(app=0)), ('plan', dict(app=2, v2=True)), ('debit', dict(app=6, v2=True))]:
    m = l2.measure(l2.run(N, 7, w, **P, **c))
    r = dict(stage=label, case=name, **{k: float(m[k]) for k in ('b_total_med', 'b_total_mean', 'b_debtfree_end', 'b_marks', 'b_unpaid_mo') if k in m})
    out.append(r); print(json.dumps(r), flush=True)
