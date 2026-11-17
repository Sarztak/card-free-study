import numpy as np, json, sys
from layer2b import run, measure
from fit3 import bis
w = sys.argv[1]
p = json.load(open(f'fit_l2b_{w}.json')); p['b_sg'] = 1.0
p['b_med_wk'] = bis(lambda x: -measure(run(6000, 1, w, **{**p, 'b_med_wk': x}))['lack_both'], -0.65, 0.02, 40.0, it=9, geo=True)
json.dump(p, open(f'final_l2_{w}.json', 'w'))
out = {}
for s in (0.05, 0.10, 0.15, 0.25):
    m = measure(run(20000, 7, w, **{**p, 's': s}))
    out[s] = {k: (float(v) if not isinstance(v, list) else v) for k, v in m.items()}
json.dump(dict(p=p, res=out), open(f'final_l2_{w}_res.json', 'w'))
print(w, p, 'done', flush=True)
