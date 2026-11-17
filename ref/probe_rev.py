import json, sys, numpy as np
from concurrent.futures import ProcessPoolExecutor
import layer2b
P=json.load(open('fit_l2d_middle.json'))
def one(a):
    k,v,kw=a
    p={**P,k:v}
    m=layer2b.measure(layer2b.run(4000,1,'middle',**p,**kw))
    return k,v,str(kw),{q:round(float(m[q]),3) for q in ('revolving','minonly','dpd_acct','age12','age60')}
cases=[('e_in',P['e_in'],{}),('e_in',0.03,{}),('e_in',0.045,{}),('x_s',0.01,{}),('fr_mu',0.15,{}),
       ('e_in',P['e_in'],dict(room_spend=False)),('e_in',P['e_in'],dict(cs_scale=1.5)),('e_in',P['e_in'],dict(new_cards=False))]
with ProcessPoolExecutor(8) as ex:
    for r in ex.map(one,cases): print(*r, flush=True)
