"""Explore whether marginal moving returns need a few more slots at A."""
from fusion import *

def extended(f,cutoff=30.):
    r=policy(f,last='K',lower=3.,slow=1.5)
    more=r.fast & (f.Aq<cutoff)
    # The radio request decision has already been made using A8 alone.
    r.loc[more,:]=fixed(f,'L',16,0).loc[more,:]
    return r

def extend(a,f):
    return pd.concat([evaluate(a,extended(f,q),f'extend{q}') for q in [25,30,35,50]],ignore_index=True)

if __name__=='__main__':
    for v in map(int,sys.argv[1:]):
        while not (ROOT/f'fusion_{v}.csv.gz').exists(): time.sleep(3)
        a=batch(v,roads=(4,5),test=True)
        df=pd.read_csv(ROOT/f'fusion_features_{v}.csv.gz')
        rows=extend(a,df)
        show(summarize(rows))
        rows.to_csv(ROOT/f'extension_{v}.csv.gz',index=False,compression='gzip')
