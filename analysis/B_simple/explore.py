from replay import *
from scipy.special import erf
def compare(batch):
    a,f,p,e=batch
    Q=e.Aq.values; sy=e.sy.values
    def plan(index,lo,hi,cut=3,mono='A',light='l12s',heavy='four14s',use_open=True):
        codes=np.select([Q<cut,index>=hi,index>=lo],['-',mono,light],default=heavy)
        return np.where(e.Ores<=6,np.where(e.Oq>=15,'O','-'),codes) if use_open else codes
    modes={'former':former(e,f),'naive Gaussian':plan(erf(.375/(np.sqrt(2)*sy)),.70,.95),
           'mono':plan(Q,-5,-5),'mono16':plan(Q,-5,-5,mono='L'),
           'no open':plan(Q,18,27,use_open=False),'Q rule':plan(Q,18,27),
           'Q mono16':plan(Q,18,27,mono='L')}
    for k in FULL:
        for s in 'sn': modes[k+s]=plan(Q,99,99,cut=-100,heavy=k+s)
    for t in [12,14,16,18,20,22]:
        modes['Q%02d'%t]=plan(Q,t,27)
    return pd.concat([score(batch,c,n) for n,c in modes.items()],ignore_index=True)
def info(t):
    z=t[t.kind!='empty']
    return pd.Series(dict(stop=z[z.kind=='stop'].success.sum(),walk=z[z.kind=='walk'].success.sum(),
        fa=t[t.kind=='empty'].alarm.sum(),B=t.request.sum(),RB=t.RBslots.mean(),d4=(t.post==4).sum(),
        loss=t.loss_pct.mean(),end=t.end.mean(),p90=z.lateral.quantile(.90)))
if __name__=='__main__':
    t=pd.concat([compare(get(*case,FULL)) for case in DEV])
    print(t.groupby('name',sort=False).apply(info,include_groups=False).round(3).to_string())
    t.to_csv(WORK/'exploration.csv.gz',index=False)
