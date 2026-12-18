"""Additional fixed comparison; designed on 40 km/h using 100 km/h as source.
Evaluate 60, 80 without retuning. Calibration is local and fixed at 99 for every control."""
from bridge import *
import time

def run(speed):
    d=load('AB',speed,False)
    src=load('AB',100)
    out=[]; trials=[]
    def score(a,tag):
        f=Fit(a,16,ntrain=len(a.train))
        s=f.scan(g)
        z=selected_fit([f],s,False)
        row,t=evaluate(s,g,speed,16,tag,False,'AB',location=z)
        row['local_n']=int(tag[-2:]); row['pool']=len(a.train)
        out.append(row)
        t['seed']=np.tile(d.seeds[195:],3)
        trials.append(t)
        print(speed,tag,row['walk_tight'],row['stop_tight'],row['fa'],flush=True)
    for n in [8,16,64]:
        a=copy(d)
        a.train=d.train[:n]
        score(a,'local%02d'%n)
    # Identical scatter-seed budget. Local first n, other-speed last 64-n.
    for mode in ['unchanged','nearest','0.001']:
        r=transfer(src,d.v,mode)
        for n in [0,8,16]:
            b=copy(r); b.train=r.train[n:]
            assert not set(src.seeds[n:64]).intersection(d.seeds[:n])
            score(adapt(d,b,n,.25),mode+'_%02d'%n)
    pd.DataFrame(out).to_csv(BASE/f'velocity_{speed}.csv',index=False)
    pd.concat(trials).to_csv(BASE/f'velocity_{speed}_trials.csv.gz',index=False,compression='gzip')
if __name__=='__main__':
    for sp in [40,60,80]:
        deadline=time.time()+1800
        while not (BASE/f'AB_{sp}.mat').exists():
            if time.time()>deadline: raise TimeoutError(sp)
            time.sleep(4)
        run(sp)
