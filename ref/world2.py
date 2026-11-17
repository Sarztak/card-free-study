"""World model v2: a person's financial life, independent of any app.

Units: one month of the person's normal take-home income = 1.0 (median ≈ $3,780, Kuchler & Pagel users).

A person has:
  income type, normal leftover share s, savings buffer, card debts (balances, APRs, minimums, maybe a promo),
  everyday card spending share, and, when they join an app, a stated monthly payoff amount P = optimism × s.
Each month:
  income   = 1 + noise (by type) − one-month dips; during job loss, unemployment benefits only
  living   = (1 − s) × (1 + noise correlated with income)
  bills    = occasional large / small unexpected costs
  leftover = income − living − bills
  payment toward the debt = min(P, leftover) if leftover > 0, else 0
  shortfall (leftover < 0) → savings first, then partly onto a card (new debt), the rest by other means
"""
import numpy as np
from dataclasses import dataclass, field
from typing import List, Optional

DOLLARS = 3780  # median monthly income of Kuchler & Pagel's card paydown users, to show dollars

W = dict(
    # Income type (Fed SHED 2025: 30% of adults had income that varied at least occasionally).
    kind_p={'stable': 0.70, 'typical': 0.22, 'volatile': 0.08},
    # Month-to-month noise in income, share of income (JPMC: median family 36% month-to-month change, which includes
    # pay-cycle timing; ASSUMED lower for the stable group).
    sigma_inc={'stable': 0.04, 'typical': 0.15, 'volatile': 0.30},
    # Spending varies ~15% less than income (JPMC) and partly follows it (ASSUMED correlation 0.5).
    spend_vol_ratio=0.85, spend_corr=0.5,
    # One-month dips (JPMC hourly workers: >30% drop in 3% of months, 10–30% in 12%), scaled by type (ASSUMED).
    dips=[(0.12, 0.10, 0.30), (0.03, 0.30, 0.60)], dip_scale={'stable': 0.25, 'typical': 1.0, 'volatile': 2.0},
    # Job loss into unemployment: ~0.5%/month (BLS layoffs are 1.0%/month but many move straight to a new job);
    # spells: 75% short (exit 45%/month, median ~1.5 months), 25% long (exit 8%/month). Benefits ≈ 45% of pay.
    job_loss=0.005, spell=(0.75, 0.45, 0.08), benefit=0.45,
    # Unexpected bills (JPMC: 37% of families/year have a large medical/auto/tax payment, median $1,520 ≈ 0.40 of income
    # at $3,780; log-normal spread 0.8). Smaller spikes ~every 4 months, median 0.08 of income (ASSUMED size).
    bills=[(0.038, 0.40, 0.8), (0.25, 0.08, 0.6)],
    # Normal leftover share s. Calibrated (see calib2.py) so stated plans and actual paydown match Kuchler & Pagel:
    # median 15% of income, log-normal spread 0.5. (BEA personal saving rate is 3.8%, but these are people who have
    # chosen to put money toward debt; K&P users planned 16% (median) to 23% (mean) of income.)
    s_median=0.15, s_sigma=0.5,
    # Savings buffer: SHED 55% have 3 months saved (all adults); K&P users' median cash ≈ 0.55 months of income.
    # ASSUMED 40% have a buffer of 0.5–3 months; it is not refilled during payoff.
    has_savings=0.40, buffer=(0.5, 3.0),
    # Of a shortfall savings can't cover: share that goes on a card (SHED: ~40% of those unable to pay cash would
    # use a card; card carriers likely more). ASSUMED 0.6, range 0.4–0.8.
    to_card=0.6,
    # Tax refund in Feb–Apr: 73% get one (IRS 2026), average $3,676 ≈ 0.97 of income; share to debt φ (survey intent
    # 20–34%): ASSUMED 0.3.
    refund=(0.73, 0.97, 0.5), phi=0.30,
    # Card debt at the start (K&P: mean $13,808 ≈ 3.6× income; 25th pct 1.4×, 75th ~5×): log-normal median 2.8×, spread 0.8.
    debt_median=2.8, debt_sigma=0.8,
    # Number of cards carrying a balance (ASSUMED; Experian: average 3.7 active cards, 25% use one).
    ncards_p=[0.30, 0.30, 0.20, 0.12, 0.05, 0.03],
    # APRs: Fed G.19 22.36% on accounts assessed interest (Q3 2026); spread ASSUMED sd 4 points, 12–32%.
    apr_mean=0.2236, apr_sd=0.04,
    # Everyday purchases on cards: K&P users put ~31% of purchases on cards.
    card_spend_share=0.31,
    # Promo balance (0% intro or deferred interest): ASSUMED 20% of people; 0.2–1.0 of income; 3–18 months left.
    promo_p=0.20,
    # Optimism: stated payoff P = o × s. Calibrated so planned vs actual paydown matches Kuchler & Pagel
    # (~25–30 cents of debt reduction per planned dollar over 90 days; naive ~13–18c, sophisticated ~52–55c; 55% naive).
    naive_share=0.55, o_naive=(1.6, 0.4), o_soph=(1.0, 0.2),
)


@dataclass
class CardDebt:
    balance: float
    apr: float
    minimum: float
    promo: bool = False
    promo_months: int = 0
    deferred: bool = False


@dataclass
class PersonW:
    kind: str
    s: float
    buffer: float
    naive: bool
    optimism: float
    cards: List[CardDebt]
    start_month: int

    @property
    def stated(self):              # what they tell an app they'll pay each month
        return self.optimism * self.s


def draw_person(rng, w=W):
    kind = rng.choice(list(w['kind_p']), p=list(w['kind_p'].values()))
    s = w['s_median'] * np.exp(w['s_sigma'] * rng.standard_normal())
    sav = rng.random() < w['has_savings']
    naive = rng.random() < w['naive_share']
    om, osg = w['o_naive'] if naive else w['o_soph']
    o = max(1.0, om * np.exp(osg * rng.standard_normal()))
    D = w['debt_median'] * np.exp(w['debt_sigma'] * rng.standard_normal())
    n = int(rng.choice(np.arange(1, 7), p=w['ncards_p']))
    shares = rng.dirichlet(np.ones(n) * 1.5)
    cards = []
    for k in range(n):
        b = D * shares[k]
        apr = float(np.clip(rng.normal(w['apr_mean'], w['apr_sd']), 0.12, 0.32))
        mn = max(25 / DOLLARS, b * apr / 12 + 0.01 * b)
        cards.append(CardDebt(b, apr, mn))
    if rng.random() < w['promo_p']:
        pb = rng.uniform(0.2, 1.0)
        cards.append(CardDebt(pb, 0.2699, max(25 / DOLLARS, 0.03 * pb), promo=True,
                              promo_months=int(rng.integers(3, 19)), deferred=bool(rng.random() < 0.5)))
    return PersonW(kind, s, rng.uniform(*w['buffer']) if sav else 0.0, naive, o, cards, int(rng.integers(0, 12)))


def draw_life(p: PersonW, months: int, rng, w=W):
    """One possible future for this person. Returns dict of monthly arrays (income units)."""
    si = w['sigma_inc'][p.kind]
    z1 = rng.standard_normal(months); z2 = rng.standard_normal(months)
    inc = 1.0 + si * z1
    for (pr, lo, hi) in w['dips']:
        hit = rng.random(months) < pr * w['dip_scale'][p.kind]
        inc -= hit * rng.uniform(lo, hi, months)
    jobless = np.zeros(months, bool); out = False; ex = 0.0
    for t in range(months):
        if not out and rng.random() < w['job_loss']:
            out = True; ex = w['spell'][1] if rng.random() < w['spell'][0] else w['spell'][2]
        jobless[t] = out
        if out and rng.random() < ex: out = False
    inc = np.where(jobless, w['benefit'], inc)
    ss = si * w['spend_vol_ratio']
    living = (1 - p.s) * (1 + ss * (w['spend_corr'] * z1 + np.sqrt(1 - w['spend_corr'] ** 2) * z2))
    bills = np.zeros(months)
    for (pr, med, sg) in w['bills']:
        hit = rng.random(months) < pr
        bills += hit * med * np.exp(sg * rng.standard_normal(months))
    refund = np.zeros(months)
    for t in range(months):
        if (p.start_month + t) % 12 in (1, 2, 3) and rng.random() < w['refund'][0] / 3:
            refund[t] = w['refund'][1] * np.exp(w['refund'][2] * rng.standard_normal() - w['refund'][2] ** 2 / 2)
    leftover = inc - living - bills
    pay = np.zeros(months); charge = np.zeros(months); unpaid = np.zeros(months); buf = p.buffer
    for t in range(months):
        if leftover[t] >= 0:
            pay[t] = min(p.stated, leftover[t])
        else:
            gap = -leftover[t]; use = min(buf, gap); buf -= use; gap -= use
            oncard = gap * w['to_card']; charge[t] = oncard; unpaid[t] = gap - oncard
        pay[t] += w['phi'] * refund[t]
    return dict(income=inc, living=living, bills=bills, leftover=leftover, pay=pay, charge=charge,
                unpaid=unpaid, refund=refund, jobless=jobless)
