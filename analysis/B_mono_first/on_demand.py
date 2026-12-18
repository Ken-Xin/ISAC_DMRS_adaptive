"""Causal replay after waveform generation. The first pass only sees A[:8 ms].
For the evaluation set we pass only requested records of B and no B pre-roll.
Development and calibration records are available offline for normalization.
"""
from fusion import *

def limited(d,rows,begin,end):
    # Keep the original slot numbering. NaNs make accidental use visible.
    ret=copy(d)
    ret.obs=np.full((len(rows),end,4,16),np.nan,d.obs.dtype)
    ret.obs[:,begin:]=d.obs[rows,begin:end]
    ret.train=np.zeros_like(ret.obs[:1])
    return ret

def first(A,speed,n):
    r={}
    stage(NS(ch={'D':A},speed=speed,dev=n),r,'A','D',8)
    f=pd.DataFrame(r)
    q=f.Aq.to_numpy(); u=abs(f.Au.to_numpy())
    fast=(q>=15)&(u>=.60)
    ask=(~fast)&((q>=3)|((q>=1.5)&(u<=.40)))
    return f,ask,fast

def second(A,B,initial,speed,n):
    x=NS(ch={'D':A,'B':B},speed=speed,dev=n)
    rec={k:initial[k].to_numpy() for k in initial}
    stage(x,rec,'L','D',16)
    stage(x,rec,'H','B',8,offset=8,prior='A')
    f=pd.DataFrame(rec)
    aa,sa=settings(x,f,'L','D',16,0,1.)
    ab,sb=settings(x,f,'H','B',8,.008,1.)
    weight=2.*np.median(ab.energy[:n])/np.median(aa.energy[:n])
    joint=features([aa,ab],[weight,1],loops=6,coarse=sb+weight*sa)
    joint.gain=joint.p
    record(rec,'K',joint,n,0,speed)
    return pd.DataFrame(rec)

def sequential(ch,v,nref,ncal):
    # No scene ID, true position, velocity, trial pairing or target state.
    rows=np.arange(len(ch['D'].obs))
    f,ask,fast=first(limited(ch['D'],rows,0,16),v,nref)
    # Order requested test rows independently to detect any alignment dependency.
    routed=rows[ask & (rows>=nref+ncal)][::-1]
    subset=np.r_[rows[:nref+ncal],routed]
    b=second(limited(ch['D'],subset,0,32),limited(ch['B'],subset,16,32),
             f.iloc[subset],v,nref)
    for key in ('Kx','Ky','Ku','Kq'):
        f[key]=np.nan
        f.loc[subset,key]=b[key].to_numpy()
    r=policy(f,last='K',lower=3.,slow=1.5)
    assert np.array_equal(ask,r.request) and np.all(np.isfinite(r[['score','x','y','u']]))
    return r,len(routed)

def check(v,roads,d=3):
    a=batch(v,roads=roads,test=True,dmrs=d)
    r,n=sequential(a.ch,v,a.dev,a.nc)
    pred=evaluate(a,r,'K3')
    src=(f'fusion_{v}' if roads==(4,5) and d==3 else 'extra_'+str(v)+'_d'+str(d)+'_'+''.join(map(str,roads)))
    full=pd.read_csv(ROOT/(src+'.csv.gz')).query("name=='K3'").reset_index(drop=True)
    assert n==full.request.sum()
    for key in ['request','alarm','success','ms','seed','kind','road','branch']:
        assert np.array_equal(full[key],pred[key]),key
    errors=(pred[['x','y','u','score']]-full[['x','y','u','score']]).abs().max()
    assert max(errors)<1.e-4,errors
    return dict(speed=v,roads=''.join(map(str,roads)),dmrs=d,records=len(pred),b_records=n,
                b_per_record_ms=8,decision_differences=0,max_score_difference_dB=errors.score,
                max_x_difference_m=errors.x,max_y_difference_m=errors.y,max_u_difference_mps=errors.u)
if __name__=='__main__':
    results=[]
    for roads,speeds in [((4,5),[60,100,40,80]),((6,),[60,100])]:
        for v in speeds:
            result=check(v,roads)
            print(result,flush=True)
            results.append(result)
    pd.DataFrame(results).to_csv(DIR/'replay.csv',index=False)
