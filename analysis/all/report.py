"""Build the ISAC-R-13 report from the new CSV files. See README.md."""
from pathlib import Path
import os, re
import pandas as pd
import numpy as np
import fitz
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.cidfonts import UnicodeCIDFont

OUT=Path(__file__).resolve().parent
file=OUT/'ISAC-R-13_full.pdf'
read=lambda name:pd.read_csv(OUT/(name+'.csv'))
data=read('all_settings')
ref=read('reference')
mono=data.query("background=='full' and method=='mono'")
coop=data.query("background=='full' and method=='jointProjection'")
valid=ref.query("purpose=='検証' and background=='full' and method in ['mono','jointProjection']")
pa=read('paired')
eff=read('factors')
policy=read('policies').set_index('policy')
comm=read('communication')
margin=read('margin_test')
actions=read('margin_per_scene')
assert len(data)==1799 and len(comm)==316
assert policy.loc['mono_fixed','hits']==151 and policy.loc['joint_fixed','hits']==155
assert margin.query("group=='validation' and dmrs==3 and q==.95 and shift==0 and penalty==0 and rule=='margin'").hits.item()==217
fontpath=Path(os.environ.get('ISAC_JP_FONT','/System/Library/Fonts/Supplemental/Arial Unicode.ttf'))
if fontpath.is_file():
    JP='JP'
    fm.registerFont(TTFont(JP,str(fontpath)))
else:
    JP='HeiseiKakuGo-W5'
    fm.registerFont(UnicodeCIDFont(JP))
W,H=A4
L=37
R=W-L
S=R-L
P=Canvas(str(file),pagesize=A4,pageCompression=1,invariant=1)
P.setTitle('ISAC-R-13 | 単独観測と協力観測の比較 | 全4段階の分析と制御案')
P.setAuthor('ISAC-R-13  /  Mac 1 + Mac 2')
N='#142C42'; INK='#1C3549'; TEAL='#00786D'; TEAL2='#139684'; BLUE='#3869AC'
FADE='#587186'; GREY='#E0E8EC'; SUB='#F2F6F8'; PALE='#E7F6F2'; RED='#BB4830'
ROSE='#FDF0E9'; WH='#FFFFFF'; GOLD='#D59234'
cs=lambda s: HexColor(s)
def box(x,y,w,h,col):
    P.setFillColor(cs(col)); P.rect(x,H-y-h,w,h,stroke=0,fill=1)
def ln(x,y,x2,y2,col=GREY,width=.6):
    P.setStrokeColor(cs(col)); P.setLineWidth(width); P.line(x,H-y,x2,H-y2)
def dot(x,y,r,col,edge=None):
    P.setFillColor(cs(col)); P.setStrokeColor(cs(edge or col)); P.setLineWidth(1.3)
    P.circle(x,H-y,r,fill=1,stroke=bool(edge))
def runs(t,b):
    return [(g,('Helvetica-Bold' if b else 'Helvetica') if g.isascii() else JP)
        for g in re.findall('[\\x00-\\x7f]+|[^\\x00-\\x7f]+',str(t))]
def tw(t,n,b=False):
    return sum(fm.stringWidth(g,f,n) for g,f in runs(t,b))
def tx(x,y,t,n=10,col=INK,b=False,align='l',cap=None):
    w=tw(t,n,b)
    if cap and w>cap:
        if cap/w<.82: print('narrow',round(cap/w,2),str(t)[:55])
        n*=cap/w;w=cap
    x-=w*{'c':.5,'r':1,'l':0}[align]
    if x<L-3 or x+w>R+3: print('overflow',round(x,1),round(x+w,1),str(t)[:60])
    P.setFillColor(cs(col))
    for g,f in runs(t,b):
        P.setFont(f,n)
        P.drawString(x,H-y,g)
        if b and f==JP:
            P.drawString(x+.23,H-y,g)
        x+=fm.stringWidth(g,f,n)
def lineitems(y,items,n=10,dy=16,col=INK,x=L,cap=S):
    for i,t in enumerate(items):tx(x,y+i*dy,t,n,col,cap=cap)
def hdr(num,theme,title,lead):
    P.bookmarkPage(str(num))
    P.addOutlineEntry(title,str(num))
    box(L,26,26,3,TEAL)
    tx(L,46,'ISAC-R-13    /    STAGES  1 – 4',9,TEAL,True)
    tx(R,46,f'{num:02d}    /    '+theme,9,FADE,True,'r')
    tx(L,82,title,21.6,N,True,cap=S)
    tx(L,105,lead,10.5,FADE,cap=S)
    ln(L,119,R,119)
    ln(L,798,R,798)
    tx(L,816,'2026.12.17     /     Mac 1 + Mac 2     /     M01–M45     /     研究メモ・採用判断前',8,FADE)
    tx(R,816,f'{num:02d}    /    13',8.7,N,True,'r')
def sec(y,label):
    box(L,y-10,3,12,TEAL)
    tx(L+10,y,label,12,N,True,cap=S-10)
def note(y,title,lines,warning=False):
    box(L,y,S,38+len(lines)*15,ROSE if warning else PALE)
    box(L,y,2.4,38+len(lines)*15,RED if warning else TEAL)
    tx(L+11,y+18,title,10.7,RED if warning else TEAL,True,cap=S-22)
    lineitems(y+36,lines,9.5,15,INK,L+11,S-22)
def tbl(y,widths,cols,rows,h=23,sz=9.5,align=None,marks=None):
    widths=np.array(widths)*S/sum(widths)
    align=align or ['l']+['c']*(len(cols)-1)
    marks=marks or {}
    for i,row in enumerate([cols]+rows):
        assert len(row)==len(widths)
        x=L
        shade=marks.get(i-1,SUB if i%2==0 else WH)
        box(L,y,S,h,N if i==0 else shade)
        for j,(s,width) in enumerate(zip(row,widths)):
            col=WH if i==0 else INK
            if isinstance(s,tuple):s,col=s
            a=align[j]
            tx(x+{'l':6,'c':width/2,'r':width-6}[a],y+h*.50+sz*.34,s,sz if i else sz-.25,col,
               i==0 or j==0,a,cap=width-(11 if a!='c' else 5))
            x+=width
        y+=h
    ln(L,y,R,y)
    return y
def done():P.showPage()
def signed(n,dec=1):
    return f'{n:+.{dec}f}' if n else f'{0:.{dec}f}'
def pct(p):return f'{p*100:.2f}'
def idxval(frame,conditions,col):
    return frame.query(conditions)[col].item()
groups={'A2':'開放路','B2':'防護柵','C4':'トラック','D4':'壁','E4':'対向車','F2':'交差点','G4':'駐車車両'}

def perc(x):return str(round(100*x))
def marks(n):return {j:PALE for j in n}
def cards(items,y=137):
    for i,(label,value,sub,col) in enumerate(items):
        w=(S-16)/3;x=L+i*(w+8)
        box(x,y,w,75,PALE if col==TEAL else SUB)
        tx(x+9,y+17,label,9,FADE,cap=w-18)
        tx(x+9,y+43,value,21,col,True,cap=w-18)
        tx(x+9,y+62,sub,8.6,INK,cap=w-18)
def chartbar(y,labels,vs,vs2,subtitle):
    x0=L+114;dx=300
    for i in range(5):
        x=x0+i*dx/4;ln(x,y+9,x,y+34*len(labels),GREY,.6)
        tx(x,y+2,str(25*i),8,FADE,False,'c')
    tx(R,y+2,subtitle,8.7,FADE,False,'r')
    for i,(s,v,w) in enumerate(zip(labels,vs,vs2)):
        yy=y+24+i*34
        tx(L,yy+2,s,10,N,True,cap=108)
        for a,dy,col in [(v,-9,BLUE),(w,0,TEAL)]:
            if a>0:box(x0,yy+dy,a/100*dx,6.5,col)
            else:dot(x0,yy+dy+3,1.7,col)
        tx(R-55,yy+2,str(v),10,BLUE,True,'r');tx(R-34,yy+2,'→',9,FADE,False,'c')
        tx(R-6,yy+2,str(w),10,TEAL,True,'r')
# 01
hdr(1,'FINDINGS','歩行者を検出するために、どの車が送信すべきか','5.9 GHz NR sidelink  ｜  Mac 1・2の全45件を再集計  ｜  受信車を固定した20 msの比較')
cards([('単独観測を継続','21.57%','151 / 700 件　誤警報 7 / 700',BLUE),
       ('毎回、他車が送信','22.14%','155 / 700 件　誤警報 11 / 700',N),
       ('背景と配置で送信車を選択','31.00%','217 / 700 件　誤警報 7 / 700',TEAL)])
sec(242,'常時協力で得た66件と失った62件')
dot(389,239,3,BLUE);tx(397,242,'単独',8.8)
dot(444,239,3,TEAL);tx(452,242,'協力・共同射影',8.8)
e=pa[pa.set=='validation']
chartbar(268,[s+'   '+groups[s] for s in e.scene],[round(v*100) for v in e.pd0],[round(v*100) for v in e.pd1],'検出率（%）')
note(520,'提案候補　協力による改善幅と、切り替え後の検出のしやすさを両方予測する',[
 '同じ位置関係でも、A2では協力が有効で、壁のあるD4では逆効果だった。背景を考慮した選択式は',
 'A2だけで協力し、残りの6場面では単独を継続した。常時協力の62件の取りこぼしを避けた。'])
sec(619,'今回の数字が示す範囲')
lineitems(642,[
 '各場面で歩行者あり100試行、なし100試行。各群を等しく重み付けした。この頁は40 RB、DM-RS 3、',
 '毎スロット送信で比較した。両方式は同じ時刻に観測を始め、選択式は保存済みの成績を切り替えた。',
 '単独との差は常時協力で +0.57ポイント（95%区間 −1.86～+3.00）、選択式で +9.43（+8.14～+10.71）。'],9.5,16)
note(699,'改善のすべてがA2に集中している',[
 '選択式は結果を見てから作った探索案。区間は固定した7場面での試行のばらつきだけを含む。',
 'B・C・F・Gの強い背景での見逃し、協力要求の遅延、実環境での通信保証は未解決。'],True)
done()
# 02
hdr(2,'STAGE 1    /    ALL SCENES','単独観測の24場面を一枚で比べる','表の値は検出率（%）。青緑が濃いほど高い。各列は左の条件だけを変え、背景反射と遮蔽を有効にした。')
f=mono[mono.stage==1].copy()
f['key']=f.apply(lambda x:f'{x.slots}-{x.dmrs}' if x.rb==40 and x.spacing==1 else f'r{x.rb}' if x.spacing==1 else f's{x.spacing}',axis=1)
hp=f.pivot(index=['scene','id','link'],columns='key',values='pd')
keys=['1-3','8-3','40-2','40-3','40-4','100-3','100-4','r20','r30','s2','s4']
w=(S-110)/len(keys)
for j,(label,k1,k2) in enumerate([('観測窓とDM-RS数',0,7),('RB数',7,9),('間隔',9,11)]):
    x=L+110+k1*w;box(x,135,(k2-k1)*w-1,17,[N,BLUE,TEAL][j]);tx(x+(k2-k1)*w/2,147,label,8,WH,True,'c')
for h,x in [('場面',L),('実験',L+38),('送受',L+77)]:tx(x,167,h,8.7,N,True)
for k,h in enumerate(['0.5/3','4/3','20/2','20/3','20/4','50/3','50/4','20','30','2','4']):
    tx(L+110+(k+.5)*w,167,h,8.6,TEAL if k==3 else N,True,'c')
y=175
for i,((s,mid,link),r) in enumerate(hp.iterrows()):
    if i and s[1]=='1':y+=3
    box(L,y,109,16.5,SUB if i%2==0 else WH)
    tx(L+3,y+11.7,s,9.2,N,True);tx(L+38,y+11.7,mid,8.7,FADE);tx(L+78,y+11.7,link,8.9)
    for j,k in enumerate(keys):
        v=round(100*r[k]);color=('#F1F4F7' if not v else '#D5F1EA' if v<25 else '#A1DBCD' if v<50 else '#458C89' if v<80 else '#006F67')
        x=L+110+j*w;box(x,y,w-1,16.5,color);tx(x+w/2,y+11.7,v,8.5,WH if v>=50 else FADE if not v else N,True,'c')
    y+=17.4
lineitems(636,['「20/3」は20 ms、DM-RS 3。RBと間隔の列は20 ms・DM-RS 3の基準から変更した。AAはAが送受信、',
 'BBはBが送受信。A～Gの位置・車速は実験ごとに異なる。全16設定の内訳は all_settings.csv に収録。'],9.1,15,FADE)
note(675,'反射物の有無と距離で、結果の読み方が変わる',[
 'B・C・F・Gの12場面では16設定すべてで検出0件。D2・D3は歩行者が近く、壁の鏡面点が壁外にある。',
 'Eは単独観測で早く飽和し、4 ms時点ではDM-RS追加の余地がある。Aでは長い観測窓の効果が大きい。',
 'D1とA1、D4とA2は単独の16設定でスコアまで一致した。独立した再現例としては数えられない。'])
done()
# 03
hdr(3,'STAGES  2 – 4    /    PAIRED COMPARISONS','同じ受信車のまま送信車を替えた結果','リンク名は送信車、受信車の順。AAからBAへ替える場合はAが受信し続け、Bが送信を担当する。')
rows=[]
for r in pa.itertuples():
    label={'select':'選定','validation':'検証','extra':'補足'}[r.set]
    rows.append([label+' '+r.scene, f'{r.fromID:02d} / {r.toID:02d}',r.fromLink+'→'+r.toLink,perc(r.pd0),perc(r.pd1),
                 int(r.gained),int(r.lost),signed(100*r.delta,0),f'{perc(r.fa0)} / {perc(r.fa1)}'])
tbl(138,[75,61,70,42,42,46,46,50,65],['区分','M番号','送受','単独','協力','救済','損失','純増','誤警報'],rows,19.6,9,marks={0:PALE,7:PALE,10:ROSE,11:ROSE,14:SUB})
lineitems(531,['単独・協力は各100件の検出数。救済は協力だけで検出、損失は単独だけで検出した件数。誤警報は単独 / 協力。',
 '基準はDM-RS 3・40 RB・間隔1・20 ms。M45のみ車間のA1。M42～M45は同じID内の方向を対応付けた。'],9,15,FADE)
sec(582,'A1では受信車によって結論が逆転する')
lineitems(604,[
 '遠いAで受信（M01・M36）　単独の見逃し87件のうち82件を救済。受信電力は理論上 +10.26 dB。',
 '近いBで受信（M42）　単独100件、協力93件。理論上 −10.37 dB。補足4比較のHolm補正後は p=0.0625。',
 '車間（M45）　99件対99件。救済・損失は各1件で、同じ試行がすべて成功したわけではない。'],9.6,18)
note(667,'比較に加えたい方式　近い車が単独で検出し、その結果を共有する',[
 'M42のBBは100件、M36のBAは95件。Aでの再観測に価値があるかは、Bの結果がAに届くまでの',
 '時間、通信失敗、位置誤差を含めて判断する。両車の単独結果を共有する処理は今回の対象外。'])
lineitems(760,['検証7比較でA2・D4・E4の符号は両側の対応検定で有意（Holm補正後 p<0.001）。独立道路への外挿は保留。'],8.9,14,FADE)
done()

# 04
hdr(4,'WAVEFORM    /    TRADE-OFFS','どのパラメータが効いたか','単独24場面を等しく集計。基準はDM-RS 3、40 RB、毎スロット、20 ms。差と区間はパーセントポイント。')
rows=[]
for k,l in [('z040.3','基準'),('z040.2','DM-RS 2'),('z040.4','DM-RS 4'),('r20','20 RB'),('r30','30 RB'),('s2','2スロット間隔'),('s4','4スロット間隔'),('z001.3','0.5 ms'),('z008.3','4 ms'),('z100.3','50 ms'),('z100.4','50 ms・DM-RS 4')]:
    r=eff[(eff.scope=='mono24')&(eff.k==k)].iloc[0]
    rows.append([l,str(r.hits),pct(r.pd),signed(r.delta*100,2),f'{r.lo*100:.2f} ～ {r.hi*100:.2f}' if r.delta else '基準',pct(r.pfa),int(r.meanRBslots)])
tbl(138,[119,51,63,54,108,62,63],['変更','検出数','検出率 %','差','差の95%区間','誤警報 %','RB×回'],rows,21.2,9.1,marks=marks([0,2,9]))
lineitems(412,['分母は各2,400。区間は同一seedの試行番号を束ねたペア・ブートストラップ。校正しきい値は固定。'],8.9,14,FADE)
sec(445,'計画書の選び方を再現したところ、群別の調整は共通設定を下回った')
labels=[('mono_fixed','単独・基準'),('mono_shared_all','単独・共通（DM-RS 4）'),('mono_group_all','単独・群別'),('transfer_group_all','単独群別の設定を協力に転用'),('joint_fixed','協力・基準（共同射影）'),('coop_shared_all','協力・共通（DM-RS 4・共同）'),('coop_group_all','協力・群別（方式も選択）')]
rr=[]
for k,label in labels:
    r=policy.loc[k]
    rr.append([label,int(r.hits),pct(r.pd),int(r.alarms),f'{r.meanMs:.1f}',f'{r.meanRBslots:.0f}',f'{r.rmseM:.2f}'])
tbl(462,[193,49,61,48,46,61,62],['検証7場面','検出','検出率 %','誤警報','ms','RB×回','誤差 m'],rr,19.5,9,marks=marks([1,5]))
lineitems(636,[
 '選定7場面の基準から誤警報の悪化が1ポイント以内で、20 ms以下の最大検出率を選ぶ。並んだ場合は短い窓、',
 '少ないRB×回、少ないDM-RSを優先。誤差は検出成功時のみの経路長RMSE。正解がゼロの場面は集計に入らない。'],8.9,15,FADE)
note(677,'設定間の差には消費資源の差も含まれる',[
 '単独の群別設定ではA・D・Eに30 RBが選ばれ、A2とD4は26件から14件に減った。全候補が0件の',
 '場面では最短の窓を選びやすい。50 ms・DM-RS 4固定の単独は検証242/700件だが、20 ms基準の',
 '2.5倍の送信エネルギーを使う。送信間隔を4倍にすると、同じ観測時間に使うエネルギーは1/4。'],True)
done()
# 05
hdr(5,'SPEED    /    DOPPLER','速度に対する谷は、周波数の探索刻みと整合する','縦軸は検出率（%）。A1・AA、歩行者は静止。M39・M01・M40・M41で配置と乱数を共通にし、車速だけを変えた。')
sp=read('speed')
for ix,(dur,top) in enumerate([(20,'20 ms'),(50,'50 ms')]):
    x0=L+ix*269; y0=163
    tx(x0,y0-14,top,12,N,True)
    for v in [0,20,40,60,80]:
        y=y0+149-v*1.83;ln(x0+20,y,x0+238,y,GREY,.6);tx(x0+14,y+3,str(v),8,FADE,False,'r')
    for dm,col in [(2,FADE),(3,BLUE),(4,TEAL)]:
        pts=sp[(sp.ms==dur)&(sp.dmrs==dm)].sort_values('speed')
        prev=None
        for pt in pts.itertuples():
            x=x0+31+65*(pt.speed-30)/10;y=y0+149-pt.pd*183
            if prev:ln(prev[0],prev[1],x,y,col,1.7)
            dot(x,y,3.5,col,WH);prev=(x,y)
            if dm==2:tx(x,y0+164,str(pt.speed),8.5,FADE,False,'c')
    tx(x0+238,343,'km/h',8.5,FADE,False,'r')
for i,(dm,col) in enumerate([(2,FADE),(3,BLUE),(4,TEAL)]):
    dot(L+9+83*i,344,3,col);tx(L+16+83*i,347,'DM-RS '+str(dm),8.5,col,True)
sec(381,'50 ms・DM-RS 3の周波数ずれと、保存されたスコアの比較')
rows=[]
for r in sp.query('ms==50 and dmrs==3').itertuples():
    rows.append([int(r.speed),f'{r.doppler:.2f}',f'{r.gapHz:.2f}',f'{r.loss25DB:.2f}',f'{r.strongQdb:.2f}',f'{r.loss5DB:.2f}',perc(r.pd)+'%'])
tbl(399,[54,89,78,80,74,86,55],['km/h','真値 Hz','ずれ Hz','予測 dB','観測 dB','5 Hz時 dB','検出率'],rows,21.5,9.3,marks={1:ROSE})
lineitems(524,[
 '予測値は等間隔のN回送信を足す際の電力損失。スロット間隔をT、最寄り格子との周波数差をδとおく。',
 '損失（dB）= 20 log10 | sinc(NTδ) / sinc(Tδ) |　　T = 0.5 ms、N = 100、sinc(x) = sin(πx)/(πx)。',
 '観測値は反射電力上位25試行で、候補スコアを真値テンプレートでの歩行者単独出力で割った比の中央値。',
 '雑音、遅延、方向のずれも含む。5 Hz列は周波数起因の計算値で、検出率を再測定した値ではない。'],9.3,17)
note(605,'40 km/hは真の信号が弱いのか',[
 '真値位置でのSCNRは30、40、50、60 km/hで13.79、14.68、14.27、13.89 dB。40 km/hの値が',
 '最も高いのに検出率は最低だった。50 msでの周波数分解能の目安は20 Hz。25 Hz刻みではずれが',
 '大きくなり得る。OFDMの格子ずれによるピーク低下は先行研究でも報告される［4］。'])
lineitems(721,[
 '次の検証　同じ受信波で25・10・5 Hz、または粗探索後の局所補間を比較する。探索点の増加で最大雑音も',
 '変わるため、各方式でしきい値を独立に再校正する。格子を細かくしても物理的な分解能は変わらない。'],9.5,16)
done()
# 06
hdr(6,'RECEIVER    /    PROJECTION','直達波を消すと、歩行者の反射まで消える場合がある','4本の受信アンテナで同じ信号を4通りに処理。数値は検出率 / 誤警報率（%）。右3列は歩行者電力の残存率。')
q=ref[(ref.background=='full')&(ref.method!='mono')];rows=[]
for i in [36,25,37,26,38,27,32,28,33,29,34,30,35,31,42,43,44,45]:
    t=q[q.id==f'M{i}'].set_index('method');wj=t.loc['jointProjection']
    methods=['none','delayLS','spatialNull','jointProjection']
    rows.append([f'M{i}  {wj.scene}  {wj.link}']+[f'{perc(t.loc[k,"pd"])} / {perc(t.loc[k,"pfa"])}' for k in methods]+[f'{t.loc[k,"pRetained"]*100:.1f}' for k in methods[1:]])
tbl(137,[102,62,58,58,62,56,56,59],['M・場面・方向','抑圧なし','遅延LS','空間','共同','LS %','空間 %','共同 %'],rows,17.8,8.8,marks={0:PALE,1:PALE,8:ROSE,9:ROSE,14:PALE,17:ROSE})
lineitems(493,['空間は空間ヌル、共同は遅延・ドップラー・空間の共同射影。数値100.0は丸め値。M45は車間配置。'],8.8,15,FADE)
sec(527,'どの方向で直達波と歩行者が似ているか')
lineitems(549,[
 'A1・BA　受信方向余弦の差が0.116。空間ヌルでは歩行者電力が約15%まで減り、検出率は35%。',
 'A1・AB　同じ2台で逆方向にすると方向差が0.379に開く。約91%を保ち、検出率は95%になる。',
 'E4・AB　超過経路長は2.23 m。40 RBで c/B は約20.8 m。周波数方向だけのLSでは歩行者の波まで',
 '直達波として引きやすい。共同射影では時間・方向の差を利用でき、電力94.7%を維持した。'],9.5,17)
note(635,'独立した計算で、電力残存率をどこまで説明できたか',[
 '一つの直達波テンプレートへの射影では、歩行者の残存率は 1 − |正規化した内積|² になる。時刻、',
 '周波数、4素子の位相から別実装で計算した残存率と、全1,799設定の保存値の最大差は0.027ポイント未満。',
 '直達波の向きとタイミングは既知。100 dB級の抑圧量には理想的な差し引きが含まれ、実車への外挿は困難。'])
lineitems(753,['共同射影が常に最多とはいえない。E2の空間ヌルは54%だが誤警報7%。方式比較では誤警報の違いが残る。'],9,14,FADE)
done()

# 07
hdr(7,'BACKGROUND    /    ABLATIONS','検出率0%には複数の原因がある','歩行者を残し、背景物の反射と遮蔽だけを切り替えた。各列でしきい値を校正し直したときの検出率（%）。')
rows=[]
fails=read('failure').set_index('nick')
for i,m in [(2,'M'),(37,'J'),(9,'M'),(26,'J'),(3,'M'),(38,'J'),(10,'M'),(27,'J'),(43,'M'),(11,'M'),(28,'J'),(13,'M'),(30,'J'),(7,'M'),(35,'J'),(31,'J')]:
    block=ref[(ref.id==f'M{i:02d}')&(ref.method==('mono' if m=='M' else 'jointProjection'))].set_index('background')
    r=block.loc['full'];loss=fails.loc[r.id+r.scene+r.link+m]
    rows.append([r.id+' '+r.scene+' '+r.link]+[perc(block.loc[k,'pd']) if k in block.index else '–' for k in ['none','reflection','shadow','full']]+
            [int(loss.missing),int(loss.below),f'{loss.aucMax:.3f}'])
tbl(138,[101,57,58,58,58,60,66,62],['実験・方向','なし','反射のみ','遮蔽のみ','両方*','候補なし','閾値以下','AUC'],rows,19.4,8.8,marks={4:ROSE,7:ROSE,10:ROSE,12:ROSE})
lineitems(487,['* 両方はfull条件。B・Dは反射だけを追加。候補なしと閾値以下はfullでの見逃しの内訳。候補は真値との対応付け後。',
 'AUCは全域最大スコアの歩行者あり・なしの順位比較。0.5付近では最大値だけで両者を区別しづらい。'],8.8,15,FADE)
sec(539,'全域の最大スコアを使うと、強い反射の影響が別の場所にも及ぶ')
lineitems(562,[
 'C2・BB　真値でのSCNRは22.4 dB。全100試行に候補があり、最強の候補さえ閾値の20.7 dB下だった。',
 'D4・BA　95件に候補あり。壁が入ると検出率92%から0%。AAでは鏡面点が壁外、BAでは壁面の約20 m。',
 'F2・BA　遮蔽だけなら100%。反射だけで0%。背景車の反射を下げられるかが次の焦点になる。',
 'C4・BBとG1・BB　遮蔽だけでも0%。反射を消せても、観測位置や遮蔽物による損失が残る。'],9.3,17)
note(641,'例外　B1では遅延LSと狭い帯域の組み合わせが効いた',[
 '40→30→20 RBで検出率は6→12→30%、誤警報率は1→0→0%。40対20 RBの差は+24ポイント、',
 '95%区間は+16～+33。B2の同じ20 RBでは0%。B1だけの効果で、通信も24.08から11.01 Mbpsに下がる。',
 '柵の位置による残留電力と、帯域ごとに異なるスコア・閾値を別々に調べたい。'])
lineitems(753,['候補や真のSCNRを使った診断は事後分析に限る。AUCは存在の識別に関する指標で、位置の正解率とは異なる。'],9,13,FADE)
done()
# 08
hdr(8,'COMMUNICATION    /    DM-RS','対向車ではDM-RS 3が通信と検出を両立した','40 RB・20 ms・毎スロット送信。歩行者あり各4,000 TB。共同射影は通信復号後に適用される。')
rows=[]
joint=read('joint_outcome')
for i in [25,33,29]:
    for d in [2,3,4]:
        r=comm[(comm.id==f'M{i}')&(comm.rb==40)&(comm.slots==40)&(comm.spacing==1)&(comm.dmrs==d)].iloc[0]
        v=joint[(joint.id==r.id)&(joint.targetMbps==20)&(joint.setting==f'z040.{d}')].iloc[0]
        rows.append([r.scene,d,f'{r.tbs:,}',f'{r.nFailed:,}',f'{100*r.bler:.3f}',f'{r.goodputMbps:.2f}',int(v.hits),int(v.goodputPass),int(v.sensedAndPassed)])
tbl(137,[49,59,61,56,68,65,47,55,62],['場面','DM-RS','TBS bit','失敗TB','BLER %','Mbps','検出','通信達成','同時達成'],rows,21.5,9.1,marks=marks([4,7]))
lineitems(369,['通信達成は20 ms内のgoodputが仮の目標20 Mbps以上。検出・通信達成・同時達成の分母は各100試行。',
 'MCS 10（表2、16QAM）、初回送信、1層。SCIのCRC失敗は全通信記録で0件。単独観測の通信は未計測。'],9,15,FADE)
sec(424,'40 km/hと60 km/hで、同程度の受信電力に揃えるとどうなるか')
tbl(440,[166,102,102,102],['初回TB-BLER（%）','DM-RS 2','DM-RS 3','DM-RS 4'],[
 ['E2　各車40 km/h','44.05','5.43','70.16'],['E4　各車60 km/h','43.90','5.49','69.30']],21,9.4)
lineitems(522,[
 '50 msの送信を直達波SNR 0.02 dB幅で区切り、両場面にある区間のBLERを等重みで平均した。使用TBは',
 'DM-RSごとにE2が10,000、E4が7,000。平均SNRは両者とも約4.03 dB。速度の独立な因果効果は未同定。',
 '送受間距離が約80 mのE以外は約40 m、SNRは約10 dBでTBエラーが観測されなかった。E2・E4の直達波',
 'ドップラー約437・655 Hzは基準経路に追従して除かれる。高移動度の周波数分散を扱う研究［2］と条件が違う。'],9.2,17)
note(606,'未解明　なぜDM-RS 4で失敗が最多になるか',[
 '歩行者なしのE4でもBLERは49.50 / 6.50 / 74.93%。実効符号化率は0.6446 / 0.6421 / 0.6479。',
 'シンボル位置、使用RE数、TBS、チャネル推定と復号が同時に変わる。歩行者の有無では説明しにくい。',
 '静止した直達波＋AWGNでSNRを掃引し、真値、既定推定［9］、平均幅固定を比較して原因を切り分ける。'],True)
lineitems(723,[
 'E4のDM-RS 3でも平均BLERは6.625%。20 Mbpsを超えた98試行と検出63試行の共通部分が61試行。',
 '通信目標を置く場合、検出率70%だけを見てDM-RS 4を選ぶと、同時達成は0件になる。'],9.4,16)
done()
# 09
hdr(9,'AUDIT    /    ASSUMPTIONS','実装と設計を照合して確認できたこと','ISAC-R-13のNotion第3～5章、実験計画、両Macのソーススナップショットと結果ファイルを照合した。')
cards([('実験と受信条件','45 / 410','Mac 1 は203条件、Mac 2 は207条件',N),
       ('受信処理・窓ごとの設定','1,799','評価359,800行、校正179,900行',TEAL),
       ('保存された通信記録','1,700,000','間隔比較などの再利用を含む',BLUE)])
sec(242,'一致した範囲と、まだ検証が必要な範囲')
tbl(259,[98,182,244],['参照箇所','検証内容','判定・留意点'],[
 ['実行記録','254集計ファイル・全45件完了','保存された53本の.mは全実験と現行で一致'],
 ['§5.1～5.3','座標から距離・速度を独立計算','最大差は経路長6e-13 m未満、周波数3e-8 Hz未満'],
 ['§5.4.1～2','距離積・角度補正・遮蔽を再計算','同一seed内で散乱係数を消すと電力差の誤差は1e-12 dB未満'],
 ['§5.4.2','車両5点と面の法線','送受両方から見える面のみ。大型車専用の実測値は未使用'],
 ['§5.4.3','柵の平均電力積分を照合','4,096点対65,536点で差0.000002 dB未満。絶対強度は仮定'],
 ['§5.4.4','鏡像法と有限壁の範囲','Dの単独では反射点が範囲外。D1・D4の協力時は壁内'],
 ['§5.6～5.8','4方式の歩行者電力保持率','独立計算と整合。直接波の理想同期、単独の自己干渉除去を仮定'],
 ['§5.9','試行から検出・誤警報・RMSEを再計算','保存値と一致。BLER・goodputも通信行から照合'],
 ['高速版','fast/scoreFastDrive.m','時刻0からの窓のみ。横断後・左折中・回復時間は未評価']
],22,8.4)
sec(511,'誤警報率1%を保証できるか')
lineitems(534,[
 '校正用の歩行者なし100件を小さい順に並べ、99番目を超えたときに検出する。連続・交換可能なら、',
 '次の値が上回る確率は校正を繰り返した平均で 2/101 ≈ 1.98%。100番目なら 1/101 ≈ 0.99%［8］。',
 '実データでは全設定の誤警報率平均1.61%、最大9%。校正最大値に変えると平均0.83%。単独の検証7場面は',
 '検出151→137件、誤警報7→3件。0/100件でもWilson 95%区間の上限は約3.7%。'],9.4,16.5)
note(614,'リスクが大きいのは、学習時のしきい値を異なる道路に転用する場合',[
 'C2からC4へ固定すると、誤警報は単独0→98%、共同射影0→47%。検証7場面合計でも単独7→102件、',
 '共同射影11→58件に増えた。場面ごとの最新の背景校正が得られる前提は、独立に検証する必要がある。'],True)
lineitems(714,[
 '実行条件は1 W・40 m直達波を10 dBとする基準雑音で −59.91 dBm。290 K・NF 7 dB・14.4 MHzの熱雑音は',
 '−95.39 dBm。差は約35.5 dBで、帯域を替えても基準の帯域内雑音は一定。絶対的な検出距離は未校正。',
 'MATLABのバッチ起動に失敗したため、保存データと別実装で照合。波形からの全処理再現は未実施。'],9.1,15.5,FADE)
done()

# 10
hdr(10,'EXPLORATORY POLICY    /    TRANSMITTER CHOICE','提案　他車に送信を頼む価値を事前に見積もる','位置情報と歩行者なしの背景統計だけで選ぶ。対象の正解座標、検出成否、真の信号電力は入力から除いた。')
sec(149,'1　道路上の探索領域で、単独と協力の予想スコアを比べる')
lineitems(172,[
 '全場面で道路座標 x=45～75 m、y=2～8 m、高さ1.5 mの217点を共通に仮定。送受信車の初期位置から、',
 '各点までの距離の積と送受方向の角度を計算し、点散乱モデルで平均受信電力を求める。'],9.4,16)
box(L,205,S,72,SUB)
tx(L+11,225,'M(a) = median  10 log10 [ 4 × Npilot × P(a, q) / Q95(a) ]',13,N,True)
lineitems(245,['a は送信車の選択、q は領域内の仮の歩行者位置。Npilotは観測中のDM-RS総RE数、4は受信素子数。',
 'Q95 は各方式で歩行者なしの校正100件から得た全域最大スコアの95%点。検出判定の閾値とは別に使う。'],9.2,15,INK,L+11,S-22)
sec(306,'2　協力の見込みが単独より3 dBを超えて高く、協力の値が0 dBを超えたら切り替える')
rows=[]
for r in actions[(actions.group=='validation')&(actions.dmrs==3)&(actions['shift']==0)&(actions['quantile']==.95)&(actions.penalty==0)].itertuples():
    rows.append([r.scene, signed(r.monoMargin),signed(r.coopMargin),signed(r.delta),'協力' if r.choose=='J' else '単独',perc(r.pd)+'%',perc(r.pfa)+'%'])
tbl(321,[65,78,78,71,66,67,70],['場面','単独 dB','協力 dB','差 dB','選択','検出率','誤警報率'],rows,19.6,9.4,marks=marks([0]))
lineitems(496,['C4は改善見込みが+12.7 dBでも、協力時の予想値が−35.5 dB。改善後に検出できそうかを確認して依頼を見送る。'],9,14,FADE)
sec(525,'3　同じ評価データの試行ごとに、選んだ送信車の成績を読み出す')
rows=[]
for key,label in [('mono','常時単独'),('joint','常時協力'),('geometry','距離と角度だけ'),('gain','背景を加え、改善幅だけ判定'),('margin','改善幅と切替後の値で判定')]:
    r=margin[(margin.group=='validation')&(margin.dmrs==3)&(margin['shift']==0)&(margin.q==.95)&(margin.penalty==0)&(margin.rule==key)].iloc[0]
    rows.append([label,f'{r.nCoop}/7',int(r.hits),int(r.alarms),int(r.gain),int(r.lost)])
tbl(542,[183,78,63,65,64,65],['仮の規則','協力場面','検出','誤警報','救済','損失'],rows,18.9,9.2,marks=marks([4]))
note(676,'探索的な再集計。前提は双方の背景統計が事前にあること',[
 '領域を前後に5・10 mずらしても選択は同じ。位置、領域、3 dB・0 dBは今回の暫定値。回折や遮蔽、',
 '投影損失を明示的に入れていないため、真の検出確率の予報ではない。観測領域を道路地図から決め、',
 '通信で受け取った背景情報が古い場合も含め、未使用の道路で比較する。'],True)
done()
# 11
hdr(11,'RESEARCH DESIGN    /    NEXT EXPERIMENT','次の実験で、協調制御の価値をどう確かめるか','研究仮説　通信で共有した背景情報を使うと、位置だけで決める方式よりも無効な協力を抑えられる。')
sec(149,'通信品質を条件に加えると、検出率だけで選んだ波形の順位が変わる')
rows=[]
lr=read('link_rule');lr=lr[lr.group=='validation']
for d,label in [('2','DM-RS 2'),('3','DM-RS 3'),('4','DM-RS 4'),('adapt','弱い回線3、強い回線4')]:
    t=lr[lr.dmrs.astype(str)==d].set_index('thresholdMbps')
    rows.append([label,t.hits.iloc[0],t.alarms.iloc[0]]+[int(t.loc[n,'simultaneous']) for n in [10,20,22,24]])
tbl(169,[158,53,58,62,62,62,62],['協力・共同射影で固定','検出','誤警報','10 Mbps','20 Mbps','22 Mbps','24 Mbps'],rows,21,9.1,marks=marks([1,3]))
lineitems(293,[
 '右4列は検出と各通信目標をともに満たした件数 / 700。便宜上、約4 dBと約10 dBの間を7 dBで分けた。',
 '20 Mbpsでは固定3から5件増えたが、すべてA2。5対0件の対応検定は両側 p=0.0625。24 Mbpsでは逆転。',
 '第10頁の送信車選択と、この表の波形選択は別の試算。単独時に通信測定がなく、統合制御は未検証。'],9.3,16)
sec(362,'実験順と、結論を保留する条件')
tbl(381,[104,218,198],['優先順','追加する対照','ここで確認すること'],[
 ['1　受信機','A1の25 / 10 / 5 Hzと局所補間','速度の谷が残るか。閾値は各方式で再校正'],
 ['2　通信','E2・E4の静止LOS、真値推定、SNR掃引','DM-RS 4のBLER悪化を再現できるか'],
 ['3　背景','C2・D4・F2の局所検出、背景差し引き','同じ誤警報率で候補が検出に変わるか'],
 ['4　未使用配置','車間距離、壁端、柵強度、遮蔽、別seed','正解の位置や反射強度を渡さずに再現するか'],
 ['5　通信の効果','共有なし・位置のみ・背景共有・古い情報','遅延、欠損、通信量を差し引いて有効か'],
 ['6　実用比較','近い車の検出結果を共有・固定協力・提案','同じ締切・総エネルギー・占有資源で比較']
],24,8.7)
sec(579,'卒論の主評価は「期限内に正しく検出して伝えられた割合」に置く')
lineitems(602,[
 '時刻tで候補領域と確信度を受け取る。締切までに単独継続、他車送信、他車の検出結果の受信のどれが',
 '最も見逃しを減らせるかを予測する。最低goodput・BLER上限・誤警報率・通信費用を全方式に課す。',
 '時計は最初の観測から進める。協力依頼・応答、次の送信機会、復号処理までを時間に含める。'],9.4,16)
note(670,'採用判断の前に',[
 '20 ms・1%・20 Mbpsは比較用の例。許容値を事前に固定し、有望な条件で独立した校正と評価を増やす。',
 'Notion §5.9.4の候補は各1万窓。遮蔽のある道路と新しい車速を含む軌跡単位で区間を出す。',
 '既存レーダーや結果共有との優劣、実車での安全性、学術的な新規性はこのデータからは決められない。'])
done()
# 12
hdr(12,'APPENDIX    /    INTERACTIONS','同じパラメータでも、効果が変わる場面はどこか','数値は検出率（%）。それぞれ20 ms・40 RB・DM-RS 3・毎スロットの基準から1項目だけ変更した。')
fr=read('interaction')
labels=[('A2 単独','M08','mono'),('A2 共同','M25','jointProjection'),('E4 共同','M29','jointProjection'),('A1 共同','M36','jointProjection'),('E2 共同','M33','jointProjection'),('B1 遅延LS','M37','delayLS'),('B2 遅延LS','M26','delayLS')]
rows=[]
for label,tag,method in labels:
    t=data[(data.id==tag)&(data.method==method)&(data.background=='full')]
    rows.append([label,tag]+[perc(t[(t.dmrs==d)&(t.rb==rb)&(t.spacing==s)&(t.slots==n)].pd.item()) for d,rb,s,n in
      [(3,40,1,40),(3,40,1,100),(3,20,1,40),(3,40,4,40),(4,40,1,40)]])
tbl(139,[107,45,61,72,68,74,73],['対象','実験','基準','50 ms','20 RB','間隔4','DM-RS 4'],rows,21,9.4,marks=marks([1,2,5]))
sec(337,'効果の差を直接計算する')
lineitems(359,['例えば、観測を20 msから50 msへ延ばすと、E4の協力観測は+25ポイント、A2の協力観測は−1ポイント。',
 '延長の効果はE4で26ポイント大きい。選定側のE2とA1でも差は+23ポイントだった。'],9.4,16)
rows=[]
for i,j,key0,text1,text2 in [(8,25,'50ms','A2 単独 − A2 共同','50 ms'),(29,25,'50ms','E4 共同 − A2 共同','50 ms'),
     (33,36,'50ms','E2 共同 − A1 共同','50 ms'),(29,25,'20RB','E4 共同 − A2 共同','20 RB'),(29,25,'spacing4','E4 共同 − A2 共同','間隔4'),
     (29,25,'DMRS4','E4 共同 − A2 共同','DM-RS 4'),(37,26,'20RB','B1 LS − B2 LS','20 RB')]:
    r=fr[(fr.idA==i)&(fr.idB==j)&(fr.action==key0)].iloc[0]
    rows.append([text1,text2,signed(r.changeA*100,0),signed(r.changeB*100,0),signed(r.interaction*100,0),f'{r.lo*100:.0f} ～ {r.hi*100:.0f}'])
tbl(394,[156,76,58,58,55,97],['前者と後者','変更','前者','後者','差','差の95%区間'],rows,20,9.2,marks=marks([1,2,6]))
lineitems(572,['単位はポイント。試行番号をまとめて再抽出。比較は事後に選び、多重性は未補正。16件の差の一覧は interaction.csv。'],8.8,14,FADE)
note(597,'B1で帯域を狭めると、なぜ検出率が上がったのか',[
 '遅延LSで40→20 RBに変えると、有限な歩行者候補スコアの中央値は3.86 dB下がった。校正閾値は',
 'それを上回る8.69 dB低下し、中央値と閾値の差が−5.97から−1.13 dBに縮まった。歩行者電力の',
 '保持率は96.5%から82.0%に低下した。候補数も100→90件に変化しており、帯域一般への外挿は控える。'])
lineitems(720,[
 '設計上の含意　A2の協力では20 msで既に92%に達するため延長の余地が小さい。E4では延長の余地がある。',
 '同一時間で送信回数を減らす場合と、送信回数を保って観測を延ばす場合を分けて再実験すると、',
 '送信エネルギー増加による効果と、周波数の識別能力向上による効果を切り分けられる。'],9.2,16)
done()
# 13
hdr(13,'EVIDENCE    /    REFERENCES','先行研究はどこまで今回の結果を支持するか','英語タイトルから文献に移動できる。手法や傾向の照合と、同じ条件での数値再現を区別した。')
sources=[
 ('3GPP TR 38.901 V19.3.0, §7.9.2.1  —  Study on channel model for frequencies from 0.5 to 100 GHz',
 'ETSI / 3GPP 技術報告、2026年。表1・5と式9～14。人 −1.37 dBsm、3.94 dBの変動、車両の面別係数を照合。',
 'トラックへの流用と面の可視判定、柵の強度は研究上の仮定。規格全体のチャネルを再現したものとは区別する。',
 'https://www.etsi.org/deliver/etsi_tr/138900_138999/138901/19.03.00_60/tr_138901v190300p.pdf#page=118'),
 ('Impact of the DMRS Pattern on NR V2X Sidelink Communications',
 'Lusvarghi, Coll-Perales & Gozalvez, IEEE VTC-Fall 2024。移動度・MCS別のBLERとTBサイズの関係を比較。',
 '相対速度のあるV2Vチャネルで高密度パターンが役立つ条件を示す。今回のEの順位を直接支持する根拠にはならない。',
 'https://uwicore.umh.es/files/paper/2024_internacional/VTC2024Fall_LinkLevel_Final.pdf'),
 ('Performance Characterization of Joint Communication and Sensing With Beyond 5G NR-V2X Sidelink',
 'Decarliほか、IEEE Transactions on Vehicular Technology 73(7), 2024。帯域・観測数・測距精度の関係。',
 '帯域とともに雑音電力も変わる条件と、帯域内雑音を一定にした今回の比較は区別が必要。測距精度と検出率も異なる。',
 'https://iris.cnr.it/retrieve/b5af0841-f2ce-4748-a209-b2dd0dd0edfc/Performance_Characterization_of_Joint_Communication_and_Sensing_With_Beyond_5G_NR-V2X_Sidelink.pdf'),
 ('ISAC-Enabled OFDM Radar: ICI and Off-Grid Effect Suppression via Signal Reconstruction',
 'Suほか、IEEE Transactions on Vehicular Technology 75(2), 2026。公開抄録を参照。DOI 10.1109/TVT.2025.3606218。',
 '遅延・ドップラーが格子に乗らないとピークが低下する点と整合。今回の速度別結果は第5頁で独立に計算した。',
 'https://doi.org/10.1109/TVT.2025.3606218'),
 ('ISAC-Enabled NR-V2X PC5 Sidelink with Direct-Path Cancellation for Vehicular Bistatic Sensing',
 'Ali, Kim & Nauman, Applied Sciences 16(23), 11576, 2026。直達波抑圧量と目的信号の損失を別々に評価。',
 '単一参照LSの中央値は抑圧21.93 dB、目的波損失0.196 dB。異なる参照・配置のため本研究の絶対値とは比較できない。',
 'https://doi.org/10.3390/app162311576'),
 ('Bistatic V2V Sensing via 5G NR Sidelink DM-RS Phase Reconfiguration: Range-Domain Null Steering with Low Communication Cost',
 'Imaniほか、ICT 2026、pp.54–55、抄録を参照。ガードレールや大型車が弱い目標を隠す問題を扱う。',
 '強い背景下の課題は共通。送信側の複数ポートを使う方式で、今回の1ポートでの性能や柵の+20 dBを裏付けない。',
 'https://doi.org/10.1109/ICT70370.2026.11594793'),
 ('Performance Investigation of Sensing Modes for Integrated Sensing and Communication (ISAC)',
 'Liuほか、APCC 2025。送受信点と物標の距離に依存する観測範囲を含め、6種類のセンシング形態を比較。',
 '観測形態の選択には先行例がある。車間で背景統計を共有する追加価値と、既存の選択法との差を検証する必要がある。',
 'https://www.ieice.org/publications/proceedings/bin/pdf_link.php?fname=W2-3-2.pdf&iconf=APCC&lang=E&number=W2-3-2&vol=97&year=2025'),
 ('Design-based conformal prediction',
 'Survey Methodology, Statistics Canada, 2023。有限標本における分位点の順位補正を参照。',
 '第9頁の予測確率は同一分布で交換可能な次の1件についての値。異なる環境に閾値を移すと、この前提が崩れる。',
 'https://www150.statcan.gc.ca/n1/en/pub/12-001-x/2023002/article/00007-eng.pdf'),
 ('nrChannelEstimate — Practical channel estimation',
 'MathWorks 5G Toolbox公式関数資料。復号側の既定の事前平均と雑音推定の仕様を確認。',
 '本実装はCDMLengths=[1 1]を指定。推定値と真値を比較し、DM-RSパターン別の推定誤差を実測する必要がある。',
 'https://www.mathworks.com/help/5g/ref/nrchannelestimate.html')]
for i,(title,c1,c2,url) in enumerate(sources):
    y=145+i*68
    tx(L,y,f'[{i+1}]',9.6,TEAL,True)
    tx(L+21,y,title,8.65,BLUE,True,cap=S-22)
    P.linkURL(url,(L+19,H-y-3,R,H-y+11),relative=0,thickness=0)
    lineitems(y+17,[c1,c2],8.45,14,INK,L+21,S-22)
    ln(L,y+44,R,y+44)
tx(L,765,'データ　ISAC-R-13 / results / Mac1・Mac2　　解析　analysis/all　　コード・再集計表の対応は同梱READMEを参照。',8.6,FADE,cap=S)
done()
P.save()
with fitz.open(file) as doc:
    assert len(doc)==13 and len(doc[-1].get_links())==9
    print(file.name,len(doc),'pages',file.stat().st_size,'bytes')

