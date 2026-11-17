import json, sys, time
from multiprocessing import Pool
from layer2b import run, measure
K = ('b_total_med', 'b_total_mean', 'b_marks', 'b_chargedoff', 'b_debtfree_end', 'b_unpaid_mo', 'b_owed_end_med', 'b_owed_end_mean', 'b_owed_end_any', 'b_writtenoff_mean')
STRATS = {'no app': dict(app=0), 'plan': dict(app=2, v2=True), 'debit': dict(app=6, v2=True), 'debit+ask': dict(app=6, v2=True, ask=True), 'debit+ask+warn': dict(app=6, v2=True, ask=True, room_warn=0.5)}
WORLDS = ('calm', 'middle', 'rough', 'stress')
def job(args):
    study, setting, w, st, kw = args
    p = json.load(open(f'fit_l2d_{w}.json'))
    c = {**STRATS[st], **kw}
    if st == 'no app': c = {k: v for k, v in c.items() if k not in ('over', 'quit_a', 'quit_k', 'ret')}
    m = measure(run(20000, 7, w, **p, **c))
    return dict(study=study, setting=setting, world=w, strategy=st, **{k: float(m[k]) for k in K})
jobs = []
for w in WORLDS:
    for st in STRATS:
        for s in (0.05, 0.10, 0.15, 0.25):
            jobs.append(('spare', f's={s}', w, st, dict(s=s)))
        for name, kw in [('lam=0.1', dict(lam=0.1)), ('lam=0.5', dict(lam=0.5)), ('rho=0', dict(rho=0.0)), ('rho=0.6', dict(rho=0.6)),
                         ('card_share=0.20', dict(card_share=0.20)), ('card_share=0.45', dict(card_share=0.45)), ('to_card=0.8', dict(to_card=0.8)),
                         ('util=0.3', dict(util_med=0.3)), ('util=0.8', dict(util_med=0.8)), ('debt_scaled', dict(debt_scaled=True)),
                         ('refund=0', dict(phi=0.0)), ('refund=0.6', dict(phi=0.6)), ('lumpy=0.05', dict(p_l=0.05)), ('lumpy=0.20', dict(p_l=0.20))]:
            jobs.append(('assume', name, w, st, kw))
        jobs.append(('allbad', 'everything bad', w, st, dict(pre_share=0.75, arrears=True, bill_fee=75.0, p_cut=0.01,
                                                             quit_a=2 * 0.0473, quit_k=1, over=0.5)))
if __name__ == '__main__':
    t0 = time.time(); out = []
    with Pool(int(__import__('os').environ.get('WORKERS', 2))) as pool:
        for i, r in enumerate(pool.imap_unordered(job, jobs)):
            out.append(r)
            if i % 20 == 0: print(f'{i+1}/{len(jobs)} {time.time()-t0:.0f}s', flush=True)
    json.dump(out, open('sweep.json', 'w')); __import__('stamp').write('sweep.json'); print('done', time.time() - t0, flush=True)
