"""Continuous line of stationary scatterers, model bank and profiled fitting.
Geometry is inferred on each record separately. No road label or true target enters the fit.
"""
from search import *
from scipy.linalg import eigh
from scipy.sparse import csr_matrix
import time

def curve(d,times):
    # Delay-dependent response per OFDM symbol. Carrier phase handled separately.
    step=.05
    knots=np.arange(-4,148,step)
    lookup=[]
    for t in times:
        ix=d.t0==t
        h=d.comp[:,ix]
        lookup.append((h@np.exp((-J/C)*np.outer(d.f[ix],knots))).T)
    return np.array(lookup),step

def line_response(d,xyz,b,idx,rx,table):
    # Integrate a subcarrier response for every pilot symbol / antenna / slot.
    # Use linear interpolation only for the slow baseband phase versus delay.
    x,y,z=xyz.T
    offset=(rx-1.5)*L/2
    x=x[:,None]-d.v*idx[None,:]*.0005
    b0=40. if d.link=='AB' else 0.
    refs,step=table
    iy=(y[:,None,None]-offset[None,None,:])**2
    h=(z[:,None]-1.6)**2
    resp=np.zeros((len(x),len(idx),len(rx),16),complex)
    for kt,tt in enumerate(np.unique(d.t0)):
        dx=x-d.v*tt
        r1=np.sqrt(dx**2+y[:,None]**2+h)
        r2=np.sqrt((dx[:,:,None]-b0)**2+iy+h[:,:,None])
        path=r1[:,:,None]+r2-b0
        point=(path+4)/step
        low=point.astype(int)
        w=point-low
        f=refs[kt,low]*(1-w[:,:,:,None])+refs[kt,low+1]*w[:,:,:,None]
        resp+=f*(np.exp(-J*path/L)/(r1[:,:,None]*r2))[:,:,:,None]
    resp*=np.exp((-J*2*d.v/C)*np.outer(idx*.0005,d.fb+FC))[None,:,None,:]
    return (b.T@resp.reshape(len(x),len(idx),-1)).reshape(len(x),-1)

def bank(d,ms=16,k=4,dy=.05,slope=0.,height=.60,rangeX=(30.,66.),cache=True):
    key=f'cov_{d.link}_{len(d.f)}_{round(d.v*3.6)}_{ms}_{k}_{dy}_{slope}_{height}_{rangeX[0]}_{rangeX[1]}.npz'
    file=ROOT/key
    if file.exists() and cache:
        data=np.load(file)
        return data['Y'],data['sig'],data['V']
    b=basis(2*ms,k)
    table=curve(d,np.unique(d.t0))
    xs=np.arange(rangeX[0]+.15,rangeX[1],.30)
    ys=np.round(np.arange(2.4,4.401,dy),5)
    sig=[]; vec=[]
    for y in ys:
        pts=np.stack([xs,y+slope*(xs-48),xs*0+height],axis=1)
        mat=line_response(d,pts,b,np.arange(2*ms),np.arange(4),table)
        ev,U=eigh(mat@mat.conj().T,subset_by_index=[len(xs)-24,len(xs)-1])
        s=np.sqrt(np.maximum(1e-19,ev[::-1]))
        V=(U[:,::-1].conj().T@mat)/s[:,None]
        sig.append(s); vec.append(V)
    sig=np.array(sig); vec=np.array(vec)
    np.savez(file,Y=ys,sig=sig,V=vec)
    return ys,sig,vec

class Proj(Scan):
    def __init__(self,d,args,W,y):
        self.args=args
        self.d=reduced(d)
        self.W=W
        self.obs=W(y)
        self.energy=np.sum(abs(self.obs)**2,axis=1)
def transform(v,e,reg):
    wt=1-np.sqrt(reg/(e**2/e[0]**2+reg))
    return lambda a: a-((a@v.conj().T)*wt)@v

def profile(d,ms=16,k=4,dy=.05,reg=1e-7,slope=0.,height=.6,rangeX=(30.,66.)):
    ys,s,V=bank(d,ms,k,dy,slope,height,rangeX)
    tr,y,b,idx,rx=samples(d,ms*2,k)
    args=b,idx,rx
    scores=[]
    for j in range(len(ys)):
        w=transform(V[j],s[j],reg)
        scores.append(np.sum(abs(w(y))**2,axis=1))
    costs=np.array(scores).T
    j=costs.argmin(1)
    return NS(Y=ys,s=s,V=V,cost=costs,j=j,y=y,d=d,args=args,reg=reg)

def route_fit(prof,j=None):
    if j is None: j=prof.j
    y=prof.y
    def W(a):
        out=np.empty_like(a)
        assert not len(a)%len(j)
        # refine evaluates vectorized finite differences per record
        n=len(a)//len(j)
        indices=np.tile(j,n)
        for key in np.unique(j):
            selected=indices==key
            out[selected]=transform(prof.V[key],prof.s[key],prof.reg)(a[selected])
        return out
    return Proj(prof.d,prof.args,W,y)

def full_scan(prof,j=None,g=G):
    # Reuse a common physical template, then project only the relevant subspaces.
    if j is None: j=prof.j
    f=route_fit(prof,j)
    s=np.zeros((len(j),len(g)))
    a=np.vstack([track(f.d,g[l:l+1024],*f.args) for l in range(0,len(g),1024)])
    aa=np.sum(abs(a)**2,axis=1)
    for key in np.unique(j):
        ids=j==key
        v=prof.V[key]; e=prof.s[key]
        frac=1-prof.reg/(e**2/e[0]**2+prof.reg)
        denom=aa-abs(a@v.conj().T)**2@frac
        data=transform(v,e,prof.reg)(f.obs[ids])
        s[ids]=abs(data@a.conj().T)**2/np.maximum(1e-15,denom)
    return f,s
