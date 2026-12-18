"""Independent, time-domain variation of five positions, plus shifted-rail stress."""
from validation import *
def experiment(include_refresh):
    r=loadmat(BASE/'shift_test.mat',squeeze_me=True)
    assert np.max(r['err'])<1e-8 and r['speed']==80 and r['shift']==.10
    d=load('AB',80,False)
    assert not set(d.seeds).intersection(r['seeds'])
    # layout: rail variant / state / trial / time / rx / frequency
    test=r['data'].transpose(5,4,3,2,1,0)*1e6
    assert test.shape==(2,3,100,32,4,16)
    walk=r['truth'][:,[0,1,3]]; stop=walk.copy(); stop[:,2]=0
    truth=np.vstack([np.full_like(walk,np.nan),walk,stop])
    records=[]; details=[]
    protocols=['nominal','moved']
    if include_refresh:
        rest=loadmat(BASE/'shift_background.mat',squeeze_me=True)
        assert np.array_equal(rest['seeds'],r['seeds'])
        neg=rest['background'].transpose(3,2,1,0)*1e6
        protocols+=['recalibrate','refresh']
    for scene in protocols:
        a=copy(d)
        obs=test[int(scene!='nominal')].reshape(300,32,4,16)
        cal=d.obs[:99,:32]
        dev=load('AB',80)
        if scene in ['recalibrate','refresh']: cal=neg[96:]
        if scene=='refresh':
            a.train=neg[:64]
            dev.train=a.train
            dev.obs=neg[64:96]
        a.obs=np.concatenate([cal,obs])
        def record(tag,s,z,dur):
            row,t=evaluate(s,g,80,16,tag,False,'AB',truth,z,dur)
            row['experiment']=scene
            t['experiment']=scene
            t['seed']=np.tile(r['seeds'][:100],3)
            t['configuration']=np.tile(np.repeat(np.arange(1,6),20),3)
            print(scene,tag,row['walk_tight'],row['stop_tight'],row['fa'],row['walk_ms'],row['stop_ms'],flush=True)
            details.append(t)
            records.append(row)
        blocks={}; fits={}
        for length in (8,16):
            f=Fit(a,length)
            s=f.scan(g)
            scale=Fit(dev,length).scan(g)[:32].max()
            blocks[length]=(s,g[s.argmax(1)],scale)
            fits[length]=f
        selected,_,dur=gate(blocks[8],blocks[16],80,8,16)
        yes=selected.max(1)>selected[:99].max()
        dest=g[selected.argmax(1)].copy()
        for length in (8,16):
            s=blocks[length][0]
            need=(dur==length)&yes
            if length==16: need|=s.max(1)>s[:99].max()
            z=fitted([fits[length]],s,need)
            if length==16: record('AB',s,z,None)
            dest[dur==length]=z[dur==length]
        record('adaptive8',selected,dest,dur)
    pd.DataFrame(records).to_csv(BASE/'shift_summary.csv',index=False)
    pd.concat(details).to_csv(BASE/'shift_trials.csv.gz',index=False,compression='gzip')
if __name__=='__main__':
    experiment((BASE/'shift_background.mat').is_file())
