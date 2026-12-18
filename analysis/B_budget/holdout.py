"""Run after protocol is fixed. Conditional branches are precomputed for paired replay only."""
from experiment import *
def ready(v,roads,d=2,rb=40):
    return all(fname(v,r,d,rb).exists() for r in [1,2,3,*roads])
def wait_for(v,roads,d=2,rb=40):
    start=time.time()
    while not ready(v,roads,d,rb):
        if time.time()-start>2100: raise TimeoutError((v,roads,d,rb))
        time.sleep(3)
def one(v,roads,acts,key):
    print('start',key,flush=True)
    wait_for(v,roads)
    local(v,roads)
    print('A received',key,flush=True)
    wait_for(v,roads,3)
    bundle(v,roads,BASE)
    print('core',key,flush=True)
    local(v,roads,3)
    for act in acts:
        wait_for(v,roads,*ACTIONS[act][:2])
    u=trials(v,roads,acts)
    u.to_csv(HERE/(key+'_trials.csv.gz'),index=False)
    totals(u).to_csv(HERE/(key+'.csv'),index=False)
    review(u[u.name.isin(['normal','K3_d2','K3_d3','spectrum','long','short','tiered','q12'])])
if __name__=='__main__':
    v=int(sys.argv[1])
    if v==60:
        one(60,(7,8,9),FULL,'test60')
    elif v==100:
        one(100,(4,5),BASE,'repeat100')
        for r in [7,8,9]:
            one(100,(r,),BASE,'test100_'+str(r))
