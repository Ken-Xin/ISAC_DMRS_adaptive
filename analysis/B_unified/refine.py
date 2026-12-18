"""Second-stage trajectory fitting for the *same* highest peak, no truth inputs."""
from detector import *

def track(d,g,b,idx,rx):
    """Physical template for DD/angle over a moving receiver trajectory, narrow subbands."""
    x,y,u = g.T
    base=40. if d.link=='AB' else 0.
    # Rotate each pilot to a common slot epoch; use exact projection at window centre.
    v=d.v
    t0=d.t0.mean()
    t=idx*.0005+t0
    mid=t.mean()
    ell,ang,dop=geometry(x+(u-v)*mid,y,u,v,d.link)
    delays=ell[:,None]-dop[:,None]*L*(d.t0-t0)
    resp=np.exp((-J/C)*(d.f[None,:]*delays - dop[:,None]*C*(d.t0-t0)))
    freq=(d.comp@resp.T).T
    # Per-antenna, per-slot path and path loss. The phase at the common reference is arbitrary.
    offset=(rx-1.5)*.5*L
    along=x[:,None]+(u-v)[:,None]*t
    r1=np.sqrt(along**2+y[:,None]**2+.01)
    r2=np.sqrt((along[:,:,None]-base)**2+(y[:,None,None]-offset)**2+.01)
    path=r1[:,:,None]+r2-base
    delta=path-ell[:,None,None]
    # Subtract f_D at the ego velocity, with separate centre and frequency terms.
    rate=delta+2*v*(t[None,:,None]-t0)
    carrier=np.exp((-J/L)*rate)/(r1[:,:,None]*r2)
    # Small in-band motion correction via first-order Taylor expansion in residual delay.
    a0=(b.T@carrier)
    a1=(b.T@(carrier*rate))
    a2=(b.T@(carrier*rate**2))
    w=(-J/C)*d.fb
    return ((a0[:,:,:,None]+a1[:,:,:,None]*w+.5*a2[:,:,:,None]*w*w)*freq[:,None,None,:]).reshape(len(x),-1)

class Fit:
    def __init__(self,d,ms,k=4,kind='amf',loading=.5,rank=None,ntrain=64,rx=None,idx=None):
        self.d=d
        tr,y,b,idx,rx=samples(d,int(2*ms),k,idx,rx)
        self.args=(b,idx,rx)
        tr=tr[:ntrain]
        self.W=model(tr,kind,loading,rank)
        self.obs=self.W(y-tr.mean(0))
        # Estimate per-coordinate thermal floor with the high order space/time modes.
        self.variance=np.median(np.abs(tr.reshape(len(tr),k,-1)[:,-1])**2)/np.log(2)
    def scan(self,g):
        a=self.W(steering(self.d,g,*self.args))
        a/=np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-15)
        return np.abs(self.obs@a.conj().T)**2
    def candidate(self,g,rows):
        a=self.W(track(self.d,g,*self.args))
        a/=np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-15)
        return np.abs(np.einsum('ij,ij->i',self.obs[rows],a.conj()))**2

def local(fits,weights,g0,du=0,dy=.125):
    # Same bounds for all records. The coarse score defines the alarm.
    # A local fit only refines the position and velocity to report.
    delta=grid(np.arange(-1.5,1.51,.25),np.arange(-1.5,1.51,dy),
               np.array([0.]) if not du else np.arange(-2,3)*du)
    ng=len(delta)
    candidates=g0[:,None,:]+delta
    candidates=np.clip(candidates,[44,-5,-2.5],[100,5,2.5])
    C,inv=np.unique(np.round(candidates.reshape(-1,3),6),axis=0,return_inverse=True)
    if len(C)>48000:
        # Keep the template bank bounded when peaks differ across many trials.
        from copy import copy
        out=[]
        for region in np.array_split(np.arange(len(g0)),2):
            batch=[copy(fit) for fit in fits]
            for fit in batch: fit.obs=fit.obs[region]
            out.append(local(batch,weights,g0[region],du,dy))
        return np.concatenate(out)
    inv=inv.reshape(len(g0),ng)
    pred=np.zeros_like(inv,dtype=float)
    # Use batched template generation for candidates repeated between trials.
    for fit,w in zip(fits,weights):
        if w==0: continue
        a=np.empty((len(C),fit.obs.shape[1]),dtype=np.complex64)
        for start in range(0,len(C),1024):
            ij=slice(start,start+1024)
            f=fit.W(track(fit.d,C[ij],*fit.args))
            a[ij]=f/np.maximum(1e-15,np.linalg.norm(f,axis=1,keepdims=True))
        for i in range(len(g0)):
            pred[i]+=w*np.abs(a[inv[i]]@fit.obs[i].conj())**2
    return candidates[np.arange(len(g0)),pred.argmax(1)]
