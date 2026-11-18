"""Export the forecaster's fitted prior, calibrated 'by' levels and a sample of the residual library for the prototype."""
import json, numpy as np
from layer4 import library
from layer4c import prior2
libs = []
for w in ('calm', 'middle', 'rough'): libs += library(w)
PR = prior2(libs)
lv = json.load(open('l4c_levels.json'))['all_by90']
rng = np.random.default_rng([7, 901])
idx = rng.choice(len(PR['z']), 2000, replace=False)
z = [[round(float(v), 2) for v in PR['z'][k][:60]] for k in idx]        # first 60 months of each sequence is plenty (sequences repeat)
out = dict(m0=PR['m0'], tau2=PR['tau2'], s0=PR['s0'], nu0=PR['nu0'], eff=0.37, by_level={k: v for k, v in lv.items()}, on_pace_level=50, z=z)
json.dump(out, open('forecaster_export.json', 'w'), separators=(',', ':'))
json.dump(dict(m0=PR['m0'], tau2=PR['tau2'], s0=PR['s0'], nu0=PR['nu0'], n_z=len(PR['z']), idx=idx.tolist()), open('forecaster_export_meta.json', 'w'))
print({k: round(v, 4) for k, v in out.items() if isinstance(v, float)}, 'z sample', len(z))
