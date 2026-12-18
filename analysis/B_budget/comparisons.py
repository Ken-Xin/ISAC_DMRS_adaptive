"""Audits, paired comparisons and cost accounting for data produced by experiment.py."""
from experiment import *
from scipy.stats import binomtest, beta
def read_runs(key):
    return pd.concat([pd.read_csv(f'{key}{pre}_trials.csv.gz') for pre in ('','_early')
                     if Path(f'{key}{pre}_trials.csv.gz').exists()],ignore_index=True)
def resources(u):
    rows=[]
    for name,d in u.groupby('name',sort=False):
        # Benchmark traffic: one TB in every scheduled slot regardless of sensing.
        # After a short request the transmitter returns to its initial configuration.
        loss=np.where(d.dmrs==3,32*512,d.slots*np.select(
          [d.rb==20,d.post==3,d.post==4],[12552-5504,512,1024],0))
        row=dict(name=name,avg_TBS_32slot=(32*12552-loss).mean(),avg_loss_bits=loss.mean(),
          loss_pct=100*loss.mean()/(32*12552),mean_reply_RBslots=d.RBslots.mean(),
          n_req=sum(d.request),N=len(d),A8=sum(d.branch=='A'),clear=sum(d.branch=='O'),
          A16=sum(d.branch=='L'),reject=sum(d.branch=='-'))
        for sel,r in d[d.request].groupby(['rb','post','slots']):
            k='rb%g_d%g_slots%g'%sel
            row[k]=len(r)
        if name in ['q12','early_q12','q10']:
            bits=10 if name=='q10' else 12
            row['B_bytes_per_decision']=(64*bits+4)*d.request.mean()
            row['cmd_bytes_per_decision']=8*d.request.mean()
        rows.append(row)
    return pd.DataFrame(rows)
def paired(u,primary='normal'):
    rows=[]
    pos=u[(u.name==primary)&(u.kind!='empty')].copy()
    for other in ['K3_d2','K3_d3','short','long','range','score','same','always3late','tiered','spectrum','late2','early','no_open','q12']:
        neg=u[(u.name==other)&(u.kind!='empty')].copy()
        if neg.empty: continue
        m=pos.merge(neg,on=['seed','kind','road','speed'],validate='one_to_one',suffixes=('','_other'))
        assert len(m)==len(pos)
        for key,t in m.groupby('kind'):
            diff=t.success.astype(int)-t.success_other.astype(int)
            t=t.assign(delta=diff)
            wins=sum(diff>0); losses=sum(diff<0); total=wins+losses
            rng=np.random.default_rng(1401)
            draws=np.zeros(10000)
            for _,g in t.groupby(['road','X','Y','U']):
                draws+=rng.choice(g.delta.to_numpy(),size=(len(draws),len(g)),replace=True).sum(1)
            lo,hi=np.quantile(draws*100/len(diff),[.025,.975])
            rows.append(dict(primary=primary,other=other,kind=key,n=len(t),wins=wins,losses=losses,
                delta_pp=100*diff.mean(),boot_low=lo,boot_high=hi,
                exact_p=binomtest(wins,total,.5).pvalue if total else 1.))
    return pd.DataFrame(rows)
def allocation(u):
    by={k:u[u.name==k].sort_values(['road','kind','seed']).reset_index(drop=True) for k in ['normal','short','long']}
    s,t,g=[by[k] for k in ['short','long','normal']]
    assert np.all(s.request==g.request) and np.all(t.request==g.request)
    assert np.all(t.seed==s.seed) and np.all(t.seed==g.seed)
    cap=max(z.threshold.max() for z in by.values())
    sel=g.request.to_numpy()
    m=(g.branch=='lights').sum()
    def correct(w):
        return np.where(w.kind=='empty',w.score>cap,(w.score>cap)&(w.lateral<.375)&(w.xy<=2)&(w.dv<=.5)).astype(int)
    light,full,used=[correct(z) for z in [s,t,g]]
    assert np.array_equal(used,np.where(g.branch=='lights',light,full))
    rows=[]
    def summarize_alloc(label,metric):
        d={'method':label,'requests':sum(sel),'light':m,'gate':cap}
        for kind in ['stop','walk','empty']: d[kind]=sum(metric[g.kind==kind])
        rows.append(d)
    summarize_alloc('normal',used)
    summarize_alloc('random_expected',full+(light-full)*(m/sum(sel)))
    # Oracle only for the quota size, never for which candidate merits resources.
    for k,sort in [('range_rank',g.Ax),('score_rank',-g.Aq),('sx_rank',g.sx),('sy_rank',g.sy)]:
        order=np.argsort(np.where(sel,sort,np.inf),kind='stable')[:m]
        mix=full.copy(); mix[order]=light[order]
        summarize_alloc(k,mix)
    return pd.DataFrame(rows)
def audit():
    out=[]
    for f in sorted(OUT.glob('rb*/v*.mat')):
        if 'tmp' in f.name: continue
        z=loadmat(f,squeeze_me=True,variable_names=['road','speed','first','seeds','linkCheck','nP','nD','tbs','err','noiseW','rb','dmrs'])
        e=z['linkCheck'].reshape(-1,3)
        e=e[np.all(np.isfinite(e),axis=1)]
        assert z['err'].max()<1e-8
        out.append(dict(file=str(f.relative_to(OUT)),road=z['road'],speed=z['speed'],RB=z['rb'],D=z['dmrs'],
            first_slot=z['first']-1,tbs=z['tbs'],pilotRE=z['nP'],dataRE=z['nD'],noiseW=z['noiseW'],
            err=z['err'].max(),blocks=len(e),tb_err=int(e[:,0].sum()),sci1_err=int(e[:,1].sum()),sci2_err=int(e[:,2].sum())))
    x=pd.DataFrame(out)
    x.to_csv(HERE/'recordings.csv',index=False)
    return x
def analyze(key):
    u=read_runs(key)
    main=u[u.name=='normal']
    m=totals(u)
    cost=resources(u)
    combined=m.merge(cost,on='name')
    combined.to_csv(f'{key}_summary.csv',index=False)
    totals(u,('speed','road','name')).to_csv(f'{key}_roads.csv',index=False)
    paired(u).to_csv(f'{key}_pairs.csv',index=False)
    portion=allocation(u)
    portion.to_csv(f'{key}_matched.csv',index=False)
    t=main[main.kind!='empty']
    pos=t.groupby(['kind','road','X','Y','U']).agg(n=('success','size'),success=('success','sum'),
        alarms=('alarm','sum'),requests=('request','sum'),avg_RBslots=('RBslots','mean'),mean_abs_y=('lateral','mean'))
    pos.to_csv(f'{key}_geometry.csv')
    print('quota',portion.round(2).to_string(index=False))
    print(combined[combined.name.isin(['normal','K3_d2','K3_d3','tiered','spectrum','early','short','long','q12','late2','early_q12','no_open'])][['name','walk','stop','FA','slow','brisk','req','ms','RBslots','loss_pct']].round(3).to_string(index=False))
    print('normal by request',main.groupby(['kind','branch']).success.agg(['size','sum']))
if __name__=='__main__':
    audit()
    for key in sys.argv[1:] or ['development']: analyze(key)
