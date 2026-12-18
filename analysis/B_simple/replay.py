"""ISAC-R-13 | read matched MATLAB captures, isolate caches, reuse the previous estimator."""
import sys, time, shutil
from pathlib import Path
import numpy as np
import pandas as pd
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'B_budget'))
import study
from deadline import ACTIONS, bundle, early_features, route, evaluate, decide
ORIGINAL=study.OUT
WORK=study.ROOT.parent/'B-simple-20261218-0051'
WORK.mkdir(parents=True,exist_ok=True)
study.OUT=WORK
def filename(v,r,d,rb=40):
    fn=f'v{v}_r{r}_d{d}.mat'
    if r>=10 or (v==100 and d==4): return WORK/f'rb{rb}_d{d}'/fn
    if r<=6 and rb==40:
        if d==3: return study.ROOT/fn
        if d==2 and v==60: return study.ROOT/'d2'/fn
    return ORIGINAL/f'rb{rb}_d{d}'/fn
study.fname=filename
ACTIONS.update({'two10':(2,40,5,8,12),'two12':(2,40,6,8,12),'four12':(4,40,6,8,12),'four14':(4,40,7,8,12),'four10':(4,40,5,10,12),
                'two14':(2,40,7,8,12),'four8':(4,40,4,8,12),'three8':(3,40,4,8,12)})
BASE=['l12','four14','four10']
FULL=BASE+['two14','four8','three8','early14']
DEV=[(60,(4,5)),(60,(7,8,9))]
TEST=[(v,(10,11,12)) for v in [60,100]]
STRESS=[(60,(13,14))]
def init():
    for d in (2,3,4):
        folder=WORK/f'bank40_{d}'
        folder.mkdir(exist_ok=True)
        for z in (ORIGINAL/folder.name).glob('*.npz'):
            if not (folder/z.name).exists(): shutil.copyfile(z,folder/z.name)
    for prefix in ['60_45_d2','60_789_d2']:
        for z in ORIGINAL.glob(prefix+'*.csv.gz'):
            if not (WORK/z.name).exists(): shutil.copyfile(z,WORK/z.name)
def get(v,roads,actions=BASE):
    a,f,p=bundle(v,roads,actions)
    e=early_features(a)
    assert len(f)==len(e)==a.start+3*a.n and a.nc==99
    return a,f,p,e
def former(e,f):
    e6=route(e); e8=route(f)
    early=np.isin(e6,['lights','pluss'])
    late=np.isin(e8,['lights','pluss'])
    return np.where(early,np.where(e6=='lights','l12s','four14s'),np.where(late,'four10s',e8))
def score(batch,codes,name):
    a,f,p,e=batch
    t=evaluate(a,decide(f,codes,p),name)
    t['end']=t.ms+t.request.astype(int)
    t['RBslots']=t.bms*2*t.rb
    t['pilots']=t.bms*2*t.post
    t['loss_pct']=t.bms*2*(t.post-2).clip(lower=0)*512/(32*12552)*100
    assert t.end.max()<=16
    return t
def ready(v,roads,d):
    return all(filename(v,r,d).exists() for r in (1,2,3)+roads)
def precompute(tasks,full=True):
    init()
    pending=[(v,roads,dm) for v,roads in tasks for dm in ([2,4,3] if full else [2,4])]
    while pending:
        for v,roads,dm in pending:
            if ready(v,roads,dm) and ready(v,roads,2):
                print(time.ctime(),v,roads,dm,flush=True)
                get(v,roads,{2:['l12','two14'],4:['four14','four10','four8'],3:['early14','three8']}[dm])
                pending.remove((v,roads,dm))
                break
        else: time.sleep(3)
    print('cached',time.ctime(),flush=True)
if __name__=='__main__':
    precompute(DEV if 'dev' in sys.argv else TEST+STRESS)
