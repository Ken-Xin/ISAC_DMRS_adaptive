"""Exploratory only, after the first 60 km/h evaluation. Two chances to send, never retrospective."""
from early import *
from comparisons import resources,paired
def run(key,roads):
    a,f,p=bundle(60,roads,['light','plus','lag2','lag4','q12','l12'])
    e=early_features(a)
    eval8=route(f)
    eval6=route(e)
    sent=np.isin(eval6,['lights','pluss'])
    late=(~sent)&np.isin(eval8,['lights','pluss'])
    delayed=np.where(late,'lag2s',eval8)
    t6=early_codes(e,f,'early')
    gap=abs(f.Ly-f.Lline-f.Lslope*(f.Lx-48))
    choices={
        'normal':eval8,
        'early':t6,
        'retry':np.where(sent,eval6,delayed),
        'wait_all':np.where(np.isin(eval8,['lights','pluss']),'lag2s',eval8),
        'abstain':np.where(late,'-',t6),
        'line_check':np.where(late&(gap<.15)&(abs(f.Lu)<.1),'-',t6)
    }
    out=[]
    def append(a,f,p,label,code):
        t=evaluate(a,decide(f,code,p),label)
        t['slots']=t.bms*2
        t['RBslots']=t.slots*40
        t['extraRE']=t.slots*np.where(t.post==3,180,0)
        t['request_at_ms']=np.where(t.request,8,0)
        if label in ['early','retry','line_check','abstain']:
            t.loc[sent[a.start:],'request_at_ms']=6
        out.append(t)
    for k,code in choices.items(): append(a,f,p,k,code)
    for d in [2,3]:
        b,g=local(60,roads,d)
        g=pd.concat([g,bare(b,g)],axis=1)
        cg=np.where(g.Ores<=6,np.where(g.Oq>=15,'O','-'),old(g))
        append(b,g,initplans(d),'K3_open_d'+str(d),cg)
    u=pd.concat(out,ignore_index=True)
    m=totals(u).merge(resources(u),on='name')
    m.to_csv(key+'_followup.csv',index=False)
    u.to_csv(key+'_followup_trials.csv.gz',index=False)
    print(key)
    print(u[u.name=='retry'].groupby(['kind','request_at_ms']).success.agg(['size','sum']))
    review(u)
if __name__=='__main__':
    run('development',(4,5))
    run('test60',(7,8,9))
