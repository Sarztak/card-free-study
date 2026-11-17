import json, numpy as np, importlib.util
import layer2b as new
spec=importlib.util.spec_from_file_location('old','layer2b_pre_behaviour.py'); old=importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
P=dict(b_med_wk=1.99,b_sg=1.0,e_in=0.0231,x_f=0.089,x_s=0.0175,fr_mu=0.213,min_priority=0.489)   # pre-behaviour joint fit, middle
OFF=dict(card_share=0.34,room_spend=False,new_cards=False,fr_month=False)
def show(name,m): print(f"{name:42s} revolving {m['revolving']:.3f}  min-only {m['minonly']:.3f}  late {m['dpd_acct']:.4f}", flush=True)
show('old code', old.measure(old.run(4000,1,'middle',**P)))
show('new code, all new behaviours off', new.measure(new.run(4000,1,'middle',**P,**OFF)))
for k,v in [('card_share',None),('room_spend',True),('new_cards',True),('fr_month',True)]:
    show(f'  + only {k}', new.measure(new.run(4000,1,'middle',**P,**{**OFF,k:v})))
show('new code, all on', new.measure(new.run(4000,1,'middle',**P)))
