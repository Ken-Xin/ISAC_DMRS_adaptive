"""Additional exploratory study: transfer the *same* bank of target-free recordings
from 100 km/h to slower traffic. Re-sample in travelled distance, before learning W."""
from validation import fitted
from decision import *
import sys
def transform(d,v,kind):
    """Create slot conversion matrix by matching angles over the stationary Doppler sector."""
    ts=np.arange(40)*.0005
    if kind=='unchanged': return np.eye(len(ts))
    if kind=='nearest':
        j=np.rint(((ts+d.t0.mean())*v/d.v-d.t0.mean())/.0005)
        return np.eye(40)[np.clip(j,0,39).astype(int)]
    # Relative to straight forward motion after common phase derotation.
    # Projected velocity direction sum c ranges from approximately 0 to 2.
    # Negative c is also allowed at the low end, for close scatterers.
    r=np.linspace(-2.10,.08,240)
    def dictionary(speed):
        angular=r*speed/L
        pilot=np.exp(J*np.outer(np.unique(d.t0),angular)).mean(0)
        return np.exp(J*np.outer(ts,angular))*pilot
    origin=dictionary(d.v)
    dest=dictionary(v)
    lam=float(kind)
    return (dest@origin.conj().T)@np.linalg.inv(origin@origin.conj().T+lam*len(r)*np.eye(len(ts)))

def transfer(data,v,kind):
    assert data.v>=v
    a=copy(data)
    m=transform(data,v,kind)
    def convert(y): return np.einsum('it,ntjc->nijc',m,y,optimize=True)
    a.train=convert(data.train)
    a.obs=convert(data.obs)
    a.v=v
    return a

def trial(speed,dev=True):
    d=load('AB',speed,dev)
    src=load('AB',100,True)
    modes=['unchanged','nearest','1','0.1','0.01','0.001','0.0001','0.00001','0.000001'] if dev else ['unchanged','nearest','0.001']
    out=[]
    for method in modes:
        curr=copy(d)
        source=transfer(src,d.v,method)
        curr.train=source.train
        # Target-speed P- calibration only. Same R may also be used with transferred thresholds.
        f=Fit(curr,16)
        s=f.scan(g)
        z=selected_fit([f],s,dev)
        row,t=evaluate(s,g,speed,16,str(method),dev,'AB',location=z)
        row['source_ratio']=np.median(s[:32 if dev else 99].max(1))/np.median(Fit(source,16).scan(g)[:32].max(1))
        out.append(row)
    df=pd.DataFrame(out)
    print(df[['method','speed','fa','walk_joint','stop_joint','walk_tight','stop_tight','stop_margin','source_ratio']].round(2).to_string(index=False))
    df.to_csv(BASE/f"distance_{speed}_{'dev' if dev else 'test'}.csv",index=False)
if __name__=='__main__': trial(int(sys.argv[1]),'--test' not in sys.argv)
