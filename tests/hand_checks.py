"""Hand-checkable cases for layer 2/3. layer2b.py is loaded unmodified, with a test hook injected in memory:
life() is replaced by a deterministic household, and the card setup is overridden after the random draws."""
import sys, types, numpy as np
import os; REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ref')
sys.path.insert(0, REF)
import layer1c
from layer1c import T, WARM
src = open(f'{REF}/layer2b.py').read()
hook = "    rev = debt0.copy()                                            # mode: revolving or paying in full\n"
assert hook in src
src = src.replace(hook, hook + "    if TEST is not None:\n        debt0 = TEST['debt0']; bal = TEST['bal'].copy(); apr = TEST['apr']; lim = TEST['lim']; has = lim > 0\n"
                  "        fr = TEST['fr']; rev = TEST['rev'].copy(); xr = TEST.get('xr', np.zeros(N)); D = bal.sum(1); w = bal / np.maximum(D[:, None], 1e-9)\n")
mod = types.ModuleType('l2t'); mod.__dict__['TEST'] = None
exec(compile(src, 'layer2b_test', 'exec'), mod.__dict__)

def household(N, inc, reg, Bstar, s=0.0, inc_arr=None):
    """Deterministic life: constant income and regular spending, no shocks, no refunds, no lumpy wants."""
    Y = np.full(N, float(inc))
    def fake_life(*a, **k):
        return dict(Y=Y, inc=(np.tile(inc_arr, (N, 1)) if inc_arr is not None else np.full((N, T), float(inc))), fixed=np.zeros((N, T)), want=np.zeros((N, T)), z=np.zeros((N, T)),
                    R=np.full(N, float(reg)), Bstar=np.full(N, float(Bstar)), refund=np.zeros((N, T)), lam=0.0, maxcut=0.1,
                    sig_c=0.0, poor=np.zeros(N, bool), s=s)
    mod.life = fake_life

def setup(bal, apr, lim, fr, rev, debt0=True):
    bal = np.atleast_2d(np.array(bal, float)); K = 6; N = bal.shape[0]
    pad = lambda a: np.hstack([np.atleast_2d(np.array(a, float)), np.zeros((N, K - np.atleast_2d(a).shape[1]))])
    mod.TEST = dict(bal=pad(bal), apr=pad(apr) + (pad(apr) == 0) * 0.2, lim=pad(lim), fr=np.full(N, fr), rev=np.full(N, rev),
                    debt0=np.full(N, debt0))

def go(**kw):
    base = dict(b_med_wk=1, b_sg=0.1, card_share=0.0, p_l=0.0, phi=0.0, e_in=0.0, x_f=0.0, x_s=0.0, min_priority=0.0, to_card=0.0)
    return mod.run(1, 1, 'middle', **{**base, **kw})

ok = True
def check(name, got, want, tol=0.02):
    global ok
    g, w_ = np.asarray(got, float), np.asarray(want, float)
    passed = np.allclose(g, w_, atol=tol, rtol=1e-6)
    ok &= passed
    print(('PASS ' if passed else 'FAIL ') + name + ('' if passed else f'\n     got  {np.round(g, 2)}\n     want {np.round(w_, 2)}'))

# 1. One card, revolving, pays 10% of the statement (above the minimum), plenty of cash, no new charges.
household(1, inc=5000, reg=3000, Bstar=50000); setup([[1000]], [[0.24]], [[5000]], fr=0.10, rev=True)
r = go()
b = 1000.0; want = []
for t in range(5):
    m = max(25, b * 0.02 + 0.01 * b); pay = max(0.10 * b, m); i = (b - 0.3 * pay) * 0.02; b = b - pay + i; want.append(b)
check('1 revolving 10%: balances after 5 months', r['carried'][0, :5], want)
check('1 interest month 1 = 2% x (1000 - 0.3 x 100) = 19.40', r['interest'][0, 0], 19.40)

# 2. Minimum-only (fr=0): payment = max(25, interest + 1%).
setup([[2000]], [[0.24]], [[5000]], fr=0.0, rev=True); r = go()
check('2 first payment = 2000 x (2% + 1%) = 60', r['paid'][0, 0], 60.0)

# 3. No cash at all: misses. Fees 30 then 41, penalty APR from the 2nd miss, charge-off after 6 misses.
household(1, inc=0, reg=0, Bstar=0); setup([[1000]], [[0.24]], [[5000]], fr=0.10, rev=True); r = go()
check('3 fees months 1-3 = 30, 41, 41', r['fees'][0, :3], [30, 41, 41])
check('3 late marks months 1-6 = 1 each', r['marks'][0, :6], [1] * 6)
b1 = 1000 + 1000 * 0.02 + 30            # month 1: normal rate, no payment, fee added
b2 = b1 + b1 * 0.02 + 41                # month 2: 2nd miss -> penalty flag set this month; rate applied this month
check('3 balance after month 1 = 1000 x 1.02 + 30 = 1050', r['carried'][0, 0], b1)
print('     month 2 balance', round(r['carried'][0, 1], 2), '(normal-rate expectation', round(b2, 2), '; penalty-rate', round(b1 * (1 + 0.2999 / 12) + 41, 2), ')')
check('3 charged off at month 6, carried = 0 from then', r['carried'][0, 5:8], [0, 0, 0])
check('3 charge-off amount recorded > 0', [r['chargedoff'][0] > 1000], [1])

# 4. Pays in full (rev=False), everyday card use 30% of 3000 = 900 a month, cash ample: never carries a balance, no interest.
household(1, inc=5000, reg=3000, Bstar=20000); setup([[0]], [[0.24]], [[5000]], fr=0.1, rev=False, debt0=False); r = go(card_share=0.3)
check('4 full payer: carried after payment always 0', r['carried'][0, :24].max(), 0)
check('4 full payer: total interest 0', r['interest'][0].sum(), 0)
check('4 full payer: pays last month\'s 900 each month', r['paid'][0, 1:4], [900, 900, 900])

# 5. App plan (app=2): S = s x Y = 0.04 x 5000 = 200, no new charges, $2,000 at 24%: closed-form months to clear.
household(1, inc=5000, reg=3000, Bstar=20000, s=0.04); setup([[2000]], [[0.24]], [[5000]], fr=0.0, rev=True)
r = go(app=2, s=0.04)
b = 2000.0; n = 0
while b > 0.005:
    m = min(max(25, b * 0.03), b); pay = min(max(200, m), b); n += 1
    if pay >= b - 0.005: break
    b = b - pay + (b - 0.3 * pay) * 0.02
cm = int(np.argmax(r['carried'][0] <= 0.005)) + 1
check(f'5 app plan $200/month clears in {n} months', cm, n, tol=0)

# 6. Highest rate first: two cards 1000 @ 15% and 1000 @ 30%, app=2 with S=200 -> extra goes to the 30% card.
setup([[1000, 1000]], [[0.15, 0.30]], [[5000, 5000]], fr=0.0, rev=True); r = go(app=2, s=0.04)
b15 = 1000 - (1000 - 0.3 * 25) * 0 ; print('     (6 uses carried totals only)')
m15 = max(25, 1000 * 0.15 / 12 + 10); m30 = max(25, 1000 * 0.30 / 12 + 10)
pay30 = 200 - m15
want = 1000 - m15 + (1000 - 0.3 * m15) * 0.15 / 12 + 1000 - pay30 + (1000 - 0.3 * pay30) * 0.30 / 12
check('6 month 1: minimum on 15% card, rest (200 - min) to 30% card', r['carried'][0, 0], want)

# 7. Month 1 spare cash 30 (covers one of two ~30 minimums), month 2 spare cash 65.
#    Month 2: the card missed in month 1 owes ~60 (min + past due), the other ~30. v2 pays the late card first, so the other
#    card misses for the FIRST time (fee 30). Without v2 (smallest due first), the late card misses AGAIN (repeat fee 41).
arr = np.full(T, 3065.0); arr[0] = 3030.0
for v2, fee in ((True, 30.0), (False, 41.0)):
    household(1, inc=3030, reg=3000, Bstar=0, s=0.0, inc_arr=arr)
    setup([[1000, 1000]], [[0.24, 0.24]], [[5000, 5000]], fr=0.0, rev=True)
    r = go(app=2, v2=v2, s=0.0)
    check(f'7 v2={v2}: month-2 late fee = {fee:.0f}', r['fees'][0, 1], fee)
print('ALL PASS' if ok else 'SOME CHECKS FAILED')
