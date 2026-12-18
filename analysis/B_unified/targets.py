"""Separate robustness check. Analytic off-grid point echo on actual simulated P- DM-RS records.
Ignores within-symbol ICI of the added point only. Check dev fit to time-domain path.
"""
from detector import *
from copy import copy

def point(d,traj,gain,ms=16,height=1.5):
    x,y,u=traj.T
    base=40. if d.link=='AB' else 0.
    z=np.broadcast_to(height,x.shape)-1.6
    dx=(np.arange(4)-1.5)*L/2
    ts=np.arange(2*ms)*.0005
    t=ts[:,None,None]+d.t0[None,None,:]
    derot=np.exp(-J*2*d.v*ts[:,None]*(FC+d.fb)/C)
    h=np.empty((len(x),len(ts),4,len(d.fb)),complex)
    for row in range(len(x)):
        a=x[row]+(u[row]-d.v)*t
        b=a-base
        c=y[row]-dx[:,None]
        r=np.sqrt(a*a+y[row]**2+z[row]**2)
        s=np.sqrt(b*b+c*c+z[row]**2)
        cosbeta=(a*b+y[row]*c+z[row]**2)/(r*s)
        sigma=10**((-1.37-1.5*(1-cosbeta))/20)*gain[row]
        amplitude=(1e6*L/(4*np.pi*np.sqrt(4*np.pi)))*sigma/(r*s)
        field=amplitude*np.exp(-J*(FC+d.f)*(r+s-base)/C)
        h[row]=(d.comp@field.reshape(-1,len(d.f)).T).T.reshape(len(ts),4,-1)*derot[:,None,:]
    return h

def check(d,ms=16):
    assert d.dev
    for i,u in enumerate((1.5,0.)):
        target=np.array([[56.,2.375,u]])
        flat=point(d,target,[1],ms).ravel()
        observed=(d.obs[32*(i+1):32*(i+2),:2*ms]-d.obs[:32,:2*ms]).reshape(32,-1)
        alpha=(observed@flat.conj())/np.vdot(flat,flat).real
        rem=np.linalg.norm(observed-alpha[:,None]*flat,axis=1)/np.linalg.norm(observed,axis=1)
        print(d.link,round(d.v*3.6),u,'relative RMS after complex scale',np.round(np.quantile(rem,[0,.5,1]),5),'gain rms',np.sqrt(np.mean(np.abs(alpha)**2)))
def randomize(d,ms=16):
    rng=np.random.default_rng(173813 if d.dev else 173814)
    n=32 if d.dev else 100
    nc=0 if d.dev else 99
    g=np.column_stack((rng.uniform(48,64,n),rng.uniform(1.5,2.75,n),rng.uniform(.5,2,n)*rng.choice([-1.,1.],n)))
    z=rng.uniform(1.3,1.7,n)
    stop=g.copy()
    stop[:,2]=0
    gain=10**((3.94*rng.standard_normal(n)-np.log(10)*3.94**2/20)/20)*np.exp(J*rng.random(n))
    truth=np.vstack([g*np.nan,g,stop])
    q=copy(d)
    background=d.obs[nc:nc+n,:2*ms]
    q.obs=np.concatenate([d.obs[:nc+n,:2*ms],*[background+point(d,setting,gain,ms,z) for setting in (g,stop)]])
    return q,truth

if __name__=='__main__':
    import sys
    for speed in map(int,sys.argv[1:]):
        for link in ['AA','AB']: check(load(link,speed))
