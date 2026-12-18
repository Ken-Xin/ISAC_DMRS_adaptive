"""The additional trial, with all reported in-frame stationary estimates."""
from plot_results import *
def positions():
    t=pd.read_csv(BASE/'shift_trials.csv.gz')
    t=t[(t.method=='adaptive8')&(t.scenario=='stop')]
    fig=plt.figure(figsize=(13.2,8),facecolor='white')
    labels(fig,'ガードレールが10 cmずれたときの静止位置の推定','80 km/h ・ 各配置20試行 × 5地点。横軸は後車Aからの前方距離、縦軸は道路中心からの横位置（m）。')
    tags={'nominal':'学習時と同じ柵','moved':'柵が移動、更新なし','recalibrate':'閾値だけ更新','refresh':'背景と閾値を更新'}
    for i,(tag,title) in enumerate(tags.items()):
        a=t[t.experiment==tag]
        if not len(a): continue
        ax=fig.add_axes([.077+.481*(i%2),.503-.354*(i//2),.392,.211])
        axis=a.estX.between(45,67)&a.estY.between(0,4.5)
        ax.axhline(3.125+.1*(tag!='nominal'),c='#768998',lw=2.5)
        for col,z in [(orange,~a.precise),(green,a.precise)]:
            group=a[axis & z & a.above]
            ax.scatter(group.estX,group.estY,c=col,s=35,alpha=.45,edgecolor='none')
        truths=a[['truthX','truthY']].drop_duplicates()
        ax.scatter(truths.truthX,truths.truthY,marker='+',color='#142839',s=135,lw=1.8)
        ax.set_xlim(45,67); ax.set_ylim(0,4.5)
        ax.set_xticks([46,50,54,58,62,66])
        ax.set_yticks([0,1,2,3,4])
        ax.set_axisbelow(True)
        ax.grid(color='#e1e8ed')
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0,pad=5,labelsize=10)
        ax.set_title(title+'　 成功 '+str(a.precise.sum())+'/100',loc='left',fontsize=13,pad=9,color=ink)
        ax.text(.01,-.265,f'警報なし {(~a.above).sum()} 件　 図の範囲外 {(a.above & ~axis).sum()} 件',fontsize=10,color=muted,transform=ax.transAxes)
    from matplotlib.lines import Line2D
    handles=[Line2D([],[],marker='+',ls='',ms=11,mew=1.8,c=ink,label='歩行者の真の位置'),Line2D([],[],lw=2.5,c='#768998',label='ガードレール')]
    handles += [Line2D([],[],marker='o',ls='',ms=7,c=c,label=label) for c,label in [(green,'成功した推定'),(orange,'許容誤差を超えた推定')]]
    fig.legend(handles=handles,ncol=4,frameon=False,loc='lower center',bbox_to_anchor=(.5,.008),fontsize=10)
    fig.savefig(DIR/'localization.png',dpi=170)
    plt.close(fig)
if __name__=='__main__': positions()
