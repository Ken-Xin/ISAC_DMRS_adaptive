"""Recompute ISAC-R-13 all four stages results. Run with Python 3.9+, numpy, pandas and scipy."""
from pathlib import Path
from collections import Counter
import json
import math
import hashlib

import numpy as np
import pandas as pd
from scipy.stats import binomtest

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
DATA = ROOT / 'results' / 'ISAC-R-13'
DESIGN = pd.read_csv(ROOT / 'config/experiments.csv')
MONO = 'mono'
JOINT = 'jointProjection'
METHODS = ['none', 'delayLS', 'spatialNull', JOINT]
BASE = (3, 40, 1, 40)  # DM-RS symbols, RBs, slot spacing, window in slots
KEYS = ['dmrs', 'rb', 'spacing', 'slots']
TRIALS = np.arange(1, 101)
BOOT = np.random.default_rng(130012).integers(0, 100, size=(10000, 100))
SELECT = DESIGN.query("stage==1 and purpose=='選定'").scene.to_list()
VALID = DESIGN.query("stage==2").scene.to_list()
assert len(SELECT)==len(VALID)==7 and all(a[0]==b[0] for a,b in zip(SELECT,VALID))


def save(name, rows):
    pd.DataFrame(rows).to_csv(OUT/(name+'.csv'), index=False, encoding='utf-8-sig',
                              float_format='%.10g')


def ci(diff):
    # One draw reuses the same rep indices across all scenes sharing the seed.
    samples = np.asarray(diff, dtype=float)[BOOT].mean(axis=1)
    return np.quantile(samples, [0.025, 0.975])


def match(a,b):
    a,b = np.asarray(a,dtype=bool),np.asarray(b,dtype=bool)
    gained,lost = int((b & ~a).sum()),int((a & ~b).sum())
    diff = b.astype(int)-a.astype(int)
    low,high = ci(diff)
    return dict(both=int((a & b).sum()),gained=gained,lost=lost,neither=int((~(a | b)).sum()),
                rescue=gained/(~a).sum() if not a.all() else np.nan,
                delta=diff.mean(),ciLow=low,ciHigh=high,
                exactP=binomtest(gained,gained+lost).pvalue if gained+lost else 1.)


def holm(frame):
    p = frame.exactP.to_numpy()
    ix = p.argsort()
    adj = np.empty_like(p)
    adj[ix] = np.minimum(1,np.maximum.accumulate(p[ix]*np.arange(len(p),0,-1)))
    frame['holmP'] = adj
    return frame


def audit_comm(path, q, trial_seed, scene, ident):
    df = pd.read_csv(path/'communication.csv')
    df['rep'] = df.run.str.split('-').str[-1].astype(int)
    assert set(df.phase)=={'present','absent'}
    assert len(df)==200*q.nTx and not df.duplicated(['phase','rep','slot']).any()
    assert (df.bitSeed==trial_seed+(df.rep-1)*100000+df.slot).all()
    assert (df.noiseSeed==df.bitSeed+2000000000).all()
    assert (df.delivered==df.tbs*(1-df.tbFail)).all()
    assert (df.jointDelivered==df.delivered*(1-df.sci1Fail)*(1-df.sci2Fail)).all()
    stats={}
    for slots in map(int,str(q.windows).split(',')):
        z=df[df.slot<slots]
        pos=z[z.present==1]
        neg=z[z.present==0]
        for a in [pos,neg]:
            assert (a.groupby('rep').size().reindex(TRIALS)==math.ceil(slots/q.spacing)).all()
        p = pos.groupby('rep').tbFail.mean().reindex(TRIALS)
        low,high=ci(p)
        gp=pos.groupby('rep').delivered.sum().reindex(TRIALS)/(slots*0.0005*1e6)
        gl,gh=ci(gp)
        stats[slots]=dict(trialGP=gp.to_numpy(),id=ident,scene=scene,link=q.link,job=q.job,condition=q.condition,
            dmrs=q.dmrs,rb=q.rb,spacing=q.spacing,slots=slots,background=q.background,
            nTB=len(pos),nFailed=int(pos.tbFail.sum()),sci1Fails=int(pos.sci1Fail.sum()),
            sci2Fails=int(pos.sci2Fail.sum()),bler=p.mean(),blerLow=low,blerHigh=high,
            absentBLER=neg.tbFail.mean(),jointBler=(pos.jointDelivered==0).mean(),
            goodputMbps=gp.mean(),goodputLow=gl,goodputHigh=gh,
            directSNR=pos.directInBandSNR.mean(),tbs=pos.tbs.iloc[0],
            pilotRE=pos.pilotRE.iloc[0],dataRE=pos.dataRE.iloc[0],effectiveRate=pos.effectiveRate.iloc[0])
    if q.spacing==1 and q.background=='full':
        groups=df.groupby(['phase','slot']).agg(n=('tbFail','size'),errors=('tbFail','sum'),snr=('directInBandSNR','mean'),gp=('delivered','sum')).reset_index()
        groups['id']=ident;groups['rb']=q.rb;groups['dmrs']=q.dmrs;groups['scene']=scene
        SLOTLOG.append(groups)
    return stats, len(df)


SLOTLOG=[]
def read_data():
    summaries,comm,records=[],[],{}
    totals=Counter()
    versions=set()
    sources=set()
    inventory=[]
    for design in DESIGN.itertuples():
        path=DATA/('Mac'+str(design.mac))/design.id
        manifest=json.loads((path/'manifest.json').read_text())
        assert manifest['status']=='complete' and not manifest['benchmark']
        versions.add((manifest['matlab'], manifest['uwicore']))
        directory=path/'source'
        snapshot=sorted(directory.rglob('*.m'))
        fp=tuple((str(f.relative_to(directory)),hashlib.sha256(f.read_bytes()).hexdigest()) for f in snapshot)
        sources.add(fp)
        inventory.append(dict(id=design.id,mac=design.mac,stage=design.stage,scene=design.scene,
              link=design.links,purpose=design.purpose,seed=design.seed,conditions=design.conditions,
              waveforms=design.waveforms,matlab=manifest['matlab'],uwicore=manifest['uwicore'],files=len(fp),
              snapshotSHA256=hashlib.sha256(json.dumps(fp,ensure_ascii=False).encode()).hexdigest()))
        plan=pd.read_csv(path/'plan.csv')
        assert len(plan)==design.conditions and plan.bundle.nunique()==design.bundles
        assert plan.generations.sum()==design.waveforms
        assert (plan.scene==design.scene).all() and set(plan.link)==set(design.links.split('|'))
        assert (plan.speed==design.speedKmh).all() and (plan.layout==design.layout).all()
        assert (plan.rx==4).all() and (plan.snrDB==10).all()
        for job,block in plan.groupby('job'):
            sub=path/f'job{job}'
            summary=pd.read_csv(sub/'summary.csv')
            totals['summaryFiles']+=1
            assert set(summary.condition)==set(block.condition)
            for q in block.itertuples():
                cond=sub/q.condition
                totals['conditions']+=1
                raw=pd.read_csv(cond/'windows.csv',usecols=['phase','rep','maxScore','calibrationID','scatterSeed'])
                train=raw[raw.phase=='calibration']
                assert (train.scatterSeed==design.seed+10**9+(train.rep-1)*100000+99999).all()
                evaluated=pd.read_csv(cond/'evaluation.csv')
                thresholds=pd.read_csv(cond/'thresholds.csv').set_index('calibrationID')
                totals['calibrationRows']+=len(train)
                totals['evaluationRows']+=len(evaluated)
                ss=summary[summary.condition==q.condition]
                assert set(ss.calibrationID)==set(thresholds.index)==set(evaluated.calibrationID)
                assert len(ss)==q.methods*len(str(q.windows).split(','))==len(thresholds)
                assert len(train)==len(ss)*100 and len(evaluated)==len(ss)*200
                if not q.mono:
                    commstats,n=audit_comm(cond,q,design.seed,design.scene,design.id)
                    trialGP={s:v.pop('trialGP') for s,v in commstats.items()}
                    comm.extend(commstats.values())
                    totals['commFiles']+=1
                    totals['commRows']+=n
                for rec in ss.to_dict('records'):
                    cid=rec['calibrationID']
                    for k in ['scene','link','background','dmrs','rb','spacing','speed','layout']:
                        assert rec[k]==getattr(q,k)
                    group=evaluated[evaluated.calibrationID==cid]
                    pos=group[group.phase=='present'].sort_values('rep')
                    neg=group[group.phase=='absent'].sort_values('rep')
                    for arm in [pos,neg]:
                        assert np.array_equal(arm.rep,TRIALS)
                        assert (arm.scatterSeed==design.seed+(TRIALS-1)*100000+99999).all()
                    ranked=np.sort(train.loc[train.calibrationID==cid,'maxScore'].to_numpy())
                    assert len(ranked)==100
                    gamma=thresholds.loc[cid,'windowThreshold']
                    assert gamma==ranked[98] and (group.gamma==gamma).all()
                    yes=pos.pScore.to_numpy()
                    no=neg.maxScore.to_numpy()
                    hit=pos.hit.to_numpy()
                    fa=neg.falseAlarm.to_numpy()
                    assert np.array_equal(yes>gamma,hit) and np.array_equal(no>gamma,fa)
                    assert hit.sum()==rec['nMatched'] and fa.sum()==rec['nAlarm']
                    assert rec['pd']==hit.mean() and rec['pfa']==fa.mean()
                    assert rec['nYes']==rec['nNo']==100
                    if not q.mono:
                        for k in ('nTB','nFailed','bler','jointBler','goodputMbps'):
                            assert np.isclose(rec[k],commstats[rec['slots']][k])
                    else:
                        assert rec['nTB']==0 and np.isnan(rec['bler'])
                    for field,err in [('rmseM','errorM'),('rmseHz','errorHz')]:
                        assert np.isclose(rec[field],np.sqrt((pos[err]**2).mean()),equal_nan=True)
                    key=tuple(rec[k] for k in KEYS)
                    index=(design.id,rec['method'],key,rec['background'])
                    assert index not in records
                    records[index]=dict(hit=hit,fa=fa,gp=(trialGP[rec['slots']] if not q.mono else np.full(100,np.nan)),yes=yes,no=no,gamma=gamma,cal=ranked,
                                        **{col:pos[col].to_numpy() for col in ['maxScore','pPower','doppler','signal','interference','pBefore','pAfter','errorHz','errorM','backgroundMeanW','pathM','ambiguousScore','confusionScore']},
                                        hitMax=(yes>ranked[99]).astype(int),faMax=(no>ranked[99]).astype(int))
                    finite=np.isfinite(yes)
                    # Diagnostic scores use the matched candidate and / or oracle true cell.
                    def db(x):
                        return float(10*np.log10(x)) if x>0 else -np.inf
                    extra=dict(id=design.id,mac=design.mac,stage=design.stage,purpose=design.purpose,
                               seed=design.seed,job=job,gamma99=gamma,gamma100=ranked[99],
                               pdEmp1=(yes>np.sort(no)[-2]).mean(),pfaEmp1=(no>np.sort(no)[-2]).mean(),
                               pdMax=(yes>ranked[99]).mean(),pfaMax=(no>ranked[99]).mean(),
                               finiteTarget=int(finite.sum()),anyPeak=int((pos.maxScore>gamma).sum()),
                               medianTargetDB=db(np.median(yes[finite])/gamma) if finite.any() else np.nan,
                               maxTargetDB=db(yes.max()/gamma) if finite.any() else np.nan,
                               medianBgToPDB=db(pos.backgroundMeanW.median()/pos.pPower.median()),
                               medianPpowerDB=db(pos.pPower.median()),txBlocked=pos.txBlocked.mean(),
                               rxBlocked=pos.rxBlocked.mean(),bgVisible=pos.backgroundVisible.mean(),
                               midTime=(pos.firstPilotTime.iloc[0]+pos.lastPilotTime.iloc[0])/2,pathM=pos.pathM.mean(),doppler=pos.doppler.mean(),
                               nTx=pos.nTx.iloc[0],rbTx=pos.nTx.iloc[0]*q.rb)
                    summaries.append({**extra,**rec})
    assert len(versions)==len(sources)==1
    assert totals['conditions']==410 and totals['summaryFiles']==254 and len(summaries)==1799
    save('inventory',inventory)
    print('Validated',dict(totals),versions,'snapshot files',len(next(iter(sources))))
    allrows=pd.DataFrame(summaries).sort_values(['id','job','condition','method','slots'])
    save('all_settings',allrows)
    save('communication',comm)
    save('slots',pd.concat(SLOTLOG,ignore_index=True))
    print('matching m files',sum((ROOT/f).exists() and hashlib.sha256((ROOT/f).read_bytes()).hexdigest()==v for f,v in next(iter(sources))))
    return allrows,records



if __name__=='__main__':
    import pickle
    frame, records=read_data()
    with (OUT/'cache.pkl').open('wb') as f: pickle.dump((frame,records),f,protocol=4)

