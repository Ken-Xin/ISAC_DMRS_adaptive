"""Decisions depend only on features available before the corresponding request.
Letters in the feature table denote complete receiver settings, see README.
"""
import numpy as np
import pandas as pd

def policy(f,first='A',last='J',lower=2.5,slow=.5,quick=15.,moving=.60,
           buffer=False,always=False,late_update=False):
    score=f[first+'q'].to_numpy()
    vel=abs(f[first+'u'].to_numpy())
    fast=(score>=quick)&(vel>=moving)
    # Slow weak returns often correspond to a stationary object partly overlapping the line.
    investigate=(score>=lower)|((vel<=.4)&(score>=slow))
    if buffer:
        late='R' if first=='P' else 'L'
        z=f[late+'q'].to_numpy()
        uv=abs(f[late+'u'].to_numpy())
        investigate=(z>=lower)|((uv<=.4)&(z>=slow))
    if always: investigate=np.ones(len(f),bool)
    request=(~fast)&investigate
    # No point is declared when we actively reject. No test label or road identifier.
    decision=np.where(request,f[last+'q'],np.where(fast,score,-1.e6))
    view=np.where(request,last,np.where(fast,first,'-'))
    duration=np.where(fast,8,np.where(request|buffer,16,8))
    est=np.column_stack([np.where(request,f[last+k],f[first+k]) for k in ['x','y','u']])
    return pd.DataFrame(dict(request=request,fast=fast,branch=view,ms=duration,
        bms=request.astype(int)*(16 if buffer else 8),score=decision,x=est[:,0],y=est[:,1],u=est[:,2]))

def fixed(f,code,ms,bms):
    return pd.DataFrame(dict(request=bms>0,fast=False,branch=code,ms=ms,bms=bms,score=f[code+'q'],
          x=f[code+'x'],y=f[code+'y'],u=f[code+'u']))

def trigger(f,last='J',**kwargs):
    # Deliver B only for the selected rows. This is independent of B values in all other rows.
    return policy(f,last=last,**kwargs)
