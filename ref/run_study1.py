import numpy as np, itertools, time, sys, pickle
from multiprocessing import Pool
from study1 import *
from study1 import plan_cost, living_for_gap

SPLITS = {1: [1.0], 3: [0.5, 0.3, 0.2], 5: [0.35, 0.25, 0.20, 0.12, 0.08]}
RATES = {1: [0.225], 3: [0.15, 0.225, 0.30], 5: [0.15, 0.1875, 0.225, 0.2625, 0.30]}
FORECAST_AT = (0, 3, 6, 12)
P_PATHS = 200
K0 = 6            # learning: own months carry weight k/(k+K0)

def situations():
    out = []
    for S in (400, 600, 1000):
        for kind in ('stable', 'typical', 'volatile'):
            for sav in (0, 1, 3):
                for dm in (6, 12, 24, 48):
                    for n in (1, 3, 5):
                        out.append(dict(S=S, kind=kind, sav=sav, dm=dm, n=n))
    return out

@njit(cache=True)
def apply_month(bal, apr, mins, past, late_run, pen, ontime, pay):
    n = bal.shape[0]; fees = 0.0; interest = 0.0; marks = 0
    for k in range(n):
        if bal[k] <= 0.005: continue
        due_k = min(mins[k], bal[k]) + past[k]
        if due_k > bal[k]: due_k = bal[k]
        if pay[k] + 1e-6 < due_k:
            fees += FEE2 if late_run[k] > 0 else FEE1
            late_run[k] += 1; past[k] = due_k - pay[k]; ontime[k] = 0; marks += 1
            if late_run[k] >= 2: pen[k] = 1
        else:
            late_run[k] = 0; past[k] = 0.0; ontime[k] += 1
            if pen[k] == 1 and ontime[k] >= 6: pen[k] = 0
        r = (PEN if pen[k] == 1 else apr[k]) / 12
        i = max(0.0, bal[k] - PAY_LATE * pay[k]) * r
        interest += i
        if pay[k] >= bal[k] - 0.005:
            bal[k] = 0.0; past[k] = 0.0
        else:
            bal[k] = bal[k] - pay[k] + i
    return fees, interest, marks

@njit(cache=True)
def best_order(bal, apr, mins, past, late_run, pen, S, orders, horizon):
    n = bal.shape[0]; best = 1e18; bo = 0
    due = np.zeros(n); tot = 0.0
    for k in range(n):
        if bal[k] > 0.005:
            due[k] = min(mins[k], bal[k]) + past[k]
            if due[k] > bal[k]: due[k] = bal[k]
            tot += due[k]
    for o in range(orders.shape[0]):
        pay = due.copy(); left = max(0.0, S - tot)
        for j in range(n):
            k = orders[o, j]
            if left <= 0: break
            room = bal[k] - pay[k]
            if room > 0:
                x = min(left, room); pay[k] += x; left -= x
        c, m = plan_cost(bal, apr, mins, past, late_run, pen, pay, orders[o], S, horizon)
        if c < best: best = c; bo = o
    return bo

def make_pool(seed, n_seq=20000):
    """Population ups and downs as the app assumes them: types and savings equally likely, spare = 15% of income.
    Sequences of (money available / S, new debt / S), HMAX months each."""
    rng = np.random.default_rng(seed); Sref = 600.0
    R = np.empty((n_seq, HMAX)); C = np.empty((n_seq, HMAX))
    for i in range(n_seq):
        kind = ('stable', 'typical', 'volatile')[i % 3]; sav = (0, 1, 3)[(i // 3) % 3] * (INCOME - Sref)
        lo = draw_life(rng, kind, Sref)
        for t in range(HMAX):
            if lo[t] >= 0: R[i, t] = min(Sref, lo[t]) / Sref; C[i, t] = 0
            else:
                gap = -lo[t]; use = min(sav, gap); sav -= use
                R[i, t] = 0; C[i, t] = (gap - use) / Sref
    return R, C

def run_situation(args):
    sit, seed, futures, pool = args
    R, C = pool
    rng = np.random.default_rng(seed)
    S, n = float(sit['S']), sit['n']
    D = sit['dm'] * S
    order_rates = list(RATES[n]); rng.shuffle(order_rates)
    apr0 = np.array(order_rates)
    bal0 = np.array(SPLITS[n]) * D
    orders = np.array(list(itertools.permutations(range(n))), dtype=np.int64)
    res = []
    for f in range(futures):
        bal = bal0.copy(); apr = apr0.copy(); past = np.zeros(n); lr = np.zeros(n); pen = np.zeros(n, dtype=np.int64)
        ontime = np.zeros(n); buf = sit['sav'] * (INCOME - S)
        limit = bal0 / sit.get('full', 0.75); protect = sit.get('protect', False)
        rate_order = np.argsort(apr0); forced = 0
        lo = draw_life(rng, sit['kind'], S, living_base=(living_for_gap(sit['kind'], S, sit['gap']) if 'gap' in sit else None))
        obs_r, obs_c = [], []
        fc = {}; T = None; interest = fees = marks = newdebt = 0.0; short = differ = 0
        low = int(np.argmin(apr))
        for t in range(HMAX):
            mins = np.array([true_min(bal[k], apr[k]) for k in range(n)])
            if t in FORECAST_AT:
                o = best_order(bal, apr, mins, past, lr, pen, S, orders, HMAX)
                one = forecast_paths(bal, apr, mins, past, lr, pen, orders[o], S, np.ones((1, HMAX - t)), np.zeros((1, HMAX - t)), t)[0]
                idx = rng.integers(0, R.shape[0], P_PATHS)
                Bp = forecast_paths(bal, apr, mins, past, lr, pen, orders[o], S, R[idx, :HMAX - t], C[idx, :HMAX - t], t)
                k = len(obs_r); w = k / (k + K0)
                Rc = R[idx, :HMAX - t].copy(); Cc = C[idx, :HMAX - t].copy()
                if k >= 3:
                    own = rng.random(P_PATHS) < w
                    for p in np.nonzero(own)[0]:
                        starts = rng.integers(0, k - 2, (HMAX - t) // 3 + 1)
                        seq = np.concatenate([np.arange(s0, s0 + 3) for s0 in starts])[:HMAX - t]
                        Rc[p] = np.array(obs_r)[seq]; Cc[p] = np.array(obs_c)[seq]
                Cp = forecast_paths(bal, apr, mins, past, lr, pen, orders[o], S, Rc, Cc, t)
                fc[t] = (one, *np.percentile(Bp, [5, 50, 95]), *np.percentile(Cp, [5, 50, 95]))
            # life this month
            M = sum(min(min(mins[k], bal[k]) + past[k], bal[k]) for k in range(n) if bal[k] > 0.005)
            L = lo[t]; q = sit.get('to_card', 0.6)
            cash = max(L, 0.0)
            need_liv = max(0.0, -L)                                   # living costs + bills not covered
            need_min = max(0.0, M - cash) if protect else 0.0         # minimums not covered (only if protecting them)
            use = min(buf, need_liv); buf -= use; need_liv -= use
            use2 = min(buf, need_min); buf -= use2; need_min -= use2
            liv_card = need_liv * q                                   # rest of the living gap: unpaid other bills
            charge_plan = np.zeros(n); want = liv_card + need_min; min_card = 0.0
            for k in rate_order:                                      # lowest-rate card with room first
                if want <= 0: break
                room = max(0.0, limit[k] - bal[k])
                x = min(room, want); charge_plan[k] = x; want -= x
            got = charge_plan.sum()
            if protect:
                min_card = max(0.0, got - liv_card)                   # living gap goes on first, then minimums
                if L >= M: avail = max(min(S, L), M)
                else: avail = cash + use2 + min_card
                if avail + 1e-6 < M: forced += 1
            else:
                avail = min(S, cash)
            charge = got
            pay, was_short, same = decide(bal, apr, mins, past, lr, pen, avail, S, orders, HMAX)
            short += was_short; differ += (was_short and not same)
            fe, it, mk = apply_month(bal, apr, mins, past, lr, pen, ontime, pay)
            fees += fe; interest += it; marks += mk
            if charge > 0:
                bal += charge_plan; newdebt += charge
            obs_r.append(avail / S); obs_c.append(charge / S)
            if bal.max() <= 0.005:
                T = t + 1; break
        res.append(dict(T=T, fc=fc, interest=interest, fees=fees, marks=marks, newdebt=newdebt, short=short, differ=differ, forced=forced, months=t+1, cardmonths=sum(1 for _ in range(1))))
    return sit, res

if __name__ == '__main__':
    futures = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    which = sys.argv[2] if len(sys.argv) > 2 else 'all'
    t0 = time.time()
    pool = make_pool(123)
    print(f'pool built {time.time()-t0:.0f}s', flush=True)
    sits = situations()
    if which != 'all':
        base = [s for s in sits if s['S'] == 600 and s['n'] == 3 and s['dm'] == 24 and s['sav'] == 0]
        sits = [dict(b, protect=True, full=0.75, to_card=0.6, gap=g) for b in base for g in (0.0, 0.25, 0.5)]
    jobs = [(s, 1000 + i, futures, pool) for i, s in enumerate(sits)]
    out = []
    with Pool(2) as p:
        for i, r in enumerate(p.imap_unordered(run_situation, jobs)):
            out.append(r)
            if i % 10 == 0: print(f'{i+1}/{len(jobs)} situations · {time.time()-t0:.0f}s', flush=True)
    pickle.dump(out, open(f'study1_{which}_{futures}.pkl', 'wb'))
    print(f'done in {time.time()-t0:.0f}s')
