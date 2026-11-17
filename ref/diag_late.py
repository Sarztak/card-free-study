import json, types, numpy as np
src = open('layer2b.py').read()
a1 = "        B = B - pay.sum(1)\n"; a2 = "        late = act & (pay + 1e-6 < due)\n"
assert src.count(a1) == 1 and src.count(a2) == 1
src = src.replace(a1, "        D_av = B.copy(); D_room = (np.maximum(lim - bal, 0) * has * (~(past > 0))).sum(1)\n" + a1)
src = src.replace(a2, a2 + "        DIAG.append(dict(t=t, late=late.any(1), due=tot_due, av=D_av, short=short, room=D_room, inc=inc[:, t].copy(), Y=Y, rev=rev.copy(), forg=forgot.any(1), pen=pen.any(1), nlate=late.sum(1), lim=(lim*has).sum(1), bal=stmt.sum(1)))\n")
m = types.ModuleType('l2d'); m.__dict__['DIAG'] = []; exec(compile(src, 'l2d', 'exec'), m.__dict__)
P = json.load(open('fit_l2d_middle.json'))
r = m.run(4000, 1, 'middle', **P)
D = [d for d in m.DIAG if d['t'] >= m.WARM]
cat = lambda k: np.concatenate([d[k] for d in D])
late, due, av, short, room, inc, Y, rev, nl, lim, bal = (cat(k) for k in ('late','due','av','short','room','inc','Y','rev','nlate','lim','bal'))
Yr = np.concatenate([d['Y'] for d in D])
L = late
print('late household-months: %.2f%% of household-months with a bill' % (100 * L.sum() / (due > 0).sum()))
print('gap (minimums due - cash on payment day) / monthly income: median %.2f, p25 %.2f, p75 %.2f' % tuple(np.percentile(((due - av) / Yr)[L], [50, 25, 75])))
print('share of late months where the gap < 10%% of income: %.0f%%' % (100 * (((due - av) / Yr)[L] < 0.10).mean()))
print('income this month vs usual: median %.2f; share with income < 50%% of usual (job loss/dip): %.0f%%' % (np.median((inc / Yr)[L]), 100 * ((inc / Yr)[L] < 0.5).mean()))
print('had a spending shortfall this month: %.0f%%' % (100 * (short[L] > 0).mean()))
print('unused card room elsewhere >= gap: %.0f%%' % (100 * (room[L] >= (due - av)[L]).mean()))
print('utilisation of late households: median %.2f (all with a bill: %.2f)' % (np.median((bal / np.maximum(lim, 1))[L]), np.median((bal / np.maximum(lim, 1))[due > 0])))
print('revolver at the time: %.0f%%' % (100 * rev[L].mean()))
# persistence: share of late household-months whose previous month was also late
prev = np.concatenate([D[i-1]['late'] for i in range(1, len(D))]); cur = np.concatenate([D[i]['late'] for i in range(1, len(D))])
print('late again the month after a late month: %.0f%%' % (100 * cur[prev].mean()))
