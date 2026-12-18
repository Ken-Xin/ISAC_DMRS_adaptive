"""Development-only test on new positions and both walking directions."""
from targets import *
from refine import Fit,local
from evaluate import *
def datatest(speed):
    g=grid(ys=np.arange(-5,5.01,.5))
    d,truth=randomize(load('AB',speed),20)
    a,other=randomize(load('AA',speed),20)
    assert np.allclose(truth,other,equal_nan=True)
    out=[]
    for ms in [4,8,12,16,20]:
        A=Fit(a,ms); B=Fit(d,ms)
        sa=A.scan(g); sb=B.scan(g)
        for w in [0,1]:
            s=sb+w*sa
            p=g[s.argmax(1)]
            for du in ([0,.1] if ms==16 else [0]):
                z=local([A,B],[w,1],p,du)
                row,t=evaluate(s,g,speed,ms,str(w)+'_'+str(du),link='joint' if w else 'AB',location=z,scenario=truth)
                out.append(row)
                if ms==16:
                    t[['x','y','u']]=truth
                    t.to_csv(f'dev_moved_{speed}_{w}_{du}.csv',index=False)
                print(ms,w,du,row['walk_joint'],row['stop_joint'],row['walk_tight'],row['stop_tight'],flush=True)
    brief(out)
    pd.DataFrame(out).to_csv(f'dev_round5_{speed}.csv',index=False)
if __name__=='__main__': datatest(int(__import__('sys').argv[1]))
