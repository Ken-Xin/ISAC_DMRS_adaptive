"""Exploratory geometry prior. Estimate the offset of a parallel line of scatterers.
This branch assumes a continuous rail. The learned-background detector does not use it."""
from validation import *
from targets import point
from scipy.linalg import eigh

def make_basis(d,ms=16):
    # Distances are to the road origin at t=0, not the pedestrian location.
    ys=np.arange(2.0,4.51,.10)
    xs=np.arange(30.15,68,.3)
    b=basis(ms*2,4)
    mats=[]
    for y in ys:
        hypoth=np.column_stack([xs,xs*0+y,xs*0])
        path=point(d,hypoth,np.ones(len(xs)),ms,.60)
        data=(b.T@path.reshape(len(xs),ms*2,-1)).reshape(len(xs),-1)
        # Hit directions and power in the column space only.
        s,Q=eigh(data@data.conj().T,subset_by_index=[len(xs)-24,len(xs)-1])
        s=np.sqrt(np.maximum(1e-18,s[::-1]))
        vh=(Q[:,::-1].conj().T@data)/s[:,None]
        mats.append((s,vh))
    return ys,mats
class GeometryFit(Fit):
    def __init__(self,d,args,s,vh,obs,reg):
        self.d=d
        self.args=args
        delta=s[0]**2*reg
        suppression=1.-np.sqrt(delta/(s**2+delta))
        self.W=lambda x: x-((x@vh.conj().T)*suppression)@vh
        self.obs=self.W(obs)

def scoreline(d,modelbank,reg,ms=16):
    tr,y,b,idx,rx=samples(d,ms*2,4)
    # For each reception choose the line with least unexplained power.
    ys,banks=modelbank
    fits=[GeometryFit(d,(b,idx,rx),s,vh,y,reg) for s,vh in banks]
    energy=np.array([np.sum(np.abs(f.obs)**2,axis=1) for f in fits])
    which=energy.argmin(0)
    s=np.zeros((len(y),len(g)))
    parts=[]
    for j in np.unique(which):
        f=fits[j]; rows=np.where(which==j)[0]
        f.obs=f.obs[rows]
        parts.append((rows,f))
        s[rows]=f.scan(g)
    ncal=32 if d.dev else 99
    take=s.max(1)>s[:ncal].max()
    z=g[s.argmax(1)].copy()
    for rows,f in parts:
        if take[rows].any():
            z[rows]=fitted([f],s[rows],take[rows],du=0.)
    return s,z,ys[which]
def develop(speed):
    d=load('AB',speed)
    bank=make_basis(d)
    out=[]
    for reg in [1e-4,1e-5,1e-6,1e-7]:
        s,z,y=scoreline(d,bank,reg)
        row,_=evaluate(s,g,speed,16,str(reg),True,'AB',location=z)
        print(speed,reg,np.unique(y.round(3),return_counts=True),row['walk_tight'],row['stop_tight'],flush=True)
        out.append(row)
    brief(out)
    pd.DataFrame(out).to_csv(BASE/f'line_model_dev_{speed}.csv',index=False)
if __name__=='__main__':
    for speed in [40,100]: develop(speed)
