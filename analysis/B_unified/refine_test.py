from refine import *
from evaluate import evaluate,brief
import sys
speed=int(sys.argv[1])
a,d=load('AA',speed),load('AB',speed)
g=grid(ys=np.arange(-5,5.01,.5))
out=[]
for ms in [4,8,12,16,20]:
    A=Fit(a,ms); B=Fit(d,ms)
    sa=A.scan(g); sb=B.scan(g)
    for w in [0,1]:
        s=sb+w*sa
        p=g[s.argmax(1)]
        for du in (None,0,.1):
            z=p if du is None else local([A,B],[w,1],p,du)
            # One refined coordinate per original maximum.
            row,t=evaluate(s,g,speed,ms,str(w)+'_'+str(du),link='joint' if w else 'AB',location=z)
            out.append(row)
            print(ms,w,du,row['walk_joint'],row['stop_joint'],row['walk_tight'],row['stop_tight'],
               np.round(np.quantile(z[64:], [.1,.5,.9],axis=0).T,2).tolist(),flush=True)
brief(out)
import pandas as pd
pd.DataFrame(out).to_csv(f'dev_round3_{speed}.csv',index=False)
