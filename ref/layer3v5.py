import json, sys
from layer2b import run, measure
w = sys.argv[1]; p = json.load(open(f'fit_l2d_{w}.json')); N = 20000; QA = 0.0473
K = ('b_total_med', 'b_total_mean', 'b_marks', 'b_chargedoff', 'b_debtfree_end', 'b_unpaid_mo', 'b_owed_end_med', 'b_owed_end_mean', 'b_owed_end_any', 'b_writtenoff_mean', 'b_billfees', 'fol12', 'fol24', 'fol60')
S = {'plan': dict(app=2, v2=True), 'debit': dict(app=6, v2=True), 'debit_ask': dict(app=6, v2=True, ask=True)}
out = []
def go(study, setting, c):
    m = measure(run(N, 7, w, **p, **c)); out.append(dict(study=study, setting=setting, case=c, **{k: float(m[k]) for k in K}))
    print(w, study, setting, flush=True)
# study A: giving up
go('quit', 'none', dict(app=0))
settings = {'no quitting': {}, 'perm k0': dict(quit_a=QA), 'perm k1': dict(quit_a=QA, quit_k=1), 'perm k3': dict(quit_a=QA, quit_k=3),
            'perm x2 k1': dict(quit_a=2 * QA, quit_k=1), 'return5 k1': dict(quit_a=QA, quit_k=1, ret=0.05),
            'return15 k1': dict(quit_a=QA, quit_k=1, ret=0.15)}
for sn, sk in settings.items():
    for st, sc in S.items():
        go('quit', sn + ' | ' + st, {**sc, **sk})
for o in (0.25, 0.5):
    for st in ('plan', 'debit'):
        go('quit', f'perm k3 over{o} | ' + st, {**S[st], 'quit_a': QA, 'quit_k': 3, 'over': o})
# study B: fairness-test values
grid = {'pre_share': (0.25, 0.5, 0.75), 'bill_fee': (15.0, 35.0, 75.0), 'p_cut': (0.0025, 0.005, 0.01)}
base = dict(pre_share=0.5, arrears=True, bill_fee=35.0, p_cut=0.005)
for par, vals in grid.items():
    for v in vals:
        tk = {**base, par: v}
        for st, sc in [('no app', dict(app=0))] + list(S.items()):
            go('fair', f'{par}={v} | {st}', {**tk, **sc})
harsh = dict(pre_share=0.75, arrears=True, bill_fee=75.0, p_cut=0.01)
for st, sc in [('no app', dict(app=0))] + list(S.items()):
    go('fair', 'harshest | ' + st, {**harsh, **sc})
json.dump(out, open(f'layer3v5_{w}.json', 'w')); __import__('stamp').write(f'layer3v5_{w}.json')
