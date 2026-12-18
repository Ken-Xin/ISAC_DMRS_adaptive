"""Recompute decisions independently, check A-only activation and export tidy tables."""
import hashlib
from scipy.stats import beta
from extension import *
from pathlib import Path
from scipy.io import loadmat

def check_hash():
    for base in ('locked','additional'):
        for line in (DIR/(base+'.sha256')).read_text().splitlines():
            h,fn=line.split(maxsplit=1)
            assert hashlib.sha256((DIR/fn).read_bytes()).hexdigest()==h,fn

def recording_audit(root,v,d,roads):
    rows=[]; seen=set()
    for i in sorted(set([1,2,3]+list(roads))):
        p=root/f'v{v}_r{i}_d{d}.mat'
        h=loadmat(p,squeeze_me=True,variable_names=['err','nP','nD','dmrs','noiseW','layout','road','speed','seeds','nPos','truth'])
        assert (h['speed'],h['dmrs'],h['road'])==(v,d,i)
        assert h['err'].shape==(2,3) and h['err'].max()<1e-8
        assert abs(h['noiseW']/(1.380649e-23*290*14.4e6*10**.7)-1)<1e-8
        assert not seen.intersection(h['seeds'])
        seen.update(h['seeds'])
        row=dict(speed=v,dmrs=d,road=i,ref_err=h['err'].max(),nP=h['nP'],nD=h['nD'],
                 noise_dBm=10*np.log10(1e3*h['noiseW']),nPos=h['nPos'])
        row.update(zip(['rail_start','rail_y48','rail_slope','rail_z','rail_dB_offset'],h['layout']))
        rows.append(row)
    return rows

def verify(t,f,expected):
    n=3*expected
    assert len(f)==36+99+n
    assert not t.duplicated(['name','kind','seed']).any()
    assert (t.groupby(['name','kind']).size()==expected).all()
    assert np.all(t.alarm==(t.score>t.threshold))
    ok=(t.score>t.threshold)&((t.y-t.Y).abs()<.375)&((t.u-t.U).abs()<=.5)&(
        ((t.x-t.X)+(t.u-t.U)*t.ms/2000)**2+(t.y-t.Y)**2<=4)
    assert np.all(t.success==ok)
    for tag,code in [('switch','I'),('K3','K'),('extend35','K')]:
        if tag=='extend35': r=extended(f,35.)
        else: r=policy(f,last=code,lower=3.,slow=1.5)
        q=f.Aq.to_numpy(); v=np.abs(f.Au.to_numpy())
        fast=(q>=15)&(v>=.6)
        b=(~fast)&((q>=3)|((v<=.4)&(q>=1.5)))
        assert np.array_equal(r.request,b)
        # Replace every late observation. A-only calls must stay the same.
        masked=f.copy()
        masked.loc[:,[code+x for x in ('x','y','u','q')]]=np.nan
        test=extended(masked,35.) if tag=='extend35' else policy(masked,last=code,lower=3.,slow=1.5)
        assert np.array_equal(test.request,b)
        pd.testing.assert_frame_equal(r[~b],test[~b])
        bound=max(6.,r.score[36:135].max())
        d=t[t.name==tag].reset_index(drop=True)
        assert np.allclose(d.threshold,bound)
        for k in ['request','score','x','y','u','ms','bms']:
            assert np.allclose(d[k],r[k].iloc[135:]),(tag,k)
        assert np.all(d.bms==d.request*8)
    assert ((t.kind=='empty')==t.X.isna()).all()

def ci(k,n):
    return (0. if k==0 else beta.ppf(.025,k,n-k+1),1. if k==n else beta.ppf(.975,k+1,n-k))

def export(batches,files):
    frame=pd.concat(batches,ignore_index=True)
    ds=[]
    for road in [False,True]:
        groups=[]
        for key,g in frame.groupby('part'):
            u=summarize(g,road)
            u.insert(0,'part',key)
            groups.append(u)
        out=pd.concat(groups).sort_values(['part','speed','name'])
        for k in ('walk_success','stop_success','fa'):
            lo,hi=zip(*(ci(k,n) for k,n in zip(out[k],out.n)))
            out[k+'_lo_pct']=100*np.array(lo)
            out[k+'_hi_pct']=100*np.array(hi)
        out.to_csv(DIR/('by_road.csv' if road else 'summary.csv'),index=False,float_format='%.6f')
        ds.append(out)
    pd.DataFrame(files).drop_duplicates().sort_values(['dmrs','speed','road']).to_csv(DIR/'recordings.csv',index=False)
    point=frame[frame.name.isin(['A8data','A16data','switch','K3','B16clean','extend35','early3','alwaysK'])]
    point.to_csv(DIR/'decisions.csv.gz',index=False,compression={'method':'gzip','mtime':0},float_format='%.10g')
    # Disjoint decomposition of errors for trials with a pedestrian.
    p=point[point.kind!='empty'].copy()
    p['miss']=~p.alarm
    p['position_or_speed']=p.alarm & ~p.joint
    p['lateral_only']=p.joint & ~p.success
    q=p.groupby(['part','speed','name','kind','road','X','Y']).agg(
        trials=('score','size'),requested=('request','sum'),miss=('miss','sum'),
        position_or_speed=('position_or_speed','sum'),lateral_only=('lateral_only','sum'),success=('success','sum'))
    assert (q.trials==q.miss+q.position_or_speed+q.lateral_only+q.success).all()
    q.to_csv(DIR/'by_position.csv')
    show(ds[0][ds[0].name.isin(['A16data','switch','K3','extend35','early3'])])
    print('passed:',len(batches),'batches,',len(ds[0]),'method/condition groups,',len(frame),'decisions including reused signals')

def collect(speeds=(40,60,80,100),extras=()):
    check_hash()
    batches=[]; files=[]
    for v in speeds:
        files.extend(recording_audit(ROOT,v,3,(4,5)))
        names=[f'validation_test_{v}_d3_45_trials']+[f'{k}_{v}' for k in ('fusion','timing','options','extension')]
        names.extend([f'geometry_{v}_45',f'matched_{v}_45'])
        t=pd.concat([pd.read_csv(ROOT/(fn+'.csv.gz')) for fn in names],ignore_index=True)
        f=pd.read_csv(ROOT/f'fusion_features_{v}.csv.gz')
        verify(t,f,100)
        assert t.name.nunique()==48
        t['part']='roads45'
        batches.append(t)
    for v,d in extras:
        key='6' if d==3 else '45'
        root=ROOT if d==3 else ROOT/'d2'
        files.extend(recording_audit(root,v,d,list(map(int,key))))
        p=f'extra_{v}_d{d}_{key}'
        t=pd.read_csv(root/(p+'.csv.gz'))
        if d==3:
            t=pd.concat([t,pd.read_csv(root/f'geometry_{v}_6.csv.gz'),pd.read_csv(root/f'matched_{v}_6.csv.gz')],ignore_index=True)
        assert t.name.nunique()==(43 if d==3 else 28)
        f=pd.read_csv(root/(p+'_features.csv.gz'))
        verify(t,f,50*len(key))
        t['part']='road6' if d==3 else 'dmrs2'
        batches.append(t)
    return batches,files
if __name__=='__main__':
    extras=[(60,3),(100,3),(60,2)]
    export(*collect(extras=extras[:int(sys.argv[1])] if len(sys.argv)>1 else extras))
