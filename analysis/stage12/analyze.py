"""Recompute ISAC-R-13 stage 1/2 results. Run with Python 3.9+, numpy, pandas and scipy."""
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
DESIGN = pd.read_csv(ROOT / 'config/experiments.csv').query('stage in [1,2]')
MONO = 'mono'
JOINT = 'jointProjection'
METHODS = ['none', 'delayLS', 'spatialNull', JOINT]
BASE = (3, 40, 1, 40)  # DM-RS symbols, RBs, slot spacing, window in slots
KEYS = ['dmrs', 'rb', 'spacing', 'slots']
TRIALS = np.arange(1, 101)
BOOT = np.random.default_rng(130012).integers(0, 100, size=(10000, 100))
SELECT = DESIGN.query("purpose=='選定'").scene.to_list()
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
        stats[slots]=dict(id=ident,scene=scene,link=q.link,job=q.job,condition=q.condition,
            dmrs=q.dmrs,rb=q.rb,spacing=q.spacing,slots=slots,background=q.background,
            nTB=len(pos),nFailed=int(pos.tbFail.sum()),sci1Fails=int(pos.sci1Fail.sum()),
            sci2Fails=int(pos.sci2Fail.sum()),bler=p.mean(),blerLow=low,blerHigh=high,
            absentBLER=neg.tbFail.mean(),jointBler=(pos.jointDelivered==0).mean(),
            goodputMbps=gp.mean(),goodputLow=gl,goodputHigh=gh,
            directSNR=pos.directInBandSNR.mean(),tbs=pos.tbs.iloc[0],
            pilotRE=pos.pilotRE.iloc[0],dataRE=pos.dataRE.iloc[0],effectiveRate=pos.effectiveRate.iloc[0])
    return stats, len(df)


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
        assert (plan.scene==design.scene).all() and (plan.link==design.links).all()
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
                    index=(rec['scene'],rec['method'],key,rec['background'])
                    assert index not in records
                    records[index]=dict(hit=hit,fa=fa,yes=yes,no=no,gamma=gamma,
                                        hitMax=(yes>ranked[99]).astype(int),faMax=(no>ranked[99]).astype(int))
                    finite=np.isfinite(yes)
                    # Diagnostic scores use the matched candidate and / or oracle true cell.
                    def db(x):
                        return float(10*np.log10(x)) if x>0 else -np.inf
                    extra=dict(id=design.id,mac=design.mac,stage=design.stage,purpose=design.purpose,
                               seed=design.seed,job=job,gamma99=gamma,gamma100=ranked[99],
                               pdMax=(yes>ranked[99]).mean(),pfaMax=(no>ranked[99]).mean(),
                               finiteTarget=int(finite.sum()),anyPeak=int((pos.maxScore>gamma).sum()),
                               medianTargetDB=db(np.median(yes[finite])/gamma) if finite.any() else np.nan,
                               maxTargetDB=db(yes.max()/gamma) if finite.any() else np.nan,
                               medianBgToPDB=db(pos.backgroundMeanW.median()/pos.pPower.median()),
                               medianPpowerDB=db(pos.pPower.median()),txBlocked=pos.txBlocked.mean(),
                               rxBlocked=pos.rxBlocked.mean(),bgVisible=pos.backgroundVisible.mean(),
                               pathM=pos.pathM.mean(),doppler=pos.doppler.mean(),
                               nTx=pos.nTx.iloc[0],rbTx=pos.nTx.iloc[0]*q.rb)
                    summaries.append({**extra,**rec})
    assert len(versions)==len(sources)==1
    assert totals['conditions']==261 and totals['summaryFiles']==177 and totals['commFiles']==60
    save('inventory',inventory)
    print('Validated',dict(totals),versions,'snapshot files',len(next(iter(sources))))
    allrows=pd.DataFrame(summaries).sort_values(['id','job','condition','method','slots'])
    save('all_settings',allrows)
    save('communication',comm)
    return allrows,records


def paired_analysis(frame, rec):
    def get(s, mode=MONO, k=BASE, bg='full'):
        return rec[(s,mode,k,bg)]

    def compare(s, a, b, **labels):
        return dict(scene=s,pd0=a['hit'].mean(),pd1=b['hit'].mean(),fa0=a['fa'].mean(),
                    fa1=b['fa'].mean(),**match(a['hit'],b['hit']),**labels)

    full=frame[frame.background=='full']
    mono=full[full.method==MONO]
    primary=frame[(frame[KEYS].values==BASE).all(axis=1)]
    save('reference',primary)
    paired=holm(pd.DataFrame([compare(s,get(s),get(s,JOINT)) for s in VALID]))
    save('paired_cooperation',paired)
    paired_trials=[]
    for s in VALID:
        ref=get(s)
        coop=get(s,JOINT)
        for i in range(100):
            paired_trials.append(dict(scene=s,rep=i+1,monoHit=ref['hit'][i],coopHit=coop['hit'][i],
                monoFA=ref['fa'][i],coopFA=coop['fa'][i],
                monoScore=ref['yes'][i],coopScore=coop['yes'][i],
                monoGamma=ref['gamma'],coopGamma=coop['gamma']))
    save('reference_trials',paired_trials)
    diag=full[full.method.isin([MONO,JOINT])].copy()
    diag['missingUnique']=100-diag.finiteTarget
    diag['belowOrAtThreshold']=diag.finiteTarget-diag.nMatched
    assert (diag.belowOrAtThreshold>=0).all()
    save('miss_diagnosis',diag[['id','scene','method',*KEYS,'missingUnique','belowOrAtThreshold',
        'nMatched','nAlarm','maxTargetDB','medianTargetDB','scnrDB','gamma99','gamma100','pdMax','pfaMax']])
    selected=full.set_index(['scene','method',*KEYS])
    base_alarm=np.array([get(s)['fa'] for s in VALID])
    changes=[]
    factor_keys=[(2,40,1,40),(4,40,1,40),(3,20,1,40),(3,30,1,40),
                 (3,40,2,40),(3,40,4,40),(3,40,1,1),(3,40,1,8),(3,40,1,100)]
    for mode,scenes in [(MONO,sorted(mono.scene.unique())),(JOINT,VALID)]:
        for s in scenes:
            for k in factor_keys:
                changes.append(compare(s,get(s,mode),get(s,mode,k),method=mode,**dict(zip(KEYS,k))))
    save('paired_parameters',holm(pd.DataFrame(changes)))
    save('paired_methods',holm(pd.DataFrame([compare(s,get(s,m),get(s,JOINT),ref=m)
        for s in VALID for m in METHODS if m!=JOINT])))
    save('paired_background',holm(pd.DataFrame([compare(r.scene,get(r.scene,r.method,BASE,r.background),
        get(r.scene,r.method),method=r.method,ref=r.background)
        for r in primary.itertuples() if r.background!='full' and r.method in (MONO,JOINT)])))

    # Evaluate 24-scene factor contrasts, clusters are (seed,rep), with all scenes equally weighted.
    effects=[]
    for mode,scenes in [(MONO,sorted(mono.scene.unique())),(JOINT,VALID)]:
        for k in factor_keys:
            delta=np.array([get(s,mode,k)['hit']-get(s,mode)['hit'] for s in scenes])
            seeds=np.array([int(mono[mono.scene==s].seed.iloc[0]) for s in scenes])
            rng=np.random.default_rng(81113)
            boot=np.zeros(len(BOOT))
            for seed in np.unique(seeds):
                boot+=delta[seeds==seed].sum(axis=0)[rng.integers(0,100,size=BOOT.shape)].mean(axis=1)/len(scenes)
            low,high=np.quantile(boot,[.025,.975])
            effects.append(dict(method=mode,**dict(zip(KEYS,k)),sceneCount=len(scenes),
                pd=np.mean([get(s,mode,k)['hit'] for s in scenes]),pfa=np.mean([get(s,mode,k)['fa'] for s in scenes]),
                delta=delta.mean(),low=low,high=high,better=sum(delta.sum(axis=1)>0),
                worse=sum(delta.sum(axis=1)<0),tied=sum(delta.sum(axis=1)==0)))
    save('factor_contrasts',effects)

    # PLAN §5: the common-setting constraint applies to the equally weighted mean Pfa.
    # Rank ties at the same duration and resource cost by pilot count, then spacing and RB.
    candidates=[k for s,m,k,b in rec if s=='A1' and m==MONO and b=='full' and k[3]<=40]
    def select(scenes,keys):
        def total(k,field):
            return sum(int(get(s,MONO,k)[field].sum()) for s in scenes)
        allowed=[k for k in keys if total(k,'fa')<=total(BASE,'fa')+len(scenes)]
        return min(allowed,key=lambda k:(-total(k,'hit'),k[3],k[1]*math.ceil(k[3]/k[2]),k[0],k[2],k[1]))
    policies={'fixed':[BASE]*7}
    for version,keys in [('single',[k for k in candidates if sum(x!=y for x,y in zip(k,BASE))<=1]),
                          ('joint',candidates)]:
        policies['common_'+version]=[select(SELECT,keys)]*7
        policies['group_'+version]=[select([s],keys) for s in SELECT]
    details=[]
    overall=[]
    baseline=np.array([get(s)['hit'] for s in VALID])
    for rule,ks in policies.items():
        for mode in [MONO,JOINT]:
            hits,alarms=[],[]
            for train,s,k in zip(SELECT,VALID,ks):
                y=get(s,mode,k)
                hits.append(y['hit'])
                alarms.append(y['fa'])
                g=get(train,MONO,k)
                details.append(dict(policy=rule,selection=train,validation=s,method=mode,**dict(zip(KEYS,k)),
                                    trainMonoPd=g['hit'].mean(),trainMonoPfa=g['fa'].mean(),
                                    localPd=y['hit'].mean(),localPfa=y['fa'].mean(),
                                    frozenPd=(y['yes']>g['gamma']).mean() if mode==MONO else np.nan,
                                    frozenPfa=(y['no']>g['gamma']).mean() if mode==MONO else np.nan,
                                    **match(get(s,MONO,k)['hit'],y['hit'])))
            low,high=ci((np.asarray(hits)-baseline).mean(axis=0))
            f_low,f_high=ci(np.asarray(alarms).mean(axis=0))
            fd_low,fd_high=ci((np.asarray(alarms)-base_alarm).mean(axis=0))
            scored_rows=pd.DataFrame([selected.loc[(s,mode,*k)] for s,k in zip(VALID,ks)])
            nmatch=scored_rows.nMatched.sum()
            rmse=lambda column: np.sqrt((scored_rows[column]**2*scored_rows.nMatched).sum()/nmatch) if nmatch else np.nan
            overall.append(dict(policy=rule,method=mode,pd=np.mean(hits),pfa=np.mean(alarms),
                                pfaLow=f_low,pfaHigh=f_high,faDelta=np.mean(alarms)-base_alarm.mean(),
                                faDeltaLow=fd_low,faDeltaHigh=fd_high,
                                ambiguousRate=scored_rows.ambiguousRate.mean(),matched=nmatch,
                                rmseM=rmse('rmseM'),rmseHz=rmse('rmseHz'),
                                deltaVsFixedMono=np.mean(hits)-baseline.mean(),low=low,high=high,
                                ms=np.mean([k[3]*.5 for k in ks]),rbTx=np.mean([k[1]*math.ceil(k[3]/k[2]) for k in ks])))
    save('policy_detail',details)
    save('policy_mean',overall)
    # Oracle comparison is retrospective: inspect the best per-scene observation at BASE only.
    modes=[JOINT if get(s,JOINT)['hit'].sum()>get(s)['hit'].sum() else MONO for s in VALID]
    print('Equal-scene reference mono, joint, post hoc better branch:',baseline.mean(),
          np.mean([get(s,JOINT)['hit'] for s in VALID]),np.mean([get(s,m)['hit'] for s,m in zip(VALID,modes)]))
    print('Selection',policies)
    print('Validation\n',paired.round(4).to_string(index=False))
    print(pd.DataFrame(overall).round(4).to_string(index=False))
    # Non-dominated on 4 metrics (varying exposure 20 ms fixed). False alarms are reported separately.
    trade=full[(full.method==JOINT)&(full.slots==40)].copy()
    trade=trade.sort_values('scene',kind='stable')
    pts=[]
    for s,block in trade.groupby('scene'):
        scores=block[['pd','goodputMbps','bler','pfa']].to_numpy()*[1,1,-1,-1]
        for x in scores:
            pts.append(not ((scores>=x).all(axis=1)&(scores>x).any(axis=1)).any())
    trade['nondominated']=pts
    save('tradeoff',trade[['scene',*KEYS,'pd','pfa','goodputMbps','bler','nondominated']])


if __name__=='__main__':
    paired_analysis(*read_data())

