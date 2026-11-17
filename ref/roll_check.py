import json, numpy as np, sys
sys.path.insert(0,'../tests'); from harness import load_l2
m=load_l2(); WARM=12
for w in ['calm','middle','rough']:
    p=json.load(open(f'fit_l2d_{w}.json'))
    r=m.run(8000,7,w,keep=True,**p) if 'keep' in m.run.__code__.co_varnames else m.run(8000,7,w,**p)
    mm=m.measure(r)
    n1,n2=r['n_l1'],r['n_l2']
    print(w, 'roll %.3f'%(n2[:,WARM+1:].sum()/n1[:,WARM:-1].sum()), {k:round(float(v),4) for k,v in mm.items() if k in('revolving','dpd_acct','minonly','age60')})
