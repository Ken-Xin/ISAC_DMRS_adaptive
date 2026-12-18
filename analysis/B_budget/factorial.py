"""Separate effect of A's extra 8 ms from receiver tuning on fixed DM-RS 3."""
from experiment import *
def ablate(v):
    a,f=local(v,(4,5),3)
    g=bare(a,f)
    act=route(pd.concat([f,g],axis=1))
    short=pd.read_csv(str(prefix(v,(4,5),3))+'_rx_short.csv.gz')
    rec={}
    p=initplans(3)
    p['shorts']=('shorts',12,40,3,8)
    last={}
    for ms,tag in [(8,'A'),(16,'L')]:
        A,sa=settings(a,f,tag,'D',ms,0,1.)
        for scale,w,label in [(4.,.25,'strong'),(1.,2.,'prior')]:
            if scale not in last: last[scale]=settings(a,f,'H','B',8,.008,scale)
            B,sb=last[scale]
            rel=np.median(B.energy[:a.dev])/np.median(A.energy[:a.dev])
            z=features([A,B],[rel*w,1],loops=6,coarse=sb+rel*w*sa)
            z.gain=z.p
            name=label+str(ms)
            record(rec,name,z,a.dev,0,v)
            p[name]=(name,16,40,3,8)
    u=pd.concat([f,g,short,pd.DataFrame(rec)],axis=1)
    out=[]
    for label in ('strong8','strong16','prior8','prior16'):
        for timed in [False,True]:
            ask=np.where(act=='lights','shorts' if timed else label,np.where(act=='pluss',label,act))
            t=evaluate(a,decide(u,ask,p),label+('_adapt' if timed else '_full'))
            t['slots']=t.bms*2
            t['RBslots']=t.slots*40
            t['extraRE']=180*32
            out.append(t)
    assert np.allclose(u.prior16q,u.Kq,rtol=1e-4,atol=.005)
    s=pd.concat(out,ignore_index=True)
    review(s)
    return s
if __name__=='__main__':
    d=pd.concat([ablate(v) for v in (100,80,60,40)],ignore_index=True)
    totals(d).to_csv('factorial.csv',index=False)
    d.to_csv('factorial_trials.csv.gz',index=False)
