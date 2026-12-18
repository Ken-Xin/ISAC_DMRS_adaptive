from audit import *
import pickle
with (OUT/'cache.pkl').open('rb') as f: a,recs=pickle.load(f)
comm=pd.read_csv(OUT/'communication.csv')
a['m']=a.method.map({MONO:'M',JOINT:'J','delayLS':'L','none':'N','spatialNull':'S'})
a['nick']=a.id+a.scene+a.link+a.m
a['k']=a.apply(lambda r: f'z{r.slots:03d}.{r.dmrs}' if r.rb==40 and r.spacing==1 else f'r{r.rb}' if r.spacing==1 else f's{r.spacing}',axis=1)
z=a[a.background=='full']; ref=z[z.k=='z040.3']; b=ref[ref.m.isin(['M','J'])]
def get(i,m='M',k=BASE,bg='full'):
 return recs[(f'M{i:02d}' if isinstance(i,int) else i,{'M':MONO,'J':JOINT,'N':'none','L':'delayLS','S':'spatialNull'}.get(m,m),k,bg)]
def show(df,cols='',n=3):print((df[cols.split()] if cols else df).round(n).to_string(index=False))
# PLAN sections 3 and 5. Rows with the same seed share scatter and pilot noise streams.
train=list(zip(range(1,8),[36,37,38,32,33,34,35]))
valid=list(zip(range(8,15),range(25,32)))
extra=[(42,42),(43,43),(44,44),(45,45)]
key=lambda row:tuple(getattr(row,c) for c in KEYS)
def conf(i,m='M',k=BASE,bg='full'):
    return a[(a.id==f'M{i:02d}')&(a.m==m)&(a.background==bg)&(a[KEYS].values==k).all(axis=1)].iloc[0]
def paired(x,y,**more):
    return dict(**more,pd0=x['hit'].mean(),pd1=y['hit'].mean(),fa0=x['fa'].mean(),fa1=y['fa'].mean(),**match(x['hit'],y['hit']))
pairs=[]; held=[]; contrasts=[]; switch=[]
for g,group in [('select',train),('validation',valid),('extra',extra)]:
 for u,v in group:
    x=conf(u);y=conf(v,'J')
    row=paired(get(u),get(v,'J'),set=g,scene=x.scene,fromID=u,toID=v,fromLink=x.link,toLink=y.link,layout=x.layout)
    pairs.append(row)
    for m in ['L','S','N']:
        switch.append(paired(get(v,m),get(v,'J'),set=g,scene=x.scene,id=v,ref=m))
for group in [pairs,switch]:
 for lab in ['select','validation','extra']:
    filt=[p for p in group if p['set']==lab]
    for r,pval in zip(filt,holm(pd.DataFrame(filt)).holmP):r['holmP']=pval
save('paired',pairs);save('suppression',switch)
for r in z.itertuples():
    if key(r)==BASE:continue
    contrasts.append(paired(get(r.id,r.m),get(r.id,r.m,key(r)),nick=r.nick,action=r.k))
save('factor_pairs',holm(pd.DataFrame(contrasts)))
save('background_pairs',holm(pd.DataFrame([paired(get(r.id,r.m,BASE,r.background),get(r.id,r.m),nick=r.nick,fromBg=r.background)
 for r in a.itertuples() if key(r)==BASE and r.background!='full'])))
save('reference',a[a.k=='z040.3'])
for (i,j),(u,v) in zip(train,valid):
 for sid,tid,modes in [(i,u,'M'),(j,v,'NLSJ')]:
    for r in z[(z.id==f'M{sid:02d}')&z.m.isin(list(modes))].itertuples():
        k=key(r);p=get(sid,r.m,k);q=get(tid,r.m,k)
        held.append(dict(train=sid,test=tid,source=r.scene,dest=conf(tid,r.m,k).scene,m=r.m,k=r.k,
              pd=q['hit'].mean(),pfa=q['fa'].mean(),frozenPd=(q['yes']>p['gamma']).mean(),frozenPfa=(q['no']>p['gamma']).mean(),
              gammaShiftDB=10*np.log10(q['gamma']/p['gamma'])))
save('hold_threshold',held)
def pick(ids,me,one=False,limit=40,base='J',gmin=None):
    # common means over each of seven scenes; tag controls only exact method ties
    zz=z[z.id.isin([f'M{i:02d}' for i in ids]) & (z.slots<=limit)]
    alarm=zz[(zz.m==base)&(zz.k=='z040.3')].pfa.mean()
    keep=zz[zz.m.isin(list(me))].copy()
    if one:keep=keep[(keep.dmrs==3)|(keep.slots==40)]
    if gmin:keep=keep[(keep.goodputMbps>=gmin)&(keep.bler<=.10)]
    q=keep.groupby(['m','k',*KEYS,'rbTx']).agg(pd=('pd','mean'),pfa=('pfa','mean'),n=('pd','size')).reset_index()
    q=q[(q.pfa<=alarm+.01000001)&(q.n==len(ids))].copy()
    q['tie']=q.m.apply('MJLSN'.index)
    if q.empty:return None
    t=q.sort_values(['pd','slots','rbTx','dmrs','tie'],ascending=[False,True,True,True,True]).iloc[0]
    return t.m,key(t)
decisions={}
for root,base,axis,modes in [('mono','M',0,'M'),('joint','J',1,'J'),('coop','J',1,'JLSN')]:
    ix=[v[axis] for v in train]
    decisions[root+'_fixed']=[(base,BASE)]*7
    for one,limit,tag in [(True,40,'single'),(False,40,'all'),(False,100,'50ms')]:
        decisions[root+'_shared_'+tag]=[pick(ix,modes,one,limit,base)]*7
        decisions[root+'_group_'+tag]=[pick([i],modes,one,limit,base) for i in ix]
for tag in ['shared_single','group_single','shared_all','group_all','shared_50ms','group_50ms']:
    decisions['transfer_'+tag]=[('J',k) for _,k in decisions['mono_'+tag]]
# Exploratory policies. Thresholds 0.10, 20 Mbps are working examples only.
decisions['coopD4']=[('J',(4,40,1,40))]*7
decisions['monoD4']=[('M',(4,40,1,40))]*7
decisions['monoD4long']=[('M',(4,40,1,100))]*7
decisions['coopD4long']=[('J',(4,40,1,100))]*7
decisions['scene_gate']=[]
decisions['scene_gate_D4']=[]
decisions['fixed3_LS']=[('L',BASE)]*7
decisions['fixed3_null']=[('S',BASE)]*7
decisions['fixed3_none']=[('N',BASE)]*7
decisions['snr_gate']=[]
for i,j in train:
    for tag,dm in [('scene_gate',3),('scene_gate_D4',4)]:
        k=(dm,40,1,40);x=conf(i,'M',k);ans=('M',k);best=x.pd
        for m in 'JLSN':
            w=conf(j,m,k)
            if w.pd>=x.pd+.10-1e-9 and w.pd>best and w.pfa<=x.pfa+.01000001 and w.goodputMbps>=20 and w.bler<=.1:
                ans=(m,k);best=w.pd
        decisions[tag].append(ans)
    # Illustrative two link classes; 7 dB is between the only available levels (~4 and 10)
    decisions['snr_gate'].append(('J',(3 if comm[(comm.id==f'M{j:02d}')&(comm.rb==40)&(comm.spacing==1)&(comm.slots==40)&(comm.dmrs==3)&(comm.background=='full')].directSNR.item()<7 else 4,40,1,40)))
pol=[]; detail=[]
def policy_stats(name,rule):
    hs=[];fs=[];hm=[];fm=[];gp=[];jointok=[];dur=[];cost=[];bl=[];pd0=[];fa0=[];amb=[];patherr=[];ferr=[]
    for (i,j),(u,v),(m,k) in zip(train,valid,rule):
        sid,tid=(i,u) if m=='M' else (j,v)
        x=get(sid,m,k);y=get(tid,m,k)
        w=conf(tid,m,k)
        hm.append(y['yes']>x['gamma']);fm.append(y['no']>x['gamma'])
        hs.append(y['hit']);fs.append(y['fa']);dur.append(w.durationMs);cost.append(w.rbTx)
        amb.append(w.ambiguousRate)
        patherr.extend(y['errorM'][y['hit']==1]);ferr.extend(y['errorHz'][y['hit']==1])
        pd0.append(get(u)['hit']);fa0.append(get(u)['fa'])
        if m!='M':
            gp.append(y['gp']);bl.append(w.bler);jointok.append((y['gp']>=20)&(y['hit']==1))
        detail.append(dict(policy=name,trainID=sid,testID=tid,test=w.scene,link=w.link,mode=m,setting=w.k,
               trainPd=x['hit'].mean(),trainPfa=x['fa'].mean(),pd=w.pd,pfa=w.pfa,frozenPd=hm[-1].mean(),frozenPfa=fm[-1].mean(),
               durationMs=w.durationMs,rbTx=w.rbTx,goodput=w.goodputMbps,bler=w.bler,rmseM=w.rmseM,rmseHz=w.rmseHz))
    H=np.array(hs);F=np.array(fs);D=H-np.array(pd0);lo,hi=ci(D.mean(axis=0))
    pol.append(dict(policy=name,hits=H.sum(),alarms=F.sum(),pd=H.mean(),pfa=F.mean(),diff=D.mean(),lo=lo,hi=hi,
            gained=(D==1).sum(),lost=(D==-1).sum(),heldHits=np.sum(hm),heldAlarms=np.sum(fm),coopScenes=len(gp),
            meanGP=np.mean(gp) if gp else np.nan,meanBler=np.mean(bl) if bl else np.nan,
            simultaneous20=np.sum(jointok) if len(gp)==7 else np.nan,meanMs=np.mean(dur),meanRBslots=np.mean(cost),
            ambiguous=np.mean(amb),rmseM=np.sqrt(np.mean(np.square(patherr))) if patherr else np.nan,
            rmseHz=np.sqrt(np.mean(np.square(ferr))) if ferr else np.nan))
for name,actions in decisions.items():policy_stats(name,actions)
save('policies',pol);save('decisions',detail)
# re-use same reps across scenes within seed, independently sample the two seeds in stage 1
factors=[]
for scope,ids,m in [('mono24',range(1,25),'M'),('mono7',range(8,15),'M'),('coop7',range(25,32),'J')]:
 for kk in z.k.unique():
    g=z[(z.k==kk)&(z.m==m)&z.id.isin([f'M{i:02d}' for i in ids])]
    assert len(g)==len(ids)
    bs=np.zeros(10000);rng=np.random.default_rng(131217)
    for seed,block in g.groupby('seed'):
        dv=np.sum([get(rr.id,m,key(rr))['hit']-get(rr.id,m)['hit'] for rr in block.itertuples()],axis=0)
        bs+=dv[rng.integers(0,100,(10000,100))].mean(axis=1)/len(g)
    factors.append(dict(scope=scope,k=kk,hits=g.nMatched.sum(),alarms=g.nAlarm.sum(),pd=g.pd.mean(),pfa=g.pfa.mean(),
        delta=g.pd.mean()-np.mean([get(i,m)['hit'].mean() for i in ids]),lo=np.quantile(bs,.025),hi=np.quantile(bs,.975),
        pdMax=g.pdMax.mean(),pfaMax=g.pfaMax.mean(),pdEmp=g.pdEmp1.mean(),meanMs=g.durationMs.mean(),meanRBslots=g.rbTx.mean()))
save('factors',factors)
co=[]
for r in z[z.m=='J'].itertuples():
    d=get(r.id,'J',key(r))
    for goal in [10,15,20,22,24]:
        co.append(dict(id=r.id,scene=r.scene,link=r.link,setting=r.k,targetMbps=goal,goodputPass=(d['gp']>=goal).sum(),
            sensedAndPassed=((d['gp']>=goal)&(d['hit']==1)).sum(),hits=r.nMatched,nAlarm=r.nAlarm,bler=r.bler,gp=r.goodputMbps))
save('joint_outcome',co)
# A1-D1 and A2-D4 have identical receiver observations when the specular point lies outside the wall
for i,j in [(1,4),(8,11)]:
    for row in z[z.id==f'M{i:02d}'].itertuples():
        for col in ['hit','fa','no','yes','cal']:
            assert np.array_equal(get(i,'M',key(row))[col],get(j,'M',key(row))[col])
print(len(pol),'policies',len(contrasts),'paired contrasts')

