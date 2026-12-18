"""Generate scan-friendly tables from the audited ISAC-R-13 CSVs."""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import csv
import json
import math
import os
import re
import pandas as pd
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont

OUT = Path(__file__).resolve().parent
DATA = OUT.parent / 'all'
SOURCE_LINK = 'https://app.notion.com/p/4388fd2101d681138922f57bd9882858'
source = pd.read_csv(DATA / 'all_settings.csv')
contrasts = pd.read_csv(DATA / 'factor_pairs.csv').set_index(['nick','action'])
comm = pd.read_csv(DATA / 'communication.csv')
assert (source['nYes'].eq(100) & source['nNo'].eq(100)).all()
assert (source['pd'].mul(100).round().eq(source['nMatched']) & source['pfa'].mul(100).round().eq(source['nAlarm'])).all()
assert (source['rx']==4).all() and len(source)==1799 and len(comm)==316
KEYS = ['id','job','condition','slots']
assert not comm.duplicated(KEYS).any()
comm_idx = comm.set_index(KEYS)
ROWS = ['scene','speed','layout','link','id','method']
BG = {'full':'背景あり','none':'背景なし','reflection':'反射のみ','shadow':'遮蔽のみ'}
METHOD = {'mono':'単独','none':'抑圧なし','delayLS':'遅延LS','spatialNull':'空間ヌル','jointProjection':'共同射影'}
METHOD_ID = {'mono':'M','none':'N','delayLS':'L','spatialNull':'S','jointProjection':'J'}
LAYOUT = {'front':'前方','between':'車間','opposing':'対向'}
GROUP = {'A':'開放路','B':'ガードレール','C':'トラック','D':'コンクリート壁','E':'対向車','F':'交差点','G':'駐車車両'}
ORDER = {m:i for i,m in enumerate(METHOD)}

@dataclass(frozen=True)
class Setting:
    dmrs:int
    slot:int
    rb:int
    spacing:int

    @property
    def action(self):
        if self.rb!=40:return f'r{self.rb}'
        if self.spacing!=1:return f's{self.spacing}'
        return f'z{self.slot:03d}.{self.dmrs}'

    @property
    def label(self):
        return f'DM-RS {self.dmrs}・{self.slot*0.5:g} ms・{self.rb} RB・間隔{self.spacing}'

    @property
    def short(self):
        if self.rb!=40:return f'{self.rb} RB'
        if self.spacing!=1:return f'間隔{self.spacing}'
        return f'{self.slot*0.5:g} ms・DM-RS {self.dmrs}'

BASE=Setting(3,40,40,1)
SETTINGS=[Setting(d,s,40,1) for s in [1,8,40,100] for d in [2,3,4]] + [
    Setting(3,40,r,1) for r in [20,30]] + [Setting(3,40,40,q) for q in [2,4]]
headers=[('1スロット / 0.5 ms',3),('8スロット / 4 ms',3),('40スロット / 20 ms',3),('100スロット / 50 ms',3),('帯域',2),('送信間隔',2)]
assert SETTINGS[7]==BASE
blocks={g:[] for g in GROUP}
counts=Counter()
for ix, values in source.groupby(ROWS):
    sc,v,layout,link,tag,method=ix
    assert len(values)==len(values.drop_duplicates(['dmrs','slots','rb','spacing','background']))
    row={'scene':sc,'speed':int(v),'layout':LAYOUT[layout],'link':link,'id':tag,'method':METHOD[method],'code':method,'bgs':{}}
    for x in values.itertuples():
        setting=Setting(x.dmrs,x.slots,x.rb,x.spacing)
        pdv,pfa=int(x.nMatched),int(x.nAlarm)
        ckey=(x.id,x.job,x.condition,x.slots)
        c=comm_idx.loc[ckey] if x.mono==0 else None
        def n(v):
            return float(v) if math.isfinite(v) else None
        cell={'pd':pdv,'pfa':pfa,'pilots':int(x.dmrs),'tx':int(x.nTx),'job':int(x.job),'cond':x.condition,
              'goodput':None if c is None else float(c.goodputMbps),'bler':None if c is None else 100*float(c.bler),
              'tb':None if c is None else int(c.nTB),'bad':None if c is None else int(c.nFailed),
              'rmse':n(x.rmseM),'scnr':n(x.scnrDB),'energy':1000*x.energyJ}
        where=row['bgs'].setdefault(x.background,{})
        where[setting.action]=cell
        counts[x.background]+=1
        if x.background=='full' and setting!=BASE:
            matched=contrasts.loc[(tag+sc+link+METHOD_ID[method],setting.action)]
            assert (matched.pd1,matched.fa1)==(x.pd,x.pfa)
            cell['ci']=[round(100*float(matched.ciLow),1),round(100*float(matched.ciHigh),1)]
    assert set(row['bgs']['full'])=={s.action for s in SETTINGS}
    base=row['bgs']['full'][BASE.action]
    for s in SETTINGS:
        cell=row['bgs']['full'][s.action]
        cell['delta']=cell['pd']-base['pd']
        cell['alarmDelta']=cell['pfa']-base['pfa']
        cell['red']=cell['delta']>=10 and cell['pfa']<=min(2,base['pfa']+1)
        cell['amber']=cell['delta']>=10 and not cell['red']
    assert all(set(vals)=={BASE.action} for b,vals in row['bgs'].items() if b!='full')
    blocks[sc[0]].append(row)
for block in blocks.values():
    block.sort(key=lambda r:(r['scene'],r['speed'],r['layout']!='前方',r['layout'],r['link'][0]!=r['link'][1],r['link'],r['id'],ORDER[r['code']]))
assert sum(map(len,blocks.values()))==103 and len(source.id.unique())==45 and counts=={'full':1648,'none':67,'reflection':42,'shadow':42}
assert source[KEYS[:-1]].drop_duplicates().shape[0]==410

def lookup(id,link,method,setting=BASE.action,bg='full'):
    hit=[r for rows in blocks.values() for r in rows if (r['id'],r['link'],r['code'])==(id,link,method)]
    assert len(hit)==1
    return hit[0]['bgs'][bg][setting]

def hit(id,link,method,key=BASE.action,bg='full'):
    return lookup(id,link,method,key,bg)['pd']

def change(id,link,method,s):
    return f'{hit(id,link,method)}% → {hit(id,link,method,s)}%'

summary=[
 ['A 開放路','A2・AA　観測20→50 ms（DM-RS 3）',change('M08','AA','mono','z100.3'),'協力BAは20 msで92%。近いBの単独はA1で100%。'],
 ['B ガードレール','B1・BA 遅延LS　40→20 RB',change('M37','BA','delayLS','r20'),'B2では同じ設定で0%。B1のgoodputは24.08→11.01 Mbps。'],
 ['C トラック','全背景ありの設定で改善候補なし','全て0%','C2・BBは反射なしで100%。C4・BBは遮蔽だけでも0%。'],
 ['D 壁','D4・AA　20→50 ms（DM-RS 3）',change('M11','AA','mono','z100.3'),'50 ms・DM-RS 4で71%。BAは壁あり0%、壁なし92%。'],
 ['E 対向車','E4・AB 共同射影　20→50 ms',change('M29','AB','jointProjection','z100.3'),'20 ms・DM-RS 4の検出70%に対し、TB-BLER 73.925%。'],
 ['F 交差点','全背景ありの設定で改善候補なし','全て0%','F2・BAは遮蔽のみ100%、反射のみ0%。'],
 ['G 駐車車両','全背景ありの設定で改善候補なし','全て0%','G4・BBは背景なし94%、遮蔽のみ0%。'],
]
notes={
'A': ['A1・AAの40 km/hではDM-RS 3→4で13→32%（20 ms）。30〜60 km/h全てで増加したが、速度とともに改善幅が増した形ではない。',
      'A1・AAの50 ms・DM-RS 3は30/40/50/60 km/hで52/22/35/48%。25 Hzのドップラー探索刻みの影響が疑われる。',
      'A2・BAの共同射影は20 ms・DM-RS 3で92%、4で97%。同じ方式・DM-RS 3のまま50 msに延長すると91%。'],
'B': ['B1・BAの遅延LSは40/30/20 RBで6/12/30%。20 RBではgoodputが24.08→11.01 Mbpsへ低下。',
      'B2・BAの遅延LSは20 RBでも0%。B3・B4は今回、単独観測のみ。B4の0 km/hは観測車の速度で、歩行者は横断する。'],
'C': ['C1〜C4の背景ありは、全ての波形と抑圧方式で0%。0%が並ぶ行の有効パラメータは未確認。',
      'C2・BBは背景なし・遮蔽のみで100%、反射のみで0%。C4・BBは遮蔽のみでも0%。背景対照は末尾の表を参照。'],
'D': ['D4・AAはDM-RS 3で20→50 msにすると26→62%。50 msでDM-RS 4にすると71%。',
      'AAの鏡面点は今回の初期窓では壁の範囲外。D4・BA共同射影は壁あり0%、壁なし92%。D2・D3の100%にも配置差がある。'],
'E': ['E1 / E2 / E3 / E4は各車30 / 40 / 50 / 60 km/h。協力ABは40・60 km/hで実施。対向の相対速度の初期値は各車の2倍。',
      'E4・ABの共同射影はDM-RS 3で20→50 msにすると63→88%。同じ20 msでDM-RS 4の検出は70%だがTB-BLERは73.925%。',
      'E4・BBは20 msでDM-RS 2と3が両方99%。この単独観測の通信性能は未測定。'],
'F': ['F1・F2で観測車は停止。背景車は動いている。現在の評価は左折前の開始時点から最大50 ms。',
      'F2・BA共同射影は反射のみ0%、遮蔽のみ100%。波形変更による改善は背景ありでは確認されていない。'],
'G': ['G1は0 km/h、G4は40 km/h。歩行者と車の配置も異なる。',
      'Gは全背景ありで0%。G4・BBは反射なしでも遮蔽が残ると0%。この結果からは、帯域やDM-RSによる救済を確認できない。'],
}
for g in ['C','F','G']:
    assert all(c['pd']==0 for row in blocks[g] for c in row['bgs']['full'].values())

# All visual outputs use the same records and the same conditions for emphasis.
W,H=landscape(A4)
L=27
R=W-L
WIDTH=R-L
INK='#142B42'
MUTED='#4B6479'
FADE='#6B8192'
NAVY='#153049'
TEAL='#007666'
RED='#C92C43'
AMBER='#C87124'
PALE='#F1F5F8'
WHITE='#FFFFFF'
GRID='#CEDCE5'
BANDS=['#F9FCFD','#F2F6FA']
PLOT=['#FFFFFF','#E8F5F2','#C9ECE4','#8CD0C0','#308C7E','#086A5F']
fontpath=os.environ.get('ISAC_JP_FONT','/System/Library/Fonts/Supplemental/Arial Unicode.ttf')
fm.registerFont(TTFont('Japanese',fontpath))
path=OUT/'ISAC-R-13_条件別結果.pdf'
pdf=Canvas(str(path),pagesize=(W,H),pageCompression=1,invariant=1)
pdf.setTitle('ISAC-R-13 A〜G 条件別実験結果')
pdf.setAuthor('ISAC-R-13')
page=0
def rgb(color):return HexColor(color)
def box(x,y,w,h,fill,stroke=None,stroke_width=1):
    pdf.setStrokeColor(rgb(stroke or fill))
    pdf.setFillColor(rgb(fill))
    pdf.setLineWidth(stroke_width)
    pdf.rect(x,H-y-h,w,h,fill=1,stroke=int(stroke is not None))
def ln(x1,y1,x2,y2,color=GRID):
    pdf.setStrokeColor(rgb(color))
    pdf.setLineWidth(.45)
    pdf.line(x1,H-y1,x2,H-y2)

def tx(x,y,t,n=10,color=INK,align='l',bold=False,max_w=None):
    t=str(t)
    spans=re.findall(r'[\x00-\x7f]+|[^\x00-\x7f]+',t)
    fonts=['Helvetica-Bold' if bold and s.isascii() else 'Helvetica' if s.isascii() else 'Japanese' for s in spans]
    tw=sum(fm.stringWidth(s,f,n) for s,f in zip(spans,fonts))
    if max_w is not None and tw>max_w:
        scale=max_w/tw
        assert scale>=.83,(t,tw,max_w)
        n*=scale;tw=max_w
    x-=tw*{'l':0,'c':.5,'r':1}[align]
    assert x>=L-1 and x+tw<=R+1,(x,tw,t)
    pdf.setFillColor(rgb(color))
    for span,font in zip(spans,fonts):
        pdf.setFont(font,n)
        pdf.drawString(x,H-y,span)
        if bold and font=='Japanese':
            pdf.drawString(x+.14,H-y,span)
        x+=fm.stringWidth(span,font,n)

def header(name,title,sub):
    global page
    page+=1
    pdf.bookmarkPage(name)
    pdf.addOutlineEntry(title,name,level=0)
    box(L,21,28,2.5,TEAL)
    tx(L,39,'ISAC-R-13   /   NR V2X Sidelink',9,TEAL,bold=True)
    tx(R,39,'実験結果  /  M01–M45',9,FADE,align='r')
    tx(L,68,title,21,INK,bold=True)
    tx(L,87,sub,9.6,MUTED,max_w=WIDTH)
    ln(L,99,R,99)

def footer(txt='出典　ISAC-R-13の集計CSV　/　MAC 1・2　/　保存済みデータ'):
    ln(L,564,R,564)
    tx(L,579,txt,8,FADE,max_w=WIDTH-52)
    tx(R,579,f'{page:02d} / 11',8.6,INK,align='r',bold=True)
    pdf.showPage()

def plain_table(y, cols, rows, widths, h=22, labelcols=1, size=9, colors=None, first=()):
    for i,line in enumerate([cols]+rows):
        x=L
        box(L,y,sum(widths),h,NAVY if i==0 else BANDS[(i-1)%2])
        for j,(cell,w) in enumerate(zip(line,widths)):
            align='l' if j<labelcols else 'c'
            if colors and i>0 and j in colors:
                val=cell.split(' / ')[0]
                if val.isdigit():
                    shade,bold=heat(int(val))
                    box(x+1,y+.6,w-2,h-1.2,shade)
                else:bold=False
            else:bold=False
            f=WHITE if i==0 or bold else TEAL if j in first and i>0 else INK
            tx(x+5 if align=='l' else x+w/2,y+h/2+size*.34,cell,size,f,align,i==0 or bold or j==0,max_w=w-9)
            x+=w
        y+=h
    ln(L,y,L+sum(widths),y)
    return y

def heat(value):
    i=0 if value==0 else 1 if value<15 else 2 if value<40 else 3 if value<65 else 4 if value<85 else 5
    return PLOT[i],i>=4

def pair(c):
    return '—' if c is None else f"{c['pd']} / {c['pfa']}"

def overview():
    header('overview','A〜Gの実験結果と有効なパラメータ','45実験・410受信条件・1,799設定。受信4本。A〜Gの表は背景あり、末尾に背景を切り替えた対照を収録。')
    widths=[86,250,116,WIDTH-452]
    y=plain_table(124,['場面','効果が見えた変更','検出率','条件と注意点'],summary,widths,35,4,9.8)
    for i,g in enumerate(GROUP):
        top=124+35*(i+1)
        pdf.linkRect('',g,(L,H-top-35,L+86,H-top),relative=0,thickness=0)
    tx(L,y+31,'表の読み方',12,INK,bold=True)
    box(L,y+43,48,18,'#C9ECE4',RED,1.4)
    tx(L+24,y+56,'30 / 0',9,INK,'c',True)
    tx(L+59,y+56,'左が検出率、右が誤警報率（%）。各100試行。緑が濃いほど検出率が高い。',9.6,MUTED)
    tx(L,y+79,'赤枠は同じ行の基準より検出率が10ポイント以上改善し、誤警報率が2%以下かつ増加が1ポイント以内の設定。',9.4,INK)
    tx(L,y+96,'基準は40 RB・DM-RS 3・毎スロット送信・40スロット窓（20 ms）。赤枠は今回の探索基準で、統計的有意性や通信性能は別に確認する。',9.1,MUTED)
    tx(L,y+113,'橙枠は検出率が10ポイント以上改善し、誤警報率が赤枠の条件を外れた設定。',9.1,MUTED)
    tx(L,y+130,'AA・BBは単独観測。ABはA送信・B受信、BAはB送信・A受信。協力4方式の差は行間で比較する。',9.1,MUTED)
    
    footer()

LABEL_WIDTH=[43,37,35,35,37,58]
CW=(WIDTH-sum(LABEL_WIDTH))/16
def metrics_page(g):
    header(g,f'{g}　{GROUP[g]}',f'{len(blocks[g])}行・{len(blocks[g])*16}設定　｜　各セルは検出率 / 誤警報率（%）。緑の濃さは検出率。赤枠は同じ行の20 ms・DM-RS 3基準からの改善候補。')
    y=111
    x=L+sum(LABEL_WIDTH)
    row_height=14.1 if g=='A' else 16.5
    box(L,y,sum(LABEL_WIDTH)-.7,30,NAVY)
    for group,n in headers:
        box(x,y,CW*n-.7,15,NAVY)
        tx(x+CW*n/2,y+10.7,group,8.1,WHITE,align='c',bold=True)
        x+=CW*n
    x=L
    for label,w in zip(['場面','km/h','配置','送受','実験','受信処理'],LABEL_WIDTH):
        tx(x+w/2,y+19,label,8.8,WHITE,align='c',bold=True)
        x+=w
    for j,s in enumerate(SETTINGS):
        box(x,y+15,CW-.7,15,TEAL if s==BASE else '#355269')
        lower=f'{s.dmrs}' if j<12 else str(s.rb) if j<14 else str(s.spacing)
        tx(x+CW/2,y+26,lower if s!=BASE else '3 基準',8.7,WHITE,align='c',bold=s==BASE)
        x+=CW
    y+=30
    prev=None
    for i,row in enumerate(blocks[g]):
        k=(row['scene'],row['speed'],row['id'],row['link'])
        x=L
        box(L,y,WIDTH,row_height,BANDS[i%2])
        if k != prev:
            ln(L,y,R,y,'#A7BBC7')
        prev=k
        for key,w in zip(['scene','speed','layout','link','id','method'],LABEL_WIDTH):
            tx(x+w/2,y+row_height*.5+2.9,row[key],8.1,MUTED if key=='method' else INK,'c',key=='scene')
            x+=w
        for j,s in enumerate(SETTINGS):
            a=row['bgs']['full'][s.action]
            bg,dark=heat(a['pd'])
            box(x+.75,y+.55,CW-1.5,row_height-1.1,bg,RED if a['red'] else AMBER if a['amber'] else '#66A897' if s==BASE else None,1.45 if a['red'] or a['amber'] else .52)
            tx(x+CW/2,y+row_height*.5+2.9,pair(a),8.4,WHITE if dark else INK,'c',a['red'] or a['pd']>=85)
            x+=CW
        y+=row_height
    ln(L,y,R,y)
    yy=y+16
    tx(L,yy,'各窓の3列は左からDM-RS 2・3・4。帯域と間隔の列は、20 ms・DM-RS 3の基準からその項目だけを変更。',8.45,FADE)
    for i,line in enumerate(notes[g]):
        tx(L,yy+19+14*i,line,8.8,INK,max_w=WIDTH)
    footer('速度は観測車ごとの値。AB・BAは送信車→受信車。0%は100試行で検出0件。赤枠は候補、橙枠は誤警報の条件を外れた改善。')

def background_pages():
    rows=[]
    for g in GROUP:
        for r in blocks[g]:
            if len(r['bgs'])==1:continue
            a=[r['bgs'].get(k,{}).get(BASE.action) for k in ['full','none','reflection','shadow']]
            rows.append([r[k] for k in ['scene','speed','layout','link','id','method']]+[pair(x) for x in a])
    assert len(rows)==67
    widths=[56,48,49,49,51,92]+[(WIDTH-345)/4]*4
    for number,part in enumerate([rows[:34],rows[34:]],1):
        header('bg'+str(number),f'背景反射と遮蔽の切り分け　{number}/2','40 RB・DM-RS 3・毎スロット・20 ms固定。検出率 / 誤警報率（%）。「—」は未実施。')
        y=plain_table(113,['場面','km/h','配置','送受','実験','受信処理','背景あり','背景なし','反射のみ','遮蔽のみ'],part,widths,12.15,6,8.3,range(6,10))
        tx(L,y+17,'背景なしは反射と遮蔽を無効化。ガードレールと壁では背景ありと背景なしを比較。各設定は個別に校正。',8.5,FADE)
        footer()

def comm_page():
    header('communication','E2・E4の通信とセンシング','送信A・受信B、センシングは共同射影。40 RB・間隔1・観測20 ms。100試行、各条件で4,000 TB。')
    rows=[]
    joins=pd.read_csv(DATA/'joint_outcome.csv')
    for mid in ['M33','M29']:
        for d in [2,3,4]:
            k=f'z040.{d}'
            a=lookup(mid,'AB','jointProjection',k)
            together=joins[(joins['id']==mid)&(joins.setting==k)&(joins.targetMbps==20)&(joins.link=='AB')].sensedAndPassed.item()
            rows.append(['E2・40' if mid=='M33' else 'E4・60',d,pair(a),f"{a['bler']:.3f}",f"{a['goodput']:.2f}",f'{together} / 100'])
    y=plain_table(122,['場面・km/h','DM-RS','検出 / 誤警報 %','初回TB-BLER %','goodput Mbps','検出＋20 Mbps'],rows,[104,88,132,141,141,WIDTH-606],25,1,9.8)
    tx(L,y+22,'20 Mbpsは試算用の目標。検出とgoodputが同じ試行で条件を満たした件数を右端に表示。',9.3,MUTED)
    tx(L,y+42,'その他の通信条件はHTMLの「goodput」または「BLER」に切り替えると全設定で比較できる。',9.3,MUTED)
    tx(L,y+72,'速度を変えた実験の収録範囲',12,INK,bold=True)
    data=[
      ['A1','AA 30 / 40 / 50 / 60 km/h','同じ前方配置の単独で速度を変更。協力と車間の補足条件は40 km/h。'],
      ['E1〜E4','BB 30 / 40 / 50 / 60 km/h','対向条件。ABの実測は40 / 60 km/h。乱数seedも異なる。'],
      ['B・C・D・F・G','各場面に記載の速度','場面によって停止または40 km/h。速度だけの全組み合わせは実施していない。'],
    ]
    plain_table(y+84,['場面','速度を振った条件','比較時の注意'],data,[101,256,WIDTH-357],24,3,9.4)
    footer()

overview()
for group in GROUP:
    metrics_page(group)
background_pages()
comm_page()
assert page==11
pdf.save()


# Standalone browser view for filtering the same 1,799 audited settings.
payload={'blocks':blocks,'groups':GROUP,'columns':[
    {'key':s.action,'label':s.label,'short':s.short,'heading':str(s.dmrs) if i<12 else str(s.rb) if i<14 else str(s.spacing)}
    for i,s in enumerate(SETTINGS)],'bg':BG,'headers':headers,'summary':summary,'notes':notes}
html=r"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ISAC-R-13 | A〜G 条件別実験結果</title>
<style>
:root{font-family:-apple-system,BlinkMacSystemFont,"Hiragino Sans","Yu Gothic",sans-serif;color:#142b42;background:#f3f6f9;font-size:15px;line-height:1.5;--line:#cbdae3;--navy:#153049;--teal:#007666;--red:#c92c43;--amber:#c87124}
*{box-sizing:border-box}
body{margin:0}
main{max-width:1640px;margin:auto;padding:26px clamp(13px,3vw,46px) 30px}
header{border-top:3px solid var(--teal);padding:13px 0 10px}
header p{margin:0;color:#066e60;font-size:.83rem;font-weight:650}
h1{font-size:clamp(1.55rem,3vw,2.3rem);margin:.22em 0 .3em;line-height:1.2}
h2{font-size:1.45rem;margin:12px 0 5px}
small,.muted{font-size:.85rem;color:#4b6479}
button,select,input{font:inherit}
button,select{color:inherit}
button:focus-visible,select:focus-visible,input:focus-visible,a:focus-visible{outline:3px solid #2c60bf;outline-offset:2px}
nav,.controls,.legend{display:flex;flex-wrap:wrap;gap:7px;align-items:center}
nav{margin:10px 0 13px}
nav button{border:1px solid var(--line);background:white;border-radius:5px;padding:7px 12px;cursor:pointer}
nav button[aria-pressed=true]{background:var(--navy);color:white;border-color:var(--navy);font-weight:650}
.controls{padding:8px 0 10px;gap:10px 18px;font-size:.89rem}
.controls select{min-height:34px;padding:3px 8px;border:1px solid #b5c9d6;border-radius:4px;background:white}
.controls label[hidden]{display:none}
.legend{font-size:.84rem;gap:10px 15px;margin:4px 0 9px}
.swatch{display:inline-block;width:17px;height:13px;vertical-align:-1px;margin-right:5px;background:#fff}
.swatch.red{border:2px solid var(--red)}.swatch.amber{border:2px solid var(--amber)}.swatch.high{background:#086a5f}.swatch.base{border:1px solid #66a897}
.scroll{overflow:auto;max-height:68vh;border:1px solid var(--line);border-radius:6px;background:white}
table{border-collapse:separate;border-spacing:0;width:100%;white-space:nowrap;font-variant-numeric:tabular-nums;font-size:.86rem}
th,td{text-align:center;padding:0}
thead th{background:#153049;color:white;font-weight:600;position:sticky;z-index:2;top:0;height:30px;font-size:.82rem}
thead tr:nth-child(2) th{top:30px;background:#355269;height:27px}
thead tr:nth-child(2) th.base,thead th.base{background:var(--teal)}
thead th,td{border-right:1px solid #e0e8ed;border-bottom:1px solid #e0e8ed}
th.scene,td.scene{position:sticky;left:0;z-index:1;min-width:51px}
th.scene{z-index:3}
td.scene{font-weight:700}
td.rowkey{padding:0 .32rem;height:31px}
tbody tr:nth-child(odd) .rowkey{background:#f1f6fa}
tbody tr:nth-child(even) .rowkey{background:#fff}
tr.new-group td{border-top:1px solid #9cb2c1}
td.value{min-width:56px}
td.value button{display:block;width:100%;height:30px;padding:0 .24rem;cursor:pointer;background:transparent;border:2px solid transparent;font-variant-numeric:tabular-nums;color:inherit}
td.value button:hover{box-shadow:inset 0 0 0 2px #365a79}
td.value button.red{border-color:var(--red);font-weight:750}
td.value button.amber{border-color:var(--amber);font-weight:700}
td.value button.base{box-shadow:inset 0 0 0 1px #66a897}
td.value button[aria-current=true]{outline:3px solid #3561b3;outline-offset:-3px}
.empty{padding:16px 10px;color:#4b6479}
#detail{display:none;padding:9px 12px;margin:8px 0;border-left:3px solid #3561b3;background:#fff;font-size:.90rem}
#detail.active{display:block}
#detail strong{display:block;margin-bottom:2px}
#notes{margin-top:10px;padding-left:1.3rem;font-size:.88rem}
#summary{margin-top:10px}
#summary summary{cursor:pointer;color:#006d5e;font-size:.92rem;font-weight:620}
#summary table{margin-top:6px;white-space:normal}
#summary td,#summary th{text-align:left;padding:6px 8px}
footer{margin-top:16px;color:#4b6479;font-size:.82rem;border-top:1px solid var(--line);padding:8px 0}
a{color:#006d5e}
</style></head>
<body><main>
<header><p>ISAC-R-13・NR V2X Sidelink</p><h1>A〜Gの条件別実験結果</h1>
<span class="muted">45実験・410受信条件・1,799設定。受信アンテナ4本。速度は観測車1台あたり。</span></header>
<nav aria-label="場面を選択" id="nav"></nav>
<div class="controls">
<label>表示 <select id="view"><option value="full">波形・観測条件</option><option value="bg">背景反射・遮蔽</option></select></label>
<label>表示指標 <select id="metric"><option value="pd">検出率 / 誤警報率（%）</option><option value="delta">基準比の検出率差（ポイント）</option><option value="goodput">goodput（Mbps）</option><option value="bler">初回TB-BLER（%）</option><option value="rmse">経路長RMSE（m）</option></select></label>
<label>受信処理 <select id="method"><option value="all">全方式</option><option value="mono">単独</option><option value="none">抑圧なし</option><option value="delayLS">遅延LS</option><option value="spatialNull">空間ヌル</option><option value="jointProjection">共同射影</option></select></label>
<label>車速 <select id="speed"><option value="all">全速度</option><option>0</option><option>30</option><option>40</option><option>50</option><option>60</option></select> km/h</label>
<label id="highlight"><input type="checkbox" id="redonly"> 赤枠のある行だけ</label>
</div>
<div class="legend"><span><i class="swatch red"></i>検出 +10 pt以上、誤警報 ≤2%かつ基準+1 pt以内</span><span><i class="swatch amber"></i>検出 +10 pt以上、誤警報は基準外</span><span><i class="swatch base"></i>20 ms・DM-RS 3・40 RB・間隔1</span><span><i class="swatch high"></i>緑の濃さは検出率</span></div>
<h2 id="title"></h2><div id="info" class="muted" aria-live="polite"></div>
<div class="scroll" tabindex="0" aria-label="条件別の結果表"><table id="grid"></table></div>
<div id="detail" aria-live="polite"></div>
<ul id="notes"></ul>
<details id="summary"><summary>A〜Gの主な結果</summary><table id="summary-table"></table></details>
<footer>1スロット＝0.5 ms。AA・BBは単独。ABはA送信・B受信、BAはB送信・A受信。セルを選択すると送信回数・通信指標・基準との差を確認できます。赤・橙の判定は波形比較の検出と誤警報を使っています。「—」は未実施・未測定。<br>出典は実験１コードの全設定集計および <a href="__SOURCE__">ISAC-R-13 の結果</a>。</footer>
</main>
<script id="simdata" type="application/json">__DATA__</script>
<script>
"use strict";
const data=JSON.parse(document.getElementById('simdata').textContent);
const $=id=>document.getElementById(id);
const base='z040.3';
const labels=['場面','車速','配置','送受','実験','受信処理'];
const keys=['scene','speed','layout','link','id','method'];
let group='A';
const navButtons={};
const txt=(name,text)=>{const node=document.createElement(name);node.textContent=text;return node;};
for(const [id,name] of [['all','全場面'],...Object.entries(data.groups).map(([a,b])=>[a,a+' '+b])]){
  const button=txt('button',name);button.type='button';navButtons[id]=button;$('nav').append(button);
  button.addEventListener('click',()=>{group=id;render();});
}
const colors=['#fff','#e8f5f2','#c9ece4','#8cd0c0','#308c7e','#086a5f'];
const colorIndex=n=>n===0?0:n<15?1:n<40?2:n<65?3:n<85?4:5;
function signed(n){return n>0?'+'+n:n===0?'0':String(n);}
function display(c,metric){
  if(!c)return '—';
  if(metric==='pd')return c.pd+' / '+c.pfa;
  if(metric==='delta')return c.delta===undefined?'—':signed(c.delta);
  return c[metric]===null?'—':c[metric].toFixed(metric==='bler'?3:2);
}
function showCell(row,desc,c,button){
  const old=document.querySelector('button[aria-current="true"]');if(old)old.removeAttribute('aria-current');
  button.setAttribute('aria-current','true');
  const detail=$('detail');
  detail.replaceChildren(txt('strong',[row.scene,row.id,row.speed+' km/h',row.layout,row.link,row.method,desc].join('　')));
  const fields=[
    '検出 '+c.pd+'/100、誤警報 '+c.pfa+'/100',
    c.delta===undefined?'':'基準比 '+signed(c.delta)+' pt、誤警報差 '+signed(c.alarmDelta)+' pt',
    c.ci?'検出率差の95%区間 '+c.ci[0]+'〜'+c.ci[1]+' pt（同じ試行の再抽出）':'',
    '窓内 '+c.tx+'回送信・'+c.energy.toFixed(1)+' mJ',
    c.goodput===null?'通信は未測定':'goodput '+c.goodput.toFixed(2)+' Mbps、初回TB-BLER '+c.bler.toFixed(3)+'%（'+c.bad+'/'+c.tb+' TB）',
    '元データ job'+c.job+'/'+c.cond
  ].filter(Boolean);
  detail.append(txt('span',fields.join('　｜　')));detail.classList.add('active');
}
function render(){
  const bg=$('view').value==='bg';
  $('highlight').hidden=bg;
  $('metric').options[1].disabled=bg;
  if(bg&&$('metric').value==='delta')$('metric').value='pd';
  const metric=$('metric').value;
  let rows=group==='all'?Object.values(data.blocks).flat():data.blocks[group];
  rows=rows.filter(r=>($('speed').value==='all'||r.speed===Number($('speed').value))&&($('method').value==='all'||r.code===$('method').value));
  if(bg)rows=rows.filter(r=>Object.keys(r.bgs).length>1);
  else if($('redonly').checked)rows=rows.filter(r=>Object.values(r.bgs.full).some(c=>c.red));
  for(const [name,button] of Object.entries(navButtons))button.setAttribute('aria-pressed',name===group?'true':'false');
  $('title').textContent=group==='all'?'A〜G　全場面':group+'　'+data.groups[group];
  $('info').textContent=bg?'背景の対照は20 ms・DM-RS 3・40 RB・間隔1固定。表示 '+rows.length+' 行。':
    '表示 '+rows.length+' 行・'+rows.length*16+' 設定。各窓の列はDM-RS数。帯域・間隔の列は20 msの基準から単独で変更。';
  const table=$('grid');table.replaceChildren();
  const head=table.createTHead(),top=head.insertRow();
  for(const [i,l] of labels.entries()){
    const th=txt('th',l);th.rowSpan=bg?1:2;th.scope='col';if(i===0)th.className='scene';top.append(th);
  }
  if(bg){for(const label of Object.values(data.bg)){const th=txt('th',label);th.scope='col';top.append(th);}}
  else{
    for(const [label,count] of data.headers){const th=txt('th',label);th.colSpan=count;th.scope='colgroup';top.append(th);}
    const sub=head.insertRow();
    for(const c of data.columns){
      const th=txt('th',c.heading+(c.key===base?' 基準':''));th.scope='col';th.title=c.label;
      if(c.key===base)th.className='base';sub.append(th);
    }
  }
  const body=table.createTBody();
  if(!rows.length){const c=body.insertRow().insertCell();c.colSpan=bg?10:22;c.className='empty';c.textContent='該当する実験条件がありません。';}
  let previous='';
  for(const r of rows){
    const tr=body.insertRow();
    const next=[r.scene,r.speed,r.id,r.link].join('/');
    if(next!==previous)tr.className='new-group';
    previous=next;
    keys.forEach((k,i)=>{const td=tr.insertCell();td.className='rowkey'+(i===0?' scene':'');td.textContent=r[k];});
    const line=bg?Object.entries(data.bg).map(([key,label])=>[label,r.bgs[key]?.[base],key==='full']):
      data.columns.map(s=>[s.label,r.bgs.full[s.key],s.key===base]);
    for(const [desc,c,isbase] of line){
      const td=tr.insertCell();td.classList.add('value');
      if(!c){td.textContent='—';continue;}
      const tone=colorIndex(c.pd);td.style.background=colors[tone];if(tone>=4)td.style.color='#fff';
      const button=txt('button',display(c,metric));button.type='button';
      button.className=(!bg&&c.red?'red':!bg&&c.amber?'amber':isbase?'base':'');
      const tooltip=desc+'　検出 '+c.pd+'%、誤警報 '+c.pfa+'%';
      button.title=tooltip;button.setAttribute('aria-label',tooltip);
      button.addEventListener('click',()=>showCell(r,desc,c,button));td.append(button);
    }
  }
  $('detail').classList.remove('active');
  $('notes').replaceChildren(...(group==='all'?[
    '速度を揃えて振ったのはA1・AAの30〜60 km/h。EはBBが30〜60 km/h、ABが40・60 km/h。その他は配置と速度がセット。'
  ]:data.notes[group]).map(s=>txt('li',s)));
}
for(const name of ['view','metric','method','speed','redonly'])$(name).addEventListener('change',render);
const summary=$('summary-table');
for(const [i,items] of [['場面','効果が見えた変更','検出率','条件と注意点'],...data.summary].entries()){
  const tr=i===0?summary.createTHead().insertRow():summary.insertRow();
  for(const item of items)tr.append(txt(i===0?'th':'td',item));
}
render();
</script></body></html>"""
html=html.replace('__SOURCE__',SOURCE_LINK).replace('__DATA__',json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<','\\u003c'))
(OUT/'ISAC-R-13_条件別結果.html').write_text(html,encoding='utf-8')

