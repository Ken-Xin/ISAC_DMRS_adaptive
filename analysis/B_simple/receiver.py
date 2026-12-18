"""Exploratory sensitivity of a single fixed fusion rule to nuisance regularization."""
from replay import *
from receive import data,settings,segment,compressed,plane,nearest,alternate,jacobian,cleanfit,corrected_map,global_fit,features,record
def option(a,f,A,sa,b,act,reg,parameters):
    d,rb,ms,off,bits=ACTIONS[act]
    assert np.array_equal(a.seed,b.seed) and off==8 and b.dmrs==d
    dd=compressed(segment(b.ch['B'],off),ms,bits)
    h=plane(dd,ms,dy=.02,reg=reg)
    j=nearest(h,(f.Aline+f.Aslope*off*.001*dd.v).to_numpy(),f.Aslope.to_numpy())
    r=alternate(h,initial=j,it=3)
    jac=jacobian(h,r.j)
    out={}
    for scale,weights in parameters:
        raw,U,fac=cleanfit(h,r,Jac=jac,scale=scale)
        sb=corrected_map(h,r.j,raw,U,fac,off*.001)
        B=global_fit(raw,off*.001)
        rel=np.median(B.energy[:a.dev])/np.median(A.energy[:a.dev])
        for w in weights:
            tag=f'{act}_r{-np.log10(reg):.0f}_s{scale}_w{w}_'
            z=features([A,B],[rel*w,1],loops=6,coarse=sb+rel*w*sa)
            z.gain=z.p
            record(out,tag,z,a.dev,0,a.speed)
    return pd.DataFrame(out)
def extra(batch,actions,regs,pars):
    a,f,p,e=batch
    A=None
    parts=[f]
    roads=tuple(np.unique(a.road))
    for act in actions:
        d,rb,ms,off,bits=ACTIONS[act]
        for reg in regs:
            stem=str(study.prefix(a.speed,roads,2))
            targets=[f'{act}_r{-np.log10(reg):.0f}_s{s}_w{w}_' for s,ws in pars for w in ws]
            dest=Path(stem+'_'+targets[0]+'extra.csv.gz')
            if not dest.exists():
                if A is None:
                    study.switch(2,40)
                    A,sa=settings(a,f,'A','D',8,0,1.)
                b=data(a.speed,roads,d,rb)
                t=option(a,f,A,sa,b,act,reg,pars)
                t.to_csv(dest,index=False)
            else: t=pd.read_csv(dest)
            assert all(key+'q' in t for key in targets)
            parts.append(t)
            for key in targets: p[key]=(key,off+ms,rb,d,off)
    return a,pd.concat(parts,axis=1),p,e
if __name__=='__main__':
    for act in ['four14','l12']:
        for reg in [1e-8,1e-7,1e-6,1e-9]:
            for case in DEV:
                batch=extra(get(*case),[act],[reg],[(4,[.25,1]),(1,[.25])])
                a,f,p,e=batch
                print(time.ctime(),case,flush=True)
                for tag in p:
                    if '_r' not in tag: continue
                    t=score(batch,np.where(e.Ores<=6,'O',tag),tag)
                    print(tag,*[int(t[t.kind==k].success.sum()) for k in ['stop','walk']],int(t[t.kind=='empty'].alarm.sum()),flush=True)
