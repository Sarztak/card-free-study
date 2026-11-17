import json, sys
from layer2b import run, measure
w = sys.argv[1]; p = json.load(open(f'fit_l2d_{w}.json')); N = 20000
K = ('b_total_med', 'b_total_mean', 'b_marks', 'b_chargedoff', 'b_debtfree_end', 'b_unpaid_mo', 'b_owed_end_med', 'b_owed_end_mean', 'b_owed_end_any', 'b_writtenoff_mean', 'b_clear_med')
tests = {'base': {}, 'all': dict(pre_share=0.5, arrears=True, p_cut=0.005)}
out = []
for tn, tk in tests.items():
    for c in [dict(app=0), dict(app=2, v2=True), dict(app=2, v2=True, ask=True), dict(app=6, v2=True), dict(app=6, v2=True, ask=True), dict(app=6, v2=True, room_warn=0.5), dict(app=6, v2=True, ask=True, room_warn=0.5)]:
        m = measure(run(N, 7, w, **p, **tk, **c))
        out.append(dict(test=tn, case=c, **{k: float(m[k]) for k in K})); print(w, tn, c, flush=True)
json.dump(out, open(f'layer3v4_{w}.json', 'w')); __import__('stamp').write(f'layer3v4_{w}.json')
