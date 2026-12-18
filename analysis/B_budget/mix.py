"""Physical future-only AA(8ms) + AB(4/8ms) combinations; no label in the search."""
from study import *
def token(d,rb,ms,off=8):
    return f'P{d}_{rb}_{ms}_{off}_'
def mix(v,roads,d=3,rb=40,ms=8,off=8,base=2,test_prior=True):
    assert 8<=off and off+ms<=16
    tic=time.time()
    a,f=local(v,roads,base)
    stem=str(prefix(v,roads,base))+'_'+token(d,rb,ms,off)
    dest=Path(stem+'fit.csv.gz')
    if dest.exists(): return a,pd.concat([f,pd.read_csv(dest)],axis=1)
    print('begin',v,roads,d,rb,ms,off,flush=True)
    A,sa=settings(a,f,'A','D',8,0,1.)
    b=data(v,roads,d,rb)
    assert np.array_equal(a.seed,b.seed)
    rec={k:f[k].to_numpy() for k in ['Aline','Aslope']}
    if test_prior:
        rec.update({k.replace('A','N'):v for k,v in rec.copy().items()})
    if d==base and rb==40 and ms==8 and off==8:
        rec.update({k:f[k].to_numpy() for k in ['Hline','Hslope']})
    else:
        stage(b,rec,'H','B',ms,offset=off,prior='A')
    print('stage',round(time.time()-tic,1),flush=True)
    df=pd.DataFrame(rec)
    result={}
    for tag in (['H','N'] if test_prior else ['H']):
        B,sb=settings(b,df,tag,'B',ms,off*.001,1.)
        rel=np.median(B.energy[:a.dev])/np.median(A.energy[:a.dev])
        for w in ([0,1,2,4] if tag=='H' else [2]):
            z=features([A,B],[rel*w,1],loops=6,coarse=sb+rel*w*sa)
            z.gain=z.p
            record(result,tag+str(w),z,a.dev,0,v)
    extra=pd.DataFrame(result)
    assert np.isfinite(extra.values).all()
    extra.to_csv(dest,index=False)
    print('done',v,roads,d,rb,ms,off,round(time.time()-tic,2),flush=True)
    return a,pd.concat([f,extra],axis=1)
if __name__=='__main__':
    v=60
    for d,rb,ms,off in [(3,40,8,8),(2,40,8,8),(3,40,4,8),(2,40,4,8),(4,40,8,8),(4,40,4,8),(3,20,8,8),(3,20,4,8)]:
        while not fname(v,5,d,rb).exists(): time.sleep(3)
        a,f=mix(v,(4,5),d,rb,ms,off)
        show(summarize(pd.concat([evaluate(a,policy(f,last=k,lower=3,slow=1.5),k) for k in ['H0','H1','H2','H4','N2']])))
