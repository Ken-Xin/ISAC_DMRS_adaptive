"""Render the fixed 16 Dec 2026 ISAC-R-13 findings from analyzed CSVs. Use reportlab and PyMuPDF."""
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
file=OUT/'ISAC-R-13_report.pdf'
read=lambda name:pd.read_csv(OUT/(name+'.csv'))
data=read('all_settings')
ref=read('reference')
mono=data.query("background=='full' and method=='mono'")
coop=data.query("background=='full' and method=='jointProjection'")
valid=ref.query("purpose=='検証' and background=='full' and method in ['mono','jointProjection']")
pa=read('paired_cooperation')
eff=read('factor_contrasts')
policy=read('policy_mean')
comm=read('communication')
assert len(data)==909 and len(mono)==384 and len(coop)==112
assert pa.gained.sum()==66 and pa.lost.sum()==62 and pa.both.sum()==89
assert comm.query("scene=='E4' and rb==40 and slots==40 and spacing==1").nFailed.tolist()==[1990,265,2957]
assert tuple(policy.query("method=='mono'").matched)==(151,161,124,161,124)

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
P.setTitle('ISAC-R-13 | 単独観測と協力観測の比較 | 段階1・2')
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
    tx(L,46,'ISAC-R-13    /    STAGES  1 + 2',9,TEAL,True)
    tx(R,46,f'{num:02d}    /    '+theme,9,FADE,True,'r')
    tx(L,82,title,21.6,N,True,cap=S)
    tx(L,105,lead,10.5,FADE,cap=S)
    ln(L,119,R,119)
    ln(L,798,R,798)
    tx(L,816,'2026.12.16     /     Mac 1 + Mac 2     /     M01–M31     /     研究メモ・採用判断前',8,FADE)
    tx(R,816,f'{num:02d}    /    09',8.7,N,True,'r')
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
# 01
hdr(1,'RESULTS','協力観測で歩行者の見逃しは減るか','受信車と観測時間20 msを揃えて送信車を変更。A2で66件を補い、D4とE4で計62件を失った。')
for i,(label,value,sub,col) in enumerate([
    ('単独での検出率','21.57%','151 / 700　誤警報率 1.00%',BLUE),
    ('協力での検出率','22.14%','155 / 700　誤警報率 1.57%',TEAL),
    ('純増（ポイント）','+0.57','95%区間  −1.86 ～ +3.00',N)]):
    x=L+i*(S+8)/3
    box(x,136,(S-16)/3,77,SUB if i!=1 else PALE)
    tx(x+10,153,label,9,FADE)
    tx(x+10,180,value,22,col,True)
    tx(x+10,201,sub,8.6,INK,cap=(S-16)/3-20)
sec(243,'検証7場面の検出率と、同じ試行での得失')
dot(309,240,3.6,BLUE);tx(318,243,'単独',8.8)
dot(354,240,3.6,TEAL);tx(363,243,'協力（共同射影）',8.8)
tx(R,243,'各100試行',8.8,FADE,False,'r')
x0=L+116;dx=193
for i in range(5):
    x=x0+i*dx/4
    ln(x,278,x,478,GREY,.55)
    tx(x,269,str(i*25)+'%',8,FADE,False,'c')
for x,s in [(L,'場面'),(L+74,'送受信'),(L+345,'単独'),(L+385,'協力'),(L+435,'補えた'),(L+490,'失った')]:
    tx(x,269,s,8.5,FADE,False,'l' if x==L else 'c')
for i,r in enumerate(pa.itertuples()):
    s=r.scene
    v=valid[valid.scene==s]
    y=292+i*29
    tx(L,y+3,s,10,N,True);tx(L+22,y+3,groups[s],8.5,INK,cap=38)
    tx(L+77,y+3,'→'.join(v.link),8.4,FADE,False,'c')
    xx=x0+r.pd0*dx;xx2=x0+r.pd1*dx
    if xx==xx2:dot(xx,y,5.2,WH,BLUE);dot(xx,y,2.9,TEAL)
    else:
        ln(xx,y,xx2,y,'#A0B5BE',2.7);dot(xx,y,4.1,BLUE);dot(xx2,y,4.1,TEAL)
    for x,num,col in [(345,round(r.pd0*100),BLUE),(385,round(r.pd1*100),TEAL),
                       (435,r.gained,TEAL if r.gained else FADE),(490,r.lost,RED if r.lost else FADE)]:
        tx(L+x,y+3,str(num)+('%' if x<400 else ''),9.7,col,True,'c')
ln(L,483,R,483)
lineitems(501,['AAは車Aが送受信、BAは車Bが送信して車Aが受信。補えた件数は協力だけ、失った件数は単独だけで検出した回数。',
               '基準はDM-RS 3シンボル、40 RB、毎スロット送信。誤警報は歩行者がいない別の各100試行で数えた。'],8.6,14,FADE)
sec(550,'平均値に隠れた3場面の違い')
lineitems(573,['A2　単独が見逃した74件のうち66件（89.2%）を協力で検出。歩行者に近い車Bから送る利点が大きい。',
               'D4　単独では壁の反射が生じない配置。送信車を替えると壁の反射が入り、単独の26件をすべて失う。',
               'E4　歩行者に近い車Bの単独観測で99件を検出。対向車Aからの送信に替えると63件に減る。'],9.8,21)
note(649,'研究上の問い　送信車を切り替える前に、その効果を予測できるか',[
    '結果を見てA2だけ協力を選ぶと217/700件（31.0%）。実運用で得られる性能を示す値ではなく、選択の余地を示す参考値。',
    '候補位置・車両間距離・強い背景の有無から切り替えを決め、未使用の道路配置と乱数で検証する価値がある。'])
lineitems(751,['ここで比較したのは同時刻の二つの送信条件。通知後の追加観測、結果の融合、緊急制動までの遅れは次の検証対象。',
              '出典　paired_cooperation.csv  /  reference_trials.csv  /  policy_mean.csv'],8.6,15,FADE)
done()
# 02
hdr(2,'MONOSTATIC','全24場面のどこで波形が効いたか','単独観測の検出率（%）。各セルは歩行者あり100試行。太枠は基準のDM-RS 3・20 ms。')
def rgb(t):
    stops=[(0,(242,246,248)),(25,(173,228,220)),(60,(48,157,151)),(100,(11,68,91))]
    for (a,x),(b,y) in zip(stops,stops[1:]):
        if a<=t<=b:return '#%02x%02x%02x'%tuple(round(i+(j-i)*(t-a)/(b-a)) for i,j in zip(x,y))
keys=[(d,40,1,w) for d in (2,3,4) for w in (1,8,40,100)]+[(3,r,1,40) for r in (20,30)]+[(3,40,i,40) for i in (2,4)]
mat=mono.pivot(index='scene',columns=['dmrs','rb','spacing','slots'],values='nMatched').loc[:,keys]
start=L+64;cw=(S-64)/16;top=179;rh=17.4
for j,count,title in [(0,4,'DM-RS 2  /  ms'),(4,4,'DM-RS 3  /  ms'),(8,4,'DM-RS 4  /  ms'),(12,2,'帯域 RB'),(14,2,'間隔')]:
    box(start+cw*j,134,cw*count-1,19,N if j!=4 else TEAL)
    tx(start+cw*(j+count/2),147,title,8.7,WH,True,'c')
for j,n in enumerate(['0.5','4','20','50']*3+['20','30','2','4']):
    tx(start+cw*(j+.5),170,n,9.2,INK,True,'c')
tx(L,170,'場面',8.5,FADE);tx(L+27,170,'役割',8.5,FADE)
roles={'補足':'補','選定':'選','検証':'検'}
for i,(s,row) in enumerate(mat.iterrows()):
    y=top+i*rh
    role=mono.loc[mono.scene==s,'purpose'].iloc[0]
    tx(L+2,y+11.6,s,9.8,N,True)
    tx(L+34,y+11.6,roles[role],8.5,TEAL if role=='検証' else FADE,role=='検証')
    for j,v in enumerate(row):
        x=start+j*cw
        box(x,y,cw-.7,rh-.5,rgb(v))
        tx(x+(cw-.7)/2,y+11.6,v,8.8,WH if v>=54 else (FADE if v==0 else N),v>=70,'c')
    if i and mat.index[i-1][0]!=s[0]:ln(L,y,R,y,'#A9BCC7',.8)
P.setLineWidth(1.35);P.setStrokeColor(cs(GOLD));P.rect(start+6*cw,H-top-len(mat)*rh,cw-.7,len(mat)*rh,fill=0,stroke=1)
for j in [4,8,12,14]:ln(start+j*cw-.3,154,start+j*cw-.3,top+24*rh,WH,1.5)
tx(L,614,'平均',8.8,N,True)
for j,val in enumerate(mat.mean()):
    tx(start+cw*(j+.5),614,f'{val:.1f}',8.6,TEAL if j==6 else N,True,'c')
ln(L,623,R,623)
lineitems(641,['選＝選定用、検＝検証用、補＝補足。左12列は40 RB・毎スロット送信。右4列はDM-RS 3・20 msで1項目を変更。',
               '帯域20 / 30 / 40 RBは7.2 / 10.8 / 14.4 MHz。送信間隔の単位はスロット（1スロット＝0.5 ms）。'],8.8,14,FADE)
note(677,'12場面では16設定すべてが0件',[
    'B（ガードレール）、C（トラック）、F（交差点）、G（駐車車両）は今回の波形候補だけでは改善を観測できなかった。',
    'D2・D3とEは20 msでほぼ飽和。一方、A2ではDM-RS 4のまま20 msから50 msに延ばすと31%から71%に伸びる。'])
tx(L,773,'Dの単独観測は全場面で壁の鏡面反射点が壁の範囲外。A1とD1、A2とD4が同じ結果になる理由は4ページに示す。',8.6,FADE,cap=S)
done()
# 03
hdr(3,'WAVEFORMS','20 msの範囲なら何を変えるか','24場面平均では、帯域を40 RBに保って毎スロット送信し、DM-RSを3から4へ増やすと約3ポイント上がる。')
sec(148,'基準から1項目を変更したときの検出率')
labels=['DM-RS 2','DM-RS 4','20 RB','30 RB','2スロット間隔','4スロット間隔','観測 0.5 ms','観測 4 ms','観測 50 ms']
rows=[['基準','29.29','0.67','基準','—','—','22.14']]
for label,r,q in zip(labels,eff[eff.method=='mono'].itertuples(),eff[eff.method!='mono'].itertuples()):
    rows.append([label,pct(r.pd),pct(r.pfa),(signed(100*r.delta,2),TEAL if r.delta>0 else RED),
                 f'{r.low*100:+.2f} ～ {r.high*100:+.2f}',f'{r.better} / {r.tied} / {r.worse}',pct(q.pd)])
tbl(164,[99,61,62,54,97,77,69],['設定','単独 Pd','単独 Pfa','単独差','差の95%区間','増 / 同 / 減','協力 Pd'],rows,h=21.5,sz=9.1,marks={0:PALE,2:PALE})
lineitems(417,['Pdは検出率、Pfaは誤警報率（%）。差はポイント。増 / 同 / 減は単独24場面の件数。協力は検証7場面のみの平均。',
               '単独の平均は選定・検証・補足を含むため、協力との直接比較には1ページの同一7場面を使う。'],8.8,15,FADE)
sec(462,'送信回数・観測時間と検出率を一緒に読む')
lineitems(484,['間隔を1から4スロットへ広げると、20 msに送る回数は40回から10回へ、送信エネルギーは20から5 mJへ減る。',
               '50 msへ延ばすと送信エネルギーは20 msの2.5倍。観測時間と積算エネルギーの寄与を分けるには等エネルギー対照が要る。'],9.5,16)
sec(533,'手掛かりが増える時間は、観測する車によって違う')
rows=[]
for s in ['A2','E4']:
    for method,label in [('mono','単独'),('jointProjection','協力')]:
        block=data.query("background=='full' and method==@method and scene==@s and rb==40 and spacing==1")
        vals=[' / '.join(str(block[(block.dmrs==d)&(block.slots==t)].nMatched.item()) for d in [2,3,4]) for t in [1,8,40,100]]
        rows.append([s+'　'+label,*vals])
tbl(547,[90,100,100,105,100],['場面・方式','0.5 ms','4 ms','20 ms','50 ms'],rows,h=21,marks={1:PALE,3:PALE})
tx(L,670,'各セルはDM-RS 2 / 3 / 4の検出率（%）。50 msは補足。時間を延ばしてもA2の協力では20 msを上回らなかった。',8.7,FADE,cap=S)
note(692,'切り替えを考える動機',[
    'A2では単独で50 ms待っても最高71%。協力なら20 ms・DM-RS 2でも91%だった。逆にE4では単独が20 msで99%。',
    '同じ設定を全場面で使った平均だけでは、この優先順位の入れ替わりを捉えにくい。'])
done()
# 04
hdr(4,'CLUTTER','0件だった理由を背景の対照で探る','背景反射と遮蔽を一つずつ切り替え、歩行者が見える条件を調べた。各設定でしきい値を再校正している。')
sec(148,'背景を外すと、検出率はどこまで戻るか')
rows=[]
for s in ['B2','C2','C4','D4','F2','G4']:
    for m in ['mono','jointProjection']:
        t=ref[(ref.scene==s)&(ref.method==m)].set_index('background')
        if not len(t):continue
        r=t.loc['full']
        vals=[str(int(t.loc[g,'nMatched'])) if g in t.index else '—' for g in ['none','reflection','shadow','full']]
        rows.append([s+'  '+('単独' if m=='mono' else '協力'),*vals,int(r.finiteTarget),
                     (f'{r.maxTargetDB:+.1f}',RED if r.maxTargetDB<0 else TEAL)])
tbl(164,[78,67,68,64,62,86,85],['場面','背景なし','反射のみ','遮蔽のみ','全背景','固有候補あり','最大余裕 dB'],rows,h=19.6,sz=9.1,marks={1:PALE,2:PALE,6:PALE})
lineitems(418,['背景4列は検出率（%）。「—」は未設定。右2列は全背景。固有候補は評価時に歩行者だけに対応付けられたピーク。',
   '最大余裕は100試行中の最大の固有候補スコアをしきい値で割り、10 log10で表示。負なら最も強い候補も不合格。'],8.5,14,FADE)
sec(466,'C2とD4は、候補が残ってもしきい値を超えない')
lineitems(488,[
   'C2の単独では全100試行で固有候補があった。トラックの反射を入れると、最も強い候補でもしきい値より20.7 dB低い。',
   'D4の協力では壁の反射点が道路のx＝20 m付近に入る。壁ありのしきい値は壁なしの約2.8万倍（44.5 dB）に達した。',
   'D4の単独では反射点がx＝0～0.56 mにあり、壁の区間4～68 mから外れる。D1も同様で、A1とD1、A2とD4が重なる。'],9.35,17)
sec(561,'C4とG4は遮蔽だけでも厳しい。F2は反射だけで崩れる')
lineitems(584,[
   'C4・G4では送信車を替えても、歩行者から受信車Bへ届く経路が遮られる。遮蔽損失は1区間20 dBの設定。',
   'F2は遮蔽だけなら単独46%、協力100%。反射が入ると両方0%。B2の協力も防護柵を外したときに96%へ戻る。',
   'B3・B4の単独は基準で固有候補自体が0件。しきい値を下げる操作だけで、すべての見逃しを回復することは難しい。'],9.35,17)
note(653,'次の比較では、背景の扱いと送信地点を分ける',[
    'C2・D4・F2で背景ピークを抑える処理や局所的なしきい値を検証する。C4・G4では受信車を替える対照も必要になる。',
    '背景なしの数値は、背景を消した対照での検出率。実際の抑圧処理で得られる改善量は未測定。'])
tx(L,753,'出典　reference.csv  /  miss_diagnosis.csv  /  paired_background.csv。C2は段階1の選定用で、ここでは単独のみ。',8.6,FADE,cap=S)
done()
# 05
hdr(5,'RECEIVER','直達波を消すと歩行者の反射も消えるか','A2では空間ヌル、E4では遅延LSが、歩行者の反射まで大きく削った。共同射影は両場面で反射の大半を残した。')
sec(148,'協力観測の受信処理4方式')
methods=['none','delayLS','spatialNull','jointProjection']
names=['抑圧なし','遅延LS','空間ヌル','共同射影']
rows=[]
for s in ['A2','E4']:
    for m,label in zip(methods,names):
        r=ref.query("scene==@s and method==@m and background=='full'").iloc[0]
        rows.append([s+'  '+label,r.nMatched,r.nAlarm,f'{100*r.faLow:.1f} ～ {100*r.faHigh:.1f}',
                     f'{100*r.pRetained:.1f}',f'{r.scnrDB:.1f}',f'{r.rmseM:.2f}' if r.nMatched else '—'])
tbl(164,[100,51,51,87,82,73,75],['方式','Pd %','Pfa %','Pfa 95%区間','反射残存 %','SCNR dB','RMSE m'],rows,h=21.8,sz=9.25,marks={3:PALE,7:PALE})
lineitems(379,[
    '反射残存は処理後に残る歩行者の電力比。SCNRは真の経路を使って求める診断値。RMSEは検出できた試行の超過経路長誤差。',
    'B2・C4・D4・F2・G4は全背景の16設定×4方式すべてで検出0件。4方式が対象にするのは送信車からの直達波。'],8.6,14,FADE)
sec(426,'なぜA2とE4で効く処理が違うのか')
lineitems(448,[
    'A2の超過経路長は約33.46 m。遅延LSは歩行者の反射を約97%残し、共同射影と同じ92試行で検出した。',
    '空間ヌルは直達波が来る方向を弱める。A2では歩行者の反射も15%ほどしか残らず、検出率は38%となった。',
    'E4の超過経路長は約2.23 m。遅延だけでは直達波に近く、遅延LSは歩行者の電力も約97%削った。',
    '共同射影は遅延・時間変化・アンテナ間の位相を併用する。E4では空間ヌルより9件多く検出したが、',
    '誤警報も0件から2件に増えた。21比較のHolm補正後は p＝0.066。優劣の確定には追加試行が要る。'],9.6,16.6)
sec(550,'位置と周波数の誤差は、検出件数と一緒に読む')
rows=[]
for r in valid.sort_values(['scene','stage']).itertuples():
    if r.nMatched:
        rows.append([r.scene+'  '+r.link,r.nMatched,100-r.nMatched,'往復長' if r.mono else '超過経路長',
                     f'{r.rmseM:.2f}',f'{r.rmseHz:.2f}'])
tbl(564,[90,60,60,112,99,100],['場面','検出','見逃し','長さの定義','長さ RMSE m','周波数 RMSE Hz'],rows,h=20.6,sz=9.2)
lineitems(710,['単独では往復長を2で割ると片道距離。A2は約1.05 m、E4は約0.46 m。協力の超過経路長は片道距離とは別の量。',
              '未検出の誤差は集計対象外。検証7場面の基準でしきい値を超えた曖昧ピークの割合は単独・共同射影ともに0%。',
              '検出は経路長・周波数・方向の許容幅を満たすピークで採点した。実環境での歩行者分類精度は評価対象外。'],8.9,16,FADE)
done()
# 06
hdr(6,'COMMUNICATION','E4でDM-RSを増やすと何を失うか','E4のDM-RS 3から4への変更で、検出は7件増加。正しく届く情報量は毎秒22.48から6.01 Mbitへ約73%減った。')
sec(147,'20 msで通信と検出を同時に比較')
tr=read('tradeoff')
for i,s in enumerate(['A2','E4']):
    l=L+28+264*i;ww=208;yt=191;h=130
    tx(l,174,s+('   開放路・BA' if i==0 else '   対向車・AB'),10,N,True)
    tx(l+ww,174,'検出率（%）',8,FADE,False,'r')
    for j in [0,25,50,75,100]:
        y=yt+h-j*h/100
        ln(l,y,l+ww,y,GREY)
        tx(l-6,y+3,j,7.7,FADE,False,'r')
    for j in [0,5,10,15,20,25]:
        x=l+j*ww/26.5
        ln(x,yt+h,x,yt+h+3,FADE)
        tx(x,yt+h+13,j,8,FADE,False,'c')
    tx(l+ww/2,352,'Goodput  (Mbps)',8.6,FADE,True,'c')
    tt=tr[tr.scene==s]
    offsets=[[(3,15),(-15,7),(-13,-5),(-14,-5),(0,-7),(14,8),(-2,-8)],
             [(0,-8),(-2,-9),(-2,-9),(-14,11),(13,-7),(15,5),(7,10)]][i]
    for j,r in enumerate(tt.itertuples()):
        x=l+r.goodputMbps*ww/26.5;y=yt+h-r.pd*h
        color=(BLUE if i==0 else TEAL) if j<3 else FADE
        dot(x,y,2.95,color if r.nondominated else WH,color)
        dx,dy=offsets[j]
        tx(x+dx,y+dy,['RS2','RS3','RS4','20R','30R','I2','I4'][j],8.15,color,True,'c')
lineitems(371,['RS2～RS4はDM-RSの数、20R・30RはRB数、I2・I4は間隔。基準のRS3から1項目を変更。右上ほど両指標が高い。',
               '塗りつぶしは検出率・goodput・BLER・誤警報率の4指標でパレート最適な点。白抜きは同じ場面に優る設定がある点。'],8.5,14,FADE)
sec(415,'E4の初回TBの復号結果と共同射影の検出率')
rows=[]
for row in comm.query("scene=='E4' and slots==40 and rb==40 and spacing==1").itertuples():
    part=tr[(tr.scene=='E4')&(tr.dmrs==row.dmrs)&(tr.rb==40)&(tr.spacing==1)].iloc[0]
    rows.append([f'DM-RS {row.dmrs}',f'{row.nFailed:,} / {row.nTB:,}', f'{row.bler*100:.3f}',
                 f'{row.blerLow*100:.2f} ～ {row.blerHigh*100:.2f}',f'{row.goodputMbps:.3f}',
                 int(round(part.pd*100)),int(round(part.pfa*100))])
tbl(430,[70,90,65,106,81,52,52],['40 RB','失敗 / TB','BLER %','95%区間','Mbps','Pd %','Pfa %'],rows,h=22,marks={1:PALE},sz=9.3)
lineitems(538,[
    'A2・B2・C4・D4・F2・G4は上の3設定すべてで各0/4,000件の失敗。DM-RS 2 / 3 / 4で25.104 / 24.080 / 23.056 Mbps。',
    'E4のDM-RS 3で20 / 30 / 40 RBにすると、goodputは10.86 / 16.70 / 22.48 Mbps、検出率は25 / 44 / 63%。',
    'DM-RS 3から4では検出13件を得て6件を失った。純増の95%区間は−1～+15ポイント（対応ありの正確検定 p＝0.167）。'],8.95,15)
note(595,'E4の通信エラーは原因の切り分けが必要',[
    '歩行者なしでもBLERは49.50 / 6.50 / 74.93%。SCIの復号失敗は3設定で各0件。歩行者反射だけでは説明できない。',
    'E4は初期間隔80 m・直達SNR約4 dB。他の6場面は40 m・約10 dB。速度の効果と距離の効果が混在する。',
    '速度と距離を独立に変え、同じ受信SNRで理想チャネル推定と現行推定を比べる。符号化やDM-RS位置の影響も調べる。'],True)
lineitems(705,['通信は協力観測のみ。goodputは正しく復号したTBの情報ビット数を無送信時間を含む観測時間で割った値。初回送信を評価。',
               '40 RBのDM-RS 2 / 3 / 4で情報量は12,552 / 12,040 / 11,528 bit、パイロットREは480 / 660 / 900。',
               '直達波抑圧4方式は同じ通信復号を共有。4倍に数えず、同じ試行のTBをまとめて区間を求めた。'],8.8,16,FADE)
tx(L,768,'出典　communication.csv  /  tradeoff.csv  /  paired_parameters.csv',8.3,FADE)
done()
# 07
hdr(7,'TRANSFER','場面別に選んだ波形は別の配置でも効くか','選定7場面で波形を決め、別の7場面で検証した。群別設定は資源を節約したが、検出率が下がり、誤警報が増えた。')
sec(148,'20 ms以内で選定した設定の成績')
rows=[]
for pol,m,label in [('fixed','mono','固定・単独'),('common_single','mono','共通・単独'),
                    ('group_single','mono','群別・単独'),('group_joint','mono','群別同時・単独'),
                    ('fixed','jointProjection','固定・協力'),('common_single','jointProjection','共通・協力'),
                    ('group_single','jointProjection','群別・協力')]:
    q=policy.query('policy==@pol and method==@m').iloc[0]
    rows.append([label,pct(q.pd),pct(q.pfa),f'{q.pfaLow*100:.2f} ～ {q.pfaHigh*100:.2f}',
                 f'{q.ms:.2f}',f'{q.rbTx:.0f}','基準' if m=='mono' and pol=='fixed' else
                 f'{q.deltaVsFixedMono*100:+.2f}  [{q.low*100:+.2f}, {q.high*100:+.2f}]'])
tbl(163,[95,49,46,87,45,51,146],['波形・観測','Pd %','Pfa %','Pfa 95%区間','ms','資源量','検出差 [95%区間]'],rows,h=21.8,sz=8.85,marks={1:PALE,2:ROSE})
lineitems(355,[
    '差は固定・単独からのポイント。資源量はRB数×送信回数の平均。協力でも単独で選んだ波形を使い、受信処理は共同射影。',
    '固定はDM-RS 3、共通はDM-RS 4。群別は1項目の変更、群別同時はDM-RSと時間の組合せも許可。共通は両方で同じ選択。'],8.65,15,FADE)
sec(403,'群別に1項目だけ変えたときの選択と失敗')
det=read('policy_detail').query("policy=='group_single' and method=='mono'")
rows=[]
for r in det.itertuples():
    old=valid.query("method=='mono' and scene==@r.validation").iloc[0]
    rows.append([r.selection+' → '+r.validation,'30 RB・20 ms' if r.rb==30 else '40 RB・0.5 ms',
                 f'{100*r.trainMonoPd:.0f} / {100*r.trainMonoPfa:.0f}',f'{old.nMatched} / {old.nAlarm}',
                 f'{100*r.localPd:.0f} / {100*r.localPfa:.0f}',int(round(100*r.localPd-old.nMatched))])
tbl(417,[80,103,83,95,95,56],['選定 → 検証','波形','選定時','検証・固定','検証・群別','検出差'],rows,
    h=19.7,sz=9.0,marks={0:ROSE,3:ROSE,4:ROSE})
lineitems(592,[
    '各セルは検出率 / 誤警報率（%）。DM-RSは3、毎スロット送信。A・D・Eで帯域を狭めると、検証時の誤警報が各7件になった。',
    'B・C・F・Gは選定時の検出が全候補0件。同率時に短い時間を優先する規則で0.5 msが選ばれたため、成功例には数えられない。'],8.8,15,FADE)
note(631,'選び方自体を見直す',[
    '群別設定は平均の資源量を約66%削減した一方、誤警報率は固定より2.43ポイント上がった。検出差の−27件はA・D・Eで生じた。',
    '全候補0件なら「波形選択を保留」と記録し、背景処理の変更や別の受信地点を試す。場面名だけから波形を決める根拠は弱い。'])
lineitems(725,[
    '選定規則　誤警報率が基準＋1ポイント以内の候補で検出率を最大化。同率なら時間、資源量、DM-RS数の順に小さい方を選択。',
    '共通設定の制約は7場面平均に適用。選定場面と検証場面ではそれぞれに対応する歩行者なしデータでしきい値を校正した。'],8.65,15,FADE)
done()
# 08
hdr(8,'UNCERTAINTY','誤警報率1%をどう検証するか','各場面の誤警報評価は100試行。1件の違いが1ポイントになるため、値の大小と推定の幅を併記した。')
sec(149,'基準設定の誤警報率と、協力による検出率の差')
rows=[]
for r in pa.itertuples():
    v=valid[valid.scene==r.scene].sort_values('stage')
    rates=[f'{q.nAlarm}  [{q.faLow*100:.1f}, {q.faHigh*100:.1f}]' for q in v.itertuples()]
    diff=f'{100*r.delta:+.0f}  [{100*r.ciLow:+.0f}, {100*r.ciHigh:+.0f}]' if r.gained+r.lost else '0  /  不一致なし'
    rows.append([r.scene,*rates,diff,'< 0.001' if r.holmP<.001 else '1.000'])
tbl(163,[60,114,114,144,80],['場面','単独 Pfa %','協力 Pfa %','検出差（ポイント）','補正後 p'],rows,
    h=21.9,sz=9.35,marks={0:PALE,3:ROSE,4:ROSE})
lineitems(357,[
    '誤警報率はWilson 95%区間、検出差は対応付き再抽出の95%区間。検出の差は7場面の正確McNemar検定をHolm補正した。',
    '両方式で0/100の場合、各検出率の95%区間上限は約3.7%。不一致が0件でも母集団での同等性は確定できない。'],8.7,15,FADE)
sec(404,'校正用100件の上から2番目を使うとどうなるか')
lineitems(427,[
    '現行は歩行者なし各100試行の全探索最大値を並べ、昇順99番目をしきい値にする。校正データ内で上回るのは1件。',
    '新しい試行と校正データが交換可能で同値がない場合、新標本が上位2件に入る確率は2/101（約1.98%）。',
    '最大値を使う場合の期待値は1/101（約0.99%）。特定の校正結果で誤警報率1%が保証されるわけではない。'],9.45,16.8)
rows=[]
for s in ['A2','D4','E4']:
    v=valid[valid.scene==s].sort_values('stage')
    vals=[]
    for q in v.itertuples():
        vals.extend([f'{q.nMatched} / {q.nAlarm}',f'{100*q.pdMax:.0f} / {100*q.pfaMax:.0f}'])
    rows.append([s,*vals])
tbl(486,[68,110,110,110,110],['場面','単独・99番','単独・最大','協力・99番','協力・最大'],rows,h=21,sz=9.2)
tx(L,588,'数値は検出率 / 誤警報率（%）。保存済みの各スコアを再判定。最大値に替えてもA2で協力が有利、D4・E4で単独が有利。',8.75,FADE,cap=S)
note(611,'C2のしきい値をそのままC4へ移すと、誤警報が0件から98件に増える',[
    '固定波形の単独観測で確認した感度分析。C4の現地校正では0/100件。C2のしきい値を持ち越すと98/100件で、検出は0件のまま。',
    '背景に合わせた校正が重要。実車で歩行者なしを事前に確保できるか、背景を推定して追従できるかは次の課題になる。'],True)
lineitems(710,[
    '区間は固定した場面・校正値での試行のばらつき。校正し直した場合の変動や道路の選び方による変動は含まない。',
    '共通の乱数を使う場面・方式は同じ試行番号でまとめ、1万回再抽出。24場面の平均差は乱数系列ごとに独立に再抽出した。',
    '出典　paired_cooperation.csv  /  reference.csv  /  policy_detail.csv（frozenPfa）'],8.65,15,FADE)
done()
# 09
hdr(9,'NEXT TESTS','次の実験で確かめること','研究仮説は、強い反射と遮蔽を見分けて、受信処理・観測地点・送信波形の優先順位を変えられるか。')
sec(148,'段階3・4で選択規則を検証する手順')
for i,(num,title,lines) in enumerate([
   ('01','受信処理を先に検証する',[
       'C2・D4・F2で、現行の全探索しきい値、背景推定後の検出、局所しきい値を比較。B3・B4は候補生成も調べる。',
       '正解の歩行者位置は採点だけに使う。探索領域と窓全体の誤警報率をそろえ、背景を誤って歩行者とした件数も数える。']),
   ('02','送信車の選択と受信車の選択を分ける',[
       'A2では候補領域までの距離、D4では壁の鏡面反射の成立、E4では直達波との重なりを切り替えの説明変数にする。',
       'C4・G4で受信車側が遮られる場合は受信地点も変える。基準は常時単独、常時協力、通信制約付きの切り替え。']),
   ('03','通信の条件を満たす波形の中から選ぶ',[
       '要求goodput、許容BLER、誤警報率、待ち時間を先に定め、条件を満たす候補で検出率を比較。満たさない率も報告する。',
       'E4のBLERを距離・速度・受信SNR別に検証。DM-RS配置と情報ビット数を記録し、推定誤差を分離する。'])]):
    y=178+i*75
    tx(L,y,num,13,TEAL,True)
    tx(L+29,y,title,11.1,N,True)
    lineitems(y+19,lines,9.08,15,INK,L+29,S-29)
note(403,'検証データの使い方',[
    '段階3では選定用7場面の協力データで方式を選び、段階4では速度・方向・配置を変えて確認する。',
    '本分析で検証7場面をすでに参照した。ここから作る新しい規則の最終評価は、未使用の配置・乱数・校正データで行う。'])
sec(504,'入力の整合性と再計算の範囲')
tbl(518,[104,137,73,80,119],['担当','対象','実験数','受信条件','生成スロット'],[
    ['Mac 1','段階1・2',15,126,'1,308,000'],['Mac 2','段階1・2',16,135,'1,400,000'],
    ['合計','M01～M31',31,261,'2,708,000']],h=20,sz=9.15,marks={2:PALE})
lineitems(618,[
    '完了記録31件。保存されたMATLABコード53本のハッシュ・R2026b Update 3・UWICOREの版が一致した。',
    '177集計ファイルを対象に校正90,900行、評価181,800行、通信662,000行を照合。方式と窓を含め909行にまとめた。',
    '送信1本・受信4本、5.9 GHz、SCS 30 kHz、MCS 10、基準SNR 10 dB、AWGN。送受信位置を既知とし、単独の直接漏れは除外。',
    '探索の照合幅は経路長±10.41 m、周波数±25 Hz、方向余弦±0.25。Fは旋回前、B4・D5は横断開始直後の最大50 ms。',
    '上記の照合は出力同士の整合性確認。伝搬モデルの実測妥当性、実機の自己干渉、警報までの実時間は別途検証が必要。'],8.9,16)
ln(L,706,R,706)
lineitems(725,['参照　Notion ISAC-R-13（実験1）  /  docs/PLAN.md  /  config/experiments.csv  /  保存済み実行コードと試行記録',
               '主な実装　measureWindow.m、evaluateResults.m、projectDirect.m、tracePaths.m、decodeLink.m',
               '再集計　analysis/stage12/analyze.py     作図　analysis/stage12/report.py     入力　results/ISAC-R-13/Mac1・Mac2'],8.55,15,FADE)
done()
P.save()

# Export individual figures directly from the vector report to keep every number in sync.
pdf=fitz.open(file)
assert len(pdf)==9
for i,name,crop in [(0,'cooperation',(28,60,W-28,526)),(1,'heatmap',(28,60,W-28,665)),
                     (3,'background',(28,60,W-28,441)),(5,'tradeoff',(28,60,W-28,586))]:
    pdf[i].get_pixmap(matrix=fitz.Matrix(3,3),clip=fitz.Rect(crop),alpha=False).save(OUT/(name+'.png'))
print(file.name,len(pdf),'pages')

