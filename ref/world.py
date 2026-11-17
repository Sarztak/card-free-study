"""World model: realistic months for one person paying down cards (plan section 4.2).

Everything is scaled to monthly take-home income I. The person's planned card amount is B = beta * I.
Each month produces:
  A[t]       money actually available for the cards this month (≥ 0)
  charge[t]  emergency costs that end up on a card this month

Sources for each piece are in the PRIORS table; values marked 'assumed' are tested over a range.
"""
import numpy as np
from dataclasses import dataclass, field

PRIORS = {
    # B as a share of take-home income. Assumed (no data on this group); range 0.08–0.30.
    'beta': 0.15,
    # Normal month-to-month wobble in the money left for cards, as a share of B. Assumed by income type.
    'sigma': {'stable': 0.05, 'typical': 0.15, 'volatile': 0.30},
    # One-month income dips (JPMorgan Chase Institute, hourly workers: pay down >30% in 3% of months, 10–30% in 12%).
    # The lost income comes out of the money for cards first.
    'dip_small': (0.12, 0.10, 0.30),   # (chance per month, smallest drop, largest drop) as share of income
    'dip_big':   (0.03, 0.30, 0.60),
    # Income type scales how often dips happen (stable people rarely see them). Assumed.
    'dip_scale': {'stable': 0.25, 'typical': 1.0, 'volatile': 2.0},
    # Job loss: 1.0% of workers laid off per month (BLS JOLTS, Sep 2026). Spell length: mix of short and long
    # spells fitted to BLS (median ~12 weeks, ~28% at 27+ weeks, mean ~25 weeks): 72% short (exit 30%/month),
    # 28% long (exit 8%/month). Benefits replace part of pay; nothing is left for the cards during a spell.
    'job_loss': 0.010, 'spell_short': (0.72, 0.30), 'spell_long_exit': 0.08,
    # Large unexpected bills (JPMC: 37% of families a year have a large medical/auto/tax payment, median $1,520;
    # Fed SHED: 21% had an unexpected medical bill, median $1,000–1,999). Sized against a median-income family's
    # take-home (~$4,700/month): median 0.32 × income, log-normal spread 0.8 (JPMC medical mean $2,089 vs median $1,143).
    'big_bill': (0.038, 0.32, 0.8),
    # Smaller spending spikes about every 4 months (JPMC). Size assumed: median 0.08 × income.
    'small_bill': (0.25, 0.08, 0.6),
    # Who has savings to absorb bills (Fed SHED 2025: 55% have 3 months saved; card carriers likely fewer).
    # Assumed central 40%, range 25–55%. A buffer is 1–3 months of income and is not refilled during payoff.
    'has_savings': 0.40, 'buffer_months': (1.0, 3.0),
    # Of a bill that neither savings nor this month's money covers: share that goes on a card
    # (SHED: of adults who can't pay $400 in cash, about 40% would use a card; card carriers likely more). Range 0.4–0.8.
    'to_card': 0.6,
    # Tax refunds: 73% of returns get one (IRS, early 2026), average $3,676 ≈ 0.78 × median take-home.
    # Arrives Feb–Apr. Share put on the cards φ: survey intent 20–34% to debt; central 0.30, range 0–0.6.
    'refund': (0.73, 0.78, 0.5), 'phi': 0.30,
}


@dataclass
class Person:
    kind: str = 'typical'
    has_savings: bool = False
    buffer: float = 0.0      # in units of income
    phi: float = 0.30
    beta: float = 0.15
    to_card: float = 0.6
    start_month: int = 0     # calendar month of t=0 (0 = January)


def draw_person(rng, kind=None, P=PRIORS, **over):
    kind = kind or rng.choice(['stable', 'typical', 'volatile'], p=[0.3, 0.5, 0.2])
    sav = rng.random() < over.get('has_savings_p', P['has_savings'])
    return Person(kind=kind, has_savings=sav,
                  buffer=rng.uniform(*P['buffer_months']) if sav else 0.0,
                  phi=over.get('phi', P['phi']), beta=over.get('beta', P['beta']),
                  to_card=over.get('to_card', P['to_card']), start_month=int(rng.integers(0, 12)))


def draw_months(person: Person, months: int, paths: int, rng, P=PRIORS):
    """Return A (paths × months) and charge (paths × months), both in units of B (the planned amount = 1.0)."""
    b = person.beta                      # B = b × income, so 1 unit of income = 1/b units of B
    k = P['dip_scale'][person.kind]
    A = 1.0 + P['sigma'][person.kind] * rng.standard_normal((paths, months))
    # one-month income dips: lost income comes out of the money for cards first
    for (p, lo, hi) in (P['dip_small'], P['dip_big']):
        hit = rng.random((paths, months)) < p * k
        A -= hit * rng.uniform(lo, hi, (paths, months)) / b
    # job loss spells
    jobless = np.zeros((paths, months), bool)
    out = np.zeros(paths, bool); exit_p = np.zeros(paths)
    for t in range(months):
        start = (~out) & (rng.random(paths) < P['job_loss'])
        short = rng.random(paths) < P['spell_short'][0]
        exit_p = np.where(start, np.where(short, P['spell_short'][1], P['spell_long_exit']), exit_p)
        out = out | start
        jobless[:, t] = out
        out = out & ~(rng.random(paths) < exit_p)
    A = np.where(jobless, 0.0, A)
    # bills
    bills = np.zeros((paths, months))
    for (p, med, sig) in (P['big_bill'], P['small_bill']):
        hit = rng.random((paths, months)) < p
        bills += hit * med * np.exp(sig * rng.standard_normal((paths, months))) / b
    # pay bills: savings first, then this month's money, then part goes on a card
    buf = np.full(paths, person.buffer / b)
    charge = np.zeros((paths, months))
    A = np.maximum(A, 0.0)
    for t in range(months):
        use = np.minimum(buf, bills[:, t]); buf -= use; rest = bills[:, t] - use
        from_A = np.minimum(A[:, t], rest); A[:, t] -= from_A; rest -= from_A
        charge[:, t] = rest * (rng.random(paths) < person.to_card)
    # tax refunds in Feb–Apr, share φ to the cards
    for t in range(months):
        cal = (person.start_month + t) % 12
        if cal in (1, 2, 3):
            hit = rng.random(paths) < P['refund'][0] / 3
            size = P['refund'][1] * np.exp(P['refund'][2] * rng.standard_normal(paths) - P['refund'][2] ** 2 / 2) / b
            A[:, t] += hit * size * person.phi
    return A, charge, jobless
