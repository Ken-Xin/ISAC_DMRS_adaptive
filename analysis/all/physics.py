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
# Independent reconstruction using PLAN coordinates and analytic derivatives.
from scipy.stats import rankdata
from numpy.linalg import norm
c=299792458; fc=5.9e9; lam=c/fc
db=lambda x:10*np.log10(np.maximum(x,1.e-300))
def geometry(r):
 s=r.scene;V=r.speed/3.6; t=r.midTime
 va=np.array([V,0.,0]); vb=(-va if s[0]=='E' else va)
 A=np.array([80. if r.layout=='between' else 0.,0.,1.6])+va*t
 B=np.array([80.,-3.25,1.6] if s[0]=='E' else [40.,0.,1.6])+vb*t
 vp=np.array(([1.5,0.] if s in ['A2','B2','C2','D3','D4'] or s[0]=='E' else
               [0.,-1.5] if s in ['A3','B4','C4','D5','G1','G4'] else [0.,0.])+[0.])
 P=np.array([60 if s in ['D2','D3','C3'] else 49 if s[0]=='F' else 72 if s=='G4' else 56,
              2.375 if s[0]=='B' else 4.9 if s=='G4' else 6.5,1.5])+vp*t
 T,vt=(A,va) if r.link[0]=='A' else (B,vb)
 R,vr=(B,vb) if r.link[1]=='B' else (A,va)
 d1=norm(P-T); d2=norm(P-R); d0=norm(T-R)
 u1=(P-T)/d1; u2=(P-R)/d2; u0=(T-R)/d0 if d0 else np.zeros(3)
 f0=-np.dot(vt-vr,u0)/lam; fp=-(np.dot(vp-vt,u1)+np.dot(vp-vr,u2))/lam-f0
 L=d1+d2-d0
 dp=(-1.37-1.5*(1-np.dot(u1,u2)))+db((lam/(4*np.pi))**2/(4*np.pi*(d1*d2)**2))
 power=dp-20*(r.rxBlocked+r.txBlocked)*(r.background in ['shadow','full'])
 # Retention is analytic under a point echo, constant range and plane-wave steering.
 du=(u2[1]-u0[1])*(-1 if s[0]=='E' and r.link[1]=='B' else 1)
 spatial=abs(np.mean(np.exp(1j*np.pi*np.arange(4)*du)))**2
 cols={2:[5,11],3:[2,7,12],4:[2,5,8,11]}[r.dmrs]
 freqs=[(np.arange(120 if i<=4 else 0,12*r.rb,2)-6*r.rb)*30000 for i in cols]
 got=np.array([len(f) for f in freqs]);w=got/got.sum()
 freqcoh=np.array([np.mean(np.exp(-2j*np.pi*f*L/c)) for f in freqs])
 times=(np.array(cols)*1096+16-512)/30.72e6
 tcoh=abs(np.mean(np.exp(2j*np.pi*fp*np.arange(r.nTx)*r.spacing*.0005)))**2
 joint=abs(np.sum(w*freqcoh*np.exp(2j*np.pi*fp*times)))**2*spatial*tcoh
 pred={'N':1.,'M':1.,'S':1-spatial,'J':1-joint,'L':1-np.sum(w*abs(freqcoh)**2)}[r.m]
 item=get(r.id,r.m,(r.dmrs,r.rb,r.spacing,r.slots),r.background)
 zdb=db(item['pPower'])-power
 return dict(nick=r.nick,action=r.k,background=r.background,scene=s,seed=r.seed,m=r.m,txP=d1,rxP=d2,d0=d0,
        dU=du,path=L,errPathM=L-r.pathM,doppler=fp,errHz=fp-r.doppler,directHz=f0,expectedDB=power,
        recordedMedianDB=r.medianPpowerDB,retainPred=pred,retainActual=r.pRetained,
        deltaRetention=pred-r.pRetained,deltaTxP=db(d2**2/d1**2)-1.5*(1-np.dot(u1,u2)),
        nPilots=got.sum(),time=t),zdb
geo=[];zs={}
for r in a.itertuples():
 row,Z=geometry(r);base=zs.setdefault(r.seed,Z)
 row['maxPowerErrorDB']=np.max(abs(Z-base))
 geo.append(row)
g=pd.DataFrame(geo);save('physics',g)
print('max errors',g[['errPathM','errHz','maxPowerErrorDB','deltaRetention']].abs().max().to_dict())
show(g[(g.action=='z040.3')&(g.background=='full')&g.nick.str[:3].isin(['M36','M42','M45','M29','M33'])&g.m.isin(['L','S','J'])],'nick txP rxP dU directHz deltaTxP retainPred retainActual')
print('noise dBm ref and thermal',db((lam/(4*np.pi*40))**2*.1)+30,db(1.380649e-23*290*14.4e6)+7+30)
print('scatter',[(s,Z.mean(),Z.std(ddof=1),np.mean(10**(Z/10))) for s,Z in zs.items()])
# Test the 25 Hz grid against saved target scores, without reusing detection decisions.
grid=[]
for slots in [8,40,100]:
 for dm in [2,3,4]:
    for i in [39,1,40,41]:
        k=(dm,40,1,slots); x=get(i,'M',k); row=z[(z.id==f'M{i:02d}')&(z[KEYS].values==k).all(axis=1)].iloc[0]
        f=row.doppler; t=slots*.0005
        # Frequency response of an equal-interval pulse train. Inter-symbol residual within one slot is negligible here.
        def loss(df):return db((np.sinc(t*df)/np.sinc(.0005*df))**2)
        gap=lambda step:abs(f-step*round(f/step))
        good=np.argsort(x['pPower'])[-25:]
        assert len(good)==25
        ratio=x['yes'][good]/x['signal'][good]
        grid.append(dict(id=i,speed=row.speed,ms=1000*t,dmrs=dm,doppler=f,gapHz=gap(25),loss25DB=loss(gap(25)),
             loss5DB=loss(gap(5)),scnr=row.scnrDB,gamma=row.gamma99,pd=row.pd,pfa=row.pfa,pdEmp1=row.pdEmp1,
             finiteTop=int(np.isfinite(ratio).sum()),strongQdb=db(np.median(ratio[np.isfinite(ratio)])) if np.isfinite(ratio).any() else np.nan,
             medianScoreDB=row.medianTargetDB,rmseHz=row.rmseHz))
save('speed',grid);show(pd.DataFrame(grid).query('ms==50'),'dmrs speed doppler loss25DB loss5DB pd pfa scnr finiteTop strongQdb')
# Independent arithmetic check: integrate the same distributed rail mean on finer and coarser meshes.
def rail(n,start,T,R):
 Q=np.c_[np.linspace(start+16/n,start+32-16/n,n),np.full(n,3.125),np.full(n,.6)]
 return (32/n)*np.sum(1/(norm(Q-T,axis=1)*norm(Q-R,axis=1))**2)
T=np.array([0,0,1.6]);R=np.array([40,0,1.6]);P=np.array([56,2.375,1.5])
def human(T,R):
 co=np.dot(T-P,R-P)/(norm(T-P)*norm(R-P))
 return 10**((-1.37-1.5*(1-co))/10)/(norm(T-P)*norm(R-P))**2
eta=100*human(T,R)/rail(8192,32,T,R)
rr=[]
for scene,start in [('B1',8),('B2',32)]:
 for link,rx in [('AA',T),('AB',R)]:
    for n in [64,256,1024,4096,8192,65536]:
        rr.append(dict(scene=scene,link=link,n=n,expectedDB=db(eta*rail(n,start,T,rx)/human(T,rx)),
            integrationErrorDB=db(rail(n,start,T,rx)/rail(65536,start,T,rx))))
save('rail',rr);show(pd.DataFrame(rr).query('n==4096'),n=8)
# The maximum anywhere in the cube is a deployable scalar. This AUC measures presence, not localization.
cube=[]
for row in b.itertuples():
 x=get(row.id,row.m)
 p=x['maxScore'];n=x['no'];auc=(rankdata(np.r_[p,n])[:100].sum()-5050)/10000
 cube.append(dict(nick=row.nick,aucMax=auc,nMatched=row.nMatched,anyPeak=row.anyPeak,
       missing=100-row.finiteTarget,below=row.finiteTarget-row.nMatched,maxTargetDB=row.maxTargetDB,
       deltaPeakDB=np.median(db(p)-db(n)),samePower=np.median(x['pPower'])))
save('failure',cube)
slots=pd.read_csv(OUT/'slots.csv')
q=slots[(slots.phase=='present')&(slots.rb==40)&slots.id.isin(['M29','M33'])].copy()
q['interval']=pd.cut(q.slot,[-1,9,19,29,39,59,79,99])
st=q.groupby(['id','dmrs','interval'],observed=True).agg(n=('n','sum'),errors=('errors','sum'),dB=('snr','mean')).reset_index()
st['bler']=st.errors/st.n;save('link_time',st)
print(st.pivot(index=['id','interval'],columns='dmrs',values='bler').round(3))

