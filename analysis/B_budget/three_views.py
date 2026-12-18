"""Additional exploratory test: include A after the switch with a separate nuisance gain.
Avoid treating different subcarrier masks as if they were one coherent fixed mask.
"""
from experiment import *
def extra_view(v,roads,key):
    a,f,p=bundle(v,roads,['light','plus'])
    A,sa=settings(a,f,'A','D',8,0,1.)
    b=data(v,roads,3)
    cols={k:f[k].to_numpy() for k in ('Aline','Aslope')}
    stage(b,cols,'D','D',8,offset=8,prior='A')
    stage(b,cols,'B','B',8,offset=8,prior='A')
    more=pd.DataFrame(cols)
    T,st=settings(b,more,'D','D',8,.008,1.)
    out=[]
    standard=route(f)
    for tag,scale,w in [('extra',4.,.25),('equal',1.,1.)]:
        B,sb=settings(b,more,'B','B',8,.008,scale)
        u=np.median(B.energy[:a.dev])/np.median(A.energy[:a.dev])*w
        z=np.median(B.energy[:a.dev])/np.median(T.energy[:a.dev])*w
        r=features([A,T,B],[u,z,1],loops=6,coarse=sb+u*sa+z*st)
        r.gain=r.p
        record(f,tag,r,a.dev,0,v)
        p[tag]=(tag,16,40,3,8)
        c=np.where(standard=='pluss',tag,standard)
        t=evaluate(a,decide(f,c,p),tag)
        t['slots']=t.bms*2
        t['RBslots']=t.slots*40
        t['extraRE']=t.slots*np.where(t.post==3,180,0)
        out.append(t)
    u=pd.concat(out,ignore_index=True)
    u.to_csv(f'{key}_three_trials.csv.gz',index=False)
    totals(u).to_csv(f'{key}_three.csv',index=False)
    review(u)
if __name__=='__main__':
    extra_view(60,(4,5),'development')
    while not (HERE/'test60_trials.csv.gz').exists(): time.sleep(2)
    extra_view(60,(7,8,9),'test60')
