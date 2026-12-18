"""Adaptive duration. All gating uses received data, fixed settings and development-only scales."""
from refine import *
from evaluate import *
from copy import copy
g=grid(ys=np.arange(-5,5.01,.5))
def learn_scale(speed,ms):
    d=load('AB',speed)
    score=Fit(d,ms).scan(g)
    return score[:32].max()

def inspect(speed):
    d=load('AB',speed)
    for ms in [4,8,12,16,20]:
        b=Fit(d,ms)
        s=b.scan(g)
        p=g[s.argmax(1)]
        rel=10*np.log10(s.max(1)/s[:32].max())
        print(speed,ms,'score dB background,walk,stop',np.round(np.percentile(rel.reshape(3,-1),[0,5,50,95,100],axis=1).T,1).tolist())
        for group in [slice(32,64),slice(64,96)]:
            print('velocity distribution',dict(zip(*[x.tolist() for x in np.unique(p[group,2],return_counts=True)])))
if __name__=='__main__': inspect(int(__import__('sys').argv[1]))

def selected_fit(fits,s,dev,du=.1,dy=.1):
    # Coarse alarm is frozen before location refinement. Refine all alarms
    # including false alarms; no labels or true coordinates are available.
    ncal=32 if dev else 99
    peak=s.max(1)
    take=peak>peak[:ncal].max()
    pred=g[s.argmax(1)].copy()
    if np.any(take):
        subset=[copy(f) for f in fits]
        for f in subset: f.obs=f.obs[take]
        pred[take]=local(subset,[1]*len(fits),pred[take],du=du,dy=dy)
    return pred

def gate(early,late,speed,short,long,margin=10,minv=1.):
    # early, late = (N x G scores, N x 3 locations, null development scale).
    # Only the first coarse score and its argmax determine the duration.
    s0,z0,a0=early
    s1,z1,a1=late
    use=(s0.max(1)>=a0*10**(margin/10)) & (np.abs(g[s0.argmax(1),2])>=minv)
    s=np.where(use[:,None],s0/a0,s1/a1)
    z=np.where(use[:,None],z0,z1)
    return s,z,np.where(use,short,long)
