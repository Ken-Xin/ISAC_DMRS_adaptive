"""Reproduce development steps 1 and 4. Never opens calibration/test records."""
from refine import Fit,local
from evaluate import *
import sys

def initial():
    d=load('AA',40)
    g=grid()
    stages=[]
    for ms in [4,8,12,16,20]:
        for how in ['raw','notch','cut']:
            s=scan(d,ms,g,how,loading=0,rank=7,k=3)
            stages.append(evaluate(s,g,40,ms,how)[0])
    pd.DataFrame(stages).to_csv('dev_round1.csv',index=False)

def variations(speed):
    g=grid(ys=np.arange(-5,5.01,.5))
    out=[]
    for link in ['AA','AB']:
        d=load(link,speed)
        opt={'all':{},'n16':dict(ntrain=16),'n32':dict(ntrain=32),
              'rx1':dict(rx=np.array([1])),'rx2':dict(rx=np.array([1,2])),
              '8slots':dict(idx=np.arange(0,32,4)), '16slots':dict(idx=np.arange(0,32,2)),
              'k2':dict(k=2),'k6':dict(k=6),'load2':dict(loading=2),'load01':dict(loading=.1)}
        for tag,args in opt.items():
            a=Fit(d,16,**args)
            s=a.scan(g)
            p=g[s.argmax(1)]
            z=local([a],[1],p)
            row,_=evaluate(s,g,speed,16,link+'_'+tag,link=link,location=z)
            out.append(row)
    brief(out)
    pd.DataFrame(out).to_csv(f'dev_round4_{speed}.csv',index=False)
if __name__=='__main__':
    if sys.argv[1]=='40': initial()
    variations(int(sys.argv[1]))
