import layer2b as new
P=dict(b_med_wk=1.99,b_sg=1.0,e_in=0.0231,x_f=0.089,x_s=0.0175,fr_mu=0.213,min_priority=0.489)
def show(name,m): print(f"{name:42s} revolving {m['revolving']:.3f}  min-only {m['minonly']:.3f}  late {m['dpd_acct']:.4f}", flush=True)
show('all on', new.measure(new.run(4000,1,'middle',**P)))
for k,v in [('room_spend',False),('new_cards',False),('fr_month',False)]:
    show(f'  all on except {k}', new.measure(new.run(4000,1,'middle',**P,**{k:v})))
