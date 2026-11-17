import sys, json, importlib.util, numpy as np
l1f, l2f, P, label = sys.argv[1], sys.argv[2], json.loads(sys.argv[3]), sys.argv[4]
def load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); sys.modules[name] = m; s.loader.exec_module(m); return m
load('layer1c', l1f); l2 = load('l2', l2f)
m = l2.measure(l2.run(4000, 1, 'middle', **P))
print(f"{label:58s} revolving {m['revolving']:.3f}  min-only {m['minonly']:.3f}  late {m['dpd_acct']:.4f}", flush=True)
