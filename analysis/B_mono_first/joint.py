"""Alternating nuisance and point-reflector fitting for the monostatic-first trial."""
from physical import *
def update(h,z):
    # Residual after the best complex target amplitude at location z,
    # for all candidate lateral offsets of the line.
    x=h.y
    a=track(reduced(h.d),z,*h.args)
    raw=np.sum(a.conj()*x,axis=1)
    den=np.sum(abs(a)**2,axis=1)
    cost=h.cost.copy()
    for j,v in enumerate(h.V):
        ev=h.s[j]
        rho=1-h.reg/(ev**2/ev[0]**2+h.reg)
        b=a@v.conj().T
        w=b.conj()*rho
        power=abs(raw-np.sum(w*(x@v.conj().T),axis=1))**2/np.maximum(1e-16,den-np.sum(w*b,axis=1).real)
        cost[:,j]-=power
    return cost

def alternate(h,initial=None,it=3,loops=4,other=None,weight=1.,rescan=False):
    # One layout index per record, without exchanging information among records.
    j=h.j.copy() if initial is None else initial.copy()
    f,s=full_scan(h,j)
    x0=G[s.argmax(1)]
    z=x0.copy()
    for i in range(it+1):
        f=route_fit(h,j)
        if rescan and i==it and it:
            f,s=full_scan(h,j)
            z=G[s.argmax(1)]
        z,p=refine([f],z,loops=loops)
        if i==it: break
        resid=update(h,z)
        if other is not None:
            oth=update(other,z)
            resid+=weight*(oth-oth.min(1)[:,None])
        j=resid.argmin(1)
    before=h.cost.min(1)
    increase=np.maximum(1e-12,before-f.energy+p)
    return NS(j=j,x0=x0,z=z,E=f.energy,p=p,frac=p/f.energy,
              gain=increase,fracgain=increase/before,background=before)

if __name__=='__main__':
    from geomdev import check
    a=batch(60)
    for step in [.05,.01]:
        b=profile(a.ch['B'],dy=step)
        d=profile(a.ch['D'],dy=step,reg=1e-6)
        for hx,idx,oth in [(d,None,None),(b,None,None),(b,d.j,None),(b,d.j,d)]:
            start=time.time()
            r=alternate(hx,idx,other=oth)
            h=copy(hx); h.j=r.j
            check(a,r,h,(step,h.d.link,idx is not None,oth is not None,round(time.time()-start,1)))
            ix=a.start; n=a.n
            ratios=10*np.log10(r.gain[ix:]/max(r.gain[:ix]))
            print('gain dB',np.percentile(ratios.reshape(3,n),[5,50,95],axis=1).T.round(1).tolist(),flush=True)
