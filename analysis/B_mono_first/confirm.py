"""Locked road-holdout comparison. The only B-on-demand arm uses slots 16 through 31."""
from extract import *
from metrics import *

def variants(f):
    # Only A controls the decision to request B. Branch-specific threshold
    # re-calibration is repeated for the entire policy, not chosen per test case.
    routes={
        'A8pilot':fixed(f,'P',8,0), 'A8data':fixed(f,'A',8,0),
        'A16pilot':fixed(f,'R',16,0),'A16data':fixed(f,'L',16,0),
        'B16plain':fixed(f,'B',16,16),'B16clean':fixed(f,'C',16,16),
        'both16':fixed(f,'U',16,16),
        'switch':policy(f,last='I',lower=3.,slow=1.5),
        'switch_raw':policy(f,last='H',lower=3.,slow=1.5),
        'switch_heavy':policy(f,last='J',lower=3.,slow=1.5),
        'switch_gentle':policy(f,last='I',lower=1.,slow=0.),
        'switch_strict':policy(f,last='I',lower=6.,slow=6.),
        'switch_every_unclear':policy(f,last='I',always=True),
        'buffer':policy(f,last='U',lower=3.,slow=1.5,buffer=True),
        'buffer_raw':policy(f,last='T',lower=3.,slow=1.5,buffer=True),
        'buffer_every_unclear':policy(f,last='U',always=True,buffer=True)}
    return routes

def validation(v,roads=(4,5),dmrs=3):
    a=batch(v,roads=roads,test=True,dmrs=dmrs)
    src=path(a)
    if not src.exists(): compute(a)
    f=pd.read_csv(src)
    traces=pd.concat([evaluate(a,route,tag) for tag,route in variants(f).items()],ignore_index=True)
    s=summarize(traces)
    prefix=ROOT/('validation_'+src.name[9:-7])
    s.to_csv(str(prefix)+'.csv',index=False)
    traces.to_csv(str(prefix)+'_trials.csv.gz',index=False,compression='gzip')
    show(s[s.name.isin(['A8pilot','A8data','A16data','B16clean','switch','buffer'])])
    return traces

def wait(v,roads=(4,5),dmrs=3):
    deadline=time.time()+1900
    while not all(name(v,r,dmrs).exists() for r in set(roads).union([1,2,3])):
        if time.time()>deadline: raise TimeoutError(v)
        time.sleep(4)
if __name__=='__main__':
    for v in [60,100,40,80]:
        wait(v)
        validation(v)
