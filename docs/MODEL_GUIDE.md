# ISAC-R-13　数式とコードの対応

[実行手順](../README.md) ｜ [実験計画と座標](PLAN.md) ｜ [手動チェックリスト](MANUAL_CHECKLIST.md) ｜ [Notionのモデル解説](https://app.notion.com/p/4248fd2101d680608c7fe015735ca2cb)

## 1　A1の計算を追う

Mac 1が最初に計算するM01を例にする。Aは40 km/hで東に走り、自分で電波を送って受け取る。Pは (56, 6.5) m に立っている。送信直後の歩行者反射が受信車に届くまでに進む距離は約112.75 m。受信機は4本のアンテナで、その反射に合う信号を探す。

| 順番 | ファイル | 処理 |
|---|---|---|
| 1 | [runMac.m](../runMac.m) | [担当表](../config/experiments.csv) のM01からA1・前方・AA・40 km/h・乱数の起点10013を読む |
| 2 | [fastPlan.m](../fast/fastPlan.m) | 受信7条件を波形生成5組にまとめる。どの波形を再利用するかは `bundle` 列で分かる |
| 3 | [buildScenario.m](../src/scenario/buildScenario.m)、[roadState.m](../src/scenario/roadState.m) | [A.m](../config/scenarios/A.m) の初期値から車、歩行者、受信素子の位置を計算する |
| 4 | [runFastBundle.m](../fast/runFastBundle.m) | 送信波を生成し、伝搬と雑音を加え、受信波をOFDM復調する |
| 5 | [scoreFastDrive.m](../fast/scoreFastDrive.m) | 各窓でDM-RSを取り出し、反射の候補を探す。候補の位置を正解と照合する |
| 6 | [calibrate.m](../src/evaluation/calibrate.m)、[evaluateResults.m](../src/evaluation/evaluateResults.m) | 校正データでしきい値を決め、評価データで検出率や誤警報率を計算する |

## 2　波形と試行を区別する

**受信条件**は場面、送受信方向、速度、背景、帯域、DM-RS数、送信間隔などが決まった組み合わせ。**観測窓**はその受信データを先頭からどこまで読むかを表す。1スロットは0.5 ms。例えば100スロット分のデータから、先頭1・8・40・100スロットでの判定を取り出す。

送信間隔2スロットなら20 msの窓でスロット0、2、…、38の20回分を読む。間隔4なら0、4、…、36の10回分を読む。受信時刻と観測終了時刻を保ち、ドップラー推定と通信の経過時間に使う。

校正用には歩行者なしの100試行を作る。評価用の各試行では、背景、雑音、送信データをそろえて、歩行者の成分を含む場合と取り除いた場合をそれぞれ復調する。送信波形は校正100回と評価100回で生成するため、M01の生成数は (3 × 100 + 2 × 40) × 200 = 76,000スロットとなる。

- `P−` は歩行者なし、`P+` は歩行者あり。協力観測では双方の通信も復号する。
- `M番号` は担当表の行、`job番号` は比較項目、`C番号` はそのjob内の受信条件、`rep` は試行番号。
- [runFastStudy.m](../runFastStudy.m) が各受信条件の保存を管理する。計算済みの条件には `completed.mat` が入る。

## 3　UWICOREと5G Toolboxの受け渡し（第4章、5.7節）

固定版の [UWICORE本体](https://github.com/uwicore/NR-V2X-SL-LinkLevelSimulator/blob/8c2f55fd0c86878d15b97d9255b8dd3bab725e1a/NRV2XSL-LinkLevelSimulator.m) を手順の基準にした。A〜Gは固定版の個別関数を呼び出す。

| 固定版の場所 | 本実験のファイル | 計算内容 |
|---|---|---|
| 18〜74、381〜384行 | [linkResources.m](../src/communication/linkResources.m) | `getMCSinformation(10,1)`、`nrSidelinkIndices`。PSCCH 3シンボル・10 RB、AGCとガードを含め全REの重複・欠落を検査 |
| 395〜464行 | [generateTx.m](../src/communication/generateTx.m) | SCI2の2A相当35ビット、`nrTBSSidelink`、`nrULSCH`、`DataControlMultiplexing`、`nrSCI1Encode`、PSSCH・PSCCHと各DM-RSを生成。データREと符号化率は割当から再計算 |
| 468〜500行 | 同上 | PSSCHを1レイヤで生成し、1本のアンテナから送信。第2シンボルを第1に複製。`nrOFDMModulate` のFFT長は1024、窓処理0。全スロット平均電力で正規化 |
| 509〜551行 | [applyTapBank.m](../fast/applyTapBank.m)、[receiveGrid.m](../src/communication/receiveGrid.m) | 3次元伝搬、AWGN、理想同期、`nrOFDMDemodulate`。診断成分も同じ復調器を通す |
| 575〜638行 | [decodeLink.m](../src/communication/decodeLink.m) | `nrChannelEstimate`、`nrEqualizeMMSE`、SCI復号、`nrPSSCHDecode`、CSI重み付け、`nrULSCHDecoder`。各TBでデコーダをリセット |

SCI1は固定版と同様にサイズに応じた乱数ビットを符号化する。受信側は送信側のSCI1 CRCとDM-RSを既知として使う。`tbFail` はこの条件のTB誤り、`jointDelivered` はSCI1・SCI2・TBがすべて通ったときの情報ビット数。復調後の通信入力に掛ける $10^5$ は全条件共通の数値スケールで、信号と雑音をともに拡大する。

## 4　位置がどう受信波になるか（5.1〜5.6節）

### 4.1　車体座標とアンテナ

道路上の座標をm、時刻を秒に統一する。`p` は車体中心直下の位置、$\delta_j$ は前・左・上の順に測った反射点までの距離。左折すると同じ右面でも道路上の向きが変わる。

$$
q_j=p+R_z(\psi)\delta_j,\qquad n_j=R_z(\psi)n_j^{\rm local}.
$$

[vehicleScatter.m](../src/channel/vehicleScatter.m) の `pos = v.origin+local*v.R.'` は各点を行ベクトルで書いた式。`normal` は向きだけを回転する。[roadState.m](../src/scenario/roadState.m) の `g.elements` はアレイ中心 $b$ に車体左方向のずれを足す。

$$
b_m=b+\left(m-\frac{N_R+1}{2}\right)\frac{\lambda}{2}
[-\sin\psi,\cos\psi,0],\quad m=1,\ldots,N_R .
$$

$N_R=4$ なら素子のずれは $[-3,-1,1,3]\lambda/4$。単独でも送信位置は屋根中央、受信位置は各素子。自己干渉は理想除去する。

### 4.2　長さ・位相・ドップラー

[tracePaths.m](../src/channel/tracePaths.m) の `r.length` は物理的な全長、`r.ref` は送信点から受信アレイ中心までの直線距離。単独では `r.ref=0`。第1行が直達、第2行がP、第3行以降が背景。

$$
L_{jm}=\|a-q_j\|+\|b_m-q_j\|,\quad
\tau_{jm}=L_{jm}/c,\quad \ell_{jm}=L_{jm}-L_{\rm ref}.
$$

`r.relative` が $\ell$、`r.delay` が $\tau$、`r.field` が複素振幅に $\exp(-j2\pi\ell/\lambda)$ を掛けた値。理想同期後の時間軸を使うので、直達波にも受信素子ごとの長さの差が残る。

[pathTruth.m](../src/channel/pathTruth.m) は $h=10^{-5}$ 秒の中心差分で正解の周波数を求める。

$$
\nu=-\frac{\ell(t+h)-\ell(t-h)}{2h\lambda}.
$$

`hz` は相対ドップラー、`absoluteHz` は $L$ の差分による絶対値基準の符号付き周波数。搬送波位相に運動が含まれるため、受信波にこの周波数を再度掛けると二重計上になる。

### 4.3　受信電力から波の振幅へ

[tracePaths.m](../src/channel/tracePaths.m) で利得0 dBiを線形1として、`free` と `point` を先に作る。$P_t$ は送信電力、$d_1,d_2$ は反射点の前後の距離、$A$ は遮蔽損失。

$$
P_0=P_t\left(\frac{\lambda}{4\pi d_0}\right)^2,\qquad
P_j=\frac{P_t\lambda^2\sigma_j}{(4\pi)^3d_1^2d_2^2}10^{-A/10}.
$$

波に掛けるのは振幅なので `r.gain` は $\sqrt{P_j}$ と散乱位相を組み合わせる。例えば20 dBの損失は電力を1/100、振幅を1/10にする。[blocked.m](../src/channel/blocked.m) は各脚を車体座標に戻し、3軸の直方体内に入る区間が重なるか調べる。他の車両が経路を遮るときだけ、その脚に1回損失を与える。`r.block` には幾何学的な交差を、`r.gain` にはその条件で損失を適用した結果を残す。

### 4.4　歩行者と車両（5.4.2節）

$$
\sigma_{P,\mathrm{dBsm}}=-1.37-3\sin^2(\beta/2)+X,\qquad
X\sim\mathcal N(-s^2\ln(10)/20,s^2).
$$

`tracePaths` の `cosine` はPから見た送受信方向の内積。$-3\sin^2(\beta/2)=-1.5(1-\cos\beta)$ と書き換えた。[scatteringDraw.m](../src/channel/scatteringDraw.m) の `multiplier` が $10^{X/20}e^{j\chi}$ を生成する。人体は $s=3.94$ dB、車両は3.41 dB。位相 $\chi$ は一様乱数。走行中は同じ乱数を持ち、角度と距離を更新する。

送信点と受信点の両方から見える車両の面を [vehicleScatter.m](../src/channel/vehicleScatter.m) の `visible` が選ぶ。$u_t,u_r$ は面から各アンテナへ向かう単位ベクトル。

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

前・左・後・右・屋根の5点を候補とし、見える面ごとに係数表を引く。係数は [3GPP TR 38.901 v19.3.0 表7.9.2.1-4・5](https://www.etsi.org/deliver/etsi_tr/138900_138999/138901/19.03.00_60/tr_138901v190300p.pdf#page=120)。Type 3への適用、直方体での裏面除去は本研究の仮定。

### 4.5　ガードレール（5.4.3節）

`scatteringDraw` 内の `rail` で横板を等分する。`weights` は各点の $1/(d_1d_2)^2$。共通係数は比を取ると消える。

$$
\Delta x=32/N,\quad q_i=(x_s+(i+1/2)\Delta x,3.125,0.60),\quad
\eta=\frac{10^{C_G/10}\bar\sigma_P/(d_{AP}d_{PB})^2}
{\Delta x_{\rm ref}\sum_i 1/(d_{Ai}d_{iB})^2}.
$$

B2の前方配置、時刻0、A送信・B受信を基準にする。$C_G=20$ dBはこの配置で柵の平均受信電力が歩行者の100倍になるという仮定。8,192点で長さ当たりの強度を校正し、実験では32 mの柵を4,096等分して各区間の中央で計算する。開始位置 $x_s$ はB1で8 m、B2〜B4で32 m。

`railGain` は $\sqrt{\eta\Delta x}\,z_i$。$z_i$ は平均0、平均二乗振幅1の複素ガウス乱数。細かい格子の隣接2点を足して $\sqrt{2}$ で割る。受信側では各点の複素波を加算する。位相が異なるため、受信電力はアンテナの位置や時刻によって変わる。

### 4.6　有限壁（5.4.4節）

[wallReflection.m](../src/channel/wallReflection.m) は送信点を壁 $y=9$ で鏡映し、鏡像と受信素子を結ぶ直線が壁と交わる点Qを計算する。$4\le x_Q\le 68$、$0\le z_Q\le6$ で有効。`ct` は壁法線と入射方向のなす角の余弦。

$$
\kappa=0.0462 f_{\rm GHz}^{0.7822},\quad
\epsilon_r=5.24-j\frac{\kappa}{2\pi f_c\epsilon_0},\quad
u=\sqrt{\epsilon_r-1+\cos^2\theta}.
$$
$$
\Gamma_{\rm TE}=\frac{\cos\theta-u}{\cos\theta+u}.
$$

`tracePaths` の壁経路は `free*gamma/r.length(end)`。協力時の直達波に対する電力比は $(d_0/L_w)^2|\Gamma_{\rm TE}|^2$。TEは電界が入射面に垂直な偏波。鏡面反射では入射角と反射角が等しい。反射点Qが壁の外なら係数は0になる。[実験計画のDの解釈](PLAN.md) も参照。

### 4.7　時間波形と雑音（5.5〜5.6節）

$$
y_m(t)=\sum_j g_{jm}(t)e^{-j2\pi\ell_{jm}(t)/\lambda}
 x(t-\ell_{jm}(t)/c)+w_m(t).
$$

[prepareTapBank.m](../fast/prepareTapBank.m) は遅延をサンプル数に直し、整数位置の前後12点を含む25点で窓付きsinc補間を行う。同じ座標で繰り返し使う遅延や位相を先に計算し、各試行の散乱係数を掛ける。[applyTapBank.m](../fast/applyTapBank.m) はOFDMシンボル境界の間を複素線形補間し、4本分の受信波を作る。各経路を逐次計算する [applyChannel.m](../src/channel/applyChannel.m) との一致は [testFastStudy.m](../tests/testFastStudy.m) で照合する。

- 基準雑音は $P_{\rm ref}=P_t(\lambda/(4\pi\cdot40))^2$、$N=P_{\rm ref}10^{-\mathrm{SNR}_{\rm ref}/10}$。既定の1 Wは正規化基準。
- 複素時系列の分散は $Nf_s/B$。実部と虚部に半分ずつ割り当てる。`parts(:,:,4)` が雑音、`sum(parts,3)` が最終受信信号。帯域 $B=12N_{\rm RB}\Delta f$、サンプルレート $f_s$。基準SNRは40 mの自由空間の直達電力に対する値で、歩行者反射のSNRは距離・角度・遮蔽で変わる。

## 5　DM-RSから候補を求める（5.7〜5.8節）

**観測**　[receiveGrid.m](../src/communication/receiveGrid.m) の `o.h` は実際のPSSCH DM-RS位置に限った $Y/X$。行がRE、列が素子。`o.f` は中心からの周波数、`o.t` は有効OFDMシンボル中央の実時刻。`o.d` は既知の送受信位置から計算する直達波の見本。

$$
d_{knm}=\exp[-j2\pi(f_c+f_k)(L_{0m}(t_n)-L_{0,\rm center}(t_n))/c].
$$

**射影**　[projectDirect.m](../src/sensing/projectDirect.m) は $\alpha=d^Hz/(d^Hd)$ を求めて $z-d\alpha$ を返す。$H$ は複素共役転置。直達と同じ位相パターンの一部がPにも含まれると、Pまで小さくなる。

| コードの分岐 | 係数を推定する範囲 | 読む場所 |
|---|---|---|
| `none` | 入力全体をそのまま返す | `out = h` |
| `delayLS` | 時刻・素子を固定した周波数列 | `timeIndex` ごとに `accumarray` で内積を合計 |
| `spatialNull` | 1つのREの全素子 | `sum(...,2)` |
| `jointProjection` | 1窓の全REと全素子 | `d(:)'*h(:)` |
| `mono` | 単独では送信時の自己干渉を理想除去した入力を使う | [scoreFastDrive.m](../fast/scoreFastDrive.m) |

**探索**　[scorePedestrian.m](../src/sensing/scorePedestrian.m) は長さ $L$、ドップラー $\nu$、受信アレイ左方向への方向余弦 $u$ で見本を作る。$m$ は中央を0とした素子番号。空間項は搬送波を用いる遠方界近似。

$$
s_{knm}=e^{-j2\pi f_k L/c}e^{j2\pi(t_n-t_1)\nu}e^{j\pi m u},
\qquad S=\frac{|(Ps)^HPh|^2}{\|Ps\|^2}.
$$

`correlate` の `delay`、`time`、`space` がそれぞれ式の3因子。欠けたREを観測数に含めず、実際の周波数と時刻で積和を計算する。射影は直交射影で $P^H=P=P^2$ なので、分子は $|s^HPh|^2$。分母 `energy` は全要素数から射影で消えたエネルギーを引く。大きな射影行列を作る必要がない。明示的に見本を射影する照合コードは [testProjection](../tests/testDesign.m) に置いた。

- 探索範囲は全長差0〜200 mを4 m刻み、−1500〜1500 Hzを25 Hz刻み、方向余弦−1〜1を0.25刻み。左右一列のアレイでは前後の区別に限界がある。
- 残るエネルギーの比が $10^{-10}$ 以下なら観測不能とし、スコアを $-\infty$ にする。各軸の直前より大きく直後以上の局所最大を候補とする。3軸の隣接セルを使い、同点時は先のセルを優先する。
- 判定後の対応付けは長さ±10.41 m、周波数±25 Hz、方向余弦±0.25。周波数格子の間隔と物理的な分解能 $1/T$ は異なる。

## 6　判定と成績（5.9節）

[calibrate.m](../src/evaluation/calibrate.m) は校正用のPなしで各窓の最大スコアを昇順に並べ、$\lceil(1-P_{\rm FA})N\rceil$ 番目を採用する。走行用には各走行の最大値から同様に決める。判定は厳密な $S>\gamma$。100窓の校正なら99番目。誤警報率は別の100試行で測る。

[measureWindow.m](../src/evaluation/measureWindow.m) は候補を生成した後、最初と最後のDM-RSの中間時刻の真値と照合する。Pだけに対応し得る候補の最大値が `pScore`、背景にも一致する最大値が `ambiguousScore`。同一Pに複数候補があるときは最高スコアの1件を誤差計算に使う。真値は候補が決まった後の採点に使う。

| 集計列 | コードの計算と読み方 |
|---|---|
| `bler`、`jointBler` | TB失敗数／初回送信TB数。後者はSCI失敗も未達。主集計は評価Pありのみ、単独は対象外 |
| `goodputMbps`、`efficiency` | 成功TBビット合計を無送信時間込みの経過秒で割り、Mbpsに換算。利用効率は割当Hzと経過秒の積で割る。情報量はTB単位の近似 |
| `pd`、`pfa` | Pありで `pScore > gamma` の窓の割合、Pなしで `maxScore > gamma` の窓の割合。未検出も分母に含む |
| `separation`、`ambiguousRate` | 曖昧な候補だけの窓は見逃しとして集計する。背景ありの分離成功率は検出率と同じ。曖昧な候補が1個以上出た率も併記 |
| `rmseM`、`rmseHz` | 対応した $N$ 件で $\sqrt{\sum_i(\hat x_i-x_i)^2/N}$。0件はNaN。単独は往復長、協力は超過長。`nMatched` と `nMiss` を併記 |
| `suppressionDB`、`pRetained` | 直達の処理前／処理後をdBに変換。Pは処理後／処理前を比率で記録。対象成分なしはNaN |
| `scnrDB` | 診断時だけ真値方向の見本を射影し、同じ重みで各成分を照合。$10\log_{10}[\sum P_P/\sum(P_{\rm direct}+P_{\rm bg}+P_{\rm noise})]$。未検出窓も含む |
| `confusion`、`confusionAbsent` | C・Fで、Pに一致せず車体に一致する候補がしきい値を超えた窓の割合。Pあり・なしを別々に集計 |

独立な比率は [rateInterval.m](../src/evaluation/rateInterval.m) のWilson区間。複数窓と方式差は [driveBootstrap.m](../src/evaluation/driveBootstrap.m) で走行単位に1000回再標本化する。`paired.csv` の差は各方式の検出率から `none` の検出率を引いた値。
