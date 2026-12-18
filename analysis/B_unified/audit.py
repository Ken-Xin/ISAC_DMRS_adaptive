"""Regenerate compact CSVs and verify each per-condition count against individual trial rows."""
from detector import *
import pandas as pd
from scipy.stats import binomtest
import sys
def audit(tag,speed):
    grouped=tag in ['shift','pool','route']
    file=BASE/(tag if grouped else tag+'_'+str(speed))
    summary=pd.read_csv(str(file)+('_summary' if grouped else '')+'.csv')
    trials=pd.read_csv(str(file)+'_trials.csv.gz')
    assert len(trials)==300*len(summary)
    assert np.isfinite(trials[['score','threshold','estX','estY','estV']]).all().all()
    assert np.array_equal(trials.score>trials.threshold,trials.above)
    assert not trials.loc[trials.scenario=='none','truthX'].notna().any()
    assert (trials['speed']==speed).all()
    if grouped or tag=='partner':
        assert len(set(trials.seed))==100
        assert set(trials.seed).isdisjoint(load('AB',speed).seeds)
    else:
        assert sorted(trials.seed.unique())==sorted(load('AB',speed).seeds[195:])
    rows=[]
    for r in summary.itertuples():
        a=trials[(trials.ms==r.ms)&(trials.method==r.method)]
        if grouped: a=a[a.experiment==r.experiment]
        assert len(a)==300 and len(set(a.seed))==100 and len(set(a.threshold))==1
        assert a.groupby('seed').size().eq(3).all()
        assert a.groupby('scenario').size().eq(100).all()
        assert np.isclose(a.threshold.iloc[0],r.threshold)
        assert a.loc[a.scenario=='none','above'].sum()==r.fa
        for state in ['walk','stop']:
            b=a[a.scenario==state]
            err=np.hypot(b.estX-b.truthX+(b.estV-b.truthV)*b.actualMs*.0005,b.estY-b.truthY)
            assert np.allclose(err,b.xyErr)
            inside=b.above&(err<=2)&((b.estV-b.truthV).abs()<=.5)
            both=inside&((b.estY-b.truthY).abs()<.375)
            correct=both&((b.estV.abs()>=.25)==(b.truthV.abs()>=.25))
            assert inside.sum()==getattr(r,state+'_joint')
            assert both.sum()==getattr(r,state+'_tight')
            assert correct.sum()==getattr(r,state+'_state')
            assert np.array_equal(both,b.precise)
            assert np.isclose(b.actualMs.mean(),getattr(r,state+'_ms'))
            assert (b.above&b.near&~b.rail).sum()==getattr(r,state+'_unique')
        if str(r.method).startswith('adaptive'):
            short=int(r.method[8:])
            assert set(a.actualMs).issubset({short,16})
            if tag in ['main','offgrid']:
                for length in [short,16]:
                    c=trials[(trials.ms==length)&(trials.method=='AB')]
                    keep=a.actualMs.to_numpy()==length
                    if keep.any():
                        # The selected raw score must just be rescaled by a constant.
                        assert np.ptp(c.score.to_numpy()[keep]/a.score.to_numpy()[keep])<1e-8
                        chosen=keep&a.above.to_numpy()&c.above.to_numpy()
                        assert np.allclose(a[['estX','estY','estV']].to_numpy()[chosen],c[['estX','estY','estV']].to_numpy()[chosen])
        rows.append(dict(experiment=getattr(r,'experiment',tag),speed=speed,method=r.method,ms=r.ms,
            walk=r.walk_tight,static=r.stop_tight,false_alarm=r.fa,walk_ms=r.walk_ms,
            static_ms=r.stop_ms,empty_ms=r.empty_ms,walk_joint=r.walk_joint,static_joint=r.stop_joint,
            walk_state=r.walk_state,static_state=r.stop_state,walk_unique=r.walk_unique,static_unique=r.stop_unique,
            walk_lat90=r.walk_lat90,static_lat90=r.stop_lat90,walk_v90=r.walk_v90,static_v90=r.stop_v90))
    return pd.DataFrame(rows)

def collect(partial=False):
    frames=[]
    for sp in [40,60,80,100]:
        for mode in ['main','offgrid','sensitivity','velocity','line','coop','coopvar']:
            if sp==100 and mode=='velocity': continue
            if partial and not (BASE/f'{mode}_{sp}_trials.csv.gz').exists(): continue
            frame=audit(mode,sp)
            frames.append(frame)
        if (BASE/f'AB_{sp}.mat').exists():
            for link in ['AA','AB']:
                a=loadmat(BASE/f'{link}_{sp}.mat',squeeze_me=True)
                assert a['dmrs']==3 and len(a['f'])==660
                assert np.isclose(a['noiseW'],1.380649e-23*290*14.4e6*10**.7,rtol=1e-8,atol=0)
                assert max(a['errs'])<1e-8
                assert np.array_equal(a['phases'],np.repeat([1,2,3,4],[64,32,99,100]))
                assert len(np.unique(a['seeds']))==295
    for tag in ['shift','pool','route']:
        if (BASE/(tag+'_summary.csv')).exists(): frames.append(audit(tag,80))
    if (BASE/'partner_80.csv').exists(): frames.append(audit('partner',80))
    df=pd.concat(frames,ignore_index=True)
    assert not df.duplicated(['experiment','speed','ms','method']).any()
    assert np.isfinite(df.select_dtypes('number')).all().all()
    a=df[df.experiment=='main']
    b=df[df.experiment=='offgrid']
    if not partial:
        assert len(a)==56 and len(b)==20 and len(df[df.experiment=='velocity'])==36
        assert len(df[df.experiment=='sensitivity'])==32 and len(df[df.experiment=='line'])==4
    for tag in ['main','offgrid','sensitivity','velocity','line','coop','coopvar']:
        tab=df[df.experiment==tag]
        if not tab.empty: tab.round(6).to_csv(DIR/f'{tag}_summary.csv',index=False)
    extra=df[~df.experiment.isin(['main','offgrid','velocity','sensitivity','line','coop','coopvar'])]
    if len(extra): extra.round(6).to_csv(DIR/'independent_summary.csv',index=False)
    for k in ['walk','static','false_alarm']:
        ci=[binomtest(int(n),100).proportion_ci() for n in df[k]]
        df[k+'_low95']=[100*c.low for c in ci]
        df[k+'_high95']=[100*c.high for c in ci]
    df.round(6).to_csv(BASE/'all_intervals.csv',index=False)
    print('PASS',len(df),'rows,',300*len(df),'trial records (repeated analyses, not independent).')
    print(df[df.method=='adaptive8'].iloc[:,:10].to_string(index=False))
    return df
if __name__=='__main__': collect('--partial' in sys.argv)
