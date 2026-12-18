"""Change the grant alone, leaving the 8ms trigger and the receiver identical."""
from comparisons import *
def same_trigger(key,roads):
    a,f,p=bundle(60,roads,FULL)
    main=route(f)
    active=np.isin(main,['lights','pluss'])
    out=[]
    for label in ['lights','plains','shorts','pluss','fourSs','fours','halfSs','halfs']:
        t=evaluate(a,decide(f,np.where(active,label,main),p),label)
        t['slots']=t.bms*2
        t['RBslots']=t.slots*t.rb
        t['extraRE']=t.slots*np.select([t.rb==20,t.post==4,t.post==3],[60,420,180],0)
        out.append(t)
    u=pd.concat(out,ignore_index=True)
    u.to_csv(key+'_grants_trials.csv.gz',index=False)
    totals(u).merge(resources(u),on='name').to_csv(key+'_grants.csv',index=False)
    review(u)
if __name__=='__main__':
    same_trigger('development',(4,5))
    same_trigger('test60',(7,8,9))
