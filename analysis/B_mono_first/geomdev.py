from physical import *
def check(a,r,h,name):
    yhat=h.Y[h.j][a.start:]
    y0=np.tile(np.array([read(a.speed,i)['layout'][1] for i in a.road]),3)
    pos=r.z[a.start:]
    delta=pos-a.truth[:,[0,1,3]]
    ok=(np.hypot(delta[:,0],delta[:,1])<2)&(abs(delta[:,1])<.375)&(abs(delta[:,2])<=.5)
    def counts(x): return x.reshape(3,-1).sum(1).tolist()
    def med(x): return np.median(x.reshape(3,-1),axis=1).round(3).tolist()
    print(name,'railerr',med(abs(yhat-y0)),'geom',counts(ok),'s/p',end=' ')
    for value in [r.p,r.frac]:
        rel=10*np.log10(value[a.start:]/np.max(value[:a.dev]))
        print(counts(ok&(rel>0)),med(rel),end=' ')
    print('stop lat err',np.round(np.median(abs(delta[-a.n:,1])),3),flush=True)
if __name__=='__main__':
    a=batch(60)
    for view in ['B','D']:
        for reg in [1e-6,1e-7,1e-8,1e-5]:
            t=time.time()
            h=profile(a.ch[view],reg=reg)
            f,s=full_scan(h)
            r=features([f],coarse=s)
            check(a,r,h,(view,reg,round(time.time()-t,1)))
