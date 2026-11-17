import json, sys
from layer2b import run, measure
w = sys.argv[1]; p = json.load(open(f'fit_l2d_{w}.json')); N = 20000
K = ('b_interest', 'b_interest_mean', 'b_fees', 'b_marks', 'b_chargedoff', 'b_clear_med', 'b_debtfree_end')
cases = [dict(app=0), dict(app=1)]
for over in (0.0, 0.25, 0.5):
    for adh in (1.0, 0.75):
        for app in (2, 3, 5):
            cases.append(dict(app=app, over=over, adhere=adh))
for bk in (0.5, 2.0):
    cases.append(dict(app=3, over=0.0, adhere=1.0, buf_k=bk))
out = []
for c in cases:
    m = measure(run(N, 7, w, **p, **c))
    out.append(dict(case=c, **{k: float(m[k]) for k in K})); print(w, c, {k: round(float(m[k]), 3) for k in K}, flush=True)
json.dump(out, open(f'layer3_{w}.json', 'w'))
