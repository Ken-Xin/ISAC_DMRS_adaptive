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
# Equal weights on common 0.02 dB bands so the two opposing speeds have similar in-band SNR.
x=pd.read_csv(OUT/'slots.csv')
p=x[(x.phase=='present')&(x.rb==40)&x.id.isin(['M33','M29'])].copy()
p['low']=(np.floor(p.snr/.02)*.02).round(2)
g=p.groupby(['low','dmrs','id']).agg(n=('n','sum'),errors=('errors','sum'),snr=('snr','mean')).reset_index()
g['bler']=g.errors/g.n;g['common']=g.groupby(['low','dmrs']).n.transform('size')==2
save('snr_bins',g);show(g[g.common].groupby(['id','dmrs']).agg({'n':'sum','snr':'mean','bler':'mean'}).reset_index(),n=5)
# Identical all-band time domain noise at the same speed is not assumed across RB.
for d in [2,3,4]:
 for i in [33,29]:
    y=p[(p.dmrs==d)&(p.id==f'M{i}')]
    print(d,i,np.corrcoef(y.snr,y.errors)[0,1].round(3))
# What happens if the controller has a stale background map? Fix decision only, or both decision and threshold.
from proposal import decide,grp
checks=[]
for d in [3,4]:
 k=(d,40,1,40)
 for q in [.5,.95,.99]:
    for plan in ['local','train']:
        for (si,sj),(i,j) in zip(grp[0][1],grp[1][1]):
            w=b[(b.id==f'M{j}')&(b.m=='J')].iloc[0]
            x=get(i,'M',k);y=get(j,'J',k);u=get(si,'M',k);v=get(sj,'J',k)
            cm,cj=(x['cal'],y['cal']) if plan=='local' else (u['cal'],v['cal'])
            xx,yy,_=decide(w.link,w.layout,cm,cj,{3:660,4:900}[d]*40,0,q)
            go=yy-xx>3 and yy>0
            s=y if go else x;old=v if go else u
            checks.append(dict(dmrs=d,q=q,prior=plan,scene=w.scene,choice='J' if go else 'M',hits=s['hit'].sum(),
                 alarms=s['fa'].sum(),staleHits=(s['yes']>old['gamma']).sum(),staleAlarms=(s['no']>old['gamma']).sum()))
save('prior_test',checks)
show(pd.DataFrame(checks).query('dmrs==3 and q==.95'))


# Post-hoc differences in the response to a parameter change. Keep repeated trial IDs together.
deltas={}
for i,m in [(8,'M'),(25,'J'),(29,'J'),(33,'J'),(36,'J'),(37,'L'),(26,'L')]:
    for k0,alt in [('50ms',(3,40,1,100)),('20RB',(3,20,1,40)),('spacing4',(3,40,4,40)),('DMRS4',(4,40,1,40))]:
        deltas[i,k0]=get(i,m,alt)['hit']-get(i,m)['hit']
inter=[]
for ii,jj in [(8,25),(29,25),(33,36),(37,26)]:
    for action in ['50ms','20RB','spacing4','DMRS4']:
        u,v=deltas[ii,action],deltas[jj,action]
        if ii==37:
            # B1/B2 are assigned to different independent seeds.
            rng=np.random.default_rng(1713)
            lo,hi=np.quantile(u[BOOT].mean(1)-v[rng.integers(0,100,size=BOOT.shape)].mean(1),[.025,.975])
        else:lo,hi=ci(u-v)
        inter.append(dict(idA=ii,idB=jj,action=action,changeA=u.mean(),changeB=v.mean(),interaction=(u-v).mean(),lo=lo,hi=hi))
save('interaction',inter)

