import random, numpy as np
from e0_milp import solve_milp
from engine import *
random.seed(42)
for case in range(20):
    n = random.randint(2, 5); cards = []
    for k in range(n):
        b = random.choice([600, 1500, 3000, 5000, 9000]) * random.uniform(.7, 1.3); apr = random.uniform(.15, .30)
        cards.append(Card(f'c{k}', b, apr, round(max(25, b * apr / 12 + .01 * b), 2)))
    B = sum(c.minimum for c in cards) * random.uniform(1.1, 2.5)
    key, order, r = best_order(cards, lambda m: B)
    T=r.months+6
    res = solve_milp(cards, B, T)
    d=r.interest-res.fun
    if abs(d)>0.5:
        print(f"case {case} diff {d:.2f} n={n} B={B:.0f} months={r.months} order={order}")
        for c in cards: print(f"   {c.name} bal {c.balance:.0f} apr {c.apr:.3f} min {c.minimum:.0f}")
        nb=n*(T+1); x=res.x
        P=np.array([[x[nb+i*T+t] for t in range(T)] for i in range(n)])
        Bb=np.array([[x[i*(T+1)+t] for t in range(T+1)] for i in range(n)])
        print("   MILP payments by month:")
        for t in range(min(T,r.months+2)): print("     ",t, " ".join(f"{P[i,t]:8.1f}" for i in range(n)), " | bal ", " ".join(f"{Bb[i,t]:8.1f}" for i in range(n)))
