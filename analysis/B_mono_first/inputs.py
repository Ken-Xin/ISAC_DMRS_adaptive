"""Independent splits for ISAC-R-13. Detection modules receive only channels and known metadata."""
import os, sys
from pathlib import Path
from types import SimpleNamespace as NS
from copy import copy
from functools import lru_cache
import numpy as np
import pandas as pd
from scipy.io import loadmat
DIR=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('MONO_INPUT',DIR.parents[1]/'results/ISAC-R-13/B-mono-first-20261217-2023'))
sys.path.insert(0,str(DIR.parent/'B_unified'))
from detector import C,FC,L,J,basis,samples,geometry,grid,model
from refine import Fit,track

def name(v,r,d=3):
    return ROOT/f'v{v}_r{r}_d{d}.mat'
@lru_cache(maxsize=12)
def read(v,r,d=3):
    x=loadmat(name(v,r,d),squeeze_me=True)
    assert x['speed']==v and x['road']==r and x['dmrs']==d and x['err'].max()<1e-8
    assert x['nPos']==(12 if r<=3 else 50)
    assert np.isclose(x['noiseW'],1.380649e-23*290*14.4e6*10**.7,rtol=1e-8,atol=0)
    # (trial, slot, element, subband) for each of A pilot, A known payload, B pilot
    x['X']=x['X'].transpose(4,3,2,1,0)*1e6
    x['Y']=x['Y'].transpose(5,4,3,2,1,0)*1e6
    return x

def batch(v,learn=(1,2,3),roads=(1,2,3),test=False,dmrs=3):
    # Training: 24 background drives / road. Development: 12 triplets.
    # Confirmation: 33 negatives per training road, evaluation on fresh roads only.
    assert set(learn)<=set((1,2,3)) and (not test or set(roads).isdisjoint(learn))
    src=[read(v,r,dmrs) for r in learn]
    obs=[read(v,r,dmrs) for r in roads]
    if test: assert all(r>=4 for r in roads)
    else: assert all(r<=3 for r in roads)
    def background(slc):
        return np.concatenate([r['X'][:,slc] for r in src],axis=1)
    train=background(slice(12,36))
    dev0=background(slice(0,12))
    cal=background(slice(36,69)) if test else train[:,:0]
    def samples_for(q):
        return np.concatenate([r['X'][:,:r['nPos']] if q==0 else r['Y'][:,q-1] for r in obs],axis=1)
    data=np.concatenate([dev0,cal]+[samples_for(q) for q in (0,1,2)],axis=1)
    dev=len(dev0[0]); nc=len(cal[0]); start=dev+nc
    rs=np.concatenate([np.full(r['nPos'],r['road']) for r in obs])
    seed=np.concatenate([r['seeds'][:r['nPos']] for r in obs])
    truth=np.concatenate([r['truth'] for r in obs])
    static=truth.copy(); static[:,3]=0.
    truth=np.concatenate([np.full_like(truth,np.nan),truth,static])
    if test:
        seeds=np.concatenate([r['seeds'] for r in src]+[seed])
        assert len(set(seeds))==len(seeds)
    out={}
    r=src[0]
    for j,k in enumerate(('P','D','B')):
        n=r['nP']+(r['nD'] if k=='D' else 0)
        code=['PA','DA','PB'][j]
        out[k]=NS(train=train[j],obs=data[j],link='AB' if j==2 else 'AA',
           v=v/3.6,fb=r['FD' if j==1 else 'FA'],comp=r[code],
           f=r['freq'][:n],t0=r['time'][:n],counts=r['ND' if j==1 else 'NA'])
    return NS(ch=out,dev=dev,nc=nc,start=start,n=len(seed),speed=v,truth=truth,seed=seed,
              road=rs,learn=learn,test=test,dmrs=dmrs)
