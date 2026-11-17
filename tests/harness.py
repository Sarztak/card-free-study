"""Test harness. Loads the simulation modules unmodified. For layer 2, a copy of layer2b is built in memory with one
test hook (card setup override) and a replaceable life() so households can be made deterministic and hand-checkable."""
import os, sys, types, numpy as np
import os; REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ref')
sys.path.insert(0, REF)
os.chdir(REF)                                   # fitted-parameter JSON files are read by relative path
import layer1c                                  # noqa: E402
from layer1c import T, WARM                     # noqa: E402

_HOOK = "    rev = debt0.copy()                                            # mode: revolving or paying in full\n"
_INJ = ("    if TEST is not None:\n"
        "        debt0 = TEST['debt0']; bal = TEST['bal'].copy(); apr = TEST['apr']; lim = TEST['lim']; has = lim > 0\n"
        "        fr = TEST['fr']; rev = TEST['rev'].copy(); xr = TEST.get('xr', np.zeros(N))\n"
        "        D = bal.sum(1); w = bal / np.maximum(D[:, None], 1e-9)\n")

def load_l2():
    """Fresh copy of layer2b with the test hook. Real life() unless replaced via set_household()."""
    src = open(f'{REF}/layer2b.py').read()
    assert _HOOK in src, 'test hook anchor missing in layer2b.py: update harness'
    mod = types.ModuleType('l2t'); mod.__dict__['TEST'] = None; mod.__dict__['__file__'] = f'{REF}/layer2b.py'
    exec(compile(src.replace(_HOOK, _HOOK + _INJ), f'{REF}/layer2b.py', 'exec'), mod.__dict__)
    return mod

def set_household(mod, N, inc, reg, Bstar, s=0.0, inc_arr=None, fixed=None, want=None):
    """Deterministic lives: constant (or given) income, constant regular spending, no shocks/refunds unless given."""
    Y = np.full(N, float(inc))
    def fake_life(*a, **k):
        I = np.tile(np.asarray(inc_arr, float), (N, 1)) if inc_arr is not None else np.full((N, T), float(inc))
        return dict(Y=Y, inc=I, fixed=np.zeros((N, T)) if fixed is None else fixed, want=np.zeros((N, T)) if want is None else want,
                    z=np.zeros((N, T)), R=np.full(N, float(reg)), Bstar=np.full(N, float(Bstar)), refund=np.zeros((N, T)),
                    lam=0.0, maxcut=0.1, sig_c=0.0, poor=np.zeros(N, bool), s=s)
    mod.life = fake_life

def set_cards(mod, bal, apr, lim, fr=0.0, rev=True, debt0=True):
    bal = np.atleast_2d(np.asarray(bal, float)); N = bal.shape[0]; K = 6
    def pad(a, fill=0.0):
        a = np.atleast_2d(np.asarray(a, float)); return np.hstack([a, np.full((N, K - a.shape[1]), fill)])
    mod.TEST = dict(bal=pad(bal), apr=pad(apr, 0.20), lim=pad(lim), fr=np.full(N, float(fr)), rev=np.full(N, bool(rev)),
                    debt0=np.full(N, bool(debt0)))

QUIET = dict(b_med_wk=1, b_sg=0.1, card_share=0.0, p_l=0.0, phi=0.0, e_in=0.0, x_f=0.0, x_s=0.0, min_priority=0.0, to_card=0.0)
def go(mod, N=1, **kw):
    return mod.run(N, 1, 'middle', **{**QUIET, **kw})
