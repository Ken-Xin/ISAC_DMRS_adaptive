# ISAC-R-13　手動チェックリスト

[Notionの第3〜5章](https://app.notion.com/p/4248fd2101d680608c7fe015735ca2cb) ｜ [実験条件](README.md) ｜ [数式と変数の読み方](MODEL_GUIDE.md) ｜ [照合用テスト](tests/testDesign.m)

**初期状態は全項目未判定。** このチェック表の値は期待値。実行時にはコピーを実行フォルダに置き、実測値と根拠を記入してからチェックする。想定と違う結果は設定・コード・仮説のどこに原因があるかを記録する。

| 記録欄 | 記入内容 |
|---|---|
| 確認日、担当、実行ID |  |
| MATLAB・5G Toolbox・UWICORE版 |  |
| ソースの版・差分、設定と乱数 |  |
| 場面、配置、方向、速度、背景 |  |
| 校正数、評価数、窓長、更新間隔 |  |
| 失敗・未確認の項目、対応Issue |  |

## 1　ファイルと設計の照合（波形生成前）

- [ ] 1.1 [README第3章](README.md#scenes) と [A.m〜G.m](config/scenarios) を左右に開く。各行のPのx、y、進行方向、静止／走行、対向速度を転記して比較した。
- [ ] 1.2 [common.m](config/common.m) の5.9 GHz、30 kHz、MCS 10、40 RB、DM-RS 3、40スロット、受信4本をNotion第4.3節と照合した。追加試験では変更対象と固定対象を記録した。
- [ ] 1.3 SNR、送信電力、遮蔽損失、探索格子、許容幅、試行数、C4等の終了条件について、暫定値と本評価用に決めた値を記録した。
- [ ] 1.4 `vendor/uwicore` のコミットが `8c2f55fd0c86878d15b97d9255b8dd3bab725e1a` で、追跡ファイルへの変更がない。MATLAB上の `which nrSidelinkIndices -all` で、送信処理中に固定版を参照することを確認した。
- [ ] 1.5 既存の [summary.json](results/communication-baseline/summary.json) と [crc.csv](results/communication-baseline/crc.csv) を照合した。保存記録は200 TB中8件失敗、BLER 0.04、TBS 12040 bit、OFDM往復誤差 $10^{-10}$ 未満。`DelaySpread` 警告と公開条件の相違を記録した。旧試作と新実験のIDを混ぜていない。

### 条件数だけ確認するとき

次はMATLABで条件表だけを作る操作。コード作成時点では未実行。

~~~matlab
p = runExperiment("plan");
[height(p),nnz(~p.mono),nnz(p.mono),sum(p.methods)]
p(p.scene=="A1" & p.speed==30,["layout","link","methods"])
w = runExperiment("plan",struct('dmrs',[2 3 4],'windows',[1 8 40 100]));
[height(w),sum(w.methods)*4]
~~~

- [ ] 1.6 上から順に `[420 234 186 1122]`、A1の7行・19出力、`[1260 13464]`。窓長違いは同じ受信波形の切り出しとして数えた。
- [ ] 1.7 A〜G順の受信件数は84、88、100、92、16、8、32。E1〜E4の速度の再展開がなく、前方と車間で同一のBBは1行。G1〜3のラベルは同一走行にまとまる。
- [ ] 1.8 `rx=1` では空間ヌルを除いた協力3方式、単独1方式。`idealReference=true` の真値対照は主比較の外にある。

## 2　幾何・電力の検算（Notion 5.1〜5.4）

実験開始後の検算用。次の例はアンテナ中心と各素子で計算した値を表示する。`scene`、`layout`、`link` を変更して他の行も照合する。

~~~matlab
addpath(genpath("config"),genpath("src"))
p = runExperiment("plan");
q = table2struct(p(p.scene=="A1" & p.speed==30 & p.layout=="front" & p.link=="AB",:));
c = common();
s = buildScenario(q,c);
z = scatteringDraw(s,c,13);
a = pathTruth(s,0,c,z,true,true);
a.state.elements
[a.centre.relative(2), a.centre.hz(2)]
~~~

| ID | 確認 | 独立に求める値・許容差 | 実測値・証跡 |
|---|---|---|---|
| 2.1 | A1前方、AB、30 km/h | 超過長33.646 m、周波数差の絶対値314.85 Hz | |
| 2.2 | A1車間、AB、30 km/h | 2.135 m、6.36 Hz | |
| 2.3 | A1、BB、30 km/h | 往復長34.540 m、303.88 Hz | |
| 2.4 | C3車間、AB | 右面だけが可視。中心 (60,−1.95,1.5)、ばらつき前17.30 dBsm | |
| 2.5 | D1前方、AB | Q=(20,9,1.6)、TE約−4.2 dB、TM約−32.7 dBの直達比 | |
| 2.6 | D3、AA／BB／AB | 壁終端68でAAは壁外、BBはx=40、ABはx=60。88への延長でAAも有効 | |

- [ ] 2.7 2.1〜2.3は素子中央、時刻0、P高さ1.5 m。$\|A-P\|+\|P-B\|-\|A-B\|$ を電卓で再計算し、長さ±0.001 m、周波数±0.02 Hz以内。速度の射影から計算した長さ変化率と前後10 µsの中心差分も比較した。
- [ ] 2.8 東向き4本の隣接素子のy差は $\lambda/2$、西向きは符号が逆。位相差は $-2\pi(L_m-L_1)/\lambda$ と一致する。送受信位置とPを同じ高さにした場合は平面距離と一致する。
- [ ] 2.9 [tracePaths.m](src/channel/tracePaths.m) の `r.gain` を二乗した値を独立計算した。等利得・固定RCS・遮蔽なしで $P_P/P_0=\sigma_P d_{AB}^2/(4\pi d_{AP}^2d_{PB}^2)$。単独時の直達電力は0。
- [ ] 2.10 乱数の掛け方を確認。`z.p` と各面の `z.car` は走行中・全素子で一定。`pedDBsm=-10` は線形0.1 m²。固定値と角度モデルの比較を区別した。
- [ ] 2.11 [vehicleScatter.m](src/channel/vehicleScatter.m) で2.4を確認。可視条件は両脚の内積が正。不可視面の電力は0。車体の反射点数1／5で係数表が切り替わる。電力合わせは乱数前の平均で比較した。
- [ ] 2.12 [wallReflection.m](src/channel/wallReflection.m) の `q`、`gamma`、`inside` で2.5、2.6を確認。複素係数の位相、距離減衰を各1回反映している。

## 3　場面固有のチェック（第3章）

- [ ] 3.1 B1の柵は8〜40 m、B2〜4は32〜64 m。B2で4096分割の先頭x=32.00390625 m、y=3.125 m、z=0.60 m。Pはy=2.375 m。板上端0.775 mの外にある鏡面点を加えていない。
- [ ] 3.2 B2前方時刻0、無遮蔽、受信中心の**線形平均電力**で柵／Pが設定の10、20、30 dBになる。単一試行の複素和を校正に使っていない。Pを消しても `z.eta` が同一。
- [ ] 3.3 Bの同一シードで `coarse.railGain(i)` と細かい側の対応する2個の複素振幅の和が一致。分割数以外を固定し、[compareStudies.m](compareStudies.m) の95%区間が平均電力差±0.5 dB、検出率差±0.01に収まるかを別々に記録。区間が広い場合は未判定。
- [ ] 3.4 B4の横断は約5.33秒、y=0は約1.58秒。D5は約10.83秒と約4.33秒。端数窓を捨てるため最終判定時刻と幾何学的な終了時刻を区別した。
- [ ] 3.5 C1〜3は西へ30 km/h、C4は東へ10 km/h。C4開始時のA–Pは開、B–Pは遮。ABとBAで遮蔽脚が逆になる。20 dBを1脚だけに与えると振幅は1/10、電力は1/100。
- [ ] 3.6 E1〜4で車両のx一致は4.80、3.60、2.88、2.40秒。BのP通過時刻は別途 $(80-x_{P,0})/(v+1.5)$ で検算した。
- [ ] 3.7 F1は1台、F2は2台。`turnStart` と `turnEnd` の直前直後で車体・法線・速度が連続し、円弧半径は7.5 m。旋回車が電波の送信を行っていない。
- [ ] 3.8 G1走行の時刻0、1.5、3秒に `roadState` を呼び、Pのy=6.5、4.25、2 mを照合。A脚・B脚は順に「開・遮」「遮・遮」「開・開」。G4期限は $\min(29.5/v,3.275/1.5)$。

## 4　通信とセンシングをつなぐ（4.1、5.5〜5.8節）

実験開始後、[README第1節](README.md#status) の少数試行で `folder` を得たら、次のように先頭窓を開く。観測窓を変えた場合はファイル名も合わせる。

~~~matlab
base = fullfile(folder,"C000001");
ex = fullfile(base,"examples","present-000001");
t = load(fullfile(ex,"firstSlot.mat"));
w = load(fullfile(ex,"window-1.mat"));
mean(abs(t.tx.wave).^2)
norm(t.y-sum(t.parts,3),"fro")
size(t.grid)
fieldnames(w.snapshots)
~~~

- [ ] 4.1 [linkResources.m](src/communication/linkResources.m) の `allRE` に重複と欠落がない。40 RBなら480×14=6720 RE。PSCCH占有位置、AGC複製、最終ガードの0、1レイヤの送信波形を確認。
- [ ] 4.2 `t.tx.wave` の平均電力は1。`t.pilotRE` を `ind2sub([480 14],...)` で変換し、シンボルの種類数が2／3／4。`tx.dataRE` と `tx.tbs` が割当と整合する。
- [ ] 4.3 `t.y` は4成分の和に一致し、受信グリッドは480×14×4。AWGNの複素時系列分散は $Nf_s/B$。同じ条件・走行番号の評価Pあり／なしで第4成分が一致。熱雑音と基準SNRの同時適用がない。
- [ ] 4.4 1本の経路の分数遅延で、補間後の位相傾斜、振幅、搬送波位相の時間変化を直接求めた値と比較。スロット境界をまたいでも位相が連続。高速条件と急な遮蔽変化で境界補間の誤差を記録。
- [ ] 4.5 `reshape(t.grid,480*14,[])` から `pilotRE` を抽出し、送信DM-RSで割った値が `t.obs.h` と一致。DM-RSの時刻差には無送信区間が含まれる。
- [ ] 4.6 `communication.csv` の送信TBキーが一意。既知SCI条件の `tbFail`、`sci1Fail`、`sci2Fail` を個別に確認。TB復号失敗窓も `evaluation.csv` に残っている。単独は通信成績の対象外。
- [ ] 4.7 [projectDirect.m](src/sensing/projectDirect.m) に同じ見本 `d` を入力。noneは恒等、残り3方式は完全一致した理想見本を数値精度内で消す。実際の伝搬波形の残差は別途記録。
- [ ] 4.8 [testDesign.m](tests/testDesign.m) の `testProjection` で、射影後の見本を直接使ったスコアと高速計算が一致。分母が許容値以下のセルは `-Inf`。候補ラベルや真値の変更で通常4方式のスコアが変わらない。
- [ ] 4.9 `snapshots.none` と各方式のマップを同じ表示範囲で比較。直達波の抑圧量とPの残留率を両方確認。基準方式は入力成分があるとき0 dB、残留率1。

## 5　採点と再現性（5.9〜5.10節）

- [ ] 5.1 `phase`、`rep`、`scatterSeed` と `manifest.json` を照合。校正と評価の乱数範囲が分離され、Pあり／なしに対応する方式間では必要な乱数が共通。
- [ ] 5.2 `windows.csv` で校正用の1方式・1窓長だけを選び、最大スコアを昇順に並べて $\lceil0.99N\rceil$ 番目が窓しきい値。走行ごとの最大値を再度並べた値が走行しきい値。等号は検出に含めない。
- [ ] 5.3 背景未知の対照では `calibrationFrom` と `thresholds.csv` の `source`、しきい値の一致を確認。条件ごとに独立再校正した試験と区別した。
- [ ] 5.4 下の計算を同じ方式・窓長の `summary.csv` に照合。対応0件ならRMSEはNaN。Pと背景の両方に合う候補だけが出た窓は曖昧として処理される。
- [ ] 5.5 `nFailed/nTB`、成功TB合計／経過秒、さらに割当Hzで割った値を算出。送信間隔2／4の無送信時間と重複窓に注意。複数方式のTBを合算していない。
- [ ] 5.6 `timeline=true` で未検出走行も累積検出率の分母に含めた。E・G4の期限、B脚の見通し回復、初回検出の窓末時刻を確認。通知未実装の欄を到着時刻として集計していない。
- [ ] 5.7 独立な割合はWilson 95%区間、重複窓・方式差は走行単位の再標本化。`paired.csv` の符号は各方式からnoneを引く向き。
- [ ] 5.8 `runExperiment("plot",folder)` で再描画し、`figure_index.csv` の元条件・省略理由・エラー、PNG／PDF／FIGを確認。保存済みCRCとしきい値が一致する。
- [ ] 5.9 中断再開の検証用フォルダで、完了済み条件の再利用、未完了条件の再計算、最終集計に同じキーが2回出ないことを確認。経過秒、最大メモリ、出力量も記録。

~~~matlab
e = readtable(fullfile(base,"evaluation.csv"),"TextType","string");
e = e(e.method=="none" & e.slots==1,:);
p = e(e.phase=="present",:);
n = e(e.phase=="absent",:);
hit = p.pScore > p.gamma;
[mean(hit),mean(n.maxScore > n.gamma),sum(hit),sum(~hit)]
sqrt(mean(p.errorM(hit).^2))
10*log10(sum(p.signal)/sum(p.interference))
~~~

## 6　判定記録

| ID | 期待値 | 実測値・ファイル・行番号 | 判定（合格／要調査／未実施／対象外） | 次に確かめる点 |
|---|---|---|---|---|
| | | | | |
| | | | | |
| | | | | |

結果の良し悪しと実装の正しさは別に記録する。たとえばC3で検出率が低い場合、幾何・成分別電力・射影後のP残留率・独立評価の誤警報率を先に確認する。採用判断はISAC-R-13の結果とPull requestsで行う。
