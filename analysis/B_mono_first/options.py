"""Controls with identical point-search refinement and a 4 ms pre-request."""
from fusion import *

def early(f,tag='E',lower=3.,slow=1.5):
    # Decide whether to ask for B with 4 ms of A. A always observes at least
    # 8 ms. The early request is charged even if an 8-ms candidate is strong.
    p=policy(f,first=tag,last='K',lower=lower,slow=slow)
    normal=policy(f,last='K',lower=3.,slow=1.5)
    use=p.request & ~normal.fast
    r=fixed(f,'A',8,0)
    r.loc[use,:]=p.loc[use,:]
    r['request']=p.request; r['bms']=p.request.astype(int)*8
    r['fast']=normal.fast
    # If the request was not sent and A only became uncertain later, allow
    # a full local fit, still without accessing B.
    more=~p.request & normal.request
    r.loc[more,:]=fixed(f,'local',16,0).loc[more,:]
    reject=(~p.request)&(~normal.request)&(~normal.fast)
    r.loc[reject,'score']=-1e6; r.loc[reject,'branch']='-'
    return r

def controls(a,f):
    D={k:f[k].to_numpy() for k in f}
    A,sa=settings(a,f,'L','D',16,0,1.)
    z=features([A],loops=6,coarse=sa); z.gain=z.p
    record(D,'local',z,a.dev,0,a.speed)
    stage(a,D,'E','D',4)
    df=pd.DataFrame(D)
    out=[]
    def add(r,name):
        out.append(evaluate(a,r,name))
    add(fixed(df,'local',16,0),'A16rescan')
    only=policy(df,last='local',lower=3,slow=1.5)
    only['request']=False;only['bms']=0
    add(only,'A8then16')
    add(fixed(df,'K',16,8),'alwaysK')
    add(policy(df,last='K',lower=6,slow=6),'K6')
    add(policy(df,last='K',always=True),'Kall')
    for x,y in [(1,0),(3,1.5),(6,6)]:
        add(early(df,lower=x,slow=y),'early'+str(x))
    s=pd.concat(out,ignore_index=True)
    show(summarize(s))
    return s
if __name__=='__main__':
    for v in map(int,sys.argv[1:]):
        while not (ROOT/f'fusion_{v}.csv.gz').exists(): time.sleep(3)
        a=batch(v,roads=(4,5),test=True)
        print('start',v,flush=True)
        s=controls(a,pd.read_csv(ROOT/f'fusion_features_{v}.csv.gz'))
        s.to_csv(ROOT/f'options_{v}.csv.gz',index=False,compression='gzip')
