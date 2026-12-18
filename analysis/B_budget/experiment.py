"""Evaluation and paired study of first-stage and requested-resource choices."""
from receive import *
from control import route
BASE=['light','plus','plain','short']
FULL=BASE+['four','fourS','half','halfS','q12','l12','lag2','lag4']
def trials(v,roads,actions,extra=True):
    a,f,p=bundle(v,roads,actions)
    oldcode=old(f)
    n=len(f)
    tags={'A8':np.repeat('A',n),'A16':np.repeat('L',n),'K3_d2':oldcode,
          'always2':np.repeat('K',n),'always3late':np.repeat('pluss',n)}
    for tag in ['normal','range','score','long','short','same','no_open']:
        tags[tag]=route(f,tag)
    tags['motion60']=route(f,motion=.60)
    tags['no_precision']=route(f,motion=.60,tolerance=1e6)
    if 'halfS' in actions:
        tags.update({t:route(f,t) for t in ['tiered','spectrum']})
    if 'q12' in actions: tags['q12']=route(f,'q12')
    if 'q10' in actions: tags['q10']=route(f,'q10')
    if 'lag2' in actions:
        tags['late2']=route(f,'late2')
        tags['late4']=route(f,'late4')
    for act in actions:
        for code in 'sn':
            tags['original_'+act+code]=np.where(oldcode=='K',act+code,oldcode)
    out=[]
    def score(a,f,decision,lab):
        t=evaluate(a,decision,lab)
        t['slots']=t.bms*2
        t['RBslots']=t.rb*t.slots
        t['extraRE']=t.slots*(np.select([t.rb==20,t.post==3,t.post==4],[300,660,900],default=480)
                    -np.where(t.rb==20,240,480))
        for k in ['Aq','Ax','Ay','Au','sx','sy','gap','Ores','Oq']:
            if k in f: t[k]=f[k].to_numpy()[a.start:]
        if a.dmrs==3: t["extraRE"]=32*180
        out.append(t)
    for lab,c in tags.items():
        score(a,f,decide(f,c,p),lab)
    if extra:
        a3,f3=local(v,roads,3)
        assert np.array_equal(a3.seed,a.seed)
        for label,z in [('K3_d3',old(f3)),('A3B3_always',np.repeat('K',n))]:
            score(a3,f3,decide(f3,z,initplans(3)),label)
    u=pd.concat(out,ignore_index=True)
    return u
def totals(u,group=('speed','name')):
    out=[]
    for k,w in u.groupby(list(group),sort=False):
        row=dict(zip(group,k))
        row.update(n=len(w)//3,req=100*w.request.mean(),ms=w.ms.mean(),Bslots=w.slots.mean(),
                   RBslots=w.RBslots.mean(),pilot_extra=w.extraRE.mean(),threshold=w.threshold.iloc[0])
        for kind,x in w.groupby('kind'):
            row[kind+'_B']=x.request.sum()
            row[kind+'_slots']=x.slots.mean()
            row[kind+'_ms']=x.ms.mean()
            if kind=='empty': row['FA']=x.alarm.sum()
            else:
                row[kind]=x.success.sum()
                row[kind+'_pct']=x.success.mean()*100
                row[kind+'_alarm']=x.alarm.sum()
                row[kind+'_joint']=x.joint.sum()
                row[kind+'_lat90']=x.loc[x.alarm,'lateral'].quantile(.9)
                for key,idx in [('slow',abs(x.U)<.6),('brisk',abs(x.U)>=.6)]:
                    if kind=='walk':
                        row[key]=x.success[idx].sum()
                        row[key+'_n']=idx.sum()
        out.append(row)
    return pd.DataFrame(out)
def review(u):
    m=totals(u)
    print(m[['name','n','walk','stop','FA','req','ms','Bslots','RBslots','pilot_extra','threshold']].round(2).to_string(index=False),flush=True)
if __name__=='__main__':
    u=trials(60,(4,5),list(ACTIONS))
    u.to_csv('development_trials.csv.gz',index=False)
    totals(u).to_csv('development.csv',index=False)
    review(u)
