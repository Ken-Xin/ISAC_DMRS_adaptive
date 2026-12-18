"""Compare smaller fixed acquisition windows, including a comparable 12 ms deadline."""
from confirm import *
def controls(a):
    out=[]
    for view,ms in [('B',8),('D',12),('B',12)]:
        tag='A12data' if view=='D' else 'B'+str(ms)+'clean'
        f={}
        stage(a,f,'raw',view,ms,correction=[('clean',3.)] if view=='B' else 0)
        r=fixed(pd.DataFrame(f),'clean' if view=='B' else 'raw',ms,ms if view=='B' else 0)
        out.append(evaluate(a,r,tag))
    s=pd.concat(out,ignore_index=True)
    show(summarize(s))
    return s
if __name__=='__main__':
    for roads,speeds in [((4,5),[60,100,40,80]),((6,),[60,100])]:
        for v in speeds:
            wait(v,roads,3)
            print('window',v,roads,flush=True)
            s=controls(batch(v,roads=roads,test=True))
            s.to_csv(ROOT/('matched_'+str(v)+'_'+''.join(map(str,roads))+'.csv.gz'),index=False,compression='gzip')
