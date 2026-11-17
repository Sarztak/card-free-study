import random, numpy as np
from engine import Card, simulate, best_order
random.seed(42)
same=0; N=0; regrets=[]; rel=[]; diffs=[]; ex=[]
for case in range(500):
    n = random.randint(2, 5); cards = []
    for k in range(n):
        b = random.choice([600, 1500, 3000, 5000, 9000]) * random.uniform(.7, 1.3); apr = random.uniform(.15, .30)
        cards.append(Card(f'c{k}', b, apr, round(max(25, b * apr / 12 + .01 * b), 2)))
    B = sum(c.minimum for c in cards) * random.uniform(1.1, 2.5)
    key, order, r = best_order(cards, lambda m: B)
    aval = sorted(range(n), key=lambda k: -cards[k].apr)
    ra = simulate(cards, lambda m: B, aval)
    small = sorted(range(n), key=lambda k: cards[k].balance)
    rs = simulate(cards, lambda m: B, small)
    N += 1
    if order == aval: same += 1
    regrets.append(ra.interest - r.interest); rel.append((ra.interest - r.interest) / r.interest)
    diffs.append(rs.interest - r.interest)
    if order != aval and len(ex) < 4:
        ex.append((cards, order, aval, r.interest, ra.interest, B))
regrets = np.array(regrets); diffs = np.array(diffs)
print(f"best order = highest rate first in {same}/{N} sets ({100*same/N:.0f}%)")
print(f"when it isn't, highest-rate-first costs extra: median ${np.median(regrets[regrets>0.005]):.2f}, max ${regrets.max():.2f} (max {100*max(rel):.2f}% of interest)")
print(f"smallest balance first costs extra vs best: median ${np.median(diffs):.0f}, max ${diffs.max():.0f}")
for cards, o, a, ib, ia, B in ex:
    print(f"\nexample: ${B:.0f}/month")
    for k, c in enumerate(cards): print(f"   card {k}: ${c.balance:,.0f} at {100*c.apr:.1f}%, minimum ${c.minimum:.0f}")
    print(f"   best order {o} interest ${ib:.2f} | highest rate first {a} ${ia:.2f}")
