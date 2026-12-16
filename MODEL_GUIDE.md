# ISAC-R-13　数式から読む実験1のコード

[Notionの設計・モデル](https://app.notion.com/p/4248fd2101d680608c7fe015735ca2cb) ｜ [README](README.md) ｜ [手動チェックリスト](MANUAL_CHECKLIST.md)

対象は第3章A〜G、第4章の実験手順、第5章の物理モデルと評価。2026年12月16日のコード作成時点で、新しい経路の動作・性能は未検証。本文中の数値例は設計上の期待値。

## 1　A1を1回追う

Aは道路の東に向かって時速30 kmで走る。Bは40 m先を同じ速さで走る。歩行者Pは前方の歩道に立っている。Bの受信機には、Aから直接届く信号と、Pを経由した信号が重なって入る。各受信素子には雑音も加わる。Aから送った1つのTBがどこを通るか、次の順で読める。

| 順 | ファイルと探す変数 | 変数に入るもの |
|---|---|---|
| 1 | [runExperiment.m](runExperiment.m) → [experimentPlan.m](src/experimentPlan.m) の `q` | A1、front、30、AB、DM-RS数、SNRなど、実際に受信する1条件 |
| 2 | [runCondition.m](src/runCondition.m) → [runLink.m](src/runLink.m) の `phase`、`rep` | 校正用Pなし、評価用Pなし、評価用Pありの区分と走行番号 |
| 3 | [generateTx.m](src/communication/generateTx.m) の `grid`、`tx.wave` | データと既知の参照信号を配置した送信格子、時間波形 |
| 4 | [roadState.m](src/scenario/roadState.m) → [tracePaths.m](src/channel/tracePaths.m) の `r` | 時刻ごとのアンテナ・反射点の位置、各経路の長さと複素振幅 |
| 5 | [applyChannel.m](src/channel/applyChannel.m) の `parts`、`y` | 直達、P、背景、雑音の順に並べた診断用成分と、それらの複素和 |
| 6 | [receiveGrid.m](src/communication/receiveGrid.m) の `grid`、`o.h` | 復調後の全データと、参照信号で割った受信値 |
| 7 | [decodeLink.m](src/communication/decodeLink.m) と [scorePedestrian.m](src/sensing/scorePedestrian.m) | 送信TBのCRCと、歩行者候補の照合スコア |
| 8 | [measureWindow.m](src/evaluation/measureWindow.m) → [evaluateResults.m](src/evaluation/evaluateResults.m) | 検出候補の真値との対応、独立した校正値を使った評価、指標の分母と分子 |

**例**　DM-RSを3シンボル、連続40スロットにすると観測時間は20 ms。送信TBは40個。協力観測では、この40スロットの観測を4回異なる方法で処理する。通信成績の分母は40個のまま。複数の窓長を指定した場合は同じスロットを再利用し、窓ごとに射影と照合をやり直す。

## 2　実験条件を選ぶ（第3・4章）

[common.m](config/common.m) に既定値、[studySettings.m](config/studySettings.m) に入力チェック、[scheduleResources.m](src/communication/scheduleResources.m) に送信時刻と観測窓がある。設定は`runExperiment("plan",opts)` と `runExperiment("run",opts)` の両方に使える。

| 入力 | 値と意味 |
|---|---|
| `scenes`、`layouts`、`links`、`speeds` | 例は `["A1","C3"]`、`"between"`、`["AB","BB"]`、`[30 60]`。ABはA送信・B受信、AAとBBは単独。空なら全対象 |
| `dmrs`、`windows` | 既定3、40。主比較は `[2 3 4]` × `[1 8 40 100]`。30 kHzの1スロットは0.5 ms |
| `snrDB` | 暫定10。予備走査例は `-10:5:30`。実際の直達波のSNRは距離と遮蔽で変わる |
| `nCalibration`、`nEvaluation` | 暫定各100走行。1条件につき校正100、評価Pなし100、評価Pあり100。1窓ずつなら合計300窓。1%付近の推定精度を保証する本数は未確定 |
| `timeline`、`hopSlots` | 既定falseなら先頭の1窓ずつ。trueなら40スロット刻みが暫定値。端数窓は捨て、同じ走行の窓は相関を考慮 |
| `rb`、`rx`、`spacing` | 1実行で各1値。20／30／40 RB、1／2／4素子、1／2／4スロット間隔から選ぶ。基準は40、4、1 |
| `fixedCount` | falseなら同じ期限内で間引く。trueなら送信回数を固定し、窓を $(N-1)D+1$ スロットに延長。$D$ は間隔 |
| `energySlots` | 既定0は各送信スロットの電力一定。正の値なら指定した基準スロット数分の総エネルギーを実送信回数で割る。1窓長・先頭窓のみ指定し、基準雑音を固定。例は `energySlots=40` で20 ms相当のエネルギーを比較 |
| `background` | `"full"` は反射と遮蔽、`"reflection"` は反射のみ、`"shadow"` は遮蔽のみ、`"none"` は両方なし。配列指定可。身体反射の有無は別管理 |
| `direct`、`noiseMode` | 直達成分の有無と `"reference"`／`"thermal"`／`"off"`。雑音なしのPのみはA1、direct=false、off、評価Pあり |
| `pedDBsm`、`shadowDB` | 人体は既定NaNで角度モデル。固定−20、−10、0 dBsmも選べる。遮蔽は1脚20 dBが暫定、0、10、30、Infも指定可能 |
| `railDB`、`railN`、`railSingle` | B2前方基準の強度10／20／30 dB、4096／8192分割、単点対照の有無 |
| `vehiclePoints`、`visibleFaces`、`matchVehiclePower`、`vehicleDB` | 5／1点、可視判定、開始時の平均電力合わせ、車両RCSの追加増減。電力合わせと強度変更は別々に試す |
| `pol`、`wallEnd`、`stopD4`、`altPosition` | TE／TM、壁の終端68／88 m、停止版D4、EとFの追加位置 |
| `idealReference`、`delayOnly` | 真値の直達成分を引く診断用の追加方式、ドップラーを0 Hzに固定する対照。方向探索は残る |
| `calibrationFrom` | 別条件の `thresholds.csv` を1受信条件に適用。背景の有無で誤報が増えるかを同じしきい値で評価する。探索・波形・窓などの整合を確認 |
| `saveExamples`、`makeFigures` | 代表データの保存と集計後の作図を個別に選ぶ。両方とも既定true |

### 場面を探す

初期値は [config/scenarios](config/scenarios) のA.m〜G.mにある。時刻・期限は [buildScenario.m](src/scenario/buildScenario.m)、瞬間の座標は [roadState.m](src/scenario/roadState.m) で求める。

| 場面 | 時刻の扱いと確認点 |
|---|---|
| [A](config/scenarios/A.m) | 通常走行は暫定1秒。A3とC4は既定で $y=4.9$ mまで。接近の終点は `approachEndY` で指定 |
| [B](config/scenarios/B.m) | B1の柵はx=8〜40、B2〜B4は32〜64。B4は8 m横断。車線中心通過時刻も記録 |
| [C](config/scenarios/C.m) | Tの速度符号で東西と法線が変わる。C4のB–P遮蔽は送信方向に合わせて片脚を選ぶ |
| [D](config/scenarios/D.m) | D2・D3は車間、D5は16.25 m横断。停止版D4は独立した対照 |
| [E](config/scenarios/E.m) | BがPの横に来る期限は $(80-x_{P,0})/(v+1.5)$、車同士が並ぶ時刻は $80/(2v)$。遅い方の0.25秒後までが暫定範囲 |
| [F](config/scenarios/F.m) | 左折車の速度10 km/h、半径7.5 m。直進、円弧、接線方向の直進を切り替える。2台とも電波を反射する。旋回終了後0.5秒まで |
| [G](config/scenarios/G.m) | G1・G2・G3を指定すると共通のG1走行を選ぶ。時系列で0、1.5、3秒を確認。G4期限は $\min(29.5/v,3.275/1.5)$ 秒。期限の0.25秒後まで |

## 3　UWICOREと5G Toolboxの受け渡し（第4章、5.7節）

固定版の [UWICORE本体](https://github.com/uwicore/NR-V2X-SL-LinkLevelSimulator/blob/8c2f55fd0c86878d15b97d9255b8dd3bab725e1a/NRV2XSL-LinkLevelSimulator.m) を手順の基準にした。既存の標準チャネル試験は [runCommunicationBaseline.m](runCommunicationBaseline.m)。A〜Gは固定版の個別関数を呼び出す。

| 固定版の場所 | 本実験のファイル | 計算内容 |
|---|---|---|
| 18〜74、381〜384行 | [linkResources.m](src/communication/linkResources.m) | `getMCSinformation(10,1)`、`nrSidelinkIndices`。PSCCH 3シンボル・10 RB、AGCとガードを含め全REの重複・欠落を検査 |
| 395〜464行 | [generateTx.m](src/communication/generateTx.m) | SCI2の2A相当35ビット、`nrTBSSidelink`、`nrULSCH`、`DataControlMultiplexing`、`nrSCI1Encode`、PSSCH・PSCCHと各DM-RSを生成。データREと符号化率は割当から再計算 |
| 468〜500行 | 同上 | 送信重み $[1,0]$ の有効な1枝を生成。第2シンボルを第1に複製。`nrOFDMModulate` のFFT長は1024、窓処理0。全スロット平均電力で正規化 |
| 509〜551行 | [applyChannel.m](src/channel/applyChannel.m)、[receiveGrid.m](src/communication/receiveGrid.m) | 3次元伝搬、AWGN、理想同期、`nrOFDMDemodulate`。診断成分も同じ復調器を通す |
| 575〜638行 | [decodeLink.m](src/communication/decodeLink.m) | `nrChannelEstimate`、`nrEqualizeMMSE`、SCI復号、`nrPSSCHDecode`、CSI重み付け、`nrULSCHDecoder`。各TBでデコーダをリセット |

SCI1は固定版と同様にサイズに応じた乱数ビットを符号化する。受信側は送信側のSCI1 CRCとDM-RSを既知として使う。`tbFail` はこの条件のTB誤り、`jointDelivered` はSCI1・SCI2・TBがすべて通ったときの情報ビット数。制御フィールドを解析して未知の割当を復元する機能は将来の拡張。復調後の通信入力に掛ける $10^5$ は全条件共通の数値スケールで、信号と雑音をともに拡大する。

## 4　位置がどう受信波になるか（5.1〜5.6節）

### 4.1　車体座標とアンテナ

道路上の座標をm、時刻を秒に統一する。`p` は車体中心直下の位置、$\delta_j$ は前・左・上の順に測った反射点までの距離。左折すると同じ右面でも道路上の向きが変わる。

$$
q_j=p+R_z(\psi)\delta_j,\qquad n_j=R_z(\psi)n_j^{\rm local}.
$$

[vehicleScatter.m](src/channel/vehicleScatter.m) の `pos = v.origin+local*v.R.'` は各点を行ベクトルで書いた式。`normal` は向きだけを回転する。[roadState.m](src/scenario/roadState.m) の `g.elements` はアレイ中心 $b$ に車体左方向のずれを足す。

$$
b_m=b+\left(m-\frac{N_R+1}{2}\right)\frac{\lambda}{2}
[-\sin\psi,\cos\psi,0],\quad m=1,\ldots,N_R .
$$

$N_R=4$ なら素子のずれは $[-3,-1,1,3]\lambda/4$。単独でも送信位置は屋根中央、受信位置は各素子。自己干渉は理想除去する。

### 4.2　長さ・位相・ドップラー

[tracePaths.m](src/channel/tracePaths.m) の `r.length` は物理的な全長、`r.ref` は送信点から受信アレイ中心までの直線距離。単独では `r.ref=0`。第1行が直達、第2行がP、第3行以降が背景。

$$
L_{jm}=\|a-q_j\|+\|b_m-q_j\|,\quad
\tau_{jm}=L_{jm}/c,\quad \ell_{jm}=L_{jm}-L_{\rm ref}.
$$

`r.relative` が $\ell$、`r.delay` が $\tau$、`r.field` が複素振幅に $\exp(-j2\pi\ell/\lambda)$ を掛けた値。理想同期後の時間軸を使うので、直達波にも受信素子ごとの長さの差が残る。

[pathTruth.m](src/channel/pathTruth.m) は $h=10^{-5}$ 秒の中心差分で正解の周波数を求める。

$$
\nu=-\frac{\ell(t+h)-\ell(t-h)}{2h\lambda}.
$$

`hz` は相対ドップラー、`absoluteHz` は $L$ の差分による絶対値基準の符号付き周波数。搬送波位相に運動が含まれるため、受信波にこの周波数を再度掛けると二重計上になる。

### 4.3　受信電力から波の振幅へ

[tracePaths.m](src/channel/tracePaths.m) で利得0 dBiを線形1として、`free` と `point` を先に作る。$P_t$ は送信電力、$d_1,d_2$ は反射点の前後の距離、$A$ は遮蔽損失。

$$
P_0=P_t\left(\frac{\lambda}{4\pi d_0}\right)^2,\qquad
P_j=\frac{P_t\lambda^2\sigma_j}{(4\pi)^3d_1^2d_2^2}10^{-A/10}.
$$

波に掛けるのは振幅なので `r.gain` は $\sqrt{P_j}$ と散乱位相を組み合わせる。例えば20 dBの損失は電力を1/100、振幅を1/10にする。[blocked.m](src/channel/blocked.m) は各脚を車体座標に戻し、3軸の直方体内に入る区間が重なるか調べる。他の車両が経路を遮るときだけ、その脚に1回損失を与える。`r.block` には幾何学的な交差を、`r.gain` にはその条件で損失を適用した結果を残す。

### 4.4　歩行者と車両（5.4.2節）

$$
\sigma_{P,\mathrm{dBsm}}=-1.37-3\sin^2(\beta/2)+X,\qquad
X\sim\mathcal N(-s^2\ln(10)/20,s^2).
$$

`tracePaths` の `cosine` はPから見た送受信方向の内積。$-3\sin^2(\beta/2)=-1.5(1-\cos\beta)$ と書き換えた。[scatteringDraw.m](src/channel/scatteringDraw.m) の `multiplier` が $10^{X/20}e^{j\chi}$ を生成する。人体は $s=3.94$ dB、車両は3.41 dB。位相 $\chi$ は一様乱数。走行中は同じ乱数を持ち、角度と距離を更新する。

車両の両脚から見える面を [vehicleScatter.m](src/channel/vehicleScatter.m) の `visible` が選ぶ。$u_t,u_r$ は面から各アンテナへ向かう単位ベクトル。

$$
V_j=\mathbf1(n_j^\top u_t>0)\mathbf1(n_j^\top u_r>0),\qquad
h=R^\top(u_t+u_r)/\|u_t+u_r\|.
$$

内積の数値許容値は $10^{-10}$。二等分方向の長さが $10^{-12}$ 以下なら除外する。`phi` は車体正面0°、左90°の方位角。`theta` は真上0°の天頂角。`centres` に中心角と幅、`param` にピーク値と最大減衰を置く。

$$
A_\phi=\min(12(\Delta\phi/w_\phi)^2,A_{\max}),\quad
A_\theta=\min(12((\theta-\theta_c)/w_\theta)^2,A_{\max}),
$$
$$
S_1=\max(S_{\rm peak}-\min(A_\phi+A_\theta,A_{\max}),11.25),\qquad
\sigma_j=V_j10^{(S_1-3\sin^2(\beta/2)+X_j)/10}.
$$

1点対照では車体中央で角度区分を選び、5点時には各面ごとの表を使う。係数は [3GPP TR 38.901 v19.3.0 表7.9.2.1-4・5](https://www.etsi.org/deliver/etsi_tr/138900_138999/138901/19.03.00_60/tr_138901v190300p.pdf#page=120)。Type 3への適用、直方体での裏面除去は本研究の仮定。`matchVehiclePower` では受信中心、初期位置、無遮蔽での5点可視モデルの平均受信電力を基準に、各車の振幅倍率を一度だけ決める。

### 4.5　ガードレール（5.4.3節）

`scatteringDraw` 内の `rail` で横板を等分する。`weights` は各点の $1/(d_1d_2)^2$。共通係数は比を取ると消える。

$$
\Delta x=32/N,\quad q_i=(x_s+(i+1/2)\Delta x,3.125,0.60),\quad
\eta=\frac{10^{C_G/10}\bar\sigma_P/(d_{AP}d_{PB})^2}
{\Delta x_{\rm ref}\sum_i 1/(d_{Ai}d_{iB})^2}.
$$

基準はB2前方の時刻0、8192分割。`railGain` は $\sqrt{\eta\Delta x}\,z_i$。$z_i$ は平均0、平均二乗振幅1の独立な複素ガウス乱数。4096分割では隣り合う細かい乱数を足して $\sqrt2$ で割るため、両方で同一散乱場を比較できる。`railSingle` は横板中点に1点を置き、その配置の開始時に全体の平均受信電力を合わせる。各点の複素波を加算するため、同じ平均強度でも時刻とアンテナで打ち消し方が変わる。

### 4.6　有限壁（5.4.4節）

[wallReflection.m](src/channel/wallReflection.m) はAを壁 $y=9$ で鏡映し、鏡像と受信素子を結ぶ直線が壁と交わる点Qを計算する。$4\le x_Q\le x_{\max}$、$0\le z_Q\le6$ で有効。`ct` は壁法線と入射方向のなす角の余弦。

$$
\kappa=0.0462 f_{\rm GHz}^{0.7822},\quad
\epsilon_r=5.24-j\frac{\kappa}{2\pi f_c\epsilon_0},\quad
u=\sqrt{\epsilon_r-1+\cos^2\theta}.
$$
$$
\Gamma_{\rm TE}=\frac{\cos\theta-u}{\cos\theta+u},\qquad
\Gamma_{\rm TM}=\frac{\epsilon_r\cos\theta-u}{\epsilon_r\cos\theta+u}.
$$

`tracePaths` の壁経路は `free*gamma/r.length(end)`。電力比は $(d_0/L_w)^2|\Gamma|^2$。TEは電界が入射面に垂直、TMは平行と仮定した対照で、混合偏波は扱わない。

### 4.7　時間波形と雑音（5.5〜5.6節）

$$
y_m(t)=\sum_j g_{jm}(t)e^{-j2\pi\ell_{jm}(t)/\lambda}
 x(t-\ell_{jm}(t)/c)+w_m(t).
$$

`applyChannel` の `delayTaps` は遅延をサンプル数に直し、整数の前後12点ずつを使う窓付きsinc補間で各点の寄与をタップに足す。4096本の遅延波形を個別に全長保存せずに複素和を作れる。OFDMシンボル境界でタップを再計算し、その間は複素線形補間。最大64サンプルの遅延と補間の長さが末尾のガード内に入ることを確認する。高速移動時の補間誤差と急な遮蔽変化は検証項目。

- 基準雑音は $P_{\rm ref}=P_t(\lambda/(4\pi\cdot40))^2$、$N=P_{\rm ref}10^{-\mathrm{SNR}_{\rm ref}/10}$。既定の1 Wは正規化基準。
- 熱雑音は $N=kTB10^{NF/10}$。既定290 K、7 dB。$B=12N_{\rm RB}\Delta f$。信号の絶対電力を扱うときは `txW` も設定する。
- 複素時系列の分散は $Nf_s/B$。実部と虚部に半分ずつ割り当てる。`parts(:,:,4)` が雑音、`sum(parts,3)` が最終受信信号。熱雑音・無雑音条件での `snrDB` 列は設定上のダミー値。

## 5　DM-RSから候補を求める（5.7〜5.8節）

**観測**　[receiveGrid.m](src/communication/receiveGrid.m) の `o.h` は実際のPSSCH DM-RS位置に限った $Y/X$。行がRE、列が素子。`o.f` は中心からの周波数、`o.t` は有効OFDMシンボル中央の実時刻。`o.d` は既知の送受信位置から計算する直達波の見本。

$$
d_{knm}=\exp[-j2\pi(f_c+f_k)(L_{0m}(t_n)-L_{0,\rm center}(t_n))/c].
$$

**射影**　[projectDirect.m](src/sensing/projectDirect.m) は $\alpha=d^Hz/(d^Hd)$ を求めて $z-d\alpha$ を返す。$H$ は複素共役転置。直達と同じ位相パターンの一部がPにも含まれると、Pまで小さくなる。

| コードの分岐 | 係数を推定する範囲 | 読む場所 |
|---|---|---|
| `none` | 入力全体をそのまま返す | `out = h` |
| `delayLS` | 時刻・素子を固定した周波数列 | `timeIndex` ごとに `accumarray` で内積を合計 |
| `spatialNull` | 1つのREの全素子 | `sum(...,2)`、1素子は対象外 |
| `jointProjection` | 1窓の全REと全素子 | `d(:)'*h(:)` |
| `mono`、`ideal` | 単独は1回評価。idealは評価用の直達成分を引く別対照 | [runLink.m](src/runLink.m) の `method=="ideal"` |

**探索**　[scorePedestrian.m](src/sensing/scorePedestrian.m) は長さ $L$、ドップラー $\nu$、受信アレイ左方向への方向余弦 $u$ で見本を作る。$m$ は中央を0とした素子番号。空間項は搬送波を用いる遠方界近似。

$$
s_{knm}=e^{-j2\pi f_k L/c}e^{j2\pi(t_n-t_1)\nu}e^{j\pi m u},
\qquad S=\frac{|(Ps)^HPh|^2}{\|Ps\|^2}.
$$

`correlate` の `delay`、`time`、`space` がそれぞれ式の3因子。欠けたREを観測数に含めず、実際の周波数と時刻で積和を計算する。射影は直交射影で $P^H=P=P^2$ なので、分子は $|s^HPh|^2$。分母 `energy` は全要素数から射影で消えたエネルギーを引く。大きな射影行列を作る必要がない。明示的に見本を射影する照合コードは [testProjection](tests/testDesign.m) に置いた。

- 探索の暫定値は全長差0〜200 mを4 m刻み、−1500〜1500 Hzを25 Hz刻み、方向余弦−1〜1を0.25刻み。受信1本では方向を固定し、対応判定から外す。左右一列のアレイでは前後の区別に限界がある。
- 残るエネルギーの比が $10^{-10}$ 以下なら観測不能とし、スコアを $-\infty$ にする。各軸の直前より大きく直後以上の局所最大を候補とする。3軸の隣接セルを使い、同点時は先のセルを優先する。
- 判定後の対応付けは暫定で長さ±10.41 m、周波数±25 Hz、方向余弦±0.25。窓ごとの主ローブ実測後に、共通許容値と条件別の感度を再確認する。周波数格子の間隔と物理的な分解能 $1/T$ は異なる。

## 6　判定と成績（5.9節）

[calibrate.m](src/evaluation/calibrate.m) は校正用のPなしで各窓の最大スコアを昇順に並べ、$\lceil(1-P_{\rm FA})N\rceil$ 番目を採用する。走行用には各走行の最大値から同様に決める。判定は厳密な $S>\gamma$。100窓の校正なら99番目。評価100窓に誤警報1件を強制する処理はない。

[measureWindow.m](src/evaluation/measureWindow.m) は候補を生成した後、最初と最後のDM-RSの中間時刻の真値と照合する。Pだけに対応し得る候補の最大値が `pScore`、背景にも一致する最大値が `ambiguousScore`。同一Pに複数候補があるときは最高スコアの1件を誤差計算に使う。真値は通常4方式の候補生成から隔離してある。

| 集計列 | コードの計算と読み方 |
|---|---|
| `bler`、`jointBler` | TB失敗数／初回送信TB数。後者はSCI失敗も未達。主集計は評価Pありのみ、単独は対象外 |
| `goodputMbps`、`efficiency` | 成功TBビット合計を無送信時間込みの経過秒で割り、Mbpsに換算。利用効率は割当Hzと経過秒の積で割る。情報量はTB単位の近似 |
| `pd`、`pfa` | Pありで `pScore > gamma` の窓の割合、Pなしで `maxScore > gamma` の窓の割合。未検出も分母に含む |
| `separation`、`ambiguousRate` | 厳格な採点を採用し、曖昧な候補だけの窓は検出にも分離にも数えない。このため背景ありの分離成功率は現在の検出率と同じ。曖昧な候補が1個以上出た率も併記 |
| `rmseM`、`rmseHz` | 対応した $N$ 件で $\sqrt{\sum_i(\hat x_i-x_i)^2/N}$。0件はNaN。単独は往復長、協力は超過長。`nMatched` と `nMiss` を併記 |
| `suppressionDB`、`pRetained` | 直達の処理前／処理後をdBに変換。Pは処理後／処理前を比率で記録。対象成分なしはNaN |
| `scnrDB` | 診断時だけ真値方向の見本を射影し、同じ重みで各成分を照合。$10\log_{10}[\sum P_P/\sum(P_{\rm direct}+P_{\rm bg}+P_{\rm noise})]$。未検出窓も含む |
| `confusion`、`confusionAbsent` | C・Fで、Pに一致せず車体に一致する候補がしきい値を超えた窓の割合。Pあり・なしを別々に集計 |
| `firstDetection`、`deadlineRate` | 走行用しきい値を超えた最初の正しい窓の終了時刻。実時間での計算遅延は含まない。E・G4は期限までに検出した走行数／全評価Pあり走行数。`timeline=true` が必要 |
| `recovery`、`afterRecoveryDelay` | B–Pの遮蔽が解けた最初の観測窓の終了時刻と、そこから最初の正しい検出までの遅れ。Bを含む観測に適用 |

独立な比率は [rateInterval.m](src/evaluation/rateInterval.m) のWilson区間。複数窓と方式差は [driveBootstrap.m](src/evaluation/driveBootstrap.m) で走行単位に1000回再標本化する。`paired.csv` の差は各方式の検出率から `none` の検出率を引いた値。1走行だけでは走行間のばらつきは推定できない。

## 7　結果の読み方と再作図

実行後は `results/ISAC-R-13/<実行ID>/` を起点にする。`config.mat` はNaNやInfを含む設定も保持する。JSONでは非有限値がnullになるので、再現にはMATを使う。

1. `conditions.csv` の受信条件IDを `summary.csv` で検索し、方式・窓長・分母を見る。`scenario.mat` は各条件の時刻表。
2. 条件フォルダの `windows.csv` には校正窓と評価窓、`thresholds.csv` には窓用・走行用しきい値がある。固定しきい値を流用した場合は校正元の記録を参照する。
3. `evaluation.csv` から `windowID` で `candidates.csv` を引く。後者は評価用のしきい値適用前の局所最大。候補0件では明細行がない。`communication.csv` は協力時の評価TBを各1回記録し、`run` と `startSlot <= slot < stopSlot` で対応付ける。
4. `examples/present-000001/firstSlot.mat` の `tx.wave`、`parts`、`grid` と `window-40.mat` の `o`、`truth`、`snapshots` で先頭窓を追う。例の保存は各評価群の走行1に限定し、成功・失敗を見て選ばない。全走行の判定時刻は `drives.csv`。
5. [generateAllFigures.m](src/visualization/generateAllFigures.m) は条件ごとの比較図を作る。ROC・マップ・軌跡・初回検出は各グループでDM-RS 3、40スロット、10 dBに近い代表例。`figure_index.csv` に使用データと省略理由を記録。`error:` の行は要調査。

以下は実験後に使う例。`folder` は実行時の第2戻り値。

~~~matlab
runExperiment("plot",folder)
addpath("src/visualization")
generateAllFigures(folder,struct('scene',"C3",'speed',30,'link',"AB"))
~~~

[compareStudies.m](compareStudies.m) は1要因だけ変えた保存済みの結果を比較する。各実行から同じ1受信条件・窓長を選び、走行番号と散乱シードを照合する。例はB2の分割数の収束確認。

~~~matlab
pick = struct('scene',"B2",'layout',"front",'speed',30,'link',"AB", ...
    'slots',40,'dmrs',3,'snrDB',10);
[delta,output] = compareStudies([dir4096 dir8192],"railN",pick);
~~~

`comparison.csv` の `deltaPd` は後者から先頭実行を引いた比率差。`deltaPowerDB` は窓中央の各背景経路の電力和を全窓で合計した比。干渉による強め合い・打ち消しは検出率の比較に反映される。図はPNG・PDF・FIGの3形式。

**実装範囲**　理想同期、既知パイロット、単独の自己干渉の理想除去、初回送信、固定MCSが前提。通知の遅延と誤り、適応制御、残留自己干渉、位相・量子化雑音、地面反射、H・Iは将来課題。`notification` は未評価のためNaN。新規コードの実行時間、最大メモリ、実測の検出率・通信性能は未取得。
