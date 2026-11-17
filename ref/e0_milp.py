"""E0b: can any split of the money beat the best payment order? Steady world, no promo, no new spending.
The mixed-integer programme chooses every card's payment every month freely (any split), subject to:
  b[i,t+1] = b[i,t](1+r_i) − p[i,t](1 + 0.3 r_i)      (same interest timing as the engine)
  Σ_i p[i,t] ≤ B,  0 ≤ p ≤ b,
  p[i,t] ≥ minimum unless the card is paid in full that month   (binary z),
  every balance at zero by month T.
Objective: total interest. If the order search is optimal, MILP ≥ enumeration (minus a few cents for trailing interest)."""
import numpy as np, random, time
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix
from engine import Card, simulate, best_order, PAY_LATE_SHARE as F

def solve_milp(cards, B, T):
    n = len(cards); r = [c.apr / 12 for c in cards]; M = max(c.balance for c in cards) * 3 + 1000
    # variable layout: b[i,t] t=0..T, p[i,t], z[i,t] (paid in full), w[i,t] (trailing interest settled with the final payment)
    nb = n * (T + 1); npv = n * T
    def ib(i, t): return i * (T + 1) + t
    def ip(i, t): return nb + i * T + t
    def iz(i, t): return nb + npv + i * T + t
    def iw(i, t): return nb + 2 * npv + i * T + t
    nv = nb + 3 * npv
    c = np.zeros(nv)
    for i in range(n):
        for t in range(T):
            c[ib(i, t)] += r[i]; c[ip(i, t)] -= F * r[i]
    rows = []; lo = []; hi = []
    A = lil_matrix((n * (T + 1) + T + 4 * n * T, nv)); k = 0
    for i in range(n):
        A[k, ib(i, 0)] = 1; lo.append(cards[i].balance); hi.append(cards[i].balance); k += 1
        for t in range(T):
            A[k, ib(i, t + 1)] = 1; A[k, ib(i, t)] = -(1 + r[i]); A[k, ip(i, t)] = 1 + F * r[i]; A[k, iw(i, t)] = 1; lo.append(0); hi.append(0); k += 1
    for t in range(T):
        for i in range(n): A[k, ip(i, t)] = 1
        lo.append(-np.inf); hi.append(B); k += 1
    for i in range(n):
        for t in range(T):
            A[k, ip(i, t)] = 1; A[k, ib(i, t)] = -1; lo.append(-np.inf); hi.append(0); k += 1           # p ≤ b
            A[k, ip(i, t)] = 1; A[k, iz(i, t)] = M; lo.append(cards[i].minimum); hi.append(np.inf); k += 1  # p ≥ m − M z
            A[k, ip(i, t)] = 1; A[k, ib(i, t)] = -1; A[k, iz(i, t)] = -M; lo.append(-M); hi.append(np.inf); k += 1  # p ≥ b − M(1−z)
            A[k, iw(i, t)] = 1; A[k, iz(i, t)] = -M; lo.append(-np.inf); hi.append(0); k += 1                     # w only when paid in full
    A = A.tocsr()[:k]
    lb = np.zeros(nv); ub = np.full(nv, np.inf)
    for i in range(n): ub[ib(i, T)] = 0.0                     # cleared by month T
    ub[nb + npv: nb + 2 * npv] = 1
    integrality = np.zeros(nv); integrality[nb + npv: nb + 2 * npv] = 1
    res = milp(c, constraints=LinearConstraint(A, lo, hi), bounds=Bounds(lb, ub), integrality=integrality,
               options=dict(time_limit=20, mip_rel_gap=1e-5, disp=False))
    return res

if __name__ == "__main__":
    random.seed(42)
    rels = []; N = int(__import__("sys").argv[1]) if len(__import__("sys").argv)>1 else 500; diffs = []; worse = 0; t0 = time.time(); fails = 0
    for case in range(N):
        n = random.randint(2, 5); cards = []
        for k in range(n):
            b = random.choice([600, 1500, 3000, 5000, 9000]) * random.uniform(.7, 1.3); apr = random.uniform(.15, .30)
            cards.append(Card(f'c{k}', b, apr, round(max(25, b * apr / 12 + .01 * b), 2)))
        B = sum(c.minimum for c in cards) * random.uniform(1.1, 2.5)
        key, order, r = best_order(cards, lambda m: B)
        enum_interest = r.interest
        res = solve_milp(cards, B, r.months + 6)
        if res.status != 0:
            fails += 1; continue
        d = enum_interest - res.fun          # > 0 means some free split beats the best order
        diffs.append(d); rels.append(d/max(enum_interest,1))
        if case % 25 == 0: print(f"  case {case}: n={n} months={r.months} best-order ${enum_interest:.2f} free-split ${res.fun:.2f} ({time.time()-t0:.0f}s)", flush=True)
        if d > 1.0: worse += 1
    diffs = np.array(diffs)
    print(f"cases solved: {len(diffs)} / {N} (solver failures {fails}) in {time.time()-t0:.0f}s")
    print(f"best order minus best free split, interest $: median {np.median(diffs):.2f}, max {diffs.max():.2f}, min {diffs.min():.2f}")
    print(f"cases where a free split beats the best order by more than $1: {worse}")
    rel=np.array(rels); print(f"as a share of total interest: median {100*np.median(rel):.3f}%, max {100*rel.max():.3f}%")
    print(f"cases where a free split is better by more than $5: {(diffs>5).sum()}")
