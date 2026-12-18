"""Paired comparisons conditional on the ten tested configurations.
Resample seeds inside each (road, position) cell, carrying all four speeds
together. Intervals are descriptive and do not correct for selection.
"""
from inputs import DIR, ROOT
import pandas as pd
import numpy as np

def contrasts():
    d=pd.read_csv(DIR/'decisions.csv.gz').query("part=='roads45'").copy()
    d['id']=d.seed.astype(int)
    tags=['A16data','switch','B16clean','alwaysK','extend35']
    extra=[]
    for v in [40,60,80,100]:
        x=pd.read_csv(ROOT/f'options_{v}.csv.gz')
        extra.append(x[x.name=='A16rescan'])
    d=pd.concat([d,*extra],ignore_index=True)
    rows=[]
    for kind in ['walk','stop']:
        t=d[d.kind==kind].pivot(index=['road','X','seed','speed'],columns='name',values='success')
        assert t.shape[0]==400 and not t.isna().any().any()
        rng=np.random.default_rng(320261217)
        draws=rng.integers(10,size=(10000,10,10))
        for ref in tags+['A16rescan']:
            for speed in [0,40,60,80,100]:
                p=t if speed==0 else t[t.index.get_level_values('speed')==speed]
                diff=p.K3.astype(int)-p[ref].astype(int)
                blocks=diff.groupby(['road','X','seed']).mean()
                assert (blocks.groupby(['road','X']).size()==10).all()
                arr=blocks.to_numpy().reshape(10,10)
                boot=arr[np.arange(10)[None,:,None],draws].mean((1,2))*100
                lo,hi=np.quantile(boot,[.025,.975])
                rows.append(dict(kind=kind,speed_or_0_for_average=speed,proposed='K3',reference=ref,
                    paired_decisions=len(diff),seeds=len(blocks),wins=(diff>0).sum(),losses=(diff<0).sum(),
                    diff_pp=100*diff.mean(),lo_pp=lo,hi_pp=hi))
    r=pd.DataFrame(rows)
    print(r[r.speed_or_0_for_average==0].round(3).to_string(index=False))
    r.to_csv(DIR/'paired.csv',index=False,float_format='%.5f')
if __name__=='__main__': contrasts()
