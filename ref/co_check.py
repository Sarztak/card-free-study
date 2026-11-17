import sys, json, importlib.util, numpy as np
def load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); sys.modules[name] = m; s.loader.exec_module(m); return m
load('layer1c','layer1c.py')
old=json.load(open('prefix_results/fit_l2d_middle_pre_l1fix.json'))
for lab,f,P in [('D','layer2b_pre_cover.py',old),('E','layer2b.py',dict(old,cover_q=0.67))]:
    l2=load('l2'+lab,f); m=l2.measure(l2.run(6000,7,'middle',app=0,**P))
    print(lab, {k:round(float(m[k]),4) for k in ('b_chargedoff','b_total_med','b_total_mean','b_debtfree_end','b_marks')})
