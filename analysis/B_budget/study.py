"""ISAC-R-13. Repeatable switching study. MAT files save complex subband observations."""
from pathlib import Path
import sys,os
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'B_mono_first'))
import physical
from fusion import *
import inputs
from scipy.io import loadmat
OUT=ROOT.parent/'B-budget-20261217-2203'
OUT.mkdir(exist_ok=True,parents=True)
def fname(v,r,d,rb=40):
    fn=f'v{v}_r{r}_d{d}.mat'
    if r<=6 and rb==40:
        if d==3: return ROOT/fn
        if d==2 and v==60: return ROOT/'d2'/fn
    return OUT/f'rb{rb}_d{d}'/fn
def switch(d,rb):
    p=OUT/f'bank{rb}_{d}'
    p.mkdir(exist_ok=True)
    if d in [2,3] and rb==40:
        src=ROOT if d==3 else ROOT/'d2'
        for old in src.glob('cov_*.npz'):
            if not (p/old.name).exists(): (p/old.name).symlink_to(old)
    physical.ROOT=p
def data(v,roads,d=2,rb=40):
    def reader(v,r,d):
        x=loadmat(fname(v,r,d,rb),squeeze_me=True)
        assert x['speed']==v and x['road']==r and x['dmrs']==d and x['err'].max()<1e-8
        assert x.get('rb',40)==rb and x['nPos']==(12 if r<=3 else 50 if r<7 else 32)
        assert np.isclose(x['noiseW'],1.380649e-23*290*360000*rb*10**.7,rtol=1e-8,atol=0)
        x['X']=x['X'].transpose(4,3,2,1,0)*1e6
        x['Y']=x['Y'].transpose(5,4,3,2,1,0)*1e6
        return x
    switch(d,rb)
    import types
    build=types.FunctionType(inputs.batch.__code__,dict(vars(inputs),read=reader),'batch',inputs.batch.__defaults__)
    return build(v,roads=roads,test=True,dmrs=d)
def uncertainty(a,df):
    """Local curvature proxy after profiling out the complex gain, not a calibrated CI."""
    h=plane(a.ch['D'],8,dy=.02,reg=1e-6)
    j=nearest(h,df.Aline.to_numpy(),df.Aslope.to_numpy())
    fit=route_fit(h,j)
    z=df[['Ax','Ay','Au']].to_numpy()
    t=fit.dictionary(z)
    D=np.array([.01,.008,.004])
    g=np.stack([(fit.dictionary(z+delta)-t)/step for delta,step in zip(np.diag(D),D)],axis=2)
    g-=t[:,:,None]*(g*t.conj()[:,:,None]).sum(1)[:,None,:]
    p=abs((fit.obs*t.conj()).sum(1))**2
    scale=(fit.energy-p)/(t.shape[1]-4)/(2*np.maximum(p,1e-12))
    H=(g.conj().transpose(0,2,1)@g).real
    cov=np.linalg.inv(H+np.eye(3)*1e-8)*scale[:,None,None]
    df[['sx','sy','su']]=np.sqrt(cov.diagonal(axis1=1,axis2=2))
    df['gap']=df.Aline+(df.Ax-48)*df.Aslope-df.Ay
    df['power']=10*np.log10((abs(h.y)**2).sum(1)/np.median(fit.energy[:a.dev]))
    return df
def prefix(v,roads,d):
    return OUT/f"{v}_{''.join(map(str,roads))}_d{d}"
def local(v,roads,d=2):
    a=data(v,roads,d)
    dest=Path(str(prefix(v,roads,d))+'_local.csv.gz')
    if dest.exists(): return a,pd.read_csv(dest)
    if tuple(roads)==(4,5) and (d==3 or v==60):
        name=ROOT/f'fusion_features_{v}.csv.gz' if d==3 else ROOT/'d2'/f'extra_{v}_d2_45_features.csv.gz'
        f=pd.read_csv(name)
    else:
        rec={}
        stage(a,rec,'A','D',8)
        stage(a,rec,'L','D',16)
        stage(a,rec,'H','B',8,offset=8,prior='A')
        f=pd.DataFrame(rec)
        A,sa=settings(a,f,'L','D',16,0,1.)
        B,sb=settings(a,f,'H','B',8,.008,1.)
        rel=np.median(B.energy[:a.dev])/np.median(A.energy[:a.dev])
        z=features([A,B],[rel*2,1],loops=6,coarse=sb+rel*2*sa)
        z.gain=z.p
        record(f,'K',z,a.dev,0,a.speed)
    uncertainty(a,f)
    f.to_csv(dest,index=False)
    return a,f
if __name__=='__main__':
    for v,d in [(60,2),(60,3),(100,3),(40,3),(80,3)]:
        a,f=local(v,(4,5),d)
        print(v,d,' '.join(f.columns),flush=True)
        show(summarize(pd.concat([evaluate(a,policy(f,last='K',lower=3.,slow=1.5),'K3')]+[evaluate(a,fixed(f,k,m,b),k) for k,m,b in [('A',8,0),('L',16,0),('K',16,8)]])))
