import json, sys
from layer2b import run, measure
w = sys.argv[1]; p = json.load(open(f'fit_l2d_{w}.json')); N = 20000
K = ('b_interest', 'b_interest_mean', 'b_fees', 'b_billfees', 'b_marks', 'b_chargedoff', 'b_debtfree_end', 'b_total_med', 'b_total_mean', 'b_unpaid_mo', 'b_owed_end_med', 'b_owed_end_mean', 'b_owed_end_any', 'b_writtenoff_mean')
tests = {'base': {}, 'pay_last': dict(pre_share=0.5), 'bills': dict(arrears=True), 'cuts': dict(p_cut=0.005),
         'all': dict(pre_share=0.5, arrears=True, p_cut=0.005)}
out = []
for tn, tk in tests.items():
    cases = [dict(app=0)] + [dict(app=a, v2=True, over=o) for a in (2, 3, 5) for o in (0.0, 0.5)]
    if tn == 'all': cases += [dict(app=3, v2=True, over=0.0, buf_k=b) for b in (0.5, 2.0, 4.0)]
    for c in cases:
        m = measure(run(N, 7, w, **p, **tk, **c))
        out.append(dict(test=tn, case=c, **{k: float(m[k]) for k in K}))
        print(w, tn, c, {k: round(float(m[k]), 3) for k in K}, flush=True)
json.dump(out, open(f'layer3v2_{w}.json', 'w')); __import__('stamp').write(f'layer3v2_{w}.json')
