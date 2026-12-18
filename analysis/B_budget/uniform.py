"""Speed comparison on previous DM-RS 3 grids. Same rule, varying only B duration."""
from experiment import *
def uniform(v,roads):
    a,f=local(v,roads,3)
    g=bare(a,f)
    A,sa=settings(a,f,'A','D',8,0,1.)
    blocks=[f,g]
    p=initplans(3)
    for key in ['short','plus']:
        dest=Path(str(prefix(v,roads,3))+f'_rx_{key}.csv.gz')
        if not dest.exists():
            retrieve(a,f,A,sa,a,key).to_csv(dest,index=False)
        blocks.append(pd.read_csv(dest))
        p[key+'s']=(key+'s',8+ACTIONS[key][2],40,3,8)
    f=pd.concat(blocks,axis=1)
    out=[]
    for k in ['K3','same','normal','short','long','score','range']:
        code=old(f) if k=='K3' else route(f,k)
        code=np.where(code=='lights','shorts',code)
        t=evaluate(a,decide(f,code,p),k)
        t['slots']=t.bms*2
        t['RBslots']=t.slots*40
        t['extraRE']=180*32
        out.append(t)
    u=pd.concat(out,ignore_index=True)
    print(v,roads,flush=True)
    review(u)
    return u
if __name__=='__main__':
    for roads,vs,key in [((4,5),[40,60,80,100],'speeds_d3'),((6,),[60,100],'road6_d3')]:
        df=pd.concat([uniform(v,roads) for v in vs],ignore_index=True)
        df.to_csv(HERE/(key+'_trials.csv.gz'),index=False)
        totals(df).to_csv(HERE/(key+'.csv'),index=False)
