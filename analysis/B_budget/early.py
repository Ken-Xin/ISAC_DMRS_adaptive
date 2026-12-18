"""Additional exploratory arm: make the request at 6ms, leaving 2ms to signal B."""
from experiment import *
from control import controller
def early_features(a):
    dest=Path(str(prefix(a.speed,np.unique(a.road),2))+'_at6.csv.gz')
    if dest.exists(): return pd.read_csv(dest)
    switch(2,40)
    rec={}
    stage(a,rec,'A','D',6)
    f=pd.DataFrame(rec)
    d=a.ch['D']
    h=plane(d,6,dy=.02,reg=1e-6)
    j=nearest(h,rec['Aline'],rec['Aslope'])
    fit=route_fit(h,j)
    z=f[['Ax','Ay','Au']].to_numpy()
    t=fit.dictionary(z)
    D=np.array([.01,.008,.004])
    g=np.stack([(fit.dictionary(z+delta)-t)/step for delta,step in zip(np.diag(D),D)],axis=2)
    g-=t[:,:,None]*(g*t.conj()[:,:,None]).sum(1)[:,None,:]
    p=abs((fit.obs*t.conj()).sum(1))**2
    scale=(fit.energy-p)/(t.shape[1]-4)/(2*np.maximum(p,1e-12))
    H=(g.conj().transpose(0,2,1)@g).real
    cov=np.linalg.inv(H+np.eye(3)*1e-8)*scale[:,None,None]
    f[['sx','sy','su']]=np.sqrt(cov.diagonal(axis1=1,axis2=2))
    _,y,b,idx,rx=samples(d,12,4)
    z=features([Proj(d,(b,idx,rx),lambda x:x,y)],loops=6)
    floor=np.median((fit.energy-p)[:a.dev])
    ref=np.median((p/(fit.energy-p))[:a.dev])
    f['Ores']=10*np.log10((z.E-z.p)/floor)
    f['Oq']=10*np.log10(z.p/(z.E-z.p)/ref)
    f.to_csv(dest,index=False)
    return f
def early_codes(e,f,mode):
    ask=route(e)
    if mode=='early_full':
        ask=np.where(np.isin(ask,['lights','pluss']),'pluss',ask)
    if mode=='early_q12':
        ask=np.where(ask=='pluss','q12s',np.where(ask=='lights','l12s',ask))
    if mode=='early_safe':
        # A request can be added only from the first 6ms.
        uncertain=(e.Ores>6)&(e.Aq>=1)&(abs(e.Au)<.40)&(ask=='-')
        ask=np.where(uncertain,'pluss',ask)
    sent=~np.isin(ask,['-','O','A','L'])
    check=route(f)
    # At 8ms, an unrequested B observation is unavailable, so use a local extension.
    fallback=np.where(np.isin(check,['lights','pluss']),'L',check)
    return np.where(sent,ask,fallback)
def run_early(roads,key,quant=True):
    a,f,p=bundle(60,roads,['light','plus']+(['q12','l12'] if quant else []))
    e=early_features(a)
    out=[]
    for mode in ['early','early_full','early_safe']+(['early_q12'] if quant else []):
        code=early_codes(e,f,mode)
        r=decide(f,code,p)
        t=evaluate(a,r,mode)
        t['slots']=t.bms*2
        t['RBslots']=t.rb*t.slots
        t['extraRE']=t.slots*np.where(t.post==3,180,0)
        t[['E6q','E6x','E6y','E6u','E6sx','E6sy']]=e[['Aq','Ax','Ay','Au','sx','sy']].to_numpy()[a.start:]
        out.append(t)
    u=pd.concat(out,ignore_index=True)
    u.to_csv(HERE/f'{key}_early_trials.csv.gz',index=False)
    totals(u).to_csv(HERE/f'{key}_early.csv',index=False)
    review(u)
if __name__=='__main__':
    run_early((4,5),'development')
    while not (HERE/'test60_trials.csv.gz').exists(): time.sleep(3)
    run_early((7,8,9),'test60')
