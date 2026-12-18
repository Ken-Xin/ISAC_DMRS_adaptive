from inputs import *
from routing import *
def evaluate(a,r,name,floor=6.0):
    nc=a.nc; dev=a.dev
    # One peak per drive, one threshold for the whole decision policy.
    assert len(r)==a.start+3*a.n
    threshold=max(floor,r.score.iloc[dev:dev+nc].max()) if a.test else max(floor,r.score.iloc[:dev].max())
    d=r.iloc[a.start:].copy().reset_index(drop=True)
    d['alarm']=d.score>threshold
    d['name']=name; d['speed']=a.speed;d['dmrs']=a.dmrs;d['threshold']=threshold
    d['kind']=np.repeat(['empty','walk','stop'],a.n)
    d['road']=np.tile(a.road,3);d['seed']=np.tile(a.seed,3)
    d[['X','Y','Z','U']]=a.truth
    # Same mid-window 2D and speed accuracy as the prior study.
    d['lateral']=abs(d.y-d.Y)
    d['xy']=np.hypot(d.x-d.X+(d.u-d.U)*d.ms*.0005,d.lateral)
    d['dv']=abs(d.u-d.U)
    d['joint']=d.alarm&(d.xy<=2)&(d.dv<=.5)
    d['success']=d.joint&(d.lateral<.375)
    d['state']=d.success&((abs(d.u)>=.25)==(abs(d.U)>=.25))
    return d

def summarize(d,byroad=False):
    out=[]
    keys=['dmrs','speed','name']+(['road'] if byroad else [])
    for _,t in d.groupby(keys,sort=False):
        z={k:t[k].iloc[0] for k in keys}
        z.update(threshold=t.threshold.iloc[0],n=len(t)//3,request_pct=100*t.request.mean(),ms=t.ms.mean(),bms=t.bms.mean())
        for state,p in t.groupby('kind'):
            if state=='empty': z['fa']=int(p.alarm.sum())
            else:
                for k in ['success','joint','alarm','state']: z[state+'_'+k]=int(p[k].sum())
            z[state+'_B']=int(p.request.sum())
            z[state+'_ms']=p.ms.mean()
        out.append(z)
    return pd.DataFrame(out)
def show(summary):
    cols=['speed','name','n','walk_success','stop_success','fa','walk_B','stop_B','empty_B','request_pct','ms','threshold']
    print(summary[cols].round(2).to_string(index=False),flush=True)
