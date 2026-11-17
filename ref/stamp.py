"""Code/fit fingerprint written next to every result file, so stale results can be detected automatically."""
import hashlib, json, glob, os
FILES = ['layer1.py', 'layer1c.py', 'layer2b.py', 'layer4.py', 'layer4c.py'] + sorted(glob.glob('fit3_*.json')) + sorted(glob.glob('fit_l2d_*.json'))
def fingerprint():
    h = {}
    for f in FILES:
        h[f] = hashlib.sha256(open(f, 'rb').read()).hexdigest()[:16]
    return h
def write(result_path):
    json.dump(fingerprint(), open(result_path + '.stamp.json', 'w'), indent=0)
def stale(result_path):
    p = result_path + '.stamp.json'
    if not os.path.exists(p): return ['(no stamp)']
    old = json.load(open(p)); new = fingerprint()
    return [f for f in new if old.get(f) != new[f]]
