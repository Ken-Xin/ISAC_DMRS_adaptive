"""Frozen confirmation experiment. Run from analysis/B_unified (see protocol.md)."""
from decision import *
from targets import randomize
import argparse,time,hashlib

class Plain(Fit):
    """Controls, same local re-fit and same initial preprocessing as the proposed method."""
    def __init__(self,d,ms,remove=False):
        tr,y,b,idx,rx=samples(d,int(2*ms),4)
        self.d=d
        self.args=(b,idx,rx)
        if remove: y[:,:2*len(rx)*16]=0
        self.obs=y
        self.W=lambda a:a

def fitted(fits,s,take,du=.1):
    z=g[s.argmax(1)].copy()
    if np.any(take):
        subset=[copy(f) for f in fits]
        for f in subset: f.obs=f.obs[take]
        z[take]=local(subset,[1]*len(fits),z[take],du=du,dy=.1)
    return z

def process(speed,mode):
    tic=time.time()
    out=[]; trials=[]; blocks={}; fs={}; truth=None
    A=load('AA',speed,False); B=load('AB',speed,False)
    assert np.array_equal(A.seeds,B.seeds)
    if mode=='offgrid':
        B,truth=randomize(B,16)
    def record(ms,method,link,s,z,dur=None):
        row,t=evaluate(s,g,speed,ms,method,False,link,truth,z,dur)
        t['seed']=np.tile(B.seeds[195:],3)
        out.append(row)
        trials.append(t)
        print('%ds'%(time.time()-tic),speed,mode,ms,method,*[row[key] for key in
             ('walk_tight','stop_tight','fa','walk_ms','stop_ms')],flush=True)
    def run(ms,method,link,fits,s=None,force=None):
        if s is None: s=sum(f.scan(g) for f in fits)
        peak=s.max(1)
        take=peak>peak[:99].max()
        if force is not None: take|=force
        z=fitted(fits,s,take)
        record(ms,method,link,s,z)
        return s,z,take
    if mode in ['main','offgrid']:
        for ms in ([8,16,4,12,20] if mode=='main' else [8,16,4]):
            f=Fit(B,ms)
            s=f.scan(g)
            scale=learn_scale(speed,ms)
            # Precompute refinement for any record eligible for an early stop.
            s,z,take=run(ms,'AB','AB',[f],s,s.max(1)>=10*scale)
            if ms in (4,8,16):
                blocks[ms]=(s,z,scale)
                fs[ms]=(f,take)
        for ms in [8,4]:
            s,z,dur=gate(blocks[ms],blocks[16],speed,ms,16)
            # Recalibrate the *whole* procedure. The final threshold only
            # uses 99 calibration negatives, never held-out positives or negatives.
            yes=s.max(1)>s[:99].max()
            for n in [ms,16]:
                f,take=fs[n]
                extra=(dur==n)&yes&~take
                if np.any(extra): z[extra]=fitted([f],s,extra)[extra]
            record(16,'adaptive'+str(ms),'AB',s,z,dur)
        if mode=='main':
            sa,za,_=run(16,'AA','AA',[Fit(A,16)])
            sb,zb,_=blocks[16]
            record(16,'AB_coarse','AB',sb,g[sb.argmax(1)])
            run(16,'AA_plus_AB','joint',[Fit(A,16),fs[16][0]],sa+sb)
            for d in [A,B]:
                for remove in [False,True]:
                    run(16,d.link+('_notch' if remove else '_raw'),d.link,[Plain(d,16,remove)])
    if mode=='sensitivity':
        for name,opt in [('n16',dict(ntrain=16)),('n32',dict(ntrain=32)),
            ('rx1',dict(rx=np.array([1]))),('rx2',dict(rx=np.array([1,2]))),
            ('8slots',dict(idx=np.arange(0,32,4))),('16slots',dict(idx=np.arange(0,32,2)))]:
            run(16,name,'AB',[Fit(B,16,**opt)])
        bad=copy(B); bad.train=B.train.copy()
        bad.train[:4]=load('AB',speed).obs[64:68]
        run(16,'four_static_in_train','AB',[Fit(bad,16)])
        mismatch=copy(B)
        mismatch.train=load('AB',100 if speed<80 else 40).train
        run(16,'other_speed_train','AB',[Fit(mismatch,16)])
    dest=BASE/f'{mode}_{speed}'
    pd.DataFrame(out).to_csv(str(dest)+'.csv',index=False)
    pd.concat(trials).to_csv(str(dest)+'_trials.csv.gz',index=False,compression='gzip')
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--speeds',nargs='+',type=int,default=[40,100,60,80])
    p.add_argument('--modes',nargs='+',default=['main','sensitivity','offgrid'])
    p.add_argument('--wait',action='store_true')
    args=p.parse_args()
    for speed in args.speeds:
        if args.wait:
            deadline=time.time()+1800
            while not all((BASE/f'{link}_{speed}.mat').exists() for link in ['AA','AB']):
                if time.time()>deadline: raise TimeoutError(speed)
                time.sleep(4)
        for mode in args.modes: process(speed,mode)
