"""Render research notes and Notion input from the audited numeric tables."""
from detector import *
import pandas as pd

def table(headers,rows):
    return '\n'.join(['| '+' | '.join(map(str,headers))+' |', '| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(map(str,row))+' |' for row in rows])

def report():
    frame=pd.read_csv(BASE/'all_intervals.csv')
    get=lambda tag:frame.loc[frame.experiment==tag]
    m=get('main'); off=get('offgrid'); v=get('velocity'); a=get('sensitivity')
    speeds=sorted(m.speed.unique())
    def subset(x,method,ms=16):
        return x[(x.method==method)&(x.ms==ms)].sort_values('speed')
    def series(x,col):
        return ' / '.join(str(v) for v in x[col].tolist())
    def simple(x):
        return table(['車速 km/h','歩行成功','静止成功','誤警報','歩行 ms','静止 ms','人なし ms'],[[r.speed,r.walk,r.static,r.false_alarm,f'{r.walk_ms:g}',f'{r.static_ms:g}',f'{r.empty_ms:g}'] for r in x.itertuples()])
    def summary(items):
        rows=[]
        for label,x in items:
            rows.append([label]+[series(x,c) for c in ['walk','static','false_alarm']])
        return table(['方式','歩行成功','静止成功','誤警報'],rows)
    def comparison(df,settings):
        return summary([(f'{ms} ms',subset(df,'AB',ms)) for ms in settings]+[(str(t)+'→16 ms',subset(df,'adaptive'+str(t))) for t in (4,8)])
    primary=subset(m,'adaptive8')
    lines=['ISAC-R-13　2026年12月17日　確認試験と追加探索。採用判断は保留。','## 結論',
        '**前車Bで受けた反射を使い、静止も歩行も同じ位置・速度探索で探す。** 柵の反射と似ている成分ほど重みを下げる。8 msで強い動きが見えればそこで判定し、判断しにくい場合は16 msまで観測する。歩行者の運動状態は入力しない。',
        '後車Aが送信し、40 m前のBが受信する。両車は同速。前方の歩行者までAから56 m、Bから16 m。DM-RSは3シンボル、4素子受信、熱雑音、柵4,096点。歩行者は道路方向へ1.5 m/sまたは静止。前方の1人または0人を想定した。',
        '## 主試験　8→16 msの確認結果',simple(primary),
        '成功は100試行中、警報があり、平面誤差2 m以内、道路方向速度誤差0.5 m/s以内、横誤差37.5 cm未満だった件数。横誤差の基準は固定配置の歩行者と柵の間隔75 cmの半分。誤警報は別の歩行者なし100試行で1回以上の警報が出た件数。msの列は判定に使った受信時間の平均。処理時間と車間の伝達時間は含まない。',
        f'**従来の許容幅を1位のピークに適用した場合**、歩行は {series(primary,"walk_unique")}、静止は {series(primary,"static_unique")} 件。静止では、推定位置が正確でも近くの柵が経路長・方向・ドップラーの許容範囲に入る。従来の全ピークを対象にしたpdの改善と解釈しない。今回確認したのは、柵だけの背景から追加の点反射体の位置と速度を推定できるかで、人と標識などを分類する能力は評価していない。',
        '## 判定の流れ',
        '1. データ領域を使わずDM-RSだけで伝搬を推定し、ABでは直達波を除く。車速から前方静止物の位相変化を補正し、静止候補は残す。\n2. 同じ道路・速度の歩行者なし64例で受信信号の平均と共分散を推定する。背景に多い反射パターンを弱く評価する重みを、観測と候補の両方にかける。柵の各座標や今回の試行の背景だけの波形は与えない。\n3. 前方の位置と速度を同時に探索する。8 msの最大応答が開発用背景32例の最大を10 dB以上上回り、推定速度の絶対値も1 m/s以上なら終了。ほかは16 msまで継続。選択した窓で1位の候補の周囲だけ細かく位置と速度を推定する。\n4. 速度別・方式別に歩行者なし99例で切り替えを含めて校正し、最大値を超えたときに警報を出す。開発は40と100 km/h。条件を固定して全速度で確認した。',
        '## 時間を変えた効果',
        '以下の「 / 」は左から '+ '、'.join(map(str,speeds))+' km/h。数値は各100試行中の件数。',comparison(m,[4,8,12,16,20]),
        '8→16 msの目的は、静止を見落としにくい長さを確保しながら、強い歩行候補の判定を早めること。歩行と静止が半々で人なしを含めなければ、平均受信時間は '+f'{(primary.walk_ms.mean()+primary.static_ms.mean())/2:.2f}'+' ms。固定12 msも比較対象になる。人がいないときは通常16 msまで観測する。通信資源や消費電力の削減は未確認。',
        '## 受信点と背景処理の違い　16 ms',
        summary([(label,subset(m,k)) for label,k in [('AA 時間成分の除去','AA_notch'),('AA 背景学習','AA'),('AB 抑圧なし','AB_raw'),('AB 時間成分の除去','AB_notch'),('AB 背景学習・粗探索のみ','AB_coarse'),('AB 背景学習・再探索','AB'),('AA＋AB 電力和','AA_plus_AB')]]+[('AB 平行な柵の位置を推定',get('line').sort_values('speed'))]),
        'AAは後車A自身が受信。時間成分の除去は車速補正後に定数・一次の成分を落とす対照。過去の実装と探索・圧縮・採点が違う。ABはBが歩行者に近い利点も含む。最後の行は柵の高さと平行な形を仮定する追加探索で、共分散の学習を省き、別途閾値を校正した。',
        '## 学習例、アンテナ、スロット　AB 16 ms',
        summary([(label,subset(a,k)) for label,k in [('学習16例','n16'),('学習32例','n32'),('1素子','rx1'),('2素子','rx2'),('8スロットに間引く','8slots'),('16スロットに間引く','16slots'),('64例中4例に静止歩行者が混入','four_static_in_train')]]+[('標準 64例・4素子・32スロット',subset(m,'AB'))]),
        '## 車速に応じた背景の補正　追加探索',
        '100 km/hの背景を遅い車速で使うとき、同じ距離を進んだ時点を合わせてから背景の重みを再計算する。下表のみ速度順は '+ '、'.join(map(str,sorted(v.speed.unique())))+' km/h。40は探索、60と80は条件固定後の比較。現地8例は学習に使う数で、別に現地99例で閾値を決める。',
        summary([(lab,subset(v,key)) for lab,key in [('現地8例','local08'),('100 km/hを64例そのまま','unchanged_00'),('現地8＋変換なし56','unchanged_08'),('現地8＋最近傍56','nearest_08'),('現地8＋距離補間56','0.001_08'),('現地64例','local64')]]),
        '## 位置・高さ・速度・歩く向きを連続的に変更した近似試験',
        simple(subset(off,'adaptive8')),comparison(off,[4,8,16]),
        '受信背景は主試験と共通。歩行者だけを数式で重ねた。前方48〜64 m、横1.5〜2.75 m、高さ1.3〜1.7 m、進行方向または逆向きに0.5〜2 m/s、または静止。主試験と合算しない。']
    if len(get('nominal')):
        extra=frame[(frame.method=='adaptive8')&frame.experiment.isin(['nominal','moved','recalibrate','refresh'])]
        names=dict(nominal='元の柵',moved='柵を10 cm移動・更新なし',recalibrate='移動後に閾値のみ更新',refresh='移動後に学習と閾値を更新')
        lines.extend(['## 80 km/hの独立波形試験　追加探索',
            '新しい乱数で初期位置・高さ・歩行速度の異なる5配置を各20組、時間領域の波形から計算。8→16 ms方式。柵の位置を外側へ10 cm変え、同じ100組で比較した。',
            table(['条件','歩行成功','静止成功','誤警報','歩行 ms','静止 ms'],[[names[r.experiment],r.walk,r.static,r.false_alarm,f'{r.walk_ms:g}',f'{r.static_ms:g}'] for r in extra.itertuples()])])
    if len(get('pool_original')):
        lines+=['## 柵の位置を判定前に知らない場合　事後探索',
        '2種類の背景をあらかじめ収集し、元の柵と移動後の柵から学習32例ずつ、開発16例ずつ、校正50例と49例を用意した。試験時にどちらの配置かは教えない。どちらの方法も上の80 km/hと同じ100組で比べた。',
        table(['方法','試験した柵','歩行成功','静止成功','誤警報'],[['共通の重みを学習' if r.experiment.startswith('pool') else '受信波から重みを選択','元の位置' if r.experiment.endswith('original') else '移動後',r.walk,r.static,r.false_alarm] for r in frame[frame.experiment.str.startswith(('pool_','route_'))].itertuples()]),
        '共通の重みを学習した方が、2配置のどちらでも静止時の成功が多い。元の配置だけで学習して移動後の配置に使った場合の誤警報100件は、この比較では1件になった。既知の2配置に対する結果であり、学習していない道路で通用するかは未確認。']
    if len(get('partner')):
        j=get('partner').iloc[0]
        lines+=['## 判断が難しいときだけ2地点の受信を使う　事後探索',
        '最初の8 msはBだけで判定する。延長したときは、AとBがそれぞれ保存していた先頭から16 msの同じ位置・速度の応答電力を足す。Aの受信履歴を共有する手間がかかる。全車速で試した後の追加検討なので、主試験と分ける。',
        summary([('固定配置・Bのみ',primary),('固定配置・延長時にA＋B',get('coop')),('位置変更近似・Bのみ',subset(off,'adaptive8')),('位置変更近似・延長時にA＋B',get('coopvar'))]),
        f'80 km/hの追加波形試験で元の柵に対して同じ方法を試すと、歩行{j.walk}/100、静止{j.static}/100、誤警報{j.false_alarm}/100。Bだけのときは100・98・0件で、協調による改善は再現しなかった。柵を移動した条件ではこの協調方式は試していない。']
    if (DIR/'fixed12_summary.csv').exists():
        ref=pd.read_csv(DIR/'fixed12_summary.csv')
        names=dict(nominal='元の柵・背景一致',refresh='移動後・背景更新',pool_original='共通学習・元の柵',pool_shifted='共通学習・移動後')
        comp=[]
        for r in ref.itertuples():
            z=get(r.experiment).query('method=="adaptive8"').iloc[0]
            comp.append([names[r.experiment],r.stop_tight,z.static,r.fa,z.false_alarm,f'{(z.walk_ms+z.static_ms)/2:.2f}'])
        lines+=['## 固定12 msとの比較　80 km/hの追加波形',
        '各条件100組を再利用した事後比較。歩行成功は全条件で両方式とも100件。平均時間は歩行と静止が同じ割合と仮定し、人なしの試行を除外した値。',
        table(['背景','固定の静止成功','可変の静止成功','固定の誤警報','可変の誤警報','可変の平均 ms'],comp),
        '元の柵では静止成功が95件から98件になり、誤警報は両方0件。共通学習時は可変方式の方が平均観測時間も長い。1〜3件の差から統計的な優位性は断定できない。']
    lines+=['## 卒論で優先したい比較',
        '最初に、位置や速度を変えても同じ検出器で探せるかを検証する。次に、車速に応じた背景補正が必要な学習量と誤警報にどう効くかを評価する。8→16 msの切り替えは固定12 ms・16 msと並べ、早期判定、見逃し、誤警報を別々に比較する。固定配置で成功数が同じでも、背景の再現性が違えば性能は大きく変わる。',
        '## 結果の読み方と再現',
        '同じ速度の学習・開発・校正・確認は別の乱数。速度間と方式間は共通の乱数で比較している。100/100の二項分布の両側95%正確区間は約96.4〜100%。0/100は0〜3.6%。校正をやり直すばらつきや道路の違いは区間に含まない。真の誤警報ゼロ、実車性能、検出率99%以上を保証できる試行数ではない。',
        '実験コードは実験１コードの runBUnified.m、runBShift.m、runBPartner.m、analysis/B_unified 配下。再現手順は同フォルダの README.md。圧縮波形と試行別記録は results/ISAC-R-13/B-unified-20261217-1938 配下に保存。']
    if len(get('refresh')):
        lines.insert(lines.index('## 車速に応じた背景の補正　追加探索')+3,'60・80 km/hで現地8例と100 km/hの56例をそのまま混ぜると静止成功は47・70件。走行距離で対応させると100・100件だった。最近傍でも同数なので、複雑な補間が必須とは言えない。現地の背景を十分に用意できる場合との差と、他の道路への汎化は追加確認が必要。')
        lines.insert(lines.index('## 判定の流れ'),'固定12 msは静止が40 km/hで99件、ほかの速度では100件で、全速度で誤警報0件。8→16 msの効果は歩行時の判定を4 ms早めた点にある。誤警報の低減は今回確認できなかった。')

        lines.insert(3,'**最大の弱点は、事前に集めた背景と実際の道路との差だった。** 固定位置では全4車速で歩行・静止とも100/100。80 km/hで配置を変えた追加試験では、柵が10 cmずれると古い背景のままでは誤警報100/100。移動前後の両方を学習に入れると1/100まで減った。')
    text='\n\n'.join(lines)+'\n'
    (DIR/'report.md').write_text('# ISAC-R-13　静止・歩行を同じ受信処理で探す\n\n'+text.replace('## 柵の位置を判定前に知らない場合','![柵の横位置変更と静止推定](localization.png)\n\n## 柵の位置を判定前に知らない場合').replace('## 時間を変えた効果','![車速・観測時間別の比較](comparison.png)\n\n## 時間を変えた効果'))
    (BASE/'notion.md').write_text(text.replace('2026年12月17日','<date start="2026-12-17" />'))
if __name__=='__main__': report()
