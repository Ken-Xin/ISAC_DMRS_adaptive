"""Compare a finer attenuation model and see what is gained by a roadway-side prior."""
from mix import *
def refinements(v=60,roads=(4,5),d=3,ms=8,off=8,configs=(1e-7,1e-6,1e-8),scales=(1.,.25,4.),extra=True):
    a,f=local(v,roads)
    out={}
    A,sa=settings(a,f,'A','D',8,0,1.)
    b=data(v,roads,d,40)
    rec={k:f[k].to_numpy() for k in ['Aline','Aslope']}
    dd=segment(b.ch['B'],off)
    for reg in configs:
        tic=time.time()
        h=plane(dd,ms,dy=.02,reg=reg)
        j=nearest(h,rec['Aline']+rec['Aslope']*off*.001*dd.v,rec['Aslope'])
        r=alternate(h,initial=j,it=3)
        jac=jacobian(h,r.j)
        for scale in scales:
            raw,U,fac=cleanfit(h,r,Jac=jac,scale=scale)
            sb=corrected_map(h,r.j,raw,U,fac,off*.001)
            B=global_fit(raw,off*.001)
            rel=np.median(B.energy[:a.dev])/np.median(A.energy[:a.dev])
            for w in ([1.,.25] if extra else [1.]):
                s=sb+rel*w*sa
                tag=f'R{int(-np.log10(reg))}S{int(scale*100)}W{int(w*100)}'
                for prior in ([False,True] if extra else [False]):
                    field=tag+('P' if prior else 'F')
                    if prior:
                        line=f.Aline.to_numpy()[:,None]+(G[None,:,0]-48)*f.Aslope.to_numpy()[:,None]
                        s=np.where(G[None,:,1]<=line-.15,s,-1.)
                    z=features([A,B],[rel*w,1],loops=6,coarse=s)
                    if prior:
                        # Constrain only the lateral coordinate; no true geometry.
                        bound=f.Aline+(z.z[:,0]-48)*f.Aslope-.20
                        z.z[:,1]=np.minimum(z.z[:,1],bound)
                        z.p=sum(c*abs(np.sum(fit.obs*fit.dictionary(z.z).conj(),axis=1))**2 for c,fit in [(rel*w,A),(1,B)])
                    z.gain=z.p
                    record(out,field,z,a.dev,0,v)
            print('completed',d,reg,scale,round(time.time()-tic,1),flush=True)
    c=pd.DataFrame(out)
    c.to_csv(str(prefix(v,roads,2))+f'_regs_{d}_{ms}_{off}.csv.gz',index=False)
    return a,pd.concat([f,c],axis=1),[k[:-1] for k in c if k.endswith('q')]
if __name__=='__main__':
    a,f,tags=refinements()
    u=pd.concat([evaluate(a,policy(f,last=k,lower=3,slow=1.5),k) for k in tags])
    m=summarize(u)
    m.to_csv(HERE/'regularization.csv',index=False)
    show(m.sort_values('stop_success',ascending=False).iloc[:12])
