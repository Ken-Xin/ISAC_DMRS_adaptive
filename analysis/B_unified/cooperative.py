"""Exploratory follow-up. AB in the short window. Add AA only for extended windows.
Reported legacy diagnostic stays in AB coordinates for comparability across routing.
"""
from validation import *
def run(speed,moved,partner=False):
    aa=load('AA',speed,False); ab=load('AB',speed,False)
    truth=None
    if partner:
        assert speed==80 and not moved
        r=loadmat(BASE/'shift_test.mat',squeeze_me=True)
        u=loadmat(BASE/'partner_test.mat',squeeze_me=True)
        assert np.array_equal(u['seeds'],r['seeds'][:100]) and np.array_equal(u['truth'],r['truth'])
        assert max(u['err'].ravel())<1e-8 and max(r['err'].ravel())<1e-8
        x=u['data'].transpose(4,3,2,1,0).reshape(300,32,4,16)
        y=r['data'][:,:,:,:,:,0].transpose(4,3,2,1,0).reshape(300,32,4,16)
        aa.obs=np.concatenate([aa.obs[:99,:32],x*1e6])
        ab.obs=np.concatenate([ab.obs[:99,:32],y*1e6])
        walk=r['truth'][:,[0,1,3]]; stop=walk.copy(); stop[:,2]=0
        truth=np.vstack([np.full_like(walk,np.nan),walk,stop])
    if moved:
        aa,ta=randomize(aa,16)
        ab,truth=randomize(ab,16)
        assert np.allclose(ta,truth,equal_nan=True)
    first=[Fit(ab,8)]
    second=[Fit(ab,16),Fit(aa,16)]
    s0=first[0].scan(g); s1=sum(f.scan(g) for f in second)
    scale0=learn_scale(speed,8)
    scale1=sum(Fit(load(link,speed),16).scan(g)[:32] for link in ['AA','AB']).max()
    def block(s,scale): return s,g[s.argmax(1)],scale
    s,z,ms=gate(block(s0,scale0),block(s1,scale1),speed,8,16)
    alarm=s.max(1)>s[:99].max()
    for time,fits in [(8,first),(16,second)]:
        use=(ms==time)&alarm
        z[use]=fitted(fits,s,use)[use]
    row,t=evaluate(s,g,speed,16,'coop8',False,'AB',truth,z,ms)
    t['seed']=np.tile(ab.seeds[195:],3)
    tag='coopvar' if moved else 'coop'
    if partner:
        t['seed']=np.tile(u['seeds'],3)
        tag='partner'
    row['walk_coop']=int((ms[199:299]==16).sum())
    row['stop_coop']=int((ms[299:]==16).sum())
    row['empty_coop']=int((ms[99:199]==16).sum())
    pd.DataFrame([row]).to_csv(BASE/f'{tag}_{speed}.csv',index=False)
    t.to_csv(BASE/f'{tag}_{speed}_trials.csv.gz',index=False,compression='gzip')
    print(speed,tag,row['walk_tight'],row['stop_tight'],row['fa'],row['walk_ms'],row['stop_ms'],row['empty_ms'],flush=True)
if __name__=='__main__':
    for moving in [False,True]:
        for speed in [40,60,80,100]:
            run(speed,moving)
