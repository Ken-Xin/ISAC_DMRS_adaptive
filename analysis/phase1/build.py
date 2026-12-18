"""Rebuild Phase 1 tables from the checked MATLAB run. Python 3.9+, pandas, numpy, reportlab."""
from pathlib import Path
import json,os
import numpy as np
import pandas as pd
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor

out=Path(__file__).resolve().parent
base=out.parents[1]/'results/ISAC-R-13/phase1-20261217-114335/run'
stem='ISAC-R-13_Phase1'
s=pd.read_csv(base/'summary.csv')
pr=pd.read_csv(base/'progress.csv')
assert len(pr)==20 and pr.status.eq('complete').all() and pr.generations.sum()==432000
assert len(s)==56 and s.nYes.eq(100).all() and s.nNo.eq(100).all() and s.nCalibration.eq(1000).all()
assert s.scene.eq('A1').all() and s.link.eq('AA').all() and s.dmrs.eq(3).all() and s.rx.eq(4).all()
# (rb, spacing in slots, observation time in ms)
settings=[(40,1,4),(40,1,20),(40,1,50),(20,1,20),(30,1,20),(40,2,20),(40,4,20)]
blocks=[('thermal',40),('thermal',60),('thermal',80),('reference',40)]
methods=['mono','monoData']
data={}; checks=0
for job,grp in pr.groupby('job'):
    w=pd.read_csv(base/f'job{job}/C000001/windows.csv')
    for c in grp.itertuples():
        path=base/f'job{job}'/c.condition
        e=pd.read_csv(path/'evaluation.csv')
        thr=pd.read_csv(path/'thresholds.csv')
        b=blocks.index((c.noiseMode,c.speed))
        for slots,z in e.groupby('slots'):
            k=settings.index((c.rb,c.spacing,slots/2))
            sub=s[(s.noiseMode==c.noiseMode)&(s.speed==c.speed)&(s.rb==c.rb)&(s.spacing==c.spacing)&(s.slots==slots)]
            assert len(sub)==2 and z.nTx.eq(slots//c.spacing).all()
            assert not z.duplicated(['present','rep','method']).any()
            pair=z[z.present==1].pivot(index=['rep','scatterSeed'],columns='method',values='positionHit')
            assert len(pair)==100 and not pair.isna().any().any()
            gain=int((pair.monoData>pair.mono).sum()); loss=int((pair.monoData<pair.mono).sum())
            for m in methods:
                r=sub[sub.method==m].iloc[0]
                t=thr[(thr.method==m)&(thr.slots==slots)].iloc[0]
                cal=w[(w.phase=='calibration')&(w.method==m)&(w.slots==slots)]
                assert len(cal)==1000 and t.windowRank==991
                g=sorted(cal.maxScore)[990]
                v=z[z.method==m]
                assert np.allclose([t.windowThreshold,*v.gamma],g,rtol=1e-10,atol=0)
                pos=v[v.present==1]; neg=v[v.present==0]
                assert len(pos)==len(neg)==100 and neg.rep.nunique()==100
                assert (pos.positionScore>g).eq(pos.positionHit).all()
                assert (neg.maxScore>g).eq(neg.falseAlarm).all()
                matched=pos[pos.positionHit==1]
                assert (pos.positionHit.eq(1)&pos.positionErrorHz.abs().le(25)).eq(pos.dopplerHit).all()
                assert [len(matched),pos.dopplerHit.sum(),neg.falseAlarm.sum(),(pos.maxScore>g).sum()]==[r.nPosition,r.nDoppler,r.nAlarm,r.nPresence]
                assert np.allclose([r.pdPosition,r.pdDoppler,r.pfa,r.pdPresence],np.array([r.nPosition,r.nDoppler,r.nAlarm,r.nPresence])/100)
                assert np.allclose([r.positionRmseM,r.dopplerRmseHz],np.sqrt((matched[['positionErrorM','positionErrorHz']]**2).mean()))
                missHz=matched.loc[matched.dopplerHit==0,'positionErrorHz'].abs()
                data[b,k,m]=dict(noise=c.noiseMode,speed=c.speed,rb=c.rb,spacing=c.spacing,ms=int(slots/2),nTx=int(v.nTx.iloc[0]),method=m,
                    presence=int(r.nPresence),position=int(r.nPosition),doppler=int(r.nDoppler),fa=int(r.nAlarm),rangeM=r.positionRmseM/2,hz=r.dopplerRmseHz,
                    faL=100*r.faLow,faH=100*r.faHigh,noiseDBm=r.noiseDBm,scnr=r.scnrDB,RE=int(r.pilotRE+r.payloadRE),
                    gain=gain,loss=loss,near500=int((abs(missHz-500)<15).sum()),near1000=int((abs(missHz-1000)<15).sum()))
                checks+=len(v)
rows=[data[b,k,m] for b in (3,0,1,2) for k in range(7) for m in methods]
assert len(data)==56 and checks==11200
print('Checked',len(rows),checks)
print([(d['gain'],d['loss'],d['near500'],d['near1000']) for d in rows[:14:2]])
print([(d['near500'],d['near1000']) for d in rows[1:14:2]])
print([round(data[3,k,'monoData']['scnr']-data[3,k,'mono']['scnr'],3) for k in range(7)])
print(pd.DataFrame(rows[:14]).to_string(index=False))

pdfmetrics.registerFont(TTFont('JP',os.environ.get('ISAC_JP_FONT','/System/Library/Fonts/Supplemental/Arial Unicode.ttf')))
W,H=1040,746
pdf=Canvas(str(out/(stem+'.pdf')),pagesize=(W,H))
pdf.setTitle('ISAC-R-13  |  Phase 1  自車の送信データを使った歩行者検出')
ink='#122D45'; muted='#4B6075'; teal='#006D68'; pale='#E4F5F2'; stripe='#F1F5F9'; red='#BD3241'; amber='#995107'; white='#FFFFFF'
def rect(x,y,w,h,bg,stroke=None):
    pdf.setFillColor(HexColor(bg));pdf.setStrokeColor(HexColor(stroke or bg));pdf.setLineWidth(1.5)
    pdf.roundRect(x,H-y-h,w,h,4,fill=1,stroke=int(bool(stroke)))
def txt(x,y,s,size=13,col=ink,font='JP',align='left',limit=None):
    s=str(s)
    if limit and pdfmetrics.stringWidth(s,font,size)>limit:
        size=min(size,limit*size/pdfmetrics.stringWidth(s,font,size))
        assert size>=9, (s,size)
    pdf.setFillColor(HexColor(col));pdf.setFont(font,size)
    dict(left=pdf.drawString,right=pdf.drawRightString,center=pdf.drawCentredString)[align](x,H-y,s)
def top(num,title,sub):
    txt(36,30,'ISAC-R-13   /   EXPERIMENT 02     +     PHASE 1',11,teal,'Helvetica-Bold')
    txt(1004,30,'A1    /    AA      •      17 DEC 2026',11,muted,'Helvetica-Bold','right')
    txt(36,70,title,26,ink,limit=968); txt(36,99,sub,13,muted,limit=968)
    rect(36,710,968,1,'#C8D6DE')
    txt(36,729,'ISAC-R-13   /   phase1-20261217-114335/run     •     summary.csv   +   evaluation.csv   +   thresholds.csv   +   windows.csv',10,muted,'Helvetica')
    txt(1004,729,f'{num:02}    /    03',11,teal,'Helvetica-Bold','right')
def line(y,h,widths,vals,i=-1,marked=(),caution=(),emph=(),big=12):
    x=36; assert sum(widths)==968,sum(widths)
    rect(x,y,968,h,ink if i<0 else stripe if i%2==0 else white)
    for j,(w,v) in enumerate(zip(widths,vals)):
        col=white if i<0 else ink
        if j in emph: col=teal
        if j in marked: rect(x+4,y+2,w-8,h-4,'#FFF3F3',red);col=red
        if j in caution: rect(x+4,y+2,w-8,h-4,'#FFF0D7');col=amber
        font='Helvetica-Bold' if i>=0 and j in (*emph,*marked,*caution) and str(v).isascii() else 'JP'
        size=big if i>=0 else 11.5
        txt(x+w/2,y+h/2+size*.34,v,size,col,font,'center',w-7)
        x+=w
def note(y,label,content):
    txt(36,y,label,13,teal,limit=145);txt(189,y,content,12.5,ink,limit=810)
def pair(a,d,key,dec=0):
    return f'{a[key]:.{dec}f}  →  {d[key]:.{dec}f}'
def get(b,k): return [data[b,k,m] for m in methods]
def parameter(k): return ['短時間','基準','長時間','帯域','帯域','間隔','間隔'][k]
top(1,'強い雑音下で、20 ms の位置検出率が 29% から 93% に上昇','前方約56.4 mの静止歩行者を自車で観測。40 km/h、比較用の強いAWGN、各設定で歩行者あり・なし各100試行。')
for j,(label,num,caption) in enumerate([('40 RB・20 ms・毎スロット','+64 pt','同じ100試行のうち、新たに64件を検出'),('40 RB・50 ms・毎スロット','99 / 100','データ併用で位置とドップラーがともに正解'),('熱雑音・3車速・7設定','100 / 100','両方式とも全設定で位置検出に成功')]):
    x=36+326*j;rect(x,120,316,96,pale if j==0 else stripe)
    txt(x+14,142,label,12,teal);txt(x+14,177,num,27,ink,'Helvetica-Bold');txt(x+14,201,caption,12,muted,limit=290)
txt(36,249,'強い雑音での比較     ｜     左が DM-RS のみ、右が自車の送信データ併用',16)
txt(1004,248,'赤枠は併用で位置検出率 90% 以上、誤警報率 1% 以下',11.5,red,align='right',limit=335)
widths=[88,64,96,80,73,144,90,199,134]
line(265,32,widths,['変更点','RB','間隔 [slot]','窓 [ms]','送信数','位置検出 [%]','差 [pt]','位置＋ドップラー [%]','誤警報 [%]'])
for k,(rb,sp,ms) in enumerate(settings):
    a,d=get(3,k)
    line(299+36*k,35,widths,[parameter(k),rb,sp,ms,d['nTx'],pair(a,d,'position'),f"+{d['position']-a['position']}",pair(a,d,'doppler'),pair(a,d,'fa')],k,
         marked=[5] if d['position']>=90 and d['fa']<=1 else [],caution=[8] if d['fa']>1 else [],emph=[6],big=14)
note(579,'観測時間','データ併用の20 msは、DM-RSだけで50 ms観測した場合の51%を上回った。4 msでは42%にとどまった。')
note(608,'帯域と送信間隔','20 msで毎スロット送ると、20・30・40 RBの順に71%、85%、93%。間隔を広げると送信回数と総エネルギーも減る。')
note(637,'判定の読み方','位置は往復経路長誤差±10.41 m、方向余弦誤差±0.25以内。位置＋ドップラーは、その位置内の最強候補の誤差が±25 Hz以内。')
note(666,'誤警報と赤枠','歩行者なしで探索範囲のどこかに反応した窓の割合。赤枠は今回の実測値に基づく目印。橙色は併用時の誤警報率が1%超。')
txt(36,694,'A1のみ。クラッタなし、自己干渉は理想除去。受信4本、DM-RS 3、5.9 GHz、SCS 30 kHz、送信1 W。通信性能は今回の評価対象外。',11.5,muted)
pdf.showPage()
top(2,'熱雑音では、40・60・80 km/h の全条件で位置を検出','左が DM-RS のみ、右がデータ併用。位置とドップラーがともに合った割合も全行で両方式100%。誤差は位置検出成功時のRMSE。')
widths=[103,65,92,83,135,176,195,119]
line(118,29,widths,['車速 [km/h]','RB','間隔 [slot]','窓 [ms]','位置検出 [%]','片道距離 [m]','ドップラー [Hz]','誤警報 [%]'])
for b in range(3):
    for k,(rb,sp,ms) in enumerate(settings):
        a,d=get(b,k)
        line(149+b*156+k*21,21,widths,[d['speed'],rb,sp,ms,pair(a,d,'position'),pair(a,d,'rangeM',3),pair(a,d,'hz',3),pair(a,d,'fa')],k,emph=[0,6] if k==0 else [],caution=[7] if d['fa']>1 else [],big=12)
note(636,'短い観測窓','4 msでは全車速でドップラーRMSEが減少。40 km/hでは2.233 Hzから0.727 Hzになった。検出率は両方式とも上限に達した。')
note(663,'雑音の設定','290 K、雑音指数7 dB。20・30・40 RBの順に素子あたり−98.40、−96.64、−95.39 dBm。両雑音条件ともAWGNを加えた。')
note(690,'速度間の比較','歩行者なしの評価波形と閾値は車速間で共通。誤警報率が同じになるため、独立な300試行として合算できない。')
pdf.showPage()
top(3,'強い雑音下では、送信間隔を広げると速度推定を外す例が増えた','40 km/h、比較用AWGNは全帯域で−59.91 dBm／素子。「反応」は誤った位置を含む。片道距離とドップラーは位置検出成功時のRMSE。')
widths=[56,73,74,114,80,81,136,92,133,129]
line(122,31,widths,['RB','間隔 [slot]','窓 [ms]','受信方式','反応 [%]','位置 [%]','位置＋ドップラー [%]','誤警報 [%]','片道距離 [m]','ドップラー [Hz]'])
for k,(rb,sp,ms) in enumerate(settings):
    for j,d in enumerate(get(3,k)):
        line(156+k*49+j*23,23,widths,[rb,sp,ms,['DM-RS','データ併用'][j],d['presence'],d['position'],d['doppler'],d['fa'],f"{d['rangeM']:.3f}",f"{d['hz']:.2f}"],k,emph=[5,6] if j else [],caution=[9] if d['hz']>100 else [],big=12.5)
rect(36,509,968,74,pale)
txt(50,531,'4スロット間隔での誤り方     ｜     データ併用で位置を捉えた53件のうち、ドップラーも合ったのは38件',14,teal)
txt(50,554,'残る15件のうち14件は約500 Hz、1件は約1,000 Hzずれた。送信周期2 msの逆数は500 Hzで、その整数倍に誤りが集中している。',12.5)
txt(50,574,'2スロット間隔でも2件が約1,000 Hzずれた。周期的な送信によって似たピークが現れ、別のピークを選んだ可能性がある。',12.5)
note(608,'同一試行での検証','7設定でデータ併用により新たに位置検出したのは各39〜69件。DM-RSだけで成功して併用で失敗した例は各0件。')
note(635,'誤警報率の不確かさ','別の1,000窓で閾値を校正。評価100窓で0件でも95% Wilson区間は0〜3.70%、1件で0.18〜5.45%。目標1%の達成は未確定。')
note(662,'結果の適用範囲','強い雑音では40 km/hだけを評価。実環境の遮蔽、自己干渉、ガードレールなどの反射を含む場面には追加検証が必要。')
note(689,'集計方法','窓や受信方式の間で波形を共有。各条件の100試行を個別に集計。片道距離のRMSEは往復経路長のRMSEを2で割った値。')
pdf.showPage();pdf.save()

html="""<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ISAC-R-13 ｜ Phase 1 条件別結果</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f1f5f9;color:#142f48;font:15px/1.65 -apple-system,BlinkMacSystemFont,"Hiragino Sans",sans-serif;font-variant-numeric:tabular-nums}main{max-width:1250px;margin:auto;padding:34px 3%}small,.k{color:#006d68;letter-spacing:.09em;font-weight:700}h1{font-size:clamp(23px,3vw,35px);line-height:1.4;margin:10px 0}h2{font-size:19px;margin:0 0 8px}p{margin:5px 0 12px}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:22px 0}article,section{border:1px solid #d9e4eb;background:white;border-radius:14px;padding:20px}article:first-child{background:#16344b;color:white}article b{font-size:28px;display:block}section{margin:16px 0}.tabs{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}button{padding:8px 12px;border-radius:6px;font:inherit;font-weight:600;font-size:14px;background:#edf3f7;color:inherit;border:1px solid transparent;cursor:pointer}button[aria-pressed=true]{background:#006d68;color:white}button:hover{border-color:#006d68}#desc{background:#eef8f6;padding:10px 14px;border-left:3px solid #006d68}.scroll{overflow:auto;margin-top:14px}table{border-collapse:collapse;width:100%;font-size:14px;white-space:nowrap;text-align:center}th,td{padding:10px 9px}th{background:#16344b;color:white;font-weight:500}tr:nth-child(even){background:#f1f5f9}tbody tr:hover{background:#def3ef}.focus{outline:2px solid #bf3040;outline-offset:-4px;color:#ad2130;font-weight:bold}.warn{background:#fff0d7;color:#864307}.delta{color:#006d68;font-weight:bold}.small,footer{color:#4b6075;font-size:13px;margin-top:12px}summary{cursor:pointer;font-weight:bold;color:#006d68}details p{font-size:14px;margin-top:12px}@media(max-width:730px){.cards{grid-template-columns:1fr;gap:6px}article,section{padding:13px}article b{font-size:22px}th,td{font-size:13px;padding:9px}main{padding-top:16px}}
</style><main>
<small>ISAC-R-13　 /　 2026.12.17　 /　 実験 2 ・ PHASE 1</small>
<h1>自車の送信データを使うと、歩行者をどれだけ検出できるか</h1>
<p>A1　前方約56.4 mの静止歩行者。車Aが送受信し、同じ波形を2方式で処理。各条件で歩行者あり100試行、なし100試行。</p>
<div class="cards"><article>強い雑音・40 RB・20 ms・毎スロット<b>29% → 93%</b>データ併用で新たに64件の位置を検出</article><article>強い雑音・40 RB・50 ms・毎スロット<b>51% → 99%</b>位置とドップラーがともに正解</article><article>熱雑音・3車速・各7設定<b>100% → 100%</b>検出率が同じでも推定誤差には差がある</article></div>
<section><h2>条件別に2方式を比較</h2>
<div class="tabs" id="noise" role="group" aria-label="雑音と車速"></div>
<div class="tabs" id="metric" role="group" aria-label="指標"></div>
<p id="desc"></p><div class="scroll"><table id="grid"></table></div>
<p class="small" id="legend"></p><p id="finding"></p></section>
<section><h2>各試行で何が変わったか</h2><p>上で選んだ雑音と車速について、同じ歩行者あり100試行で位置検出の成否を比較。新規は併用で初めて成功、喪失は併用で失敗した件数。</p>
<div class="scroll"><table id="pairs"></table></div>
<p class="small">右端の2列はデータ併用で位置が合った試行に限り、ドップラーの絶対誤差が500 Hzまたは1,000 Hzの前後15 Hzに入った件数。4スロット間隔は2 ms周期で、逆数は500 Hz。周期的な送信で似たピークを選んだ可能性がある。</p></section>
<section><details open><summary>条件と解釈上の注意</summary>
<p>送信1本、受信4本、5.9 GHz、30 kHz SCS、MCS 10、1 W、DM-RS 3。自己干渉は理想除去。ガードレール、トラック、壁の反射は含まない。データ併用は自車の既知のPSSCH変調シンボルを利用。通信のBLER・goodputは未評価。</p>
<p>両方ともAWGN。熱雑音は290 K・雑音指数7 dBで帯域に比例。比較用の強い雑音は帯域内電力が一定で、40 km/hだけを評価。20・30・40 RBは7.2・10.8・14.4 MHzに対応。間隔の単位は0.5 msのスロット。送信数や観測時間の変更に伴い総送信エネルギーも変わる。</p>
<p>別の歩行者なし1,000窓で閾値を校正。評価の誤警報率は100窓中の割合。0件でも95% Wilson区間の上限は3.70%。窓・方式・車速の間で乱数や波形を共有するので、各行の試行数は合算できない。</p>
</details></section><footer>phase1-20261217-114335/run　｜　本実験の56行を評価ログ11,200行と照合。予備実験は集計から除外。</footer>
</main><script>
const raw=__DATA__;
const modes=['比較用の強い雑音・40 km/h','熱雑音・40 km/h','熱雑音・60 km/h','熱雑音・80 km/h'];
const metrics=[
['position','位置検出率','歩行者ありで、往復経路長誤差±10.41 m、方向余弦誤差±0.25以内に閾値を超える候補があった割合。','%',0],
['doppler','位置＋ドップラー','位置が合った候補のうち最も強いもののドップラー誤差が±25 Hz以内だった割合。分母は歩行者あり100試行。','%',0],
['presence','反応率','歩行者ありでどこかに反応があった割合。誤った位置も含む。','%',0],
['fa','誤警報率','歩行者なしで1件以上の反応があった窓の割合。括弧内は95% Wilson区間。','%',0],
['rangeM','距離誤差','位置検出成功時の片道距離RMSE。往復経路長のRMSEを2で割った値。小さいほど良い。',' m',3],
['hz','ドップラー誤差','位置検出成功時のドップラーRMSE。大きな誤推定も含む。小さいほど良い。',' Hz',2],
['RE','利用RE数','観測窓内で受信処理に使ったリソースエレメント数。送信データを併用しても送信回数は同じ。','',0]];
let b=0,m=0;
const el=id=>document.getElementById(id);
function tabs(id,items,idx){const root=el(id);root.innerHTML='';items.forEach((name,i)=>{const btn=document.createElement('button');btn.textContent=name;btn.setAttribute('aria-pressed',idx===i);btn.onclick=()=>{if(id==='noise')b=i;else m=i;draw();el(id).children[i].focus()};root.append(btn)})}
function table(id,heads,body){el(id).innerHTML='<thead><tr>'+heads.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+body+'</tbody>'}
function tr(a){return '<tr>'+a.map(t=>Array.isArray(t)?'<td class="'+t[1]+'">'+t[0]+'</td>':'<td>'+t+'</td>').join('')+'</tr>'}
function draw(){
tabs('noise',modes,b);tabs('metric',metrics.map(x=>x[1]),m);
let [key,label,desc,unit,dec]=metrics[m];el('desc').textContent=desc;
const fmt=x=>x[key].toFixed(dec)+unit+(m===3?' ('+x.faL.toFixed(2)+'–'+x.faH.toFixed(2)+'%)':'');
let main='',pairs='';
for(let i=b*14;i<b*14+14;i+=2){
 const a=raw[i],d=raw[i+1],gap=+(d[key]-a[key]).toFixed(dec),opts=[d.rb,d.spacing,d.ms,d.nTx];
 let mark=(b===0&&m===0&&d.position>=90&&d.fa<=1)?'focus':(m===5&&d.hz>100?'warn':'');
 main+=tr([...opts,fmt(a),[fmt(d),mark],[(gap>0?'+':'')+gap.toFixed(dec)+(unit==='%'?' pt':unit),'delta'],[d.fa+'%',d.fa>1?'warn':'']]);
 pairs+=tr([...opts,a.position-d.loss,[d.gain,'delta'],d.loss,100-a.position-d.gain,d.near500,d.near1000]);
}
table('grid',['RB','間隔 [slot]','窓 [ms]','送信数','DM-RSのみ','データ併用','併用による差','併用時の誤警報率'],main);
table('pairs',['RB','間隔 [slot]','窓 [ms]','送信数','両方成功','新規','喪失','両方失敗','約500 Hz','約1,000 Hz'],pairs);
el('legend').textContent=(b===0&&m===0?'赤枠は併用時の位置検出率90%以上かつ誤警報率1%以下の実測値。':'')+'橙色は併用時の誤警報率1%超またはドップラーRMSE 100 Hz超。差は併用からDM-RSのみを引いた値。';
el('finding').textContent=b===0?'20 ms・40 RBで送信間隔を1、2、4スロットと広げると、併用時の位置検出率は93%、74%、53%。ドップラーも合った割合は93%、72%、38%だった。':'位置検出率はすべて100%。4 msでのドップラーRMSEは、データ併用で'+raw[14*b].hz.toFixed(3)+' Hzから'+raw[14*b+1].hz.toFixed(3)+' Hzに下がった。';
}
draw();
</script></html>"""
(out/(stem+'.html')).write_text(html.replace('__DATA__',json.dumps(rows,ensure_ascii=False,default=int,allow_nan=False)),encoding='utf-8')
