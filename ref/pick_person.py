import json, numpy as np
from layer2b import run
from layer4 import series, library, STRAT
r = run(9000, 21, 'middle', **json.load(open('fit_l2d_middle.json')), **STRAT)
c, cp, i, S, true, u = series(r)
d = np.nonzero(r['debt0'])[0]
D0 = r['D0'][d]
cand = [k for k in range(len(true)) if 30 <= true[k] <= 45 and 6000 <= D0[k] <= 15000]
print(len(cand))
for k in cand[:12]:
    print(k, 'true', true[k], 'D0 %.0f S %.0f apr %.1f%%' % (D0[k], S[k], i[k] * 1200), 'u first 12', np.round(u[k, :12], 2))
