"""Stress runs (assumed behaviours, off in the main runs) and the range of the room-warning effect (40, assumed)."""
import json, sys
from layer2b import run, measure, WARM
w = sys.argv[1]; p = json.load(open(f'fit_l2d_{w}.json')); N = 20000
K = ('b_total_med', 'b_total_mean', 'b_marks', 'b_chargedoff', 'b_debtfree_end', 'b_unpaid_mo', 'b_owed_end_med', 'b_owed_end_mean', 'b_owed_end_any', 'b_writtenoff_mean', 'b_clear_med')
S = {'no app': dict(app=0), 'plan': dict(app=2, v2=True), 'debit': dict(app=6, v2=True), 'debit+ask': dict(app=6, v2=True, ask=True),
     'debit+ask+warn': dict(app=6, v2=True, ask=True, room_warn=0.5)}
STRESS = {'none': {}, 'streaky use': dict(adhere=0.75, streak=0.6), 'partial following': dict(partial=0.5), 'spend after payoff': dict(reward=0.3),
          'bigger payment swings': dict(fr_km=10.0), 'consolidate at 2y': dict(consolidate_at=WARM + 24),
          'warn 25%': None, 'warn 75%': None}
out = []
for sn, sk in STRESS.items():
    for st, c in S.items():
        if sk is None:                       # range of the assumed warning effect: only the warning strategy changes
            if st != 'debit+ask+warn': continue
            c = dict(c, room_warn=0.25 if sn == 'warn 25%' else 0.75); sk = {}
        if st == 'no app': sk = {k: v for k, v in sk.items() if k not in ('adhere', 'streak', 'partial')}
        m = measure(run(N, 7, w, **p, **c, **sk))
        out.append(dict(stress=sn, strategy=st, **{k: float(m[k]) for k in K})); print(w, sn, st, flush=True)
json.dump(out, open(f'layer3v6_{w}.json', 'w')); __import__('stamp').write(f'layer3v6_{w}.json')
