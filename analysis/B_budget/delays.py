"""Keep 16 ms deadline while allowing 2 or 4 ms before B. No signaling channel emulated."""
from mix import *
for ms,off in [(6,10),(4,12)]:
    a,f=mix(60,(4,5),3,40,ms,off,test_prior=False)
    show(summarize(pd.concat([evaluate(a,policy(f,last=k,lower=3,slow=1.5),k) for k in ['H0','H1','H2','H4']])))
