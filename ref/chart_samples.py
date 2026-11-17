import json, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
S = json.load(open('samples.json'))
fig, axes = plt.subplots(4, 1, figsize=(10, 9), sharex=True)
months = list(range(1, 25))
for ax, s in zip(axes, S):
    for m, j in zip(months, s['jobless']):
        if j: ax.axvspan(m - 0.5, m + 0.5, color='#E3E7EF', lw=0)
    ax.bar(months, s['A'], color='#3756A6', width=0.75, label='Money available for cards')
    ax.axhline(1.0, color='#555', lw=1, ls='--')
    ch = [c if c > 0.01 else 0 for c in s['charge']]
    if any(ch): ax.bar(months, [-c for c in ch], color='#C0352B', width=0.75, label='Emergency put on a card')
    ax.set_title(s['label'], loc='left', fontsize=11)
    ax.set_xlim(0.4, 24.6); ax.set_ylim(-3.2, 3.2); ax.set_yticks([-2, 0, 1, 2]); ax.set_yticklabels(['−2×', '0', 'plan', '2×'])
    ax.spines[['top', 'right']].set_visible(False)
axes[-1].set_xlabel('Month (Jan = 1; refunds arrive Feb–Apr)')
from matplotlib.patches import Patch
fig.legend(handles=[Patch(color='#3756A6', label='Money available for the cards'), Patch(color='#E3E7EF', label='Out of work (only a refund, if one arrives)'),
                    Patch(color='#C0352B', label='Emergency that ends up on a card (shown below 0)')], loc='upper right', fontsize=9, frameon=False)
fig.suptitle('Four simulated people, 24 months each  ·  dashed line = the planned monthly amount', x=0.01, ha='left', fontsize=12)
plt.tight_layout(rect=(0, 0, 1, 0.94))
plt.savefig('world_samples.png', dpi=150)
