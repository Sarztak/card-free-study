import numpy as np
from world import *
rng = np.random.default_rng(1)
print("Per person-type, over 24 months (amounts in units of the planned monthly amount B = 1.0):")
print(f"{'type':9s} {'savings':8s} {'avg/month':>9s} {'months <50%':>11s} {'months at 0':>11s} {'months >150%':>12s} {'job loss in 2y':>14s} {'card charges/yr':>15s}")
for kind in ['stable', 'typical', 'volatile']:
    for sav in [False, True]:
        p = Person(kind=kind, has_savings=sav, buffer=2.0 if sav else 0.0)
        A, ch, jl = draw_months(p, 24, 4000, rng)
        print(f"{kind:9s} {('yes' if sav else 'no'):8s} {A.mean():9.2f} {100*(A<0.5).mean():10.1f}% {100*(A<=0.001).mean():10.1f}% {100*(A>1.5).mean():11.1f}% {100*jl.any(1).mean():13.1f}% {ch.sum(1).mean()/2:14.2f}")
# a few sample people
import json
samples = []
for i, (kind, sav) in enumerate([('stable', True), ('typical', False), ('typical', True), ('volatile', False)]):
    p = Person(kind=kind, has_savings=sav, buffer=2.0 if sav else 0.0, start_month=0)
    A, ch, jl = draw_months(p, 24, 1, np.random.default_rng(10 + i))
    samples.append(dict(label=f"{kind}, {'with' if sav else 'no'} savings", A=A[0].round(2).tolist(), charge=ch[0].round(2).tolist(), jobless=jl[0].tolist()))
json.dump(samples, open('samples.json', 'w'))
