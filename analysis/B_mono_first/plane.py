"""Line parameters for unknown locations. Slopes in m/m; offsets defined at road x=48 m."""
from joint import *
def plane(d,ms=16,k=4,dy=.02,reg=1e-7,slopes=(-.016,-.008,0.,.008,.016),penalty=0):
    parts=[profile(d,ms,k,dy,reg,slope=s) for s in slopes]
    h=copy(parts[0])
    h.Y=np.concatenate([p.Y for p in parts])
    h.S=np.repeat(slopes,len(parts[0].Y))
    h.V=np.concatenate([p.V for p in parts])
    h.s=np.concatenate([p.s for p in parts])
    h.cost=np.concatenate([p.cost for p in parts],axis=1)
    if penalty: h.cost+=penalty*h.cost.min(1)[:,None]*(h.S[None,:]/.01)**2
    h.j=h.cost.argmin(1)
    return h

def pair(a,ms=16,dy=.02,view='D',slopes=(-.016,-.008,0.,.008,.016),regA=1e-6,regB=1e-7,it=3):
    h=plane(a.ch[view],ms,dy=dy,reg=regA,slopes=slopes)
    r=alternate(h,it=it)
    b=plane(a.ch['B'],ms,dy=dy,reg=regB,slopes=slopes)
    q=alternate(b,initial=r.j,it=it)
    return h,r,b,q
if __name__=='__main__':
    from policydev import logfeatures
    import sys
    for v in map(int,sys.argv[1:]):
        a=batch(v)
        tic=time.time()
        h,r,b,q=pair(a)
        print(v,'wall',round(time.time()-tic,2),flush=True)
        logs=[]
        for tag,bk,x in [('D16plane',h,r),('B16plane',b,q)]:
            row=logfeatures(a,x,tag)
            row['line']=bk.Y[x.j][a.start:]; row['slope']=bk.S[x.j][a.start:]
            logs.append(row)
        pd.concat(logs).to_csv(ROOT/f'plane_{v}.csv',index=False)
