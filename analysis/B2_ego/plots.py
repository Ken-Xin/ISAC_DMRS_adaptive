"""Render the audited ISAC-R-13 tables. Requires matplotlib, numpy, pandas."""
import os
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt, font_manager as fm
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd

root=Path(__file__).resolve().parent
font=Path(os.environ.get('ISAC_JP_FONT','/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc'))
if not font.is_file():font=Path('/System/Library/Fonts/Supplemental/Arial Unicode.ttf')
fm.fontManager.addfont(str(font))
plt.rcParams.update({'font.family':fm.FontProperties(fname=str(font)).get_name(),
    'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,
    'axes.spines.bottom':False,'xtick.major.size':0,'ytick.major.size':0,
    'text.color':'#122f45','axes.labelcolor':'#30475b','xtick.color':'#314d62','ytick.color':'#314d62','axes.unicode_minus':False})
cmap=LinearSegmentedColormap.from_list('teal',['#eef4f6','#b5e5df','#56c0b1','#148582','#005350'])
orange=LinearSegmentedColormap.from_list('coral',['#f5f4f0','#ffd9af','#ea875b','#b1441e'])
speeds=[40,60,80,100]
ms=[4,8,12,16,20,30,40,50]
colors=['#007f79','#e07235','#394c99','#9b407b']
s=pd.read_csv(root/'B2_screen.csv')
assert len(s)==32
def head(fig,title,subtitle):
    fig.text(.052,.948,'ISAC-R-13      /      B2     •     MONOSTATIC     /     DM-RS  3',size=10,color='#00766e')
    fig.text(.052,.884,title,size=22)
    fig.text(.052,.837,subtitle,size=11.5,color='#48657a')
def panel(fig,x,y,t):
    fig.text(x,y,t,size=14.2)
def heat(ax,key,cm,hi,dec=0):
    a=s.pivot(index='speedKmh',columns='durationMs',values=key).loc[speeds,ms].to_numpy()*100
    ax.imshow(a,vmin=0,vmax=hi,cmap=cm,aspect='auto')
    ax.set_xticks(np.arange(len(ms)),ms)
    ax.set_yticks(np.arange(len(speeds)),[f'{v} km/h' for v in speeds])
    ax.set_xlabel('観測時間  (ms)',labelpad=6)
    ax.tick_params(pad=6)
    ax.set_xticks(np.arange(-.5,len(ms),1),minor=True)
    ax.set_yticks(np.arange(-.5,len(speeds),1),minor=True)
    ax.grid(which='minor',color='white',linewidth=2)
    ax.tick_params(which='minor',length=0)
    for i,j in np.ndindex(a.shape):
        x=a[i,j]
        ax.text(j,i,f'{x:.{dec}f}',va='center',ha='center',color='white' if x/hi>=.68 else '#15374c',fontsize=11.8)
def curves(ax,key):
    for i,v in enumerate(speeds):
        a=s[s.speedKmh==v].sort_values('durationMs')
        ax.plot(a.durationMs,100*a[key],lw=1.8,marker=['o','s','^','D'][i],
            color=colors[i],label=f'{v} km/h',ms=8.5-i*1.5,mec='white',mew=.6,
            ls=['-','--','-.',':'][i],alpha=.92)
    ax.set_xticks(ms)
    ax.set_xlim(2.5,51.5)
    ax.set_ylim(-5,105)
    ax.set_yticks(range(0,101,25))
    ax.yaxis.set_major_formatter(PercentFormatter(100,0))
    ax.grid(axis='y',color='#dbe4e9')
    ax.set_axisbelow(True)
    ax.set_xlabel('観測時間  (ms)',labelpad=6)
    ax.legend(loc='lower right',framealpha=.93,edgecolor='white',fontsize=9,handlelength=3.8)
def save(fig,stem):
    fig.savefig(root/(stem+'.png'),dpi=160,facecolor='white')
    plt.close(fig)

fig=plt.figure(figsize=(14,9))
head(fig,'観測時間と車速による歩行者の検出率','歩行者 1.5 m/s・自車と同方向  ｜  ガードレールあり  ｜  自車速で静止クラッタを抑圧  ｜  各条件で歩行者あり・なし各20試行')
panel(fig,.051,.767,'最終検出率  Pd  (%)')
heat(fig.add_axes([.108,.534,.355,.204]),'pd',cmap,100)
panel(fig,.541,.767,'最終検出率の推移')
curves(fig.add_axes([.586,.534,.366,.204]),'pd')
panel(fig,.051,.405,'閾値判定前の歩行者候補出現率  (%)')
heat(fig.add_axes([.108,.171,.355,.204]),'candidateRate',cmap,100)
panel(fig,.541,.405,'歩行者がいないときの誤警報率  Pfa  (%)')
heat(fig.add_axes([.597,.171,.355,.204]),'pfa',orange,max(5,s.pfa.max()*100))
fig.text(.052,.054,'歩行者の距離・方向・ドップラーに合い、柵と重複しない候補が閾値を超えたら検出。各条件で1試行は5ポイント。折れ線の重なりは左上の数値を参照。',size=10.3,color='#48657a')
save(fig,'B2_screen')

v=pd.read_csv(root/'B2_validation.csv')
d=pd.read_csv(root/'B2_peak_replay.csv')
fig=plt.figure(figsize=(14,8.5))
head(fig,'12 ms と 16 ms で何が変わったか','左は初回20試行の最大ピークを再計算。右は車速ごとに選んだ観測時間で、新たな80試行だけを集計。')
panel(fig,.051,.738,'最大ピークのドップラー誤差  (Hz)')
ax=fig.add_axes([.117,.259,.350,.414])
ax.axhspan(-25,25,color='#d9f2e9')
ax.axhline(0,c='#509d8b',lw=.75)
for j,(t,col) in enumerate([(12,'#ce5628'),(16,'#087477')]):
    for i,speed in enumerate(speeds):
        a=d[(d.speed==speed)&(d.durationMs==t)].errorHz.to_numpy()
        assert len(a)==20
        pos=i-.165+j*.33
        ax.scatter(pos+np.linspace(-.081,.081,len(a)),a,s=23,alpha=.67,color=col,edgecolor='none',label=f'{t} ms' if i==0 else None)
        ax.plot([pos-.092,pos+.092],[np.median(a)]*2,c=col,lw=2)
ax.set_xlim(-.5,3.5)
ax.set_ylim(min(-55,d.errorHz.min()-8),max(30,d.errorHz.max()+8))
ax.set_yticks([-50,-25,0,25])
ax.set_xticks(range(4),speeds)
ax.set_xlabel('車速  (km/h)',labelpad=9)
ax.legend(loc='upper center',frameon=False,ncol=2)
ax.grid(axis='y',lw=.5,color='#b6ccce')
ax.set_axisbelow(True)
panel(fig,.54,.738,'追加試行の検出率と誤警報率')
ax=fig.add_axes([.55,.259,.409,.414])
ax.set_xlim(0,1);ax.set_ylim(0,1);ax.axis('off')
for x,lab in zip([.115,.342,.58,.863],['車速','観測時間','最終検出','誤警報']):
    ax.text(x,.925,lab,ha='center',va='center',fontsize=12)
for i,speed in enumerate(speeds):
    a=v[(v.speedKmh==speed)&(v.stage=='new')].iloc[0]
    y=.755-i*.201
    ax.axhline(y+.098,c='#c6d8dc',lw=.8)
    for x,lab in zip([.115,.342],[f'{int(speed)} km/h',f'{int(a.durationMs)} ms']):
        ax.text(x,y,lab,ha='center',va='center',fontsize=12)
    for x,k,col in [(.58,'nMatched','#007469'),(.863,'nAlarm','#a64c24')]:
        ax.text(x,y+.019,f'{int(a[k])}/80',ha='center',va='center',fontsize=14,color=col)
        ax.text(x,y-.046,f'{100*a[k]/80:g}%',ha='center',va='center',fontsize=10,color=col)
ax.axhline(.054,c='#c6d8dc',lw=.8)
fig.text(.059,.139,'緑の帯はドップラーの許容範囲（±25 Hz）。点は各試行、短い横線は中央値。',size=10,color='#48657a')
fig.text(.547,.139,'閾値は初回の校正値に固定。各車速で歩行者あり・なし各80試行。',size=10,color='#48657a')
fig.text(.055,.068,'40〜80 km/h は初回で誤警報がなく検出率が最大の最短時間を選択。100 km/h は両立せず、同じ 16 ms で比較。',size=11,color='#30475b')
save(fig,'B2_validation')

