from detector import *
import pandas as pd
import matplotlib as mpl
mpl.use('Agg')
from matplotlib import pyplot as plt,font_manager as fm
from matplotlib.colors import LinearSegmentedColormap,Normalize
from matplotlib.patches import FancyBboxPatch
fonts=list(Path('/System/Library/Fonts').glob('ヒラ*角* W4.ttc'))
if fonts:
    fm.fontManager.addfont(str(fonts[0]))
    plt.rcParams['font.family']=fm.FontProperties(fname=str(fonts[0])).get_name()
else:
    plt.rcParams['font.family']='Noto Sans CJK JP'
ink='#122e43'; muted='#476276'; green='#066962'; navy='#195478'; orange='#a74020'
plt.rcParams.update({'axes.unicode_minus':False,'text.color':ink,'axes.labelcolor':ink,'xtick.color':ink,'ytick.color':ink})
def labels(fig,title,sub):
    fig.text(.055,.935,'ISAC-R-13     /     B2・B3      ・      DM-RS  3      /      2026.12.17',fontsize=10,color=green)
    fig.text(.055,.868,title,fontsize=21)
    fig.text(.055,.810,sub,fontsize=12,color=muted)
def chart(ax,values,title,rows,cols,lo=70,hi=100,alarm=False,fmt='d'):
    color=LinearSegmentedColormap.from_list('a',['#f1f6f7','#b4dad6','#00635e'] if not alarm else ['#f8f2ed','#eeceae','#92311a'])
    ax.imshow(values,norm=Normalize(lo,hi),cmap=color,aspect='auto')
    for i in range(values.shape[0]):
        for j in range(values.shape[1]):
            a=values[i,j]
            ax.text(j,i,format(a,fmt),va='center',ha='center',color='white' if (a-lo)/(hi-lo)>.76 else ink,fontsize=12)
    ax.set_xticks(np.arange(len(cols)),cols,fontsize=10)
    ax.set_yticks(np.arange(len(rows)),rows,fontsize=10)
    ax.set_xticks(np.arange(len(cols)+1)-.5,minor=True)
    ax.set_yticks(np.arange(len(rows)+1)-.5,minor=True)
    ax.grid(which='minor',color='white',linewidth=2)
    ax.tick_params(which='both',length=0,pad=6)
    ax.spines[:].set_visible(False)
    ax.set_title(title,loc='left',fontsize=13,pad=13,color=orange if alarm else green)
def plots():
    m=pd.read_csv(DIR/'main_summary.csv')
    o=pd.read_csv(DIR/'offgrid_summary.csv')
    fig=plt.figure(figsize=(13.2,7.5),facecolor='white')
    labels(fig,'歩行・静止を同じ手順で探し、観測時間を切り替える','前車Bで受信。各セルは100試行中の件数。縦軸は車速（km/h）、横軸は観測時間（ms）。')
    def panel(index,df,values,title,cols,**kwargs):
        tmp=df.copy()
        tmp['label']=np.where(tmp.method=='adaptive8','8→16',tmp.ms.astype(str))
        show=tmp.pivot(index='speed',columns='label',values=values)[cols]
        r=index//2; col=index%2
        ax=fig.add_axes([.092+.486*col,.51-.344*r,.382,.203])
        chart(ax,show.to_numpy(),title,show.index,cols,**kwargs)
    cols=['4','8','12','16','20','8→16']
    fixed=m[m.method.isin(['AB','adaptive8'])]
    panel(0,fixed,'static','静止時の成功件数  ｜  固定位置',cols)
    panel(1,fixed,'false_alarm','歩行者なしでの誤警報件数  ｜  固定配置',cols,lo=0,hi=max(3,int(fixed.false_alarm.max())),alarm=True)
    moved=o[o.method.isin(['AB','adaptive8'])]
    panel(2,moved,'static','静止時の成功件数  ｜  位置・高さを変更（近似）',['4','8','16','8→16'])
    panel(3,moved,'walk','歩行時の成功件数  ｜  位置・向き・速度を変更（近似）',['4','8','16','8→16'])
    fig.text(.055,.066,'成功条件は警報あり、平面誤差2 m以内、道路方向速度誤差0.5 m/s以内、横誤差37.5 cm未満。従来の一意検出率とは別集計。',fontsize=10,color=muted)
    fig.text(.055,.029,'下段のみ歩行者の反射を数式で追加。上段と下段は背景を共有し、車速間でも乱数を共有する。誤警報の0件は真の確率ゼロを保証しない。',fontsize=10,color=muted)
    fig.savefig(DIR/'comparison.png',dpi=175)
    plt.close(fig)
if __name__=='__main__': plots()
