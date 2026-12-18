"""At development speeds, evaluate receiver settings and margins on *development only*."""
from joint import *
def logfeatures(a,v,method):
    n=a.n
    start=a.start
    xy=v.z[start:]
    delta=xy-a.truth[:,[0,1,3]]
    ok=(np.hypot(delta[:,0],delta[:,1])<=2)&(abs(delta[:,1])<.375)&(abs(delta[:,2])<=.5)
    g=v.gain
    ratio=v.gain/np.maximum(1e-12,v.E-v.p)
    c=np.array([g,ratio]).T
    c=10*np.log10(c[start:]/np.median(c[:a.dev],axis=0))
    def qq(x): return np.round(np.percentile(x.reshape(3,n),[0,10,50,90,100],axis=1).T,1).tolist()
    t=pd.DataFrame(dict(speed=a.speed,method=method,road=np.tile(a.road,3),kind=np.repeat(['empty','walk','stop'],n),seed=np.tile(a.seed,3),
        fittedX=xy[:,0],fittedY=xy[:,1],fittedV=xy[:,2],ok=ok,ratio=c[:,1],raw=c[:,0],xyerr=np.hypot(delta[:,0],delta[:,1]),laterr=abs(delta[:,1]),verr=abs(delta[:,2])))
    print(a.speed,method,'geom',ok.reshape(3,n).sum(1)[1:].tolist(),'raw',qq(c[:,0]),'ratio',qq(c[:,1]),'velocity',qq(abs(xy[:,2])),flush=True)
    return t
def search(a):
    out=[]
    for ms in [8,16,12,4]:
        for key in ['D','P','B']:
            h=profile(a.ch[key],ms=ms,dy=.02,reg=1e-6 if key!='B' else 1e-7)
            z=alternate(h,initial=AA if key=='B' else None)
            out.append(logfeatures(a,z,key+str(ms)))
            if key=='D': AA=z.j
    pd.concat(out).to_csv(ROOT/f'dev_{a.speed}.csv',index=False)
if __name__=='__main__':
    for arg in __import__('sys').argv[1:]: search(batch(int(arg)))
