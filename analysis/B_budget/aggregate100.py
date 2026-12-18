"""Aggregate completed roads as the queued MATLAB blocks arrive."""
from comparisons import *
def combine(roads):
    u=pd.concat([pd.read_csv(f'test100_{r}_trials.csv.gz') for r in roads],ignore_index=True)
    for r in roads:
        sub=u[u.road==r]
        assert sub.groupby('name').size().eq(96).all()
        assert np.all(sub.bms<=8) and np.all(sub.ms<=16)
    assert u.groupby(['name','kind']).seed.nunique().eq(len(roads)*32).all()
    m=totals(u)
    t=m[m.name.isin(['normal','K3_d2','K3_d3','long','short'])].copy()
    totals(u,('road','name')).to_csv('test100_roads.csv',index=False)
    lines=['# ISAC-R-13　100 km/hでの追加試験','',
           '集計済みの道路は '+ '、'.join(map(str,roads))+'。全3道路中'+str(len(roads))+'道路。各道路に歩行・静止・人なしを各32試行含む。',
           '60 km/hと同じ配置・乱数で速度を変更した。DM-RS 4や16 msの返送制約案はこの集計に含めない。','',
           '| 方式 | 各状態の件数 | 歩行成功 | 静止成功 | 人なし誤警報 | B依頼率 | B平均RB×スロット |',
           '|---|---:|---:|---:|---:|---:|---:|']
    labels={'normal':'主方式','K3_d2':'旧方式2','K3_d3':'旧方式3','long':'全依頼を標準','short':'全依頼を軽量'}
    for _,v in t.iterrows():
        lines.append(f'| {labels[v["name"]]} | {v.n} | {v.walk} | {v.stop} | {v.FA} | {v.req:.2f}% | {v.RBslots:.2f} |')
    lines+=['','[道路別CSV](test100_roads.csv) ・ [主実験](report.md)']
    tmp=HERE/'progress100.md.tmp'
    tmp.write_text('\n'.join(lines)+'\n')
    tmp.replace(HERE/'progress100.md')
    if len(roads)==3:
        u.to_csv('test100_trials.csv.gz',index=False)
        m.to_csv('test100.csv',index=False)
        analyze('test100')
    audit()
if __name__=='__main__':
    for end in [7,8,9]:
        for tick in range(150):
            if Path(f'test100_{end}.csv').exists(): break
            time.sleep(4)
        else: raise TimeoutError(end)
        combine(list(range(7,end+1)))
        print('saved through',end,flush=True)
