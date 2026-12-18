from replay import *
def devdata(case):
    batch=get(*case)
    a,f,p,e=batch
    s=e.iloc[a.start:].reset_index(drop=True)
    t=score(batch,former(e,f),'former')
    print(case,t.groupby('kind').agg({'alarm':'sum','success':'sum','request':'sum','RBslots':'mean','threshold':'mean'}))
    g=pd.concat([t[['kind','road','X','Y','U','branch','success','alarm']],s[['Ax','Ay','Au','Aq','Oq','Ores','sx','sy','su']]],axis=1)
    for mode in ['A','L','O','l12s','four14s']:
        t=score(batch,np.where(e.Ores<=6,'O',mode),mode)
        g[mode]=np.where(t.kind=='empty',t.alarm,t.success).astype(int)
        g[mode+'q']=t.score
    return g
if __name__=='__main__':
    g=pd.concat([devdata(c) for c in DEV],ignore_index=True)
    g.to_csv(WORK/'dev_points.csv',index=False)
    g['q']=np.where(g.Ores<=6,g.Oq,g.Aq)
    print(g.groupby(['road','kind'])[['A','L','l12s','four14s']].sum())
    print(g[g.Ores>6].groupby(['kind','U'])[['Aq','Au','sx','sy','su']].quantile([.05,.5,.95]).round(3))
    print(g[g.Ores<=6].groupby('kind')[['Aq','Oq','Ores']].quantile([.05,.5,.95]).round(3))
