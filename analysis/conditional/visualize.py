"""Build a standalone viewer and the Japanese DM-RS chart from settings.csv."""
from pathlib import Path
from functools import lru_cache
import json
import pandas as pd
from PIL import Image,ImageDraw,ImageFont
import base64
HERE=Path(__file__).resolve().parent
a=pd.read_csv(HERE/'settings.csv')
assert len(a)==960
dest=HERE/'dmrs_effect.png'

def chart():
    # Artwork rendered at 2x for use in the viewer and printed handouts.
    im=Image.new("RGB",(2040,1252),"white"); g=ImageDraw.Draw(im)
    @lru_cache(None)
    def font(n,b):
        f=next(Path('/System/Library/Fonts').glob('*角*W%d.ttc'%(6 if b else 4)))
        return ImageFont.truetype(str(f),n*2)
    navy='#102D44'; muted='#496379';teal='#007969';blue='#315FAD'
    def t(x,y,text,n=15,color=navy,b=False,anchor='lm'):
        f=font(n,b);bound=g.textbbox((x*2,y*2),text,font=f,anchor=anchor)
        assert bound[0]>=0 and bound[2]<=im.width,(text,bound)
        g.text((x*2,y*2),text,font=f,fill=color,anchor=anchor)
    def rect(x,y,w,h,c,r=0):
        g.rounded_rectangle((x*2,y*2,2*(x+w),2*(y+h)),2*r,fill=c)
    t(36,32,'ISAC-R-13    /    A2・E4    /    40 RB・毎スロット送信',14,teal,True)
    t(36,76,'DM-RS を 2 から 4 に増やすと、検出率はどれだけ伸びるか',26,navy,True)
    t(36,116,'各100試行。棒は検出率の改善幅（ポイント）。右端の数値は変更前と変更後の検出率。',15,muted)
    rect(35,151,948,44,navy,7)
    t(51,173,'場面と観測方式',15,'white',True)
    for j,title in enumerate(['観測時間 4 ms','観測時間 20 ms']):
        t(246+380*j,173,title,16,'white',True)
    for i,(s,m) in enumerate([('A2','mono'),('A2','jointProjection'),('E4','mono'),('E4','jointProjection')]):
        y=199+74*i
        if i%2==0:rect(35,y,948,74,'#F2F7FA',4)
        t(51,y+28,s+'   '+('単独' if i%2==0 else '協力'),18,navy,True)
        t(51,y+53,'開放路・40 km/h' if s=='A2' else '対向配置・60 km/h',13,muted)
        for j,w in enumerate([8,40]):
            x=246+380*j
            df=a.query('scene==@s and method==@m and slots==@w and spacing==1 and rb==40').set_index('dmrs')
            p,q=[int(df.loc[d,'nMatched']) for d in [2,4]]
            c=teal if j==0 else blue
            rect(x,y+30,150,14,'#DFE8EE',5)
            if q>p:rect(x,y+30,(q-p)*150/35,14,c,5)
            t(x+165,y+37,f'+{q-p}',19,c,True)
            t(x+336,y+37,f'{p}% → {q}%',16,navy,False,'rm')
    rect(35,508,948,1,'#BCCDD7')
    t(36,536,'A2 は協力時に短い窓で効く。E4 は協力時に長い窓で効く。',18,navy,True)
    t(36,570,'協力は共同射影を使用。単独と協力で受信車は共通。図は元の校正値で集計し、設定ごとの実測誤警報率は0～4%。',13,muted)
    t(36,596,'評価データ上で誤警報率を1%に揃えた場合も、4 msと20 msのどちらで効果が大きいかは全4行で同じ。',13,muted)
    im.save(dest,optimize=True)
if not dest.exists() or list(Path('/System/Library/Fonts').glob('*角*W4.ttc')):chart()

keep=['scene','method','link','id','speed','durationMs','dmrs','rb','spacing','nTx','energyJ','rbTx','nMatched','nAlarm',
      'pdAt1PctFA','bler','goodputMbps','rmseM','scnrDB','faLow','faHigh']
keep+= [f'{pre}{n}Pct' for pre in ['hitAndGE','roc1AndGE'] for n in [10,15,20,22,23,24,25]]
raw=a[keep].sort_values(['scene','method','durationMs','spacing','rb','dmrs']).to_json(orient='records',double_precision=6)
page="""<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ISAC-R-13｜条件別の波形比較</title>
<style>
*{box-sizing:border-box}body{font-family:-apple-system,BlinkMacSystemFont,'Hiragino Sans',sans-serif;margin:0;background:#f4f7f8;color:#102d44;line-height:1.65}main{max-width:1130px;margin:0 auto;padding:26px}section{padding:23px;margin:16px 0;background:white;border:1px solid #d8e3e8;border-radius:12px}h1,h2,p{margin:0 0 .48em}h1{font-size:clamp(23px,4vw,33px)}h2{font-size:20px}.kicker{color:#007969;font-size:13px;font-weight:700;letter-spacing:.08em}p,.hint{font-size:14px;color:#486275}.controls{display:flex;flex-wrap:wrap;gap:14px;margin-bottom:20px}label{display:flex;flex-direction:column;font-size:13px;color:#496379}select{font:inherit;font-size:15px;color:#102d44;border:1px solid #a9c0cc;background:white;border-radius:6px;padding:8px;margin-top:4px;max-width:100%}div.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:8px 9px;text-align:right;border-bottom:1px solid #e2e9ed}th{background:#102d44;color:white;font-size:12px}td:first-child,th:first-child{text-align:left}tr.base{font-weight:bold;background:#e9f4fa}td.score{font-weight:700;color:#075f57}td.joint{font-weight:700;color:#2757a1}tr:hover td{outline:1px solid #aac9d3}td.split, tr.split td{border-top:2px solid #afc5ce}.tag{color:#007969;font-weight:bold}img{width:100%;height:auto;display:block}summary{cursor:pointer;font-weight:bold;color:#14685e}details{margin-top:16px}strong{color:#102d44}.hint{margin-top:13px}button{background:#e3f3ee;color:#145850;border:1px solid #c4e2d8;cursor:pointer;font:inherit;font-size:13px;border-radius:7px;padding:6px 11px;margin:2px 4px 8px 0}button:hover{background:#cedfe4}@media(max-width:600px){main{padding:11px}section{padding:12px}td,th{padding:6px 7px}}
</style><main>
<div class=kicker>ISAC-R-13　/　MAC 1 + MAC 2　/　2026.12.17</div>
<h1>どの条件で、どの波形が効くか</h1>
<p>全背景のデータから、単独24場面と協力9場面を収録。各条件は歩行者あり100試行、なし100試行。窓は同じ開始時刻からの観測です。</p>
<section><h2>場面と観測方式を変えて比較</h2>
<div id="shortcuts"><button data-k="A2 mono">A2 単独</button><button data-k="A2 jointProjection">A2 協力</button><button data-k="E4 mono">E4 単独</button><button data-k="E4 jointProjection">E4 協力</button><button data-k="D2 mono">D2 近距離</button><button data-k="D4 jointProjection">D4 壁あり</button></div>
<div class=controls>
<label>場面<select id="scene"></select></label>
<label>観測方式・直達波抑圧<select id="mode"></select></label>
<label>判定の基準<select id="roc"><option value="0">元の校正値</option><option value="1">事後的に誤警報率1%に揃える</option></select></label>
<label>通信下限の例<select id="goal"></select></label></div>
<h2 id="title"></h2><p id="intro"></p><div class=scroll><table id="waves"></table></div>
<p id="comment" class=hint></p>
<details><summary>数値と判定方法の読み方</summary>
<p><strong>検出率</strong>は歩行者だけに対応したピークがしきい値を上回った割合。誤警報率は歩行者なしで探索範囲のどこかに1件以上の警報が出た割合です。誤警報0件でも95% Wilson区間の上限は約3.7%です。</p>
<p><strong>元の校正値</strong>は独立した歩行者なし100試行を昇順に並べた99番目。事後比較は評価用の歩行者なし100試行で2番目に大きいスコアをしきい値にします。1件だけが上回るため表上の誤警報率は1%ですが、未知データでの性能保証には使えません。</p>
<p><strong>同時達成</strong>は同じ歩行者あり試行で検出でき、かつ観測窓のgoodputが選択した下限以上だった割合。goodputは成功した情報ビットを無送信時間込みの窓長で割った値です。通信は協力観測のみで評価し、直達波抑圧の4方式は同じ通信結果を共有します。</p>
<p><strong>長さRMSE</strong>は検出できた試行に限定した単独の往復長、協力の超過経路長の誤差。事後比較では元の保存情報にない誤差を補完しないため非表示です。<strong>RB×回</strong>はRB数と送信回数の積。1スロットは0.5 ms。間隔1は毎回、間隔2は1回おき、間隔4は4スロットに1回。送信電力を一定にしているため回数を減らすと総エネルギーも減ります。</p></details>
</section>
<section><h2>波形の効果が変わる4つの場面</h2><img alt="A2とE4の単独と協力でDM-RSを増やした検出差" src="data:image/png;base64,CHART_IMAGE">
<p>上のグラフは元の校正値で固定。A2とE4では配置・速度・送受信方向が異なります。二つの差を車速だけに帰属させることはできません。</p>
</section>
<section><h2>観測条件から試す候補</h2>
<p><strong>近距離で見通しがよいとき</strong>　D2・D3では単独20 ms、40 RB、DM-RS 3で間隔1から2にしても両場面とも100/100件。4にすると98/100件。壁の反射点が範囲外にある対照です。</p>
<p><strong>無線資源の量を揃えて経路長を測るとき</strong>　A1・A2協力で、20 RBを毎スロット送る場合と40 RBを1回おきに送る場合を比較。両方で検出した各72試行に絞ると、経路長RMSEはA1で3.28→2.06 m、A2で3.45→2.08 m。両方とも800 RB・スロットで、送信エネルギーは20→10 mJです。</p>
<p><strong>強い背景反射や遮蔽があるとき</strong>　B2・C4・D4・F2・G4の協力は全16設定・4方式で検出0件。背景を含む全体しきい値、ピークの候補生成、遮蔽経路を別に検証する必要があります。</p>
<p><strong>範囲</strong>　M01～M31と、完了を確認したM32（D1協力）・M36（A1協力）。段階3の残りと段階4は対象外。シナリオの横断比較は探索的な結果で、新しい走行条件での再検証が必要です。</p></section>
</main>
<script>
const data=DATA_HERE;
const g=id=>document.getElementById(id),sc=g('scene'),md=g('mode'),gc=g('goal'),roc=g('roc');
const labels={mono:"単独",jointProjection:"協力・共同射影",delayLS:"協力・遅延LS",spatialNull:"協力・空間ヌル",none:"協力・抑圧なし"};
const names={A:"開放路",B:"ガードレール",C:"トラック",D:"コンクリート壁",E:"対向配置",F:"交差点",G:"駐車車両"};
function opt(el,t,v){el.add(new Option(t,v))}
for(let x of [...new Set(data.map(x=>x.scene))])opt(sc,x+'　'+names[x[0]],x);
for(let n of [10,15,20,22,23,24,25])opt(gc,n+' Mbps',n);
gc.value='20';
function modes(prefer) {
 md.innerHTML='';for(let [k,v] of Object.entries(labels)){if(data.some(x=>x.scene===sc.value && x.method===k))opt(md,v,k)}
 if([...md.options].some(x=>x.value===prefer))md.value=prefer;
 draw();
}
const dec=(n,k=2)=>n==null?'—':n.toFixed(k);
function draw(){
 const a=data.filter(x=>x.scene===sc.value && x.method===md.value);
 const first=a[0],mono=md.value==='mono',match=roc.value==='1',goal=gc.value;gc.disabled=mono;
 g('title').textContent=sc.value+'　'+labels[md.value]+'　'+first.link+'　'+first.speed+' km/h';
 g('intro').textContent=first.id+'　送信車'+first.link[0]+'、受信車'+first.link[1]+'。青い行は基準波形。'+(match?'評価試行で誤警報率を1%に調整した参考値。':'元のしきい値による検出と誤警報。');
 let headings=['窓 ms','DM-RS','RB','間隔','送信回数','RB×回','検出率','誤警報率'];
 if(!match)headings.push('長さRMSE m');
 if(!mono)headings.push('Mbps','初回BLER','同時達成');
 let table='<thead><tr>'+headings.map(t=>'<th>'+t+'</th>').join('')+'</tr></thead><tbody>';
 let last=0;
 for(const x of a){
 const pd=match?x.pdAt1PctFA:x.nMatched;
 const joint=x[(match?'roc1AndGE':'hitAndGE')+goal+'Pct'];
 const h=[x.durationMs,x.dmrs,x.rb,x.spacing,x.nTx,x.rbTx];
 const style=x.durationMs===20&&x.dmrs===3&&x.rb===40&&x.spacing===1?'base':'';
 table+='<tr class="'+style+(x.durationMs!==last?' split':'')+'">'+h.map(n=>'<td>'+n+'</td>').join('')+'<td class="score" style="background:linear-gradient(to right,#c9eee3 '+pd+'%,transparent '+pd+'%)">'+pd+'%</td><td>'+(match?1:x.nAlarm)+'%</td>';
 if(!match)table+='<td>'+dec(x.rmseM)+'</td>';
 if(!mono)table+='<td>'+dec(x.goodputMbps)+'</td><td>'+dec(x.bler*100,3)+'%</td><td class="joint">'+joint+'%</td>';
 table+='</tr>';last=x.durationMs;
 }
 g('waves').innerHTML=table+'</tbody>';
 g('comment').textContent=mono?'単独では通信相手を置かず、センシングのみを評価。':'同時達成は、歩行者を検出し、同じ試行のgoodputが'+goal+' Mbps以上だった割合です。通信下限は検討用の例です。';
}
sc.onchange=()=>modes(md.value);md.onchange=gc.onchange=roc.onchange=draw;
document.querySelectorAll('[data-k]').forEach(b=>b.onclick=()=>{let [s,m]=b.dataset.k.split(' ');sc.value=s;modes(m)});
sc.value='A2';modes('jointProjection');
</script></html>"""
(HERE/'ISAC-R-13_conditions.html').write_text(page.replace('DATA_HERE',raw).replace('CHART_IMAGE',base64.b64encode(dest.read_bytes()).decode()),encoding='utf-8')

