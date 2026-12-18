"""B sends 4 slow-time coefficients x 4 elements x 16 subbands to A.
A performs the joint point search. No look-ahead and no target labels."""
from mix import *
from gate import bare,initplans,decide,old
# DM-RS, RB, duration ms, start ms, bits per real or imaginary component
ACTIONS={'light':(2,40,4,8,0),'plain':(2,40,8,8,0),'plus':(3,40,8,8,0),
         'short':(3,40,4,8,0),'four':(4,40,8,8,0),'fourS':(4,40,4,8,0),
         'half':(3,20,8,8,0),'halfS':(3,20,4,8,0),'lag2':(3,40,6,10,0),
         'lag4':(3,40,4,12,0),'q8':(3,40,8,8,8),'q10':(3,40,8,8,10),
         'q12':(3,40,8,8,12),'l10':(2,40,4,8,10),'l12':(2,40,4,8,12)}
def compressed(d,ms,bits):
    _,y,b,idx,_=samples(d,2*ms,4)
    peak=np.maximum(abs(y.real),abs(y.imag)).max(axis=1)
    step=(peak/(2**(bits-1)-1)).astype('float32').astype(float)[:,None]
    q=step*(np.rint(y.real/step)+1j*np.rint(y.imag/step))
    dd=copy(d)
    dd.obs=(b@q.reshape(len(y),4,-1)).reshape(len(y),len(idx),4,16)
    assert np.allclose(samples(dd,2*ms,4)[1],q)
    return dd
def retrieve(a,f,A,sa,b,act):
    d,rb,ms,off,bits=ACTIONS[act]
    assert 8<=off and off+ms<=16 and np.array_equal(a.seed,b.seed)
    assert d==b.dmrs
    dd=segment(b.ch['B'],off)
    assert np.all(np.abs(dd.obs[:,:2*ms]).sum((1,2,3))>0)
    if bits: dd=compressed(dd,ms,bits)
    h=plane(dd,ms,dy=.02,reg=1e-7)
    j=nearest(h,(f.Aline+f.Aslope*off*.001*dd.v).to_numpy(),f.Aslope.to_numpy())
    r=alternate(h,initial=j,it=3)
    jac=jacobian(h,r.j)
    out={}
    for label,scale,w in [('s',4.,.25),('n',1.,1.)]:
        raw,U,fac=cleanfit(h,r,Jac=jac,scale=scale)
        sb=corrected_map(h,r.j,raw,U,fac,off*.001)
        B=global_fit(raw,off*.001)
        rel=np.median(B.energy[:a.dev])/np.median(A.energy[:a.dev])
        z=features([A,B],[rel*w,1],loops=6,coarse=sb+rel*w*sa)
        z.gain=z.p
        record(out,act+label,z,a.dev,0,a.speed)
    extra=pd.DataFrame(out)
    assert np.all(np.isfinite(extra.to_numpy()))
    return extra
def bundle(v,roads,actions):
    a,f=local(v,roads)
    g=bare(a,f)
    parts=[f,g]
    plans=initplans()
    A=None
    cached=None
    for act in actions:
        d,rb,ms,off,bits=ACTIONS[act]
        dest=Path(str(prefix(v,roads,2))+f'_rx_{act}.csv.gz')
        if not dest.exists():
            tic=time.time()
            if A is None:
                switch(2,40)
                A,sa=settings(a,f,'A','D',8,0,1.)
            if cached!=(d,rb):
                b=data(v,roads,d,rb)
                cached=(d,rb)
            extra=retrieve(a,f,A,sa,b,act)
            extra.to_csv(dest,index=False)
            print('received',v,roads,act,round(time.time()-tic,2),flush=True)
        else: extra=pd.read_csv(dest)
        parts.append(extra)
        for letter in 'sn': plans[act+letter]=(act+letter,off+ms,rb,d,off)
    return a,pd.concat(parts,axis=1),plans
if __name__=='__main__':
    for actions in [['light','plain','plus','short','four','fourS','lag2','lag4','q8','q10','q12','l10','l12'],['half','halfS']]:
        while not fname(60,5,*ACTIONS[actions[0]][:2]).exists(): time.sleep(2)
        a,f,p=bundle(60,(4,5),actions)
        df=pd.concat([evaluate(a,decide(f,np.where(old(f)=='K',act+tag,old(f)),p),act+tag) for act in actions for tag in 'sn'])
        show(summarize(df))
