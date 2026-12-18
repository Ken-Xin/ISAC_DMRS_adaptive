"""Per-view matched filtering with all candidates, then continuous local re-fitting."""
from inputs import *
from scipy.linalg import svd
G=grid(ys=np.arange(-5,5.01,.5))
# Use 4 quadrature points per subband for fast intrabin response; all REs still contribute.
def reduced(d):
    if d.link=='AB': return d
    q=copy(d)
    comp=d.comp.tocoo()
    col=comp.col
    fine=((d.f[col]+7.2e6)//(90e3)).astype(int)
    # Average over symbol times after compensating bulk Doppler. A residual
    # within a slot mainly becomes a common factor in the matched filter.
    ix,inv=np.unique(fine,return_inverse=True)
    q.f=np.bincount(inv,d.f[col])/np.bincount(inv)
    q.t0=np.full(len(ix),d.t0.mean())
    from scipy.sparse import csr_matrix
    vals=comp.data*np.exp(J*(2*d.v/C)*(FC+d.f[col])*(d.t0[col]-q.t0[0]))
    q.comp=csr_matrix((vals,(comp.row,inv)),shape=(16,len(ix)))
    return q

class Scan(Fit):
    def __init__(self,d,ms,k=4,reg=.5,rx=4,stride=1,mode='amf',rank=None):
        d=reduced(d)
        sel={1:[1],2:[1,2],4:[0,1,2,3]}[rx]
        idx=np.arange(0,ms*2,stride)
        tr,y,b,idx,rx=samples(d,2*ms,k=k,idx=idx,rx=np.array(sel))
        self.d=d
        self.args=(b,idx,rx)
        self.mu=tr.mean(0)
        if mode=='notch':
            self.W=lambda x:x
            self.obs=y.copy()
            self.obs[:,:2*len(sel)*16]=0
        else:
            self.W=model(tr,mode,reg,rank)
            self.obs=self.W(y-self.mu)
        self.energy=np.sum(abs(self.obs)**2,axis=1)
    def dictionary(self,theta):
        a=self.W(track(self.d,theta,*self.args))
        return a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-14)
    def scan(self,g=G):
        # Exact space/time dictionary even at the coarse stage.
        s=np.empty((len(self.obs),len(g)))
        for j in range(0,len(g),1024):
            sl=slice(j,j+1024)
            a=self.dictionary(g[sl])
            s[:,sl]=abs(self.obs@a.conj().T)**2
        return s

def refine(fits,x0,weights=None,loops=6):
    # Eliminate one free complex gain per receiver. Estimate x, y and u
    # with damped Gauss-Newton updates and a monotone line search.
    if weights is None: weights=[1.]*len(fits)
    x=x0.copy()
    n=len(x)
    lo=np.maximum([44.,-5.,-2.5],x0-[2.,2.,.5])
    hi=np.minimum([100.,5.,2.5],x0+[2.,2.,.5])
    delta=np.array([.01,.008,.004])
    def calc(theta,deriv=False):
        score=np.zeros(n)
        H=np.zeros((n,3,3))
        rhs=np.zeros((n,3))
        for f,w in zip(fits,weights):
            if deriv:
                tt=(theta[None,:,:]+np.vstack([np.zeros(3),np.diag(delta)])[:,None,:]).reshape(-1,3)
                arr=f.dictionary(tt).reshape(4,n,-1)
                a=arr[0]
            else: a=f.dictionary(theta)
            gain=np.sum(a.conj()*f.obs,axis=1)
            score+=w*abs(gain)**2
            if not deriv: continue
            residual=f.obs-a*gain[:,None]
            grad=(arr[1:]-a[None,:,:])/delta[:,None,None]
            grad-=a[None,:,:]*np.sum(a[None,:,:].conj()*grad,axis=2,keepdims=True)
            Jt=grad.transpose(1,0,2)*gain[:,None,None]
            H+=w*(Jt.conj()@Jt.transpose(0,2,1)).real
            rhs+=w*np.sum(Jt.conj()*residual[:,None,:],axis=2).real
        if not deriv: return score
        return score,H,rhs
    for it in range(loops):
        s,H,rhs=calc(x,True)
        H+=np.eye(3)[None,:,:]*(1e-8+1e-5*np.trace(H,axis1=1,axis2=2))[:,None,None]
        step=np.linalg.solve(H,rhs[:,:,None])[:,:,0]
        step=np.clip(step,[-.8,-.65,-.22],[.8,.65,.22])
        best=x.copy(); val=s.copy()
        for rate in (1.,.35):
            candidate=np.clip(x+rate*step,lo,hi)
            score=calc(candidate)
            improve=score>val
            best[improve]=candidate[improve]; val[improve]=score[improve]
            if np.all(val>s): break
        x=best
    return x,calc(x)

def features(fits,weights=None,loops=5,coarse=None):
    if weights is None: weights=[1.]*len(fits)
    s=sum(w*f.scan() for f,w in zip(fits,weights)) if coarse is None else coarse
    x0=G[s.argmax(1)]
    z,p=refine(fits,x0,weights,loops)
    E=sum(w*f.energy for f,w in zip(fits,weights))
    return NS(x0=x0,z=z,p=p,E=E,raw=s.max(1),frac=p/E,s=s)
