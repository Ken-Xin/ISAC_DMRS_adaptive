"""Candidate evidence available to the controller. All rows processed in parallel offline."""
from uncertainty import *
SLOPES=(-.016,-.008,0.,.008,.016)

def segment(d,offset):
    if not offset: return d
    dd=copy(d)
    dt=offset*.001
    # Undo the known common derotation up to the new slot origin. Coordinates
    # are now relative to A at this instant, not at the start of the capture.
    phase=np.exp(J*2*d.v*dt*(FC+d.fb)/C)
    dd.obs=d.obs[:,2*offset:]*phase
    dd.train=d.train[:,2*offset:]*phase
    return dd

def record(df,name,r,n,offset,speed,h=None):
    x=r.z.copy()
    x[:,0]+=(speed/3.6-x[:,2])*offset*.001
    p=np.maximum(1e-13,r.gain)
    q=p/np.maximum(1e-10,r.E-r.p)
    df[name+'x']=x[:,0];df[name+'y']=x[:,1];df[name+'u']=x[:,2]
    df[name+'q']=10*np.log10(q/np.median(q[:n]))
    df[name+'raw']=10*np.log10(p/np.median(p[:n]))
    df[name+'res']=10*np.log10((r.E-r.p)/np.median((r.E-r.p)[:n]))
    if h is not None:
        df[name+'line']=h.Y[r.j]-h.S[r.j]*speed/3.6*offset*.001
        df[name+'slope']=h.S[r.j]

def nearest(h,line,slope):
    return ((h.Y[None,:]-line[:,None])**2+100*(h.S[None,:]-slope[:,None])**2).argmin(1)

def stage(a,df,name,view,ms,offset=0,prior=None,correction=0,slopes=SLOPES,reg=None,it=3,dy=.02):
    d=segment(a.ch[view],offset)
    if reg is None: reg=1e-7 if view=='B' else 1e-6
    h=plane(d,ms,dy=dy,reg=reg,slopes=slopes)
    j=None
    if prior is not None:
        line=df[prior+'line']; slope=df[prior+'slope']
        j=nearest(h,line+slope*d.v*offset*.001,slope)
    r=alternate(h,initial=j,it=it)
    record(df,name,r,a.dev,offset,a.speed,h)
    if correction:
        jac=jacobian(h,r.j)
        for label,scale in correction:
            z=clean(h,r,jac,scale)
            record(df,label,z,a.dev,offset,a.speed,h)
    return r

def path(a):
    return ROOT/('features_'+('test' if a.test else 'dev')+f'_{a.speed}_d{a.dmrs}_'+''.join(map(str,a.road[::50] if a.test else a.road[::12]))+'.csv.gz')

def compute(a,extra=True,save=True):
    D={}
    def block(tag,*args,**kwargs):
        t0=time.time()
        stage(a,D,tag,*args,**kwargs)
        print(a.speed,tag,'seconds',round(time.time()-t0,1),flush=True)
    block('A','D',8)
    block('L','D',16)
    block('H','B',8,offset=8,prior='A',correction=[('I',1.),('J',3.)])
    block('T','B',16,prior='L',correction=[('U',1.),('V',3.)])
    if extra:
        block('P','P',8)
        block('R','P',16)
        block('B','B',16,correction=[('C',3.)])
    frame=pd.DataFrame(D)
    assert np.all(np.isfinite(frame.to_numpy()))
    if save: frame.to_csv(path(a),index=False,compression='gzip')
    return frame

if __name__=='__main__':
    for v in map(int,sys.argv[1:]):
        a=batch(v)
        df=compute(a)
