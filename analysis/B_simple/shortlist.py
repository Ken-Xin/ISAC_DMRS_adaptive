from replay import *
def make_compact():
    blocks=[]
    for case in DEV:
        batch=get(*case,FULL+['two10','two12','four12'])
        a,f,p,e=batch
        g=e.iloc[a.start:].copy().reset_index(drop=True)
        stem=str(study.prefix(a.speed,case[1],2))+'_'
        for act in ['four14','l12']:
            for reg in [6,7,8]:
                t=pd.read_csv(stem+f'{act}_r{reg}_s4_w0.25_extra.csv.gz')
                for tag in t:
                    if tag.endswith('_q'):p[tag[:-1]]=(tag[:-1],15 if act=='four14' else 12,40,4 if act=='four14' else 2,8)
                f=pd.concat([f,t],axis=1)
        for tag in list(p):
            if tag in ['-','K']:continue
            t=score((a,f,p,e),np.repeat(tag,len(f)),tag)
            g[tag]=np.where(t.kind=='empty',t.score>6,(t.score>6)&(t.xy<=2)&(t.lateral<.375)&(t.dv<=.5))
        g['kind']=t.kind;g['road']=t.road;g['X']=t.X;g['U']=t.U
        blocks.append(g)
    g=pd.concat(blocks,ignore_index=True)
    g.to_csv(WORK/'compact.csv',index=False)
    return g
def compare(g):
    rows=[]
    x=g.Ax.to_numpy();y=g.Ay.to_numpy();Q=g.Aq.to_numpy();sx=g.sx.to_numpy()
    db=np.hypot(x-40,y)
    iso=g.Ores.to_numpy()<=6
    stop=(g.kind=='stop').values;walk=(g.kind=='walk').values;empty=(g.kind=='empty').values
    for cut in [1,1.5,2,2.5,3]:
        for hi in [25,26,27,28]:
            ask=(Q>=cut)&(Q<hi)&~iso
            mono=np.where(iso,g.O.values&(g.Oq.values>=6),g.A.values&(Q>=hi))
            for k,mask in [('sx',sx<=.35),('product',sx*(db/16)**2<=.5),('near',db<=16),('near18',db<=18),('Q12',Q>=12),('Q14',Q>=14),('Q16',Q>=16),('Q18',Q>=18),('Q20',Q>=20),('Q22',Q>=22),('Q24',Q>=24)]:
                light=ask&mask;long=ask&~mask
                for small in ['l12s','l12n','three8s','two10s','two10n','two12s','two12n','l12_r6_s4_w1_','l12_r7_s4_w1_','l12_r8_s4_w1_']:
                    for large in ['four14s','four14_r7_s4_w1_','four14_r6_s4_w1_','four12s']:
                        ok=mono|(light&g[small].values)|(long&g[large].values)
                        slots=10 if '10' in small else 12 if 'two12' in small else 8
                        slots2=12 if 'four12' in large else 14
                        loss=(light.sum()*8*int('three' in small)+long.sum()*2*slots2)*512/(32*12552)*100/len(g)
                        rows.append([cut,hi,k,small,large,(ok&stop).sum(),(ok&walk).sum(),(ok&empty).sum(),(light.sum()*slots+long.sum()*slots2)*40/len(g),loss])
    t=pd.DataFrame(rows,columns='cut hi rule small large stop walk fa RB loss'.split())
    t.to_csv(WORK/'shortlist.csv',index=False)
    for cut in [1.5,2,3]:
        z=t.query('hi==26 & walk==196 & cut==@cut & fa==0').sort_values(['stop','RB','loss'],ascending=[False,True,True])
        print(z.drop_duplicates('rule').round(3).to_string(index=False))
if __name__=='__main__': compare(make_compact())
