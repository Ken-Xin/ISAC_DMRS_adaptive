"""Attribution: fix the rail at the centre of the development layouts or
estimate its offset only. Keep the same gating, correction and fusion scans."""
from fusion import *

def restrict(h):
    i=np.flatnonzero(np.isclose(h.Y,3.2) & (h.S==0))
    assert len(i)==1
    h.Y=h.Y[i];h.S=h.S[i];h.V=h.V[i];h.s=h.s[i]
    h.cost=h.cost[:,i];h.j=h.cost.argmin(1)
    return h
def one(a,rule):
    rec={}
    def build(key,view,ms,offset=0,prior=None):
        d=segment(a.ch[view],offset)
        h=plane(d,ms,slopes=(0.,),dy=.02,reg=(1e-7 if view=='B' else 1e-6))
        if rule=='fixed': h=restrict(h)
        j=None if prior is None else nearest(h,rec[prior+'line'],rec[prior+'slope'])
        r=alternate(h,initial=j,it=3)
        record(rec,key,r,a.dev,offset,a.speed,h)
        if key=='H':
            z=clean(h,r,scale=1.)
            record(rec,'I',z,a.dev,offset,a.speed,h)
    build('A','D',8)
    build('L','D',16)
    build('H','B',8,8,'A')
    df=pd.DataFrame(rec)
    A,sa=settings(a,df,'L','D',16,0,1.)
    B,sb=settings(a,df,'H','B',8,.008,1.)
    rel=2*np.median(B.energy[:a.dev])/np.median(A.energy[:a.dev])
    z=features([A,B],[rel,1],loops=6,coarse=sb+rel*sa)
    z.gain=z.p
    record(rec,'K',z,a.dev,0,a.speed)
    df=pd.DataFrame(rec)
    return pd.concat([evaluate(a,policy(df,last=key,lower=3.,slow=1.5),rule+'_'+tag)
            for key,tag in [('I','switch'),('K','K3')]],ignore_index=True)
def run(v,roads=(4,5)):
    wait(v,roads,3)
    a=batch(v,roads=roads,test=True)
    print('geometry',v,roads,flush=True)
    parts=[]
    for rule in ['fixed','parallel']:
        t=one(a,rule)
        show(summarize(t))
        parts.append(t)
    df=pd.concat(parts,ignore_index=True)
    df.to_csv(ROOT/('geometry_'+str(v)+'_'+''.join(map(str,roads))+'.csv.gz'),index=False,compression='gzip')
if __name__=='__main__':
    for v in [60,100,40,80]: run(v)
    for v in [60,100]: run(v,(6,))
