"""Exploratory two-background selector. The receiver does not see the current layout.
Select a learned covariance using short-window residual after fitting one candidate.
Same 64/32/99 total budget as pooled case. Calibration uses the entire decision rule.
"""
from validation import *
def run():
    r=loadmat(BASE/'shift_test.mat',squeeze_me=True)
    rest=loadmat(BASE/'shift_background.mat',squeeze_me=True)
    a=load('AB',80,False)
    d=load('AB',80)
    bg=rest['background'].transpose(3,2,1,0)*1e6
    train=[a.train[:32,:32],bg[:32]]
    cal=np.concatenate([a.obs[:50,:32],bg[96:145]])
    dev=[d.obs[:16,:32],bg[64:80]]
    walk=r['truth'][:,[0,1,3]]; stop=walk.copy(); stop[:,2]=0
    truth=np.vstack([np.full_like(walk,np.nan),walk,stop])
    wave=r['data'].transpose(5,4,3,2,1,0).reshape(600,32,4,16)*1e6
    a.obs=np.concatenate([cal,wave])
    scores={}; fits={}; cost=[]
    for j in [0,1]:
        cur=copy(a)
        cur.train=train[j]
        ref=copy(cur)
        ref.obs=dev[j]
        for ms in [8,16]:
            f=Fit(cur,ms)
            f0=Fit(ref,ms)
            score=f.scan(g)
            devscore=f0.scan(g)
            if ms==8:
                remain=np.sum(abs(f.obs)**2,axis=1)-score.max(1)
                standard=np.median(np.sum(abs(f0.obs)**2,axis=1)-devscore.max(1))
                cost.append(remain/standard)
            scores[j,ms]=score/devscore.max()
            fits[j,ms]=f
    which=np.argmin(cost,axis=0)
    def block(ms):
        s=np.where(which[:,None]==0,scores[0,ms],scores[1,ms])
        return s,g[s.argmax(1)],1.
    s,z,dur=gate(block(8),block(16),80,8,16)
    alarm=s.max(1)>s[:99].max()
    for j in [0,1]:
        for ms in [8,16]:
            use=(dur==ms)&alarm&(which==j)
            z[use]=fitted([fits[j,ms]],s,use)[use]
    rows=[]; trials=[]
    for i,name in enumerate(['route_original','route_shifted']):
        ix=np.r_[0:99,99+i*300:399+i*300]
        row,t=evaluate(s[ix],g,80,16,'adaptive8',False,'AB',truth,z[ix],dur[ix])
        row['experiment']=name
        t['experiment']=name
        t['seed']=np.tile(r['seeds'][:100],3)
        t['bank']=which[ix][99:]
        row['matchedBank']=int((t.bank==i).sum())
        print(name,row['walk_tight'],row['stop_tight'],row['fa'],row['walk_ms'],row['stop_ms'],row['matchedBank'],flush=True)
        rows.append(row); trials.append(t)
    assert rows[0]['threshold']==rows[1]['threshold']
    pd.DataFrame(rows).to_csv(BASE/'route_summary.csv',index=False)
    pd.concat(trials).to_csv(BASE/'route_trials.csv.gz',index=False,compression='gzip')
if __name__=='__main__': run()
