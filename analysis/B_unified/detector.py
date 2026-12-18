"""ISAC-R-13. Blind forward-sector scan with adaptive matched filtering."""
from pathlib import Path
import numpy as np
from scipy.io import loadmat
from scipy.linalg import svd
from types import SimpleNamespace
import os
DIR=Path(__file__).resolve().parent
BASE=Path(os.environ.get('B_INPUT',DIR.parents[1]/'results/ISAC-R-13/B-unified-20261217-1938'))
C=299792458.
FC=5.9e9
L=C/FC
J=2j*np.pi

def load(link,speed,dev=True):
    d=loadmat(BASE/(f'{link}_{speed}'+('.mat.dev' if dev else '')+'.mat'),squeeze_me=True)
    assert d['speed']==speed and link in ['AA','AB'] and max(d['errs'])<1e-8
    assert len(set(d['seeds']))==295 and np.bincount(d['phases'].astype(int)).tolist()==[0,64,32,99,100]
    x=d['devX' if dev else 'X'].transpose(3,2,1,0)
    y=d['devY' if dev else 'Y'].transpose(4,3,2,1,0)
    learn=x[:64]
    if dev: obs=np.concatenate([x[64:],*y])
    else:
        # Exact original train and dev draws. The new calibration and test seeds never enter training.
        obs=np.concatenate([x[96:195],x[195:],*y[:,32:]])
    counts=d['counts'].ravel()
    f=d['f'].ravel()
    idx=((f/30000+240)/30).astype(int)
    fb=np.bincount(idx,f)/counts
    return SimpleNamespace(train=learn*1e6,obs=obs*1e6,link=link,v=speed/3.6,fb=fb,
        comp=d['compress'],f=f,t0=d['t0'].ravel(),counts=counts,dev=dev,seeds=d['seeds'])

def grid(xs=np.arange(45,100,2.),ys=np.arange(-5,5.1,1.),us=np.arange(-2.5,2.51,.5)):
    return np.stack(np.meshgrid(xs,ys,us,indexing='ij'),axis=-1).reshape(-1,3)
def geometry(x,y,u,v,link,z=1.5):
    b=40. if link=='AB' else 0.
    r1=np.sqrt(x*x+y*y+(z-1.6)**2)
    r2=np.sqrt((x-b)**2+y*y+(z-1.6)**2)
    return r1+r2-b,y/r2,(v-u)*(x/r1+(x-b)/r2)/L

def basis(n,k):
    return np.linalg.qr(np.polynomial.legendre.legvander(np.linspace(-1,1,n),min(k,n)-1))[0]
def samples(d,n,k=6,idx=None,rx=None):
    if idx is None: idx=np.arange(n)
    if rx is None: rx=np.arange(4)
    b=basis(len(idx),k)
    def pack(a):
        a=a[:,idx][:,:,rx,:]
        h=(b.T@a.astype(complex).reshape(len(a),len(idx),-1)).reshape(len(a),-1)
        return h
    return pack(d.train),pack(d.obs),b,idx,rx

def steering(d,g,b,idx,rx,exact=False):
    # Grid coordinates at t=0. Receiver does not know the actual pedestrian state.
    x,y,u=g.T
    slot=idx*.0005
    t=slot+d.t0.mean()
    mid=t.mean()
    ell,ang,dop=geometry(x+(u-d.v)*mid,y,u,d.v,d.link)
    # Normalize the arbitrary common carrier phase at each location.
    a=np.exp(J*np.outer(ang,(rx-1.5)*.5))
    freq=np.exp(-J*np.outer(ell,d.fb)/C)*np.sqrt(d.counts)
    if d.link=='AB' or exact:
        # Frequency response of the actual per-symbol projection and binning.
        delays,inv=np.unique(ell,return_inverse=True)
        mat=np.exp(-J*np.outer(d.f,delays)/C)
        mat*=np.exp(J*2*d.v/L*d.t0)[:,None]
        freq=(d.comp@mat).T[inv]
    time=np.exp(J*np.outer(dop-2*d.v/L,t-mid))@b
    return (time[:,:,None,None]*a[:,None,:,None]*freq[:,None,None,:]).reshape(len(x),-1)

def model(train,kind='amf',loading=1.,rank=None):
    if kind=='raw':
        return lambda x:x
    y=train-train.mean(axis=0)
    _,s,vh=svd(y,full_matrices=False,check_finite=False)
    eig=s*s/(len(y)-1)
    noise=np.median(eig[len(eig)//2:-1])
    if kind=='cut':
        scale=(eig>loading*noise).astype(float)
    elif kind=='amf':
        scale=1.-np.sqrt(loading*noise/(eig+loading*noise))
    else:
        raise ValueError(kind)
    if rank is not None: scale[rank:]=0
    return lambda x: x-((x@vh.conj().T)*scale)@vh

def scan(d,ms,g,kind='amf',loading=1.,rank=None,k=6,idx=None,rx=None,ntrain=64):
    train,obs,b,idx,rx=samples(d,int(2*ms),k,idx,rx)
    train=train[:ntrain]
    a=steering(d,g,b,idx,rx)
    if kind=='notch':
        # Temporal constant + linear rejection after binning (control).
        for q in (obs,train):
            q[:,:2*len(rx)*16]=0
        kind='raw'
    if kind!='raw':
        obs=obs-train.mean(axis=0)
    whiten=model(train,kind,loading,rank)
    aa=whiten(a)
    return np.abs(whiten(obs)@aa.conj().T)**2/np.maximum(1e-18,np.sum(np.abs(aa)**2,axis=1))
