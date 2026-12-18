"""Suppress leakage from small errors in the estimated rail offset, slope and height."""
from plane import *
from scipy.linalg import solve

def variations(h,j,table):
    # Reference each scatterer's phase to the array centre in the middle slot.
    # Its complex reflectivity is a nuisance parameter. Derivatives should
    # describe changes to the response shape, not arbitrary changes of phase.
    x=np.arange(30.15,66.,.3)
    mid=h.args[1].mean()*.0005+h.d.t0.mean()
    def mat(dy=0.,dm=0.,dh=0.):
        y=h.Y[j]+dy+(h.S[j]+dm)*(x-48)
        z=.60+dh
        points=np.stack([x,y,x*0+z],axis=1)
        ell,_,_=geometry(x-h.d.v*mid,y,0,h.d.v,h.d.link,z)
        return line_response(h.d,points,*h.args,table)*np.exp(J*ell[:,None]/L)
    a=mat()
    e=1e-3
    g=np.stack([(mat(dy=e)-a)/e,(mat(dm=e/16)-a)/(e/16),(mat(dh=e)-a)/e])
    return a,g

def jacobian(h,index):
    # Given the received waveform, infer the set of rail amplitudes that
    # explains it best. Linearize local geometry around that estimate.
    table=curve(h.d,np.unique(h.d.t0))
    jac=np.zeros((len(index),3,h.y.shape[-1]),complex)
    for j in np.unique(index):
        sel=index==j
        a,delta=variations(h,j,table)
        eig=h.s[j]
        ridge=eig[0]**2*h.reg
        cov=a@a.conj().T+ridge*np.eye(len(a))
        beta=solve(cov,a@h.y[sel].conj().T,assume_a='pos',check_finite=False).conj().T
        grad=np.einsum('ip,jpk->jik',beta,delta)
        W=transform(h.V[j],eig,h.reg)
        jac[sel]=W(grad.reshape(-1,a.shape[1])).reshape(3,sum(sel),-1).transpose(1,0,2)
    return jac

def cleanfit(h,r,Jac=None,scale=1.):
    fit=route_fit(h,r.j)
    if Jac is None: Jac=jacobian(h,r.j)
    # Diagonal prior on remaining uncertainty in m, m/m and m.
    jac=Jac*np.array([.015,.003,.09])[None,:,None]*scale
    gram=jac@jac.conj().transpose(0,2,1)
    eig,V=np.linalg.eigh(gram)
    U=(V.conj().transpose(0,2,1)@jac)/np.sqrt(np.maximum(1e-15,eig[:,:,None]))
    factors=1-1/np.sqrt(1+np.maximum(0,eig)/.35)
    def correction(x):
        raw=x.reshape(-1,len(U),x.shape[1])
        co=(np.einsum('bnk,njk->bnj',raw,U.conj())*factors)
        return (raw-np.einsum('bnj,njk->bnk',co,U)).reshape(x.shape)
    W=fit.W
    fit.W=lambda a:correction(W(a))
    fit.obs=correction(fit.obs)
    fit.energy=np.sum(abs(fit.obs)**2,axis=1)
    return fit,U,factors

def clean(h,r,Jac=None,scale=1.,start=None):
    f,U,factors=cleanfit(h,r,Jac,scale)
    z,p=refine([f],r.z if start is None else start,loops=5)
    # The line was selected without this correction; score only the
    # residual contribution of the point after nuisance projection.
    return NS(z=z,p=p,E=f.energy,gain=p,j=r.j,frac=p/f.energy)
if __name__=='__main__':
    from stress import augment
    from policydev import logfeatures
    for mode in ['tilted','flat']:
        a=augment()[0] if mode=='tilted' else batch(60)
        t0=time.time()
        h,r,b,q=pair(a)
        print('pair elapsed',round(time.time()-t0,2),mode,flush=True)
        for name,prof,out in [('B',b,q),('D',h,r)]:
            t0=time.time()
            jac=jacobian(prof,out.j)
            print('jac elapsed',round(time.time()-t0,2),flush=True)
            for scale in [.3,1,3]:
                z=clean(prof,out,jac,scale)
                dat=logfeatures(a,z,name+str(scale))
                dat.to_csv(ROOT/f'deriv_{mode}_{name}_{scale}.csv',index=False)
