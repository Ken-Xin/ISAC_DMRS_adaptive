"""Development data only, count candidate outcomes at a shared 6 dB operating point.
The deployed rules are re-evaluated with their own independent 99 background trials.
"""
from replay import *
def make():
    rows=[]
    for case in DEV:
        b=get(*case,FULL)
        a,f,p,e=b
        g=e.iloc[a.start:].copy().reset_index(drop=True)
        for tag in ['A','L','O','l12s','l12n','four8s','three8s','three8n','two14s','four14s','four14n','early14s']:
            t=score(b,np.repeat(tag,len(f)),tag)
            g[tag]=np.where(t.kind=='empty',t.score>6,(t.score>6)&(t.xy<=2)&(t.dv<=.5)&(t.lateral<.375))
        g['kind']=t.kind; g['road']=t.road
        g['X']=t.X;g['U']=t.U
        rows.append(g)
    return pd.concat(rows,ignore_index=True)
def experiment(g):
    x,y=g.Ax.values,g.Ay.values
    da=np.hypot(x,y); db=np.maximum(1,np.hypot(x-40,y))
    q=g.Aq.values
    scores={'Q':(q,[10,12,14,16,18,20,22]),
            'Qb':(q+20*np.log10(da/db),[20,22,24,25,26,27,28,30]),
            'range':(-db,[-12,-14,-15,-16,-17,-18,-19,-20]),
            'sx':(-g.sx.values,[-.20,-.25,-.30,-.35,-.40,-.45,-.50]),
            'Qrange':(q+40*np.log10(16/db),[10,12,14,15,16,18,20]),
            'sxrange':(-g.sx.values*(db/16)**2,[-.15,-.20,-.25,-.30,-.35,-.40,-.45,-.50]),
            'geo':(20*np.log10(da/db)-20*np.log10(g.sx.values),[14,15,16,17,18,19,20,21,22,23,24,25])}
    stop=(g.kind=='stop').values;walk=(g.kind=='walk').values;empty=(g.kind=='empty').values
    rows=[]
    for cut in [1,1.5,2,2.5,3,4]:
        for hi in [24,25,26,27,28,30]:
            isolated=g.Ores.values<=6
            ask=(q>=cut)&(q<hi)&~isolated
            mono=np.where(isolated,g.O.values&(g.Oq.values>=15),g.A.values&(q>=hi))
            for key,(s,grid) in scores.items():
                for lo in grid:
                    light=ask&(s>=lo)
                    heavy=ask&~light
                    for arm in ['l12s','l12n','three8s','three8n','four8s','two14s']:
                        ok=mono|(light&g[arm].values)|(heavy&g.four14s.values)
                        long=arm=='two14s'
                        d=3 if 'three' in arm else 4 if arm=='four8s' else 2
                        nlight=light.sum();nheavy=heavy.sum()
                        rows.append((cut,hi,key,lo,arm,(ok&stop).sum(),(ok&walk).sum(),(ok&empty).sum(),nlight,nheavy,
                             (nlight*(560 if long else 320)+nheavy*560)/len(g),
                             (nlight*(d-2)*8+nheavy*28)*512/32/12552/len(g)*100))
    t=pd.DataFrame(rows,columns='cut hi key lo arm stop walk fa small large RB loss'.split())
    t.to_csv(WORK/'search.csv',index=False)
    print('best per family when cut=3 high=27')
    print(t.query('cut==3 & hi==27 & fa==0 & walk==196').sort_values(['stop','RB','loss'],ascending=[False,True,True]).drop_duplicates(['key','arm']).query('arm in ["l12s","l12n","three8s"]').round(3).to_string(index=False))
    print('best compact by light arm')
    print(t.query('cut==3 & fa==0 & walk==196 & RB < 179').sort_values(['stop','RB','loss'],ascending=[False,True,True]).drop_duplicates(['arm']).round(3).to_string(index=False))
if __name__=='__main__':
    f=make()
    f.to_csv(WORK/'outcomes.csv',index=False)
    experiment(f)
