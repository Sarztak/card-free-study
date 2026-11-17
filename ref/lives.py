import numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from world2 import *
rng = np.random.default_rng(7)
# pick four contrasting people
people = []
while len(people) < 4:
    p = draw_person(rng)
    want = [('stable', False), ('typical', True), ('typical', False), ('volatile', False)][len(people)]
    if p.kind == want[0] and (p.buffer > 0) == want[1]: people.append(p)
fig, axes = plt.subplots(4, 1, figsize=(10, 10.5), sharex=True)
m = np.arange(1, 25)
for ax, p in zip(axes, people):
    L = draw_life(p, 24, rng)
    for t in range(24):
        if L['jobless'][t]: ax.axvspan(t + 0.5, t + 1.5, color='#E3E7EF', lw=0)
    ax.bar(m, L['pay'] * DOLLARS, color='#3756A6', width=0.75)
    ax.bar(m, -L['charge'] * DOLLARS, color='#C0352B', width=0.75)
    ax.axhline(p.stated * DOLLARS, color='#555', lw=1, ls='--')
    ax.axhline(p.s * DOLLARS, color='#2A7349', lw=1, ls=':')
    D = sum(c.balance for c in p.cards) * DOLLARS
    ax.set_title(f"{p.kind} income · {'savings' if p.buffer else 'no savings'} · {'over-optimistic' if p.naive else 'realistic'} planner · "
                 f"{len(p.cards)} card{'s' if len(p.cards)>1 else ''}, ${D:,.0f} owed · says ${p.stated*DOLLARS:,.0f}/mo, normally has ${p.s*DOLLARS:,.0f} spare",
                 loc='left', fontsize=9.5)
    ax.spines[['top', 'right']].set_visible(False); ax.set_ylabel('$ per month', fontsize=8)
axes[-1].set_xlabel('Month')
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
fig.legend(handles=[Patch(color='#3756A6', label='Paid toward the debt'), Patch(color='#C0352B', label='New debt put on a card (below 0)'),
                    Patch(color='#E3E7EF', label='Out of work'), Line2D([], [], color='#555', ls='--', label='What they tell an app they will pay'),
                    Line2D([], [], color='#2A7349', ls=':', label='What they normally have spare')], loc='upper center', ncol=3, fontsize=8.5, frameon=False)
plt.tight_layout(rect=(0, 0, 1, 0.95)); plt.savefig('world2_lives.png', dpi=150)
# population summary
rng = np.random.default_rng(1); rows = []
for i in range(4000):
    p = draw_person(rng); L = draw_life(p, 24, rng)
    rows.append((p.stated, L['pay'].mean(), (L['pay'] < 0.5 * p.stated).mean(), (L['pay'] <= 1e-9).mean(), L['charge'].sum() / 2, L['jobless'].any(), p.naive, sum(c.balance for c in p.cards), len(p.cards), any(c.promo for c in p.cards)))
R = np.array(rows, dtype=float)
print(f"people: 4,000 · 24 months each")
print(f"stated monthly payoff: median ${np.median(R[:,0])*DOLLARS:,.0f} ({np.median(R[:,0]):.0%} of income)")
print(f"actually paid on average, as share of stated: all {R[:,1].sum()/R[:,0].sum():.0%} · over-optimistic {R[R[:,6]==1,1].sum()/R[R[:,6]==1,0].sum():.0%} · realistic {R[R[:,6]==0,1].sum()/R[R[:,6]==0,0].sum():.0%}")
print(f"months paying under half the stated amount: {R[:,2].mean():.0%}; months paying nothing: {R[:,3].mean():.0%}")
print(f"new debt on cards per year: median ${np.median(R[:,4])*DOLLARS:,.0f}, mean ${R[:,4].mean()*DOLLARS:,.0f}; people with any: {(R[:,4]>0).mean():.0%}")
print(f"out of work at some point in 2 years: {R[:,5].mean():.0%}")
print(f"starting debt: median ${np.median(R[:,7])*DOLLARS:,.0f}; cards: mean {R[:,8].mean():.1f}; with a promo: {R[:,9].mean():.0%}")
