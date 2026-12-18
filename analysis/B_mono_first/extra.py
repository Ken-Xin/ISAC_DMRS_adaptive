"""Apply the same rules to the additional road or the alternate waveform."""
from options import controls
from extension import *

def extra(v,roads,d):
    wait(v,roads,d)
    t=validation(v,roads,d)
    a=batch(v,roads=roads,test=True,dmrs=d)
    f,r=experiment(a,pd.read_csv(path(a)))
    out=[t,r,extend(a,f)]
    if d==3: out.append(controls(a,f))
    df=pd.concat(out,ignore_index=True)
    prefix=f'extra_{v}_d{d}_'+''.join(map(str,roads))
    f.to_csv(ROOT/(prefix+'_features.csv.gz'),index=False,compression='gzip')
    df.to_csv(ROOT/(prefix+'.csv.gz'),index=False,compression='gzip')
    show(summarize(df)[lambda t:t.name.str.startswith('extend')])
if __name__=='__main__':
    if sys.argv[1]=='road':
        for v in (60,100): extra(v,(6,),3)
    elif sys.argv[1]=='waveform': extra(60,(4,5),2)
    else: raise ValueError(sys.argv[1])
