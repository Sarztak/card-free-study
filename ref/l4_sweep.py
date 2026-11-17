import json
from layer4 import library
from layer4c import prior2, forecasts, score_by
libs = [library(w) for w in ('calm', 'middle', 'rough')]; PR = prior2(libs[0] + libs[1] + libs[2])
lv = {int(t): v for t, v in json.load(open('l4c_levels.json'))['all_by90'].items()}
out = {}
for w, s, kw in [('middle', 0.05, {}), ('middle', 0.25, {}), ('rough', 0.05, {}), ('rough', 0.25, {}), ('calm', 0.25, {}),
                 ('stress', 0.10, {}), ('middle', 0.10, dict(over=-0.3)), ('middle', 0.10, dict(lam=0.5))]:
    key = f'{w} s={s} {kw}'; out[key] = score_by(forecasts(w, PR, s=s, n_eval=2000, **kw), lv); print(key, out[key], flush=True)
json.dump(out, open('l4_sweep.json', 'w')); __import__('stamp').write('l4_sweep.json')
