"""Post-hoc fixed 12 ms reference, same 80 km/h shifted test records and training budgets."""
from validation import *
def run():
    r=loadmat(BASE/'shift_test.mat',squeeze_me=True)
    base=load('AB',80,False)
    alt=loadmat(BASE/'shift_background.mat',squeeze_me=True)['background'].transpose(3,2,1,0)*1e6
    test=r['data'].transpose(5,4,3,2,1,0).reshape(2,300,32,4,16)*1e6
    walk=r['truth'][:,[0,1,3]]; stop=walk.copy(); stop[:,2]=0
    truth=np.vstack([np.full_like(walk,np.nan),walk,stop])
    rows=[]; trials=[]
    for tag,i in [('nominal',0),('refresh',1),('pool_original',0),('pool_shifted',1)]:
        d=copy(base); cal=base.obs[:99,:32]
        if tag=='refresh':
            d.train=alt[:64]; cal=alt[96:]
        if tag.startswith('pool'):
            d.train=np.concatenate([base.train[:32,:32],alt[:32]])
            cal=np.concatenate([base.obs[:50,:32],alt[96:145]])
        d.obs=np.concatenate([cal,test[i]])
        f=Fit(d,12);s=f.scan(g)
        z=selected_fit([f],s,False)
        row,t=evaluate(s,g,80,12,'fixed12',False,'AB',truth,z)
        t['seed']=np.tile(r['seeds'][:100],3)
        assert not set(r['seeds']).intersection(d.seeds)
        row['experiment']=tag; t['experiment']=tag
        checks=[]
        for group in ['walk','stop']:
            b=t[t.scenario==group]
            assert len(b)==100
            count=int(((b.score>b.threshold)&(b.xyErr<=2)&(b.vErr<=.5)&((b.estY-b.truthY).abs()<.375)).sum())
            assert row[group+'_tight']==count
            checks.append(count)
        assert t[t.scenario=='none'].above.sum()==row['fa']
        print(tag,*checks,row['fa'],flush=True)
        rows.append(row); trials.append(t)
    pd.DataFrame(rows).to_csv(DIR/'fixed12_summary.csv',index=False)
    pd.concat(trials).to_csv(BASE/'fixed12_trials.csv.gz',index=False,compression='gzip')
if __name__=='__main__': run()
