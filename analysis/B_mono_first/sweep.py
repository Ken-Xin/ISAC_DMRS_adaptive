from extract import *
from metrics import *
def run(a,f):
    out={}
    for k in ['I','J','H','T','U','V']:
        for p,s in [(1.,0.),(2.5,.5),(3.,1.5),(4.,3.),(6.,6.)]:
            z=policy(f,last=k,lower=p,slow=s,buffer=k in 'TUV')
            out[f'{k}_{p}']=evaluate(a,z,k+'_'+str(p))
    return summarize(pd.concat(list(out.values())))
def study():
    from stress import augment
    a=augment()
    d,layout=a
    data=compute(d,extra=False,save=False)
    data.to_csv(ROOT/'probe_features.csv',index=False)
    y=run(d,data)
    y.to_csv(ROOT/'probe_summary.csv',index=False)
    show(y[y.name.str.endswith(('_2.5','_3.0','_4.0'))])
if __name__=='__main__': study()
