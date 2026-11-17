import json, sys
from layer2b import run, measure
from fit3 import bis
w = sys.argv[1]; p = json.load(open(f'fit_l2d_{w}.json')); p['p_forget'] = 0.01
M = lambda **kw: measure(run(6000, 1, w, **{**p, **kw}))
for rd in range(3):
    p['p_forget'] = bis(lambda x: -M(p_forget=x)['roll'], -0.155, 0.0, 0.05, it=8)
    p['min_priority'] = bis(lambda x: -M(min_priority=x)['dpd_acct'], -0.0166, 0.0, 0.999, it=8)
    m = M(); print(w, rd, round(p['p_forget'], 4), round(p['min_priority'], 3), {k: round(float(m[k]), 4) for k in ('roll', 'dpd_acct', 'dpd_bal')}, flush=True)
json.dump(p, open(f'fit_l2e_{w}.json', 'w'))
m = measure(run(20000, 7, w, **p))
print('FINAL', w, {k: round(float(m[k]), 4) for k in ('roll', 'dpd_acct', 'dpd_bal', 'minonly', 'revolving', 'full', 'age36', 'unpaid_yr', 'b_marks', 'b_chargedoff', 'b_interest', 'b_debtfree_end')}, flush=True)
