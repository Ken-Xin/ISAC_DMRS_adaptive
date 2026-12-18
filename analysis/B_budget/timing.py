"""Visualize the 16ms deadline experiment from the emitted packet records."""
from figures import *
d=pd.read_csv('test60_deadline4_packets.csv')
fig=page()
fig.text(.055,.85,'6 ms と 8 ms に依頼を判断し、最後の 1 ms を返送に確保',fontsize=23)
fig.text(.055,.792,'探索試験    歩行 96 / 96      静止 94 / 96      誤警報 0 / 96      依頼 114 / 288      平均 10.94 ms（返送枠を含む）',color=dim,fontsize=13)
ax=fig.add_axes([.232,.295,.71,.39])
ax.set(xlim=(0,16),ylim=(-.6,2.6))
ax.set_xticks([0,2,4,6,8,10,12,13,15,16])
ax.set_yticks([2,1,0],['6 ms で軽量を依頼     32 回','6 ms で標準を依頼     67 回','8 ms で追加依頼     15 回'])
ax.set_axisbelow(True)
ax.grid(axis='x',color=grid)
for k in ax.spines: ax.spines[k].set_visible(False)
ax.tick_params(length=0,pad=10)
ax.set_xlabel('観測開始からの時間（ms）',labelpad=8)
for i,(act,label) in enumerate([('l12','DM-RS 2   /   8 スロット'),('four14','DM-RS 4   /   14 スロット'),('four10','DM-RS 4   /   10 スロット')]):
    q=d[d.action==act]
    row=q.iloc[0]
    t=row.request_ms
    end=row.finish_ms
    for left,right,c,n in [(0,t,ink,'A で判断'),(t,t+2,'#965126','依頼'),(t+2,end-1,teal,label),(end-1,end,blue,'返送')]:
        ax.barh(2-i,right-left,left=left,height=.53,color=c)
        ax.text((left+right)/2,2-i,n,color='white',ha='center',va='center',fontsize=10.8)
    if i==2: ax.vlines(6,-.25,.25,color='white',linestyle='dotted')
fig.text(.054,.157,'全て40 RB。6 ms 時点で見送った場合だけ、8 ms で依頼を再検討する。Bを使わない174回はA単独で8または16 ms観測。',fontsize=12)
fig.text(.054,.098,'Aは依頼中も8 msまで観測を続ける。依頼2 ms・返送1 msは想定値で、復号待ちや計算時間を含む実測遅延ではない。',color=dim,fontsize=11)
save(fig,'timing.png')
