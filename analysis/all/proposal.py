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
# An exploratory controller, not a new over-the-air experiment. No positive trials, no labels in decide().
from numpy.linalg import norm
from scipy.stats import binomtest
db=lambda x:10*np.log10(x)
grp=[('select',list(zip(range(1,8),[36,37,38,32,33,34,35]))),('validation',list(zip(range(8,15),range(25,32)))),('extra',[(i,i) for i in range(42,46)])]
def cars(link,layout):
 A=[80 if layout=='between' else 0,0,1.6]
 B=[80,-3.25,1.6] if layout=='opposing' else [40,0,1.6]
 return [np.array(A if ix=='A' else B) for ix in link]
def decide(link,layout,calM,calJ,pilotCount,shift=0,q=.95,penalty=0):
 # Same 1 m area mesh in road coordinates, x45..75, y2..8. No per-scene adjustment.
 T,R=cars(link,layout)
 P=np.array([[x+shift,y,1.5] for x in range(45,76) for y in range(2,9)])
 def approx(tx,bg):
    D=norm(P-tx,axis=1);Dr=norm(P-R,axis=1)
    co=((P-tx)*(P-R)).sum(axis=1)/(D*Dr)
    # 1 W, one centre Tx, four Rx. Optimistic coherent score ignores propagation loss due to blocking and canceller losses.
    power=(299792458/5.9e9/(4*np.pi))**2/(4*np.pi*(D*Dr)**2)*10**((-1.37-1.5*(1-co))/10)
    return np.median(db(4*pilotCount*power/np.quantile(bg,q)))
 x=approx(R,calM); y=approx(T,calJ)+penalty
 geo=approx(T,calM)-x
 return x,y,geo
if __name__=='__main__':
 rows=[];totals=[]
 for d in [3,4]:
  k=(d,40,1,40)
  for group,pairs in grp:
     for dx,q,penalty in [(0,.95,0),(-10,.95,0),(-5,.95,0),(5,.95,0),(10,.95,0),(0,.5,0),(0,.99,0),(0,.95,-3),(0,.95,3),(0,.95,-6)]:
         ms=[];js=[];cal=[];buf=[];idx=[]
         for i,j in pairs:
             w=b[(b.id==f'M{j:02d}')&(b.m=='J')].iloc[0]
             mono=get(i,'M',k);coop=get(j,'J',k)
             cm=mono['cal'];cj=coop['cal']
             x,y,g=decide(w.link,w.layout,cm,cj,{3:660,4:900}[d]*40,dx,q,penalty)
             row=dict(group=group,scene=w.scene,mono=i,coop=j,link=w.link,layout=w.layout,dmrs=d,shift=dx,quantile=q,penalty=penalty,
                       geoGain=g,monoMargin=x,coopMargin=y,delta=y-x,bgPenalty=db(np.quantile(cj,q)/np.quantile(cm,q)))
             buf.append(row);ms.append(mono);js.append(coop)
         rules={'mono':lambda r:False,'joint':lambda r:True,'geometry':lambda r:r['geoGain']>3,
                'gain':lambda r:r['delta']>3,'margin':lambda r:r['delta']>3 and r['coopMargin']>0,
                'background':lambda r:r['coopMargin']>0}
         for label,action in rules.items():
             picks=[action(r) for r in buf]
             mixed=[y if p else x for x,y,p in zip(ms,js,picks)]
             h=np.stack([r['hit'] for r in mixed]);f=np.stack([r['fa'] for r in mixed])
             diff=h-np.stack([r['hit'] for r in ms])
             lo,hi=ci(diff.mean(axis=0)) if group!='extra' else [np.nan]*2
             totals.append(dict(group=group,dmrs=d,rule=label,shift=dx,q=q,penalty=penalty,nCoop=sum(picks),nTotal=h.size,
                  choose=' '.join(f"M{r['coop']:02d}" for r,p in zip(buf,picks) if p),hits=h.sum(),alarms=f.sum(),pd=h.mean(),pfa=f.mean(),
                  hitsMax=sum(r['hitMax'].sum() for r in mixed),alarmsMax=sum(r['faMax'].sum() for r in mixed),
                  gain=(diff==1).sum(),lost=(diff==-1).sum(),delta=diff.mean(),lo=lo,hi=hi))
             if label=='margin':
                 for rr,p,x,y,v in zip(buf,picks,ms,js,mixed):
                     rows.append(dict(**rr,choose='J' if p else 'M',monoPd=x['hit'].mean(),jointPd=y['hit'].mean(),pd=v['hit'].mean(),pfa=v['fa'].mean()))
 save('margin_per_scene',rows);save('margin_test',totals)
 t=pd.DataFrame(totals)
 show(t.query("group=='validation' and q==.95 and shift==0 and penalty==0"),'dmrs rule nCoop choose hits alarms gain lost delta lo hi hitsMax alarmsMax')
 show(t.query("group=='validation' and dmrs==3 and rule=='margin'"),'shift q penalty nCoop choose hits alarms')
 show(pd.DataFrame(rows).query('dmrs==3 and quantile==.95 and shift==0 and penalty==0'),'scene link monoMargin coopMargin delta geoGain choose monoPd jointPd',1)
 # Link selection by the coarse 4 vs 10 dB classes, 7 dB illustrative cutoff; same pre-existing trial pairing.
 compare=[]
 for group,pairs in grp[:2]:
     for target in [10,15,20,22,24]:
         matrix={};prechoice=[]
         for tag in ['2','3','4','adapt']:
             allhits=[];both=[];fa=[]
             for i,j in pairs:
                 snr=comm[(comm.id==f'M{j:02d}')&(comm.rb==40)&(comm.spacing==1)&(comm.slots==40)&(comm.dmrs==3)&(comm.background=='full')].directSNR.item()
                 d=(3 if snr<7 else 4) if tag=='adapt' else int(tag)
                 r=get(j,'J',(d,40,1,40));allhits.append(r['hit']);both.append((r['gp']>=target)*r['hit']);fa.append(r['fa'])
             matrix[tag]=(np.array(allhits),np.array(both),np.array(fa))
         for key,(hit,ok,fa) in matrix.items():
             diff=ok-matrix['3'][1];lo,hi=ci(diff.mean(axis=0))
             compare.append(dict(group=group,thresholdMbps=target,dmrs=key,hits=hit.sum(),simultaneous=ok.sum(),alarms=fa.sum(),
                    deltaVs3=diff.mean(),lo=lo,hi=hi,gained=(diff>0).sum(),lost=(diff<0).sum()))
 save('link_rule',compare)
 show(pd.DataFrame(compare).query('group=="validation" and thresholdMbps==20'))
