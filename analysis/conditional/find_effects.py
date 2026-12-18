"""ISAC-R-13. Explore conditional effects from completed full-background trials.
Run with Python, NumPy, pandas and SciPy. No MATLAB run is started here.
"""
import hashlib
import json
from pathlib import Path
from itertools import combinations
from functools import lru_cache

import numpy as np
import pandas as pd
from scipy.stats import binomtest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "results/ISAC-R-13"
DESIGN = pd.read_csv(ROOT / "config/experiments.csv")
# Freeze this exploration at the first 31 runs plus two complete stage-3 runs.
DESIGN = DESIGN[DESIGN.id.isin([f"M{i:02d}" for i in [*range(1,33),36]])]
assert len(DESIGN)==33
N=100
REPS=np.arange(1,N+1)
SEEDS=[10013,50013]
rng=np.random.default_rng(170026)
# One row of counts per bootstrap resample; common draws for every shared seed.
COUNTS={s:rng.multinomial(N,np.full(N,1/N),size=10000).astype(np.float64) for s in SEEDS}
rows={}
trials={}
fields=['id','scene','speed','link','method','seed','dmrs','rb','spacing','slots','durationMs',
        'energyJ','nMatched','nAlarm','scnrDB','rmseM','rmseHz','pRetained','goodputMbps','bler',
        'pdLow','pdHigh','faLow','faHigh']

def save(stem,records):
    f=pd.DataFrame(records)
    f.to_csv(HERE/(stem+'.csv'),index=False,encoding='utf-8-sig',float_format='%.10g')
    return f

def loaded():
    versions=set()
    for d in DESIGN.itertuples():
        root=DATA/('Mac'+str(d.mac))/d.id
        mf=json.loads((root/'manifest.json').read_text())
        assert mf['status']=='complete' and not mf['benchmark']
        sources=tuple((str(x.relative_to(root)),hashlib.sha256(x.read_bytes()).hexdigest()) for x in sorted((root/'source').rglob('*.m')))
        versions.add((mf['matlab'],mf['uwicore'],sources))
        assert len(sources)==53
        for j in range(1,6):
            parent=root/f'job{j}'
            frame=pd.read_csv(parent/'summary.csv').query("background=='full'")
            assert len(frame)>0
            for cond,block in frame.groupby('condition'):
                folder=parent/cond
                ev=pd.read_csv(folder/'evaluation.csv',float_precision='round_trip')
                cal=pd.read_csv(folder/'windows.csv',usecols=['calibrationID','phase','rep','maxScore','scatterSeed'],float_precision='round_trip')
                cal=cal[cal.phase=='calibration']
                if not block.mono.iloc[0]:
                    comm=pd.read_csv(folder/'communication.csv')
                    comm=comm[comm.phase=='present'].copy()
                    comm['rep']=comm.run.str.split('-').str[-1].astype(int)
                    assert (comm.bitSeed==d.seed+(comm.rep-1)*100000+comm.slot).all()
                    assert (comm.delivered==comm.tbs*(1-comm.tbFail)).all()
                for r in block.itertuples():
                    assert (r.scene,r.link,r.speed,r.layout)==(d.scene,d.links,d.speedKmh,d.layout)
                    assert r.rx==4 and r.snrDB==10 and r.nYes==N and r.nNo==N
                    kk=(r.scene,r.method,r.dmrs,r.rb,r.spacing,r.slots)
                    assert kk not in trials
                    sub=ev[ev.calibrationID==r.calibrationID].sort_values('rep')
                    y=sub[sub.phase=='present']; n=sub[sub.phase=='absent']
                    c=cal[cal.calibrationID==r.calibrationID].sort_values('rep')
                    for b,extra in [(y,0),(n,0),(c,10**9)]:
                        assert np.array_equal(b.rep,REPS)
                        assert np.array_equal(b.scatterSeed,d.seed+extra+100000*(REPS-1)+99999)
                    gamma=np.sort(c.maxScore)[-2]
                    assert (sub.gamma==gamma).all()
                    ps=y.pScore.to_numpy()
                    null=n.maxScore.to_numpy()
                    hit=y.hit.to_numpy(int); fa=n.falseAlarm.to_numpy(int)
                    assert np.array_equal(ps>gamma,hit) and np.array_equal(null>gamma,fa)
                    assert hit.sum()==r.nMatched and fa.sum()==r.nAlarm
                    rec={f:getattr(r,f) for f in fields if hasattr(r,f)}
                    rec.update(id=d.id,seed=d.seed,job=j,condition=cond,rbTx=r.rb*int(y.nTx.iloc[0]),
                               nTx=int(y.nTx.iloc[0]),gamma=gamma,dopplerHz=y.doppler.iloc[0],
                               gridGapHz=abs(y.doppler.iloc[0]-25*round(y.doppler.iloc[0]/25)),
                               pathM=y.pathM.iloc[0],uniqueCandidates=np.isfinite(ps).sum())
                    v=dict(hit=hit,fa=fa,err=y.errorM.to_numpy(),power=y.pPower.to_numpy(),score=ps,neg=null)
                    # Retrospective empirical ROC points only. The original calibration
                    # remains primary. Verify the actual false-alarm count with strict >.
                    for count in [1,5]:
                        t=np.sort(null)[-count-1]
                        vals=(ps>t).astype(int)
                        v['roc'+str(count)]=vals
                        rec[f'pdAt{count}PctFA']=vals.sum()
                        rec[f'actualFA{count}Pct']=int((null>t).sum())
                    v['strict']=(ps>c.maxScore.max()).astype(int)
                    rec['pdCalMaxPct']=v['strict'].sum()
                    rec['faCalMaxPct']=int((null>c.maxScore.max()).sum())
                    if not r.mono:
                        tb=comm[comm.slot<r.slots]
                        grp=tb.groupby('rep')
                        assert (grp.size().reindex(REPS)==y.nTx.iloc[0]).all()
                        gp=grp.delivered.sum().reindex(REPS).values/(r.durationMs*1000)
                        fail=grp.tbFail.mean().reindex(REPS).values
                        assert np.isclose(gp.mean(),r.goodputMbps) and np.isclose(fail.mean(),r.bler)
                        v.update(goodput=gp,fail=fail)
                        for goal in [10,15,20,22,23,24,25]:
                            ok=gp>=goal
                            rec[f'gpGE{goal}Pct']=int(ok.sum())
                            rec[f'hitAndGE{goal}Pct']=int((ok & hit.astype(bool)).sum())
                            rec[f'roc1AndGE{goal}Pct']=int((ok & v['roc1'].astype(bool)).sum())
                    rows[kk]=rec
                    trials[kk]=v
    assert len(versions)==1 and len(rows)==(24+9*4)*16
    result=save('settings',rows.values())
    print('Checked',len(result),'rows; ROC ties',[(n,int((result[f'actualFA{n}Pct']!=n).sum())) for n in (1,5)])

def wave(d=3,w=40,rb=40,i=1):return (d,rb,i,w)
def label(t):return f'D{t[0]}_RB{t[1]}_I{t[2]}_W{t[3]}'
def key(s,m,x):return (s,m,*x)
M='mono'
J='jointProjection'

def ci(by_seed):
    dist=np.zeros(10000)
    for seed,values in by_seed.items():
        # Inputs are changes per rep in units of one detection. N=100, so
        # summing the resampled changes gives percentage points.
        dist+=np.einsum('ij,j->i',COUNTS[seed],values)
    return np.quantile(dist,[.025,.975])

@lru_cache(maxsize=None)
def pval(g,l):
    return binomtest(g,g+l).pvalue if g+l else 1.0

def compare(k1,k2,reason):
    a,b=rows[k1],rows[k2]
    x,y=trials[k1],trials[k2]
    assert a['seed']==b['seed']
    plus=int((y['hit']>x['hit']).sum())
    minus=int((y['hit']<x['hit']).sum())
    same=(x['hit']+y['hit'])==2
    lo,hi=ci({a['seed']:y['hit']-x['hit']})
    def rmse(h):
        return np.sqrt(np.mean(h['err'][same]**2)) if same.any() else np.nan
    return dict(scene=a['scene'],change=reason,method0=k1[1],method1=k2[1],
                setting0=label(k1[2:]),setting1=label(k2[2:]),pd0=a['nMatched'],pd1=b['nMatched'],
                fa0=a['nAlarm'],fa1=b['nAlarm'],gain=plus,loss=minus,deltaPP=plus-minus,loPP=lo,hiPP=hi,
                exactP=pval(plus,minus),roc1Pd0=x['roc1'].sum(),roc1Pd1=y['roc1'].sum(),
                roc1DeltaPP=(y['roc1']-x['roc1']).sum(),roc5DeltaPP=(y['roc5']-x['roc5']).sum(),
                strictDeltaPP=(y['strict']-x['strict']).sum(),matchedBoth=same.sum(),
                sameHitRMSE0=rmse(x),sameHitRMSE1=rmse(y),
                goodput0=a['goodputMbps'],goodput1=b['goodputMbps'],bler0=a['bler'],bler1=b['bler'])

def pairs():
    changes=[]
    for w in (1,8,40,100):
        for x,y in combinations([2,3,4],2):
            changes.append((wave(x,w),wave(y,w),'dmrs'))
    for d in (2,3,4):
        for x,y in [(1,8),(8,40),(40,100)]:
            changes.append((wave(d,x),wave(d,y),'window'))
    for x,y in combinations([20,30,40],2):
        changes.append((wave(rb=x),wave(rb=y),'bandwidth'))
    for x,y in combinations([4,2,1],2):
        changes.append((wave(i=x),wave(i=y),'denser'))
    changes.append((wave(rb=20),wave(i=2),'same_RBxTx'))
    out=[]
    for s,m in sorted(set(t[:2] for t in rows)):
        if m not in [M,J]:continue
        for x,y,reason in changes:
            out.append(compare(key(s,m,x),key(s,m,y),reason))
        if m==J:
            for other in [M,'none','delayLS','spatialNull']:
                out.append(compare(key(s,other,wave()),key(s,m,wave()),'mode' if other==M else 'direct'))
    df=pd.DataFrame(out)
    order=np.argsort(df.exactP.to_numpy())
    adjust=np.minimum(1,np.maximum.accumulate(df.exactP.to_numpy()[order]*np.arange(len(df),0,-1)))
    df.loc[order,'holmP']=adjust
    save('contrasts',df)
    print(len(df),'comparisons,',int((df.holmP<.05).sum()),'Holm p<0.05')

def grouped():
    # Compare effects, not only levels. Each group below uses equal scene weight.
    out=[]
    def report(name,first,second):
        # first and second contain lists of (before, after) key pairs.
        rec={'contrast':name}
        for score in ('hit','roc1','roc5','strict','fa'):
            diffs={}
            for label1,bag,sign in [('x',first,1),('y',second,-1)]:
                effect=np.zeros(N)
                for base,end in bag:
                    seed=rows[base]['seed']
                    assert seed==rows[end]['seed']
                    v=(trials[end][score]-trials[base][score])/len(bag)
                    effect+=v
                    diffs[seed]=diffs.get(seed,np.zeros(N))+sign*v
                rec[score+'_'+label1+'PP']=effect.sum()
            rec[score+'_differencePP']=sum(x.sum() for x in diffs.values())
            if score=='hit':
                rec['loPP'],rec['hiPP']=ci(diffs)
        out.append(rec)
    def paired(scenes,mode,x,y):
        return [(key(s,mode,x),key(s,mode,y)) for s in scenes]
    def dm(scenes,mode,slots):
        return paired(scenes,mode,wave(2,slots),wave(4,slots))
    A=['A1','A2']
    E=['E1','E2','E3','E4']
    for name,ss,mode in [('A1+A2 mono',A,M),('A1+A2 coop',A,J),('A1 mono',['A1'],M),('A1 coop',['A1'],J),
            ('A2 mono',['A2'],M),('A2 coop',['A2'],J),('E4 coop',['E4'],J),('E1-E4 mono',E,M),
            ('D2+D3 mono',['D2','D3'],M),('A1-A3 mono',A+['A3'],M)]:
        report(name+' / DMRS 2 to 4 / 4ms minus 20ms',dm(ss,mode,8),dm(ss,mode,40))
    for ss,name in [(A,'A1+A2'),(['A2'],'A2'),(['E4'],'E4')]:
        for w in [8,40]:
            report(f'{name} / DMRS 2 to 4 / {w/2:g}ms coop minus mono',dm(ss,J,w),dm(ss,M,w))
        for action,x,y in [('20 to 50 ms',wave(),wave(w=100)),('20 to 40 RB',wave(rb=20),wave()),('spacing 4 to 1',wave(i=4),wave())]:
            report(name+' / '+action+' / coop minus mono',paired(ss,J,x,y),paired(ss,M,x,y))
    for action,x,y in [('20 to 50 ms',wave(),wave(w=100)),('20 to 40 RB',wave(rb=20),wave()),('spacing 4 to 1',wave(i=4),wave())]:
        report('E4 minus A1+A2 coop / '+action,paired(['E4'],J,x,y),paired(A,J,x,y))
    save('interactions',out)

def subgroups():
    out=[]
    rmse=[]
    for s,m in sorted(set(t[:2] for t in rows)):
        if m not in (M,J):continue
        baseline=key(s,m,wave())
        order=np.argsort(trials[baseline]['power'])
        for band,idx in [('weak25',order[:25]),('middle50',order[25:75]),('strong25',order[75:])]:
            one=dict(scene=s,method=m,band=band,n=len(idx))
            for x in [wave(dm,w) for w in [8,40,100] for dm in [2,3,4]]+[wave(i=4),wave(i=2),wave(rb=20)]:
                t=trials[key(s,m,x)]
                suffix=f'{x[3]/2:g}ms_D{x[0]}'+(f'_RB{x[1]}' if x[1]!=40 else f'_I{x[2]}' if x[2]!=1 else '')
                one['hit_'+suffix]=int(t['hit'][idx].sum())
                one['pd_'+suffix]=100*t['hit'][idx].mean()
                one['roc1_'+suffix]=100*t['roc1'][idx].mean()
            out.append(one)
        # Same number of occupied RB-slots, not same energy or same pilot count.
        b=trials[key(s,m,wave(rb=20))]
        e=trials[key(s,m,wave(i=2))]
        same=(b['hit']+e['hit'])==2
        if not same.any():continue
        x,y=b['err'][same],e['err'][same]
        def err(t):return np.sqrt(np.mean(t*t))
        rng=np.random.default_rng(20261217)
        I=rng.integers(0,len(x),(10000,len(x)))
        vals=np.sqrt(np.mean(y[I]**2,axis=1))-np.sqrt(np.mean(x[I]**2,axis=1))
        lo,hi=np.quantile(vals,[.025,.975])
        rmse.append(dict(scene=s,method=m,nMatchedBoth=len(x),rmse20RB_I1=err(x),rmse40RB_I2=err(y),
                         deltaM=err(y)-err(x),loM=lo,hiM=hi))
    save('power_groups',out)
    save('same_resource',rmse)

if __name__=='__main__':
    loaded()
    pairs()
    grouped()
    subgroups()

