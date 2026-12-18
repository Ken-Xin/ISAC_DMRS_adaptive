"""On-demand B under a fixed end-of-observation deadline, with simulated request latency.
A and B see the same continuous PSSCH slots. No radio CTRL packet is simulated.
"""
from fusion import *

def timing(a,f):
    new={k:f[k].to_numpy() for k in f}
    out=[]
    def report(t,name,n):
        t['bms']=t.request.astype(int)*n
        out.append(evaluate(a,t,name))
    A,sa=settings(a,f,'L','D',16,0,1.)
    for delay in [2,4]:
        offset=8+delay; n=16-offset
        stage(a,new,'later','B',n,offset=offset,prior='A',correction=[('corrected',1.)])
        B,sb=settings(a,pd.DataFrame(new),'later','B',n,offset*.001,1.)
        rel=2*np.median(B.energy[:a.dev])/np.median(A.energy[:a.dev])
        z=features([A,B],[rel,1],loops=6,coarse=sb+rel*sa)
        z.gain=z.p
        record(new,'combined',z,a.dev,0,a.speed)
        df=pd.DataFrame(new)
        for x,k in [('corrected','switch'),('combined','K3')]:
            report(policy(df,last=x,lower=3,slow=1.5),k+'_delay'+str(delay),n)
    stage(a,new,'pilotB','B',8,offset=8,prior='P',correction=[('pilotClean',1.)])
    report(policy(pd.DataFrame(new),first='P',last='pilotClean',lower=3,slow=1.5),'switch_pilots',8)
    s=pd.concat(out,ignore_index=True)
    show(summarize(s))
    s.to_csv(ROOT/f'timing_{a.speed}.csv.gz',index=False,compression='gzip')
    return s
if __name__=='__main__':
    for v in map(int,sys.argv[1:]):
        while not (ROOT/f'fusion_{v}.csv.gz').exists(): time.sleep(3)
        a=batch(v,roads=(4,5),test=True)
        print('start',v,flush=True)
        timing(a,pd.read_csv(path(a)))
