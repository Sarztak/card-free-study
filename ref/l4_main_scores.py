import json, pickle
from layer4c import score_by
L = json.load(open('l4c_levels.json')); lv = {k: {int(t): v for t, v in L[k].items()} for k in ('all_by90', 'no_rough_by90')}
out = {}
for f, key in [('calm_0.0', 'all_by90'), ('middle_0.0', 'all_by90'), ('rough_0.0', 'all_by90'), ('calm_0.5', 'all_by90'),
               ('middle_0.5', 'all_by90'), ('rough_0.5', 'all_by90'), ('rough_unseen', 'no_rough_by90'), ('middle_miss', 'all_by90')]:
    out[f] = score_by(pickle.load(open(f'l4c_R_{f}.pkl', 'rb')), lv[key]); print(f, out[f], flush=True)
json.dump(out, open('l4_main_scores.json', 'w')); __import__('stamp').write('l4_main_scores.json')
