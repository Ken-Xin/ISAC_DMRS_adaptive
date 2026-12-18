"""Supplementary post-hoc background robustness check, without a test-time offset label."""
from validation import *
def run():
    r=loadmat(BASE/'shift_test.mat',squeeze_me=True)
    rest=loadmat(BASE/'shift_background.mat',squeeze_me=True)
    a=load('AB',80,False)
    d=load('AB',80,True)
    bg=rest['background'].transpose(3,2,1,0)*1e6
    train=np.concatenate([a.train[:32,:32],bg[:32]])
    cal=np.concatenate([a.obs[:50,:32],bg[96:145]])
    dev=np.concatenate([d.obs[:16,:32],bg[64:80]])
    assert len(train)==64 and len(cal)==99 and len(dev)==32
    a.train=train
    d.train=train
    d.obs=dev
    walk=r['truth'][:,[0,1,3]]; stop=walk.copy(); stop[:,2]=0
    truth=np.vstack([np.full_like(walk,np.nan),walk,stop])
    wave=r['data'].transpose(5,4,3,2,1,0).reshape(600,32,4,16)*1e6
    # Both rail layouts in one call. Only the same learned detector sees the two cases.
    a.obs=np.concatenate([cal,wave])
    blocks={}
    for ms in [8,16]:
        fit=Fit(a,ms)
        s=fit.scan(g)
        blocks[ms]=(s,g[s.argmax(1)],Fit(d,ms).scan(g).max())
    s,z,dur=gate(blocks[8],blocks[16],80,8,16)
    alarm=s.max(1)>s[:99].max()
    for ms in [8,16]:
        use=(dur==ms)&alarm
        z[use]=fitted([Fit(a,ms)],s,use)[use]
    rows=[]; trials=[]
    for i,name in enumerate(['pool_original','pool_shifted']):
        ix=np.r_[0:99,99+i*300:399+i*300]
        row,t=evaluate(s[ix],g,80,16,'adaptive8',False,'AB',truth,z[ix],dur[ix])
        row['experiment']=name
        t['experiment']=name
        t['seed']=np.tile(r['seeds'][:100],3)
        print(name,row['walk_tight'],row['stop_tight'],row['fa'],row['walk_ms'],row['stop_ms'],flush=True)
        rows.append(row); trials.append(t)
    assert rows[0]['threshold']==rows[1]['threshold']
    pd.DataFrame(rows).to_csv(BASE/'pool_summary.csv',index=False)
    pd.concat(trials).to_csv(BASE/'pool_trials.csv.gz',index=False,compression='gzip')
if __name__=='__main__': run()
