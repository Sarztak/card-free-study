import pickle, numpy as np, json
from layer4b import cols, at_level, AT
cs = pickle.load(open('l4c_calsets.pkl', 'rb')); out = {}
for q in (0.8, 0.9):
    for name, key in (('all', 'Rc'), ('no_rough', 'Rn')):
        X = cols(cs[key]); out[f'{name}_{q}'] = {t: float(np.percentile(X['pitC'][X['t'] == t], q * 100) * 100) for t in AT}
json.dump(out, open('l4c_onesided_levels.json', 'w')); print(out)
