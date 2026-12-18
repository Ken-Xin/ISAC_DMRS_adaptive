# ISAC-R-13　全4段階の集計と妥当性の検証

2026-12-17  ｜  [Notionの結果ページ](https://app.notion.com/p/4388fd2101d681138922f57bd9882858)  ｜  [実験計画](../../docs/PLAN.md)

最初に **ISAC-R-13_full.pdf** の1、9、10、12頁を読むと、主な結果、検証範囲、選択方法、場面による効果差を確認できる。提案は採用判断前の事後分析である。

## 結果を追う順番

1. `inventory.csv` でMac・担当番号・乱数系列・バージョンを特定する。同じM番号に複数の送受信方向があるため、M番号だけでまとめると別の実験が混ざる。
2. `all_settings.csv` の `id / job / condition / method / slots` で1行に絞る。例は M25 / 1 / C000002 / jointProjection / 40。A2・BA・40 RB・DM-RS 3で歩行者あり100件中92件を検出し、なし100件中2件で誤警報が出た。
3. `results/ISAC-R-13/Mac1/M25/job1/C000002/evaluation.csv` を開き、同じcalibrationIDで比較する。phase=presentでpScoreがgammaを超えた試行が検出。phase=absentでmaxScoreがgammaを超えた試行が誤警報。校正データはwindows.csv、判定値はthresholds.csvにある。
4. `paired.csv` のA2でM08とM25の共通試行を比較する。M25だけ成功が66件、M08だけ成功が0件。残りの場面も同じ方法で比較する。

## データの範囲

- M01～M45、410条件、312組、送信4,260,000スロット。全254個のsummary.csvを検査した。全1,799設定の評価359,800行、校正179,900行、154個の通信記録1,700,000行。設定数や通信行数を独立な標本数と解釈しない。
- 前方A1のM01は40 km/h、M39・40・41は30・50・60 km/h。M42はB受信、M45は車間。M43はC4、M44はG1のA受信。
- `M` は単独、`N` は抑圧なし、`L` は遅延LS、`S` は空間ヌル、`J` は共同射影。例として M25A2BAJ はM25・A2・B送信A受信・共同射影を表す。
- 基準は full、40 RB、DM-RS 3、間隔1、40スロット。1スロットは0.5 ms。z040.3の数字は窓長40スロットとDM-RS数3。r20は20 RB、s4は4スロット間隔。単位は率が0～1、時間列のdurationMsがms、midTimeが秒、通信速度がMbps。pdLow/HighとfaLow/Highは元のWilson区間。
- `finiteTarget` は閾値判定前に歩行者に一意に対応する候補が出た件数。該当なしはpScoreが負の無限大。anyPeakは探索全域で何らかのスコアが閾値を超えたPあり試行数。medianTargetDBは候補ありに限ったスコアと閾値の比。0件の場合のRMSEは欠測。rmseMは経路長単位。単独観測で片道距離換算するなら2で割る。
- pdMax/pfaMaxは校正最大値を使用した感度分析。pdEmp1/pfaEmp1は評価用Pなしの2番目に大きい値を遡及的に使った参考値で、独立評価には使えない。シーン別・方式別の元のしきい値が主結果。
- 通信の分母は無送信時間を含む窓全体で、初回TBの成功情報ビットを数える。同じ通信に4受信処理を適用するため、通信集計では4重に数えない。単独は通信を評価していない。

## ファイル一覧

| 目的 | ファイルと内容 |
| --- | --- |
| 完了・集計監査 | inventory.csv、all_settings.csv、reference.csv（基準の全背景条件） |
| 設定を変えた効果 | factors.csv（単独24・検証単独7・検証協力7）、factor_pairs.csv（基準との1,545対）、interaction.csv（設定変更の効果差） |
| 協力・抑圧・背景の比較 | paired.csv、suppression.csv、background_pairs.csv、failure.csv（見逃し内訳、全域最大値による有無の識別AUC） |
| 設定選択と転用 | policies.csv、decisions.csv、hold_threshold.csv。heldは選定側の閾値を固定して適用した結果 |
| 通信 | communication.csv、slots.csv（間隔1・fullの時刻別）、link_time.csv、snr_bins.csv、joint_outcome.csv、link_rule.csv |
| 独立した式の検証 | physics.csv、speed.csv、rail.csv |
| 協力の選択 | margin_per_scene.csv、margin_test.csv、prior_test.csv（判断用の背景と検出用閾値を別々に転用） |

## 選定と探索案を区別する

`policies.csv` のmonoは単独、jointは共同射影、coopは協力4方式から選択、transferは単独で選んだ波形を共同射影へ転用。fixedは基準、sharedは選定7場面共通、groupは群別。singleは1項目変更まで、allはDM-RSと窓長の併用を含む20 ms以下、50msは50 msも候補に入れた選定。誤警報率悪化+1ポイント以内を適用し、同率のとき短い窓、少ないRB×送信回数、少ないDM-RSを優先した。受信方式まで同率なら共同、LS、空間、抑圧なしの順にした。sharedは平均で制約を課す。scene_gateは選定時の正解ラベルを使う群別の補助対照。

第10頁の提案は `margin_test.csv` の group=validation、dmrs=3、rule=margin、shift=0、q=0.95、penalty=0 に対応。両方式のPなし100件の校正結果と車の初期位置、全場面共通の探索領域から決める。各点の平均期待電力を計算し、4素子×総DM-RS RE数を掛けた出力と校正スコア95%点の比をdBで求め、その空間中央値を使う。改善幅>3 dBかつ協力の値>0 dB。位相・遮蔽・射影損失を簡略化した見込み値で、物理的なSN比や確率とは異なる。背景の95%点と検出の99番目は役割が異なる。領域と規則はデータ閲覧後に設定した。

第11頁の通信目標は感度分析用の例。link_rule.csvのadaptは、基準の直達波SNRを仮に既知として7 dB未満で3、それ以上で4を使う。SNRは約4と10 dBの二群しかなく、7 dBの最適性や事前推定の精度は未検証。通信で背景を実際に取得するコストも含まれていない。

95%区間は同じseedの試行番号を場面間で束ね、1万回再抽出。個々の正誤差には両側の正確なMcNemar検定を用いた。pairedとsuppressionはそれぞれ選定・検証・補足ごと、factor_pairsとbackground_pairsはそれぞれ全行を1群としてHolm補正。interactionは探索的で未補正。区間は反射・雑音の変動を対象とし、しきい値の再校正、探索後の設定選択、異なる道路への汎化誤差を含まない。

## 再計算

このフォルダを実験１コードの analysis/all に置き、既存の config と results を参照する。ZIPには元の巨大な結果フォルダや一時キャッシュを含めていない。今回の検証環境はPython 3.9、NumPy 2.0、pandas 2.3、SciPy 1.13、ReportLab 4.2、PyMuPDF。スクリプトはこのフォルダ内の同名の分析出力を更新する。

```bash
python3 audit.py
python3 compare.py
python3 physics.py
python3 proposal.py
python3 checks.py
python3 report.py
```

最初の処理で作る cache.pkl は今回のローカル実行専用。外部から受け取ったキャッシュは読み込まず、audit.pyで再生成する。PDF生成にはmacOSのArial Unicodeを使い、他環境では環境変数 ISAC_JP_FONT で日本語TrueTypeフォントを指定できる。全計算は保存されたCSVを用いたもので、MATLAB波形を再生成しない。

## MATLABで次に確認する順序

| 優先 | 参照箇所 | 対照・確認 |
| --- | --- | --- |
| 1 | config/common.m、src/sensing/scorePedestrian.m | 周波数探索刻み25、10、5 Hz。ノイズと送信波を共通にし毎回再校正。真値周波数の対照は評価専用 |
| 2 | src/communication/linkResources.m、generateTx.m、decodeLink.m | 静止LOS＋AWGN、2～6 dB掃引。真値チャネル、既定推定、平均幅固定ごとに推定誤差・推定雑音・CRCとTBSを記録 |
| 3 | src/evaluation/calibrate.m、measureWindow.m | 未知の背景で局所しきい値と全域しきい値を比較。対応付けに用いる真値を検出処理に入れない |
| 4 | fast/scoreFastDrive.m、fast/applyTapBank.m | 現状は先頭窓・基準雑音。連続観測、熱雑音、固定総エネルギーは対応する経路で別途評価 |
| 5 | src/channel/vehicleScatter.m、scatteringDraw.m、wallReflection.m | 可視面、車種・柵強度・壁端のばらつき、既知の背景と時間経過後の背景で汎化を確認 |

