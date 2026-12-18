from search import *
import argparse
def quick(d,ms,k='D',**kwargs):
    f=Scan(d.ch[k],ms,**kwargs)
    z=features([f])
    ix=d.start
    n=d.n
    y=z.z[ix:]
    e=abs(y-d.truth[:,[0,1,3]])
    q=np.hypot(e[:,0],e[:,1])<=2.
    q&=e[:,2]<=.5
    good=q&(e[:,1]<.375)
    def stat(values):
        return np.round(np.percentile(values,[5,50,95]),2).tolist()
    desc=[]
    for values in [z.p,z.frac]:
        h=10*np.log10(values[ix:]/np.max(values[:d.dev]))
        desc.append((stat(h[:n]),stat(h[n:2*n]),stat(h[2*n:]),(good&(h>0)).reshape(3,n).sum(1)[1:].tolist()))
    print(ms,k,kwargs,'xyv/tight',q.reshape(3,n).sum(1)[1:],good.reshape(3,n).sum(1)[1:],'yerror',np.round(np.nanmedian(e[:,1].reshape(3,n)[1:],axis=1),3),*desc,flush=True)
    return z
if __name__=='__main__':
    import sys
    n=int(sys.argv[1]); d=batch(60,range(1,n+1),range(1,n+1))
    for ms in [16,8,12,4]:
        for view in ['D','P','B']: quick(d,ms,view)
