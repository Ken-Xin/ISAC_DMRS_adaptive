"""Confidence diagnostics. Scanning and decision use only the 8ms observations."""
from study import *
def bare(a,f):
    # Compare a one-point fit to the projected background residual of the 36 dev trials.
    name=Path(str(prefix(a.speed,np.unique(a.road),a.dmrs))+'_bare.csv.gz')
    if name.exists(): return pd.read_csv(name)
    d=a.ch['D']
    tr,y,b,idx,rx=samples(d,16,4)
    fit=Proj(d,(b,idx,rx),lambda x:x,y)
    z=features([fit],loops=6)
    q=z.p/(z.E-z.p)
    # p/noise normalized to the *same* dev reference as the clutter model.
    h=plane(d,8,dy=.02,reg=1e-6)
    j=nearest(h,f.Aline.to_numpy(),f.Aslope.to_numpy())
    proj=route_fit(h,j)
    t=proj.dictionary(f[['Ax','Ay','Au']].to_numpy())
    p=abs((proj.obs*t.conj()).sum(1))**2
    floor=np.median((proj.energy-p)[:a.dev])
    scale=np.median((p/(proj.energy-p))[:a.dev])
    g=pd.DataFrame(dict(Ox=z.z[:,0],Oy=z.z[:,1],Ou=z.z[:,2],Oq=10*np.log10(q/scale),
        Olevel=10*np.log10(z.E/floor),Ores=10*np.log10((z.E-z.p)/floor)))
    assert np.isfinite(g.values).all()
    g.to_csv(name,index=False)
    return g
def decide(f,codes,plans):
    """Each row uses one branch's point and confidence, no best-of-scores decision."""
    tags=np.asarray(codes)
    assert set(tags)<=set(plans)
    out=pd.DataFrame(dict(branch=tags,request=False,fast=False,ms=8,bms=0,rb=0,post=0,offset=0,score=-1e6,x=0.,y=0.,u=0.))
    for k in np.unique(tags):
        if k=='-': continue
        key,ms,rb,d,off=plans[k]
        sel=tags==k
        out.loc[sel,['ms','bms','rb','post','offset']]=[ms,ms-off if rb else 0,rb,d,off]
        out.loc[sel,['score','x','y','u']]=f.loc[sel,[key+s for s in 'qxyu']].to_numpy()
    out['request']=out.rb>0
    out['fast']=(out.ms==8)&(tags!='-')
    return out
def initplans(d=2):
    return {'-':None,'A':('A',8,0,0,0),'O':('O',8,0,0,0),'L':('L',16,0,0,0),'K':('K',16,40,d,8)}
def old(f):
    return policy(f,last='K',lower=3.,slow=1.5).branch.to_numpy()
def diagnostics(a,f):
    out=[]
    k=old(f)
    for kind,delay in [('K3',np.zeros(len(f),bool)),('extend35',f.Aq<35),('sigma10',f.sy>.10),('sigma15',f.sy>.15),('sigma20',f.sy>.20),('range55',f.Ax>55)]:
        r=decide(f,np.where((k=='A')&delay,'L',k),initplans(a.dmrs))
        out.append(evaluate(a,r,kind))
    return pd.concat(out,ignore_index=True)
if __name__=='__main__':
    runs=[]
    for v,d in [(60,2),(60,3),(40,3),(80,3),(100,3)]:
        a,f=local(v,(4,5),d)
        g=bare(a,f)
        print(v,d,'minimal residual rail',g.Ores.min())
        runs.append(diagnostics(a,f))
    m=summarize(pd.concat(runs))
    m.to_csv(HERE/'confidence.csv',index=False)
    print(m[m.dmrs==3].groupby('name')[['walk_success','stop_success','fa','request_pct','ms']].mean())
