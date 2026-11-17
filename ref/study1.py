"""Study 1: normal cards, no promo. A simulated person's life (the world) + the app's monthly plan and forecasts.

World (truth, the app never sees it): income, living costs, wobble by income type, dips, job loss, bills, savings.
App sees: balances, rates, minimums, late fee / penalty rate (from the statement), the stated monthly amount S,
          and at each check-in the new balances and what was paid this month.
Each month: life → money available → app searches every plan (orders; in short months also which minimums to cover)
            → payments → fees / penalty rate / interest → new debt from shortfalls onto the lowest-rate card.
Forecasts at months 0, 3, 6, 12:  A plain (every month goes to plan), B Monte Carlo with population ups and downs,
                                  C = B mixed with the person's own observed months (learning).
"""
import numpy as np, itertools, time, sys, json
from numba import njit

PAY_LATE = 0.3        # payment lands ~70% into the cycle
FEE1, FEE2, PEN = 30.0, 41.0, 0.2999
HMAX = 120            # 10 years
INCOME = 4000.0

# ---------- world parameters (agreed) ----------
SIG = {'stable': 0.04, 'typical': 0.15, 'volatile': 0.30}
DIPSCALE = {'stable': 0.25, 'typical': 1.0, 'volatile': 2.0}

def draw_life(rng, kind, S, months=HMAX, living_base=None):
    """Money left over each month (can be negative), in dollars."""
    si = SIG[kind]
    inc = INCOME * (1 + si * rng.standard_normal(months))
    for (pr, lo, hi) in ((0.12, 0.10, 0.30), (0.03, 0.30, 0.60)):
        hit = rng.random(months) < pr * DIPSCALE[kind]
        inc -= hit * rng.uniform(lo, hi, months) * INCOME
    out = False; ex = 0.0
    for t in range(months):
        if not out and rng.random() < 0.005:
            out = True; ex = 0.45 if rng.random() < 0.75 else 0.08
        if out:
            inc[t] = 0.45 * INCOME
            if rng.random() < ex: out = False
    lb = (INCOME - S) if living_base is None else living_base
    living = lb * (1 + 0.85 * si * rng.standard_normal(months))
    bills = np.zeros(months)
    for (pr, med, sg) in ((0.038, 0.40, 0.8), (0.25, 0.08, 0.6)):
        hit = rng.random(months) < pr
        bills += hit * med * INCOME * np.exp(sg * rng.standard_normal(months))
    return inc - living - bills

# ---------- card mechanics shared by world and planner ----------
@njit(cache=True)
def true_min(b, apr):
    if b <= 0.005: return 0.0
    m = b * apr / 12 + 0.01 * b
    if m < 25.0: m = 25.0
    return min(m, b)

@njit(cache=True)
def plan_cost(bal, apr, mins, past, late_run, pen, first_pay, order, S, horizon):
    """Cost of: this month's payments `first_pay`, then every later month budget S, minimums held at `mins`
    (statement), extra by `order`. Returns (total cost, months to payoff or horizon+1)."""
    n = bal.shape[0]
    b = bal.copy(); pd = past.copy(); lr = late_run.copy(); pn = pen.copy(); ontime = np.zeros(n)
    cost = 0.0
    for t in range(horizon):
        pay = np.zeros(n)
        if t == 0:
            for k in range(n): pay[k] = first_pay[k]
        else:
            due = np.zeros(n); tot = 0.0
            for k in range(n):
                if b[k] > 0.005:
                    due[k] = min(mins[k], b[k]) + pd[k]
                    if due[k] > b[k]: due[k] = b[k]
                    tot += due[k]
            left = S
            if left >= tot:
                for k in range(n): pay[k] = due[k]
                left -= tot
            else:  # largest dues first (planner's assumption for future short months)
                idx = np.argsort(-due)
                for j in range(n):
                    k = idx[j]
                    if due[k] > 0 and due[k] <= left: pay[k] = due[k]; left -= due[k]
            for j in range(n):
                k = order[j]
                if left <= 0: break
                room = b[k] - pay[k]
                if room > 0:
                    x = min(left, room); pay[k] += x; left -= x
        alive = False
        for k in range(n):
            if b[k] <= 0.005: continue
            due_k = min(mins[k], b[k]) + pd[k]
            if due_k > b[k]: due_k = b[k]
            if pay[k] + 1e-6 < due_k:
                cost += FEE2 if lr[k] > 0 else FEE1
                lr[k] += 1; pd[k] = due_k - pay[k]; ontime[k] = 0
                if lr[k] >= 2: pn[k] = 1
            else:
                lr[k] = 0; pd[k] = 0.0; ontime[k] += 1
                if pn[k] == 1 and ontime[k] >= 6: pn[k] = 0
            r = (PEN if pn[k] == 1 else apr[k]) / 12
            i = max(0.0, b[k] - PAY_LATE * pay[k]) * r
            cost += i
            if pay[k] >= b[k] - 0.005:
                b[k] = 0.0; pd[k] = 0.0
            else:
                b[k] = b[k] - pay[k] + i; alive = True
        if not alive:
            return cost, t + 1
    return cost + 1e9, horizon + 1   # never pays off within horizon: heavily penalised

@njit(cache=True)
def decide(bal, apr, mins, past, late_run, pen, avail, S, orders, horizon):
    """Search every plan for this month. Returns (payments, chosen-was-short-month, searched choice == largest-first)."""
    n = bal.shape[0]
    due = np.zeros(n); tot = 0.0
    for k in range(n):
        if bal[k] > 0.005:
            due[k] = min(mins[k], bal[k]) + past[k]
            if due[k] > bal[k]: due[k] = bal[k]
            tot += due[k]
    best = 1e18; best_pay = np.zeros(n)
    if avail + 1e-9 >= tot:
        for o in range(orders.shape[0]):
            pay = due.copy(); left = avail - tot
            for j in range(n):
                k = orders[o, j]
                if left <= 0: break
                room = bal[k] - pay[k]
                if room > 0:
                    x = min(left, room); pay[k] += x; left -= x
            c, m = plan_cost(bal, apr, mins, past, late_run, pen, pay, orders[o], S, horizon)
            if c < best: best = c; best_pay = pay
        return best_pay, False, True
    # short month: every group of minimums to cover × every order for the leftover
    lf = np.zeros(n); left = avail; idx = np.argsort(-due)
    for j in range(n):
        k = idx[j]
        if due[k] > 0 and due[k] <= left: lf[k] = due[k]; left -= due[k]
    for mask in range(1 << n):
        s = 0.0; ok = True
        for k in range(n):
            if (mask >> k) & 1:
                if due[k] <= 0: ok = False; break
                s += due[k]
        if not ok or s > avail + 1e-9: continue
        for o in range(orders.shape[0]):
            pay = np.zeros(n); left = avail - s
            for k in range(n):
                if (mask >> k) & 1: pay[k] = due[k]
            for j in range(n):
                k = orders[o, j]
                if left <= 0: break
                room = bal[k] - pay[k]
                if room > 0:
                    x = min(left, room); pay[k] += x; left -= x
            c, m = plan_cost(bal, apr, mins, past, late_run, pen, pay, orders[o], S, horizon)
            if c < best: best = c; best_pay = pay
    same = True
    for k in range(n):
        if (best_pay[k] >= due[k] - 1e-6) != (lf[k] >= due[k] - 1e-6 and due[k] > 0): same = False
    return best_pay, True, same

@njit(cache=True)
def forecast_paths(bal, apr, mins, past, late_run, pen, order, S, ratios, charges, start_t):
    """Play forward many futures with a fixed order (no search, for speed). ratios/charges: paths × months,
    money available as a share of S, and new debt as a share of S. Returns payoff month per path (absolute)."""
    P = ratios.shape[0]; n = bal.shape[0]; T = ratios.shape[1]
    out = np.empty(P)
    low = 0
    for k in range(n):
        if apr[k] < apr[low]: low = k
    for p in range(P):
        b = bal.copy(); pd = past.copy(); lr = late_run.copy(); pn = pen.copy(); ontime = np.zeros(n)
        done = HMAX + 1
        for t in range(T):
            if start_t + t >= HMAX: break
            avail = S * ratios[p, t]
            due = np.zeros(n); tot = 0.0
            for k in range(n):
                if b[k] > 0.005:
                    due[k] = min(mins[k], b[k]) + pd[k]
                    if due[k] > b[k]: due[k] = b[k]
                    tot += due[k]
            pay = np.zeros(n); left = avail
            if left >= tot:
                for k in range(n): pay[k] = due[k]
                left -= tot
            else:
                idx = np.argsort(-due)
                for j in range(n):
                    k = idx[j]
                    if due[k] > 0 and due[k] <= left: pay[k] = due[k]; left -= due[k]
            for j in range(n):
                k = order[j]
                if left <= 0: break
                room = b[k] - pay[k]
                if room > 0:
                    x = min(left, room); pay[k] += x; left -= x
            alive = False
            for k in range(n):
                if b[k] <= 0.005: continue
                due_k = min(mins[k], b[k]) + pd[k]
                if due_k > b[k]: due_k = b[k]
                if pay[k] + 1e-6 < due_k:
                    lr[k] += 1; pd[k] = due_k - pay[k]; ontime[k] = 0
                    if lr[k] >= 2: pn[k] = 1
                else:
                    lr[k] = 0; pd[k] = 0.0; ontime[k] += 1
                    if pn[k] == 1 and ontime[k] >= 6: pn[k] = 0
                r = (PEN if pn[k] == 1 else apr[k]) / 12
                i = max(0.0, b[k] - PAY_LATE * pay[k]) * r
                if pay[k] >= b[k] - 0.005:
                    b[k] = 0.0; pd[k] = 0.0
                else:
                    b[k] = b[k] - pay[k] + i; alive = True
            c = charges[p, t] * S
            if c > 0:
                b[low] += c; alive = True
            if not alive:
                done = start_t + t + 1; break
        out[p] = done
    return out

# average monthly cost of life's surprises (dips, job loss, bills, wobble), by income type, at $4,000 income
SHOCK_COST = {}
def shock_cost(kind, S=600.0, n=4000, seed=99):
    if kind not in SHOCK_COST:
        r = np.random.default_rng(seed)
        SHOCK_COST[kind] = S - np.mean([draw_life(r, kind, S).mean() for _ in range(n)])
    return SHOCK_COST[kind]

def living_for_gap(kind, S, gap):
    """Regular living costs set so the person's real average spare money is S × (1 − gap)."""
    return (INCOME - S) - shock_cost(kind) + gap * S
