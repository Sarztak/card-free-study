"""E0a: engine vs hand-worked numbers. Each expected value is computed here from the card rules directly."""
from engine import *
F = PAY_LATE_SHARE
ok = 0
def check(name, got, want, tol=0.01):
    global ok
    assert abs(got - want) <= tol, f"{name}: got {got}, want {want}"
    ok += 1
    print(f"  ok  {name}: {got:.2f}")

print("1. One card, fixed payment: month-by-month against the formula b' = b(1+r) − p(1 + r·0.3)")
c = Card('A', 1000, .24, 25)
r = simulate([c], lambda m: 100, [0])
b, r_, p, n, paid = 1000.0, .02, 100.0, 0, 0.0
while b > 0.005:
    pay = min(p, b); i = (b - F * pay) * r_; n += 1
    if pay >= b - 0.005: paid += pay + i; b = 0      # paid in full: trailing interest paid with it
    else: b = b - pay + i; paid += pay
check('months', r.months, n, 0)
check('interest = total paid − starting balance', r.interest, paid - 1000)

print("2. First month by hand: $5,000 at 18%, pay $300")
r1 = simulate([Card('A', 5000, .18, 100)], lambda m: 300, [0], horizon=1, stop_if_not_shrinking=False)
check('interest month 1 = (5000 − 0.3×300) × 1.5%', r1.interest, (5000 - .3 * 300) * .015)

print("3. Two missed months, then caught up: fees, past due, penalty rate")
c = Card('A', 2000, .22, 60)
seq = [0, 0, 200, 200]
r3 = simulate([c], lambda m: seq[m] if m < len(seq) else 200, [0], horizon=4, stop_if_not_shrinking=False)
check('fees = $30 + $41 (repeat within 6 months)', r3.fees, 71)
check('late marks', r3.late_marks, 2, 0)
b = 2000.0; I = 0
b += b * .22 / 12; I += 2000 * .22 / 12                    # month 1: nothing paid
i2 = b * .2999 / 12; b += i2; I += i2                         # month 2: 2nd miss → penalty rate
due3 = 60 + 120; i3 = (b - F * 200) * .2999 / 12; b = b - 200 + i3; I += i3   # month 3: pays 200 ≥ 180 due
i4 = (b - F * 200) * .2999 / 12; I += i4                      # month 4: still on penalty (needs 6 on-time)
check('interest across the 4 months', r3.interest, I)

print("4. Deferred-interest promo missed: charge-back on everything accrued")
pr = Promo('TV', 600, .2699, 25, months_left=3)
r4 = simulate([], lambda m: 25, [], promo=pr, horizon=3, stop_if_not_shrinking=False)
want = (575 + 550 + 525) * .2699 / 12
check('lump = interest on 575, 550, 525 at 26.99%/12', r4.lump, want)
assert r4.promo_missed; ok += 1; print('  ok  marked as missed')

print("5. Same promo cleared on time: no charge-back")
r5 = simulate([], lambda m: 200, [], promo=pr, horizon=6, stop_if_not_shrinking=False)
check('lump', r5.lump, 0); check('cleared month', r5.promo_done, 3, 0)

print("6. Never pays off: balance doesn't fall in month 1")
r6 = simulate([Card('A', 5000, .24, 150, spend=300)], lambda m: 380, [0])
assert r6.never; ok += 1; print('  ok  flagged as never (380 < 300 new + ~94 interest)')
r6b = simulate([Card('A', 5000, .24, 150, spend=300)], lambda m: 450, [0])
assert not r6b.never and r6b.months; ok += 1; print(f'  ok  at $450 it finishes in {r6b.months} months')

print("7. Short of minimums: largest minimums covered first, partial payments don't count")
pay, left = largest_minimums_first([25, 75, 100], 150)
assert pay == [25, 0, 100] and abs(left - 25) < 1e-9, pay; ok += 1; print('  ok  $150 covers $100 and $25, $75 misses, $25 left over')

print("8. Grace period: new spending on a card with a balance costs half a month of interest")
r8 = simulate([Card('A', 1000, .24, 25, spend=200)], lambda m: 100, [0], horizon=1, stop_if_not_shrinking=False)
check('interest = (1000 − 30) × 2% + 200 × 2% × ½', r8.interest, (1000 - 30) * .02 + 200 * .02 * .5)

print(f"\nE0a: {ok} checks passed")
