import json, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from layer2b import run
from layer4 import series, library, STRAT, H
from layer4c import prior2, draw_z, EFF
K = 1294; P = 500; rng = np.random.default_rng(5)
r = run(9000, 21, 'middle', **json.load(open('fit_l2d_middle.json')), **STRAT)
c, cp, i, S, true, u = series(r)
libs = [library(w) for w in ('calm', 'middle', 'rough')]; PR = prior2(libs[0] + libs[1] + libs[2])
D0 = cp[K, 0]; ik, Sk, tk = i[K], S[K], true[K]
def post(t):
    obs = u[K, :t]; n = len(obs)
    if n == 0: return PR['m0'], PR['tau2'], PR['s0'] ** 2
    ob = np.median(obs) if n >= 3 else obs.mean()
    sd = 1.4826 * np.median(np.abs(obs - np.median(obs))) if n >= 3 else PR['s0']
    d = EFF * max(n - 1, 0); s2 = (PR['nu0'] * PR['s0'] ** 2 + d * sd ** 2) / (PR['nu0'] + d)
    prec = 1 / PR['tau2'] + n / s2; return (PR['m0'] / PR['tau2'] + n * ob / s2) / prec, 1 / prec, s2
def futures(t):
    pm, pv, s2 = post(t); cur = D0 if t == 0 else c[K, t - 1]
    mu = rng.normal(pm, np.sqrt(pv), P); U = draw_z(PR['z'], P, H, rng) * np.sqrt(s2) + mu[:, None]
    paths = np.empty((P, H + 1)); paths[:, 0] = cur; b = np.full(P, cur); done = np.full(P, H + 1.0); alive = np.ones(P, bool)
    for m in range(H):
        b = np.where(alive, b * (1 + ik) - U[:, m] * Sk, 0.0); hit = alive & (b <= 0.005)
        done[hit] = m + 1; alive &= ~hit; paths[:, m + 1] = np.maximum(b, 0)
    return pm, pv, s2, done + t - 1, paths     # done: absolute month index of card-free
lv = json.load(open('l4c_levels.json'))['all']
res = {t: futures(t) for t in (0, 6, 12)}
INK, INK2, GRID = '#0b0b0b', '#52514e', '#e4e3df'; COL = {0: '#86b6ef', 6: '#2a78d6', 12: '#0d366b'}; TRUE = '#eb6834'
plt.rcParams.update({'text.parse_math': False, 'font.family': 'DejaVu Sans', 'font.size': 10, 'text.usetex': False, 'axes.edgecolor': GRID, 'axes.labelcolor': INK2,
                     'xtick.color': INK2, 'ytick.color': INK2, 'axes.spines.top': False, 'axes.spines.right': False})
fig, ax = plt.subplots(3, 1, figsize=(9, 11.5), facecolor='#fcfcfb')
for a in ax: a.set_facecolor('#fcfcfb'); a.grid(axis='y', color=GRID, lw=0.8)
# (1) posterior of typical paydown
x = np.linspace(-1.5, 5.5, 400)
for t in (0, 6, 12):
    pm, pv = res[t][0], res[t][1]; y = np.exp(-(x - pm) ** 2 / (2 * pv)) / np.sqrt(2 * np.pi * pv)
    lab = 'Before any check-in (population)' if t == 0 else f'After {t} check-ins'
    ax[0].plot(x, y, color=COL[t], lw=2, label=f'{lab}: {pm:.2f} ± {np.sqrt(pv):.2f}')
ax[0].axvline(np.median(u[K, :tk]), color=TRUE, lw=1.5, ls='--', label=f'What this person actually did (median {np.median(u[K, :tk]):.2f})')
ax[0].set_title('1 · Belief about this person\'s typical monthly paydown (× their stated $%.0f)' % Sk, loc='left', color=INK, fontsize=11)
ax[0].set_xlabel('Typical monthly paydown ÷ stated amount'); ax[0].set_yticks([]); ax[0].legend(frameon=False, fontsize=9, loc='upper right')
# (2) card-free month distribution
bins = np.arange(0, 122, 2)
for t in (0, 6, 12):
    dn = res[t][3]; ax[1].hist(np.minimum(dn, 120), bins=bins, histtype='step', lw=2, color=COL[t],
                               label=('Month 0' if t == 0 else f'Month {t}') + f': even chance by month {np.median(dn):.0f}, 8 in 10 by {np.percentile(dn, 90):.0f}')
ax[1].axvline(tk, color=TRUE, lw=1.5, ls='--', label=f'Actual card-free month: {tk}')
ax[1].set_title('2 · 500 simulated futures: when the cards reach zero', loc='left', color=INK, fontsize=11)
ax[1].set_xlabel('Months from start (120 = 10 years or more)'); ax[1].set_ylabel('Futures'); ax[1].legend(frameon=False, fontsize=9)
# (3) balance fan from month 6
t = 6; paths = res[t][4]; mo = np.arange(t - 1, t - 1 + H + 1)
lo, md, hi = np.percentile(paths, [10, 50, 90], axis=0)
ax[2].fill_between(mo, lo, hi, color='#cde2fb', lw=0, label='8 in 10 futures fall in this band')
for p in paths[:30]: ax[2].plot(mo, p, color='#86b6ef', lw=0.6, alpha=0.6)
ax[2].plot(mo, md, color='#2a78d6', lw=2, label='Middle future')
act = np.concatenate([[D0], c[K, :tk + 1]])
ax[2].plot(np.arange(-1, len(act) - 1), act, color=TRUE, lw=2, label='What actually happened')
ax[2].axvline(t - 1, color=INK2, lw=0.8, ls=':'); ax[2].text(t - 0.5, act.max() * 0.97, 'forecast made here (month 6)', color=INK2, fontsize=9)
ax[2].set_xlim(-1, 72); ax[2].set_ylim(0, act.max() * 1.05)
ax[2].set_title('3 · Balance paths from month 6: 30 of the 500 futures', loc='left', color=INK, fontsize=11)
ax[2].set_xlabel('Months from start'); ax[2].set_ylabel('Card balance ($)'); ax[2].legend(frameon=False, fontsize=9)
fig.suptitle(f'One app user (Middle world): ${D0:,.0f} owed at {ik*1200:.1f}%, says ${Sk:.0f} a month', x=0.02, ha='left', fontsize=13, color=INK, fontweight='bold')
fig.tight_layout(rect=(0, 0, 1, 0.97)); fig.savefig('/tmp/claude-0/-home-claude/365d7651-b10f-5680-9727-52e061d73b18/scratchpad/person_forecast.png', dpi=160)
for t in (0, 6, 12): print(t, 'post %.2f±%.2f noise %.2f' % (res[t][0], np.sqrt(res[t][1]), np.sqrt(res[t][2])), 'median', np.median(res[t][3]), 'p10/p90', np.percentile(res[t][3], [10, 90]))
print('true', tk, 'u median', np.median(u[K, :tk]))
