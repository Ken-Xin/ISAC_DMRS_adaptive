"""Plots for the held-out 60 km/h study."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import Rectangle
for s in Path('/System/Library/Fonts').glob('ヒラ*角* W4.ttc'):
    fm.fontManager.addfont(str(s))
    plt.rcParams['font.family']=fm.FontProperties(fname=str(s)).get_name()
ink='#102940'; teal='#006F64'; gold='#AD5317'; dim='#48657B'; grid='#DBE4E8'; blue='#336DA2'
plt.rcParams.update({'text.color':ink,'axes.labelcolor':ink,'xtick.color':dim,'ytick.color':ink,'axes.unicode_minus':False,'font.size':11})
def page():
    fig=plt.figure(figsize=(14,8),facecolor='white')
    fig.text(.055,.928,'ISAC-R-13     /     60 km/h     /     新規 3 道路     /     歩行・静止・人なし 各 96 試行',color=teal,fontsize=12)
    return fig
def save(fig,name):
    fig.savefig(name,dpi=160,bbox_inches=None)
    plt.close(fig)
def first():
    allrows=pd.concat([pd.read_csv('test60_summary.csv'),pd.read_csv('test60_followup.csv').query('name=="K3_open_d2"')]).set_index('name')
    names=['K3_d2','K3_open_d2','short','long','normal','spectrum','tiered']
    labels=['従来法（2固定）','従来法＋柵なし判定','依頼は全て軽量','依頼は全て標準','提案  /  通常','提案  /  帯域節約','提案  /  4段階']
    t=allrows.loc[names]
    fig=page()
    fig.text(.055,.851,'依頼を短くできる場面を選び、静止 92 件の成功を維持',fontsize=24)
    fig.text(.055,.797,'新規道路のうち2本は柵あり、1本は柵の反射なし。依頼を全て標準にした場合と提案3案は、歩行も96件すべて成功した。',color=dim,fontsize=12.5)
    coords=[.053,.253,.391,.526,.819]
    ends=[.233,.362,.503,.787,.957]
    heads=['方式','静止の成功','歩行の成功','Bの平均観測量  /  RB × スロット','送信TBのビット減少率']
    for x,title in zip(coords,heads): fig.text(x,.721,title,fontsize=11.5,color=dim)
    step=.074
    for i,(lab,(name,row)) in enumerate(zip(labels,t.iterrows())):
        y=.652-step*i
        c=teal if name in ['normal','spectrum','tiered'] else blue if i>=2 else dim
        if name=='normal':
            fig.add_artist(Rectangle((.045,y-.033),.91,.069,transform=fig.transFigure,color='#E4F5EF',lw=0))
        fig.text(coords[0]+.002,y,lab,va='center',color=c,fontsize=13)
        for j,k in [(1,'stop'),(2,'walk')]:
            fig.text(coords[j]+.014,y,f'{int(row[k])} / 96',ha='left',va='center',fontsize=13.5,color=ink)
        x=coords[3]
        fig.add_artist(Rectangle((x,y-.011),.202,.022,transform=fig.transFigure,color='#ECF1F5',lw=0))
        fig.add_artist(Rectangle((x,y-.011),.202*row.RBslots/340,.022,transform=fig.transFigure,color=c,lw=0))
        fig.text(x+.25,y,f'{row.RBslots:.1f}',ha='right',va='center',color=c,fontsize=13)
        fig.text(.921,y,f'{row.loss_pct:.2f} %',ha='right',va='center',color=ink,fontsize=13)
    fig.text(.055,.119,'全7案で人なし誤警報 0 / 96。Bの観測量は依頼しない試行を含む288件平均。小さいほどBの負担が軽い。',color=dim,fontsize=11)
    fig.text(.055,.077,'ビット減少率は40 RB・DM-RS 2で32スロット送る場合を基準に計算。依頼・返送の消費資源、復号失敗、他車の利用は含まない。',color=dim,fontsize=11)
    save(fig,'comparison.png')
def second():
    d=pd.read_csv('test60_trials.csv.gz')
    u=d[d.name=='normal'].copy()
    x=u[u.request].copy()
    ratio=np.hypot(x.Ax,x.Ay)/np.maximum(1.,np.hypot(x.Ax-40,x.Ay))
    fig=page()
    fig.text(.055,.85,'107 回の依頼のうち、29 回を半分のスロット数に短縮',fontsize=23)
    fig.text(.055,.796,'縦位置の不確かさが 0.30 m 以下で、推定距離比が 3 以上のとき、Bに軽量の観測を依頼する。',color=dim,fontsize=13)
    ax=fig.add_axes([.092,.177,.504,.514])
    ax.axvspan(.01,.30,ymin=(3-1)/10,ymax=1,color='#DDF4EC')
    ax.axvline(.3,ls=':',color=teal);ax.axhline(3,ls=':',color=teal)
    for k,c,mark in [('pluss',blue,'o'),('lights',teal,'^')]:
        ids=x.branch==k
        ax.scatter(x.sx[ids],ratio[ids],s=44,alpha=.8,c=c,marker=mark,edgecolors='white',linewidths=.55)
    ax.set(xscale='log',xlim=(.01,4),ylim=(1,11),yticks=[1,2,3,5,7,9,11])
    ax.set_xticks([.01,.03,.1,.3,1,3],['0.01','0.03','0.1','0.3','1','3'])
    ax.set_xlabel('縦位置の局所的な不確かさ（m、対数目盛）',labelpad=8)
    ax.set_ylabel('Aからの推定距離 / Bからの推定距離',labelpad=9)
    for s in ['top','right']: ax.spines[s].set_visible(False)
    for s in ['left','bottom']: ax.spines[s].set_color(grid)
    ax.grid(axis='y',color=grid,alpha=.65); ax.set_axisbelow(True)
    ax.text(.015,9.8,'軽量の範囲',color=teal,fontsize=13)
    fig.text(.657,.638,'▲  軽量    29 回',fontsize=17,color=teal)
    fig.text(.657,.582,'40 RB　8 スロット　DM-RS 2',fontsize=13)
    fig.text(.657,.537,'歩行 11 / 11　静止 18 / 18',fontsize=12,color=dim)
    fig.text(.657,.429,'●  標準    78 回',fontsize=17,color=blue)
    fig.text(.657,.373,'40 RB　16 スロット　DM-RS 3',fontsize=13)
    fig.text(.657,.328,'歩行 15 / 15　静止 42 / 46',fontsize=12,color=dim)
    fig.text(.657,.284,'人なし 17 回のうち誤警報 0 回',fontsize=12,color=dim)
    fig.text(.055,.053,'残り181回はAのみで終了。距離比は前車Bから見た角度の変化しやすさを近似する。歩行・静止の真値は採点にのみ使用した。',color=dim,fontsize=11)
    save(fig,'controller.png')
if __name__=='__main__': first();second()
