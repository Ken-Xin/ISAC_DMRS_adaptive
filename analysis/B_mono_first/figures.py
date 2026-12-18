"""The plot is generated only from the audited four-speed summary."""
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
P=Path(__file__).resolve().parent
fonts=list(Path('/System/Library/Fonts').glob('ヒラ*角* W4.ttc'))
if fonts:
    fm.fontManager.addfont(str(fonts[0]))
    plt.rcParams['font.family']=fm.FontProperties(fname=str(fonts[0])).get_name()
else:
    plt.rcParams['font.sans-serif']=['Noto Sans CJK JP','Yu Gothic','IPAexGothic','DejaVu Sans']
plt.rcParams.update({'axes.unicode_minus':False,'axes.spines.top':False,'axes.spines.right':False,
    'axes.spines.left':False,'axes.spines.bottom':False,'text.color':'#172F43','axes.labelcolor':'#172F43',
    'xtick.color':'#355169','ytick.color':'#355169','xtick.major.size':0,'ytick.major.size':0,'font.size':11})
def draw():
    df=pd.read_csv(P/'summary.csv').query('part=="roads45"')
    c=['#97A6B6','#4E6C9C','#008370','#C36A28']; bg='#F4F7FA'
    m=['A16data','switch','K3','B16clean']
    titles=['Aのみ 16 ms','AからBに切替','必要時にAとBを併用','Bのみ 16 ms']
    d=df.pivot(index='speed',columns='name',values='stop_success')
    a=df[df.name=='K3'].sort_values('speed')
    xs=np.arange(len(a))
    fig=plt.figure(figsize=(12.2,7.4),facecolor='white')
    fig.text(.055,.949,'ISAC-R-13     /     MONOSTATIC FIRST                                         2026.12.17',fontsize=10,color='#48677A')
    fig.text(.053,.879,'前車Bの観測を追加すると、静止した歩行者の位置を絞り込める',fontsize=20,weight='bold')
    fig.text(.055,.827,'未使用の道路2種類　｜　各車速で歩行・静止・人なし各100試行　｜　DM-RS 3シンボル',fontsize=12,color='#4D6478')
    ax=fig.add_axes([.083,.51,.875,.225])
    ax.set_ylim(0,115); ax.set_xlim(-.53,len(a)-.47)
    ax.set_yticks([0,25,50,75,100]); ax.grid(axis='y',color='#E4E9EF',lw=.8,zorder=0)
    ax.set_xticks(xs,[str(v)+' km/h' for v in d.index]); ax.tick_params(axis='x',pad=7)
    fig.text(.055,.762,'静止時の推定成功率（%）',fontsize=13,weight='bold')
    for j,k in enumerate(m):
        x=xs+(j-1.5)*.193
        ax.bar(x,d[k],.167,color=c[j],zorder=3,label=titles[j])
        for i,y in enumerate(d[k]):
            ax.text(x[i],y+1,f'{y}',ha='center',va='bottom',color=c[j] if j else '#566D82',fontsize=10)
    ax.legend(ncol=4,frameon=False,bbox_to_anchor=(1.005,1.18),loc='upper right',fontsize=10,handlelength=1.05,columnspacing=1.25)
    bot=fig.add_axes([.055,.149,.905,.245])
    bot.set_axis_off()
    bot.set_xlim(0,1);bot.set_ylim(0,1)
    fig.text(.055,.414,'併用案の内訳　　Aが最初の8 msで判断し、必要なときだけ後半8 msにBへ依頼',fontsize=13,weight='bold')
    labels=['車速','歩行成功','静止成功','誤警報','歩行時の依頼','静止時の依頼','人なしの依頼','平均観測時間']
    xx=[.063,.196,.308,.409,.531,.662,.794,.932]
    for i in range(len(a)+1):
        y=1-(i+1)/(len(a)+1)
        bot.add_patch(plt.Rectangle((0,y),1,1/(len(a)+1),fc='#1B3C54' if i==0 else (bg if i%2 else 'white'),ec='none'))
        if i:
            r=a.iloc[i-1]
            row=[str(int(r.speed))+' km/h']+[str(int(r[j]))+'%' for j in ['walk_success','stop_success','fa','walk_B','stop_B','empty_B']]+[f'{r.ms:.2f} ms']
        else: row=labels
        for j,s in enumerate(row):
            bot.text(xx[j],y+.5/(len(a)+1),s,ha='center',va='center',color='white' if not i else c[2] if j in (2,5) else '#153951',fontsize=10.5)
    fig.text(.055,.095,'成功には警報、平面誤差2 m以内、横誤差37.5 cm未満、速度誤差0.5 m/s以内のすべてが必要。',fontsize=10,color='#455F74')
    fig.text(.055,.057,'誤警報は人なしでの観測値。平均は3状態を等分した値で処理・通信遅延を含まない。併用案は60・100 km/hを見て追加した。',fontsize=10,color='#455F74')
    fig.savefig(P/'comparison.png',dpi=165)
    plt.close(fig)
if __name__=='__main__': draw()
