"""Reference engine for the credit card payoff goal (plan section 4.1).

One simulated month, in this order:
  1. amount available A this month
  2. minimums (+ anything past due) paid; if A is short, the shortfall rule decides which are covered
  3. promo set-aside x (promo rule)
  4. the rest by the card order
  5. payments come off, interest is charged on the month's average balance (APR/12, or penalty APR/12):
     the payment lands about 70% into the cycle (statement → due date ~21 days), so
     interest = rate × (balance − PAY_LATE_SHARE × payment), PAY_LATE_SHARE = 0.3.
     Paying a card off in full therefore leaves a small trailing interest the next month, as on real cards;
     new spending is added (+ half a month of interest on it while the card carries a balance)
  6. promo: shadow interest accrues; if anything is left at the deadline, the shadow amount is charged in one lump
"""
from dataclasses import dataclass, field
from itertools import permutations
from typing import Optional, Callable, List

PAY_LATE_SHARE = 0.3   # share of the cycle after the payment lands


@dataclass
class Card:
    name: str
    balance: float
    apr: float                 # e.g. 0.24
    minimum: float             # latest statement minimum (held constant, decision (b))
    spend: float = 0.0         # stated new spending per month while carrying a balance
    late_fee: float = 30.0     # research assumption; real value from the statement
    late_fee_repeat: float = 41.0
    penalty_apr: Optional[float] = 0.2999


@dataclass
class Promo:
    name: str
    balance: float
    apr: float                 # deferred rate, e.g. 0.2699
    minimum: float
    months_left: int           # deadline is at the end of month `months_left`
    shadow: float = 0.0        # deferred interest built up before today
    deferred: bool = True      # True: charge-back if not cleared; False: plain 0% then normal rate


@dataclass
class State:
    bal: List[float]
    past_due: List[float]
    late_run: List[int]
    on_time_run: List[int]
    last_late: List[int]
    penalty: List[bool]
    promo_bal: float = 0.0
    promo_shadow: float = 0.0
    promo_missed: bool = False


@dataclass
class Result:
    months: Optional[int]
    interest: float
    fees: float
    lump: float
    late_marks: int
    card_done: List[Optional[int]]
    promo_done: Optional[int]
    promo_missed: bool
    never: bool

    @property
    def cost(self):
        return self.interest + self.fees + self.lump


def largest_minimums_first(dues, A):
    """Shortfall rule: cover whole minimums, largest first; partial payments don't count as met."""
    pay = [0.0] * len(dues)
    left = A
    for k in sorted(range(len(dues)), key=lambda k: -dues[k]):
        if dues[k] > 0 and dues[k] <= left + 1e-9:
            pay[k] = dues[k]
            left -= dues[k]
    return pay, left


def promo_as_late_as_possible(k_early: int, capacity: Callable[[int, int], float]):
    """x = max(0, promo left − what the months still left before the target can cover).
    capacity(m, n) = spare money we count on over the n months after month m."""
    def rule(m, promo_left, months_left):
        target = months_left - k_early
        if target <= 1:
            return promo_left
        return max(0.0, promo_left - capacity(m, target - 1))
    return rule


def simulate(cards: List[Card], amounts: Callable[[int], float], order: List[int],
             promo: Optional[Promo] = None, promo_rule=None,
             charges: Callable[[int], float] = lambda m: 0.0,
             shortfall=largest_minimums_first, horizon=600, stop_if_not_shrinking=True) -> Result:
    n = len(cards)
    st = State(bal=[c.balance for c in cards], past_due=[0.0] * n, late_run=[0] * n,
               on_time_run=[0] * n, last_late=[-99] * n, penalty=[False] * n)
    if promo:
        st.promo_bal, st.promo_shadow = promo.balance, promo.shadow
    interest = fees = lump = 0.0
    marks = 0
    done = [None if b > 0.005 else 0 for b in st.bal]
    promo_done = None if (promo and promo.balance > 0.005) else 0
    start_total = sum(st.bal) + st.promo_bal

    for m in range(horizon):
        A = max(0.0, amounts(m))
        # 2. minimums and anything past due
        dues = [min(cards[k].minimum, st.bal[k]) + st.past_due[k] if st.bal[k] > 0.005 else 0.0 for k in range(n)]
        dues = [min(d, st.bal[k]) for k, d in enumerate(dues)]
        pdue = min(promo.minimum, st.promo_bal) if promo and st.promo_bal > 0.005 else 0.0
        if A + 1e-9 >= sum(dues) + pdue:
            pay = list(dues)
            left = A - sum(dues) - pdue
            ppay = pdue
        else:  # short: the promo minimum is treated like any other minimum
            allv = dues + [pdue]
            p2, left = shortfall(allv, A)
            pay, ppay = p2[:n], p2[n]
        # 3. promo set-aside
        if promo and st.promo_bal - ppay > 0.005 and promo_rule:
            months_left = promo.months_left - m
            x = promo_rule(m, st.promo_bal - ppay, months_left) if months_left > 0 else st.promo_bal - ppay
            x = max(0.0, min(x, left, st.promo_bal - ppay))
            ppay += x
            left -= x
        # 4. the rest by order (cards first; leftover to the promo)
        for k in order:
            if left <= 0:
                break
            room = st.bal[k] - pay[k]
            if room > 0:
                x = min(left, room)
                pay[k] += x
                left -= x
        if promo and left > 0 and st.promo_bal - ppay > 0:
            x = min(left, st.promo_bal - ppay)
            ppay += x
            left -= x
        # 5. apply to cards
        for k, c in enumerate(cards):
            if st.bal[k] <= 0.005:
                continue
            met = pay[k] + 1e-6 >= dues[k]
            if not met:
                fees += c.late_fee_repeat if m - st.last_late[k] <= 6 else c.late_fee
                st.last_late[k] = m
                st.late_run[k] += 1
                st.on_time_run[k] = 0
                st.past_due[k] = dues[k] - pay[k]
                marks += 1
                if st.late_run[k] >= 2 and c.penalty_apr:
                    st.penalty[k] = True
            else:
                st.late_run[k] = 0
                st.past_due[k] = 0.0
                st.on_time_run[k] += 1
                if st.penalty[k] and st.on_time_run[k] >= 6:
                    st.penalty[k] = False
            rate = (c.penalty_apr if st.penalty[k] else c.apr) / 12
            i = max(0.0, st.bal[k] - PAY_LATE_SHARE * pay[k]) * rate
            interest += i
            if pay[k] >= st.bal[k] - 0.005:
                # statement paid in full: the card is cleared and leaves the plan (decision A).
                # The small trailing interest is counted as cost and paid with the final payment.
                st.bal[k] = 0.0
            else:
                st.bal[k] = st.bal[k] - pay[k] + i
            if st.bal[k] > 0.005:
                new = c.spend + (charges(m) if k == next((j for j in order if st.bal[j] > 0.005), -1) else 0.0)
                gi = new * rate * 0.5
                st.bal[k] += new + gi
                interest += gi
            if st.bal[k] <= 0.005:
                st.bal[k] = 0.0
                st.past_due[k] = 0.0
                if done[k] is None:
                    done[k] = m + 1
        # 6. promo
        if promo and st.promo_bal > 0.005:
            st.promo_bal -= ppay
            months_left = promo.months_left - m
            if st.promo_bal <= 0.005:
                st.promo_bal = 0.0
                promo_done = m + 1
            elif months_left > 0:
                if promo.deferred:
                    st.promo_shadow += st.promo_bal * promo.apr / 12
                if months_left == 1:  # deadline passes with money still owed
                    st.promo_missed = True
                    if promo.deferred:
                        lump += st.promo_shadow
                        st.promo_bal += st.promo_shadow
            else:
                i = st.promo_bal * promo.apr / 12
                st.promo_bal += i
                interest += i
        total = sum(st.bal) + st.promo_bal
        if total <= 0.005:
            return Result(m + 1, interest, fees, lump, marks, done, promo_done, st.promo_missed, False)
        if stop_if_not_shrinking and m == 0 and total >= start_total - 1e-6 and charges(0) == 0:
            return Result(None, interest, fees, lump, marks, done, promo_done, st.promo_missed, True)
    return Result(None, interest, fees, lump, marks, done, promo_done, st.promo_missed, True)


def best_order(cards, amounts, **kw):
    """Try every order; cheapest cost, then soonest finish, then more cards cleared sooner."""
    best = None
    for o in permutations(range(len(cards))):
        r = simulate(cards, amounts, list(o), **kw)
        if r.never:
            continue
        key = (round(r.cost, 2), r.months, sorted(d or 10**6 for d in r.card_done))
        if best is None or key < best[0]:
            best = (key, list(o), r)
    return best
