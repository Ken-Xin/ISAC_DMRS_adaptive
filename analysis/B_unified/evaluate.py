"""Scoring only, separate from the detector. Positive and negative are paired."""
from detector import *
import pandas as pd
from scipy.stats import rankdata
def evaluate(s,g,speed,ms,method,dev=True,link='AA',scenario=None,location=None,duration=None):
    n=32 if dev else 100
    nc=0 if dev else 99
    assert s.shape==(nc+3*n,len(g))
    assert np.all(np.isfinite(s))
    ix=s.argmax(axis=1)
    peak=s[np.arange(len(ix)),ix]
    # Provisional 32-null maximum ONLY on development; fresh 99 draws in validation.
    threshold=peak[:(nc or n)].max()
    guess=g[ix[nc:]] if location is None else location[nc:]
    yes=peak[nc:]>threshold
    top=peak[nc:]
    labels=np.repeat(['none','walk','stop'],n)
    v=speed/3.6
    elapsed=np.full(len(guess),ms) if duration is None else duration[nc:]
    t=elapsed*.0005
    x,y,u=guess.T
    # Everything below this point is for audit, never to choose peaks.
    if scenario is None:
        truth=np.broadcast_to([56,2.375,0.],guess.shape).copy()
        truth[labels=='walk',2]=1.5
        truth[:n,:]=np.nan
    else:
        truth=scenario
    xx,yy,uu=truth.T
    err=np.hypot(x-xx+t*(u-uu),y-yy)
    velocity=np.abs(uu-u)
    joint=yes & (err<=2.) & (velocity<=.5)
    # Stronger diagnostic: distinguish the two lateral coordinates 0.75 m apart.
    precise=joint & (abs(y-yy)<.375)
    # Re-apply the legacy matching tolerances to the top peak in link space.
    # For a fused peak, both views must match the target, and the same
    # rail element must match both views for a rail collision.
    views=['AA','AB'] if link=='joint' else [link]
    near=np.ones(len(x),dtype=bool)
    railx=32+(np.arange(4096)+.5)*32/4096-v*t[:,None]
    railmatch=np.ones((len(x),4096),dtype=bool)
    for view in views:
        pred=geometry(x+(u-v)*t,y,u,v,view)
        target=geometry(xx+(uu-v)*t,yy,uu,v,view)
        rail=geometry(railx,3.125,0,v,view,z=.6)
        for a,b,c,r in zip(pred,target,rail,[10.41,.25,25]):
            near&=np.abs(a-b)<=r
            railmatch&=np.abs(a[:,None]-c)<=r
    overlap=railmatch.any(axis=1)
    legacy=yes & near & ~overlap
    trial=pd.DataFrame(dict(speed=speed,ms=ms,method=method,scenario=labels,rep=np.tile(np.arange(n)+1,3),
        actualMs=elapsed,score=top,threshold=threshold,above=yes,truthX=xx,truthY=yy,truthV=uu,estX=x,estY=y,estV=u,xyErr=err,vErr=velocity,
        joint=joint,precise=precise,near=near,rail=overlap,uniqueTop=legacy))
    vals=dict(speed=speed,ms=ms,method=method,n=n,fa=int(yes[:n].sum()),threshold=threshold)
    for j,key in enumerate(['walk','stop'],1):
        q=slice(j*n,(j+1)*n)
        scores=np.r_[top[:n],top[q]]
        vals.update({key+'_above':int(yes[q].sum()),key+'_joint':int(joint[q].sum()),
            key+'_tight':int(precise[q].sum()),key+'_unique':int(legacy[q].sum()),
            key+'_xy50':np.median(err[q]),key+'_xy90':np.percentile(err[q],90),
            key+'_margin':np.median(10*np.log10(top[q]/threshold)),
            key+'_auc':(rankdata(scores)[n:].sum()-n*(n+1)/2)/n**2})
    for j,key in enumerate(['empty','walk','stop']):
        q=slice(j*n,(j+1)*n)
        vals[key+'_ms']=np.mean(elapsed[q])
        if j:
            # Detect and classify as static vs moving from fitted signed velocity.
            state=(np.abs(u[q])>=.25)==(np.abs(uu[q])>=.25)
            vals[key+'_state']=int((precise[q] & state).sum())
            vals[key+'_lat90']=np.percentile(np.abs(y[q]-yy[q]),90)
            vals[key+'_v90']=np.percentile(velocity[q],90)
    return vals,trial

def brief(report):
    df=pd.DataFrame(report)
    print(df[['speed','ms','method','n','fa','walk_above','stop_above','walk_joint','stop_joint','walk_tight','stop_tight','stop_xy50','stop_margin']].round(2).to_string(index=False))

def normalized(s,n=32):
    return s / np.median(s[:n].max(axis=1))
