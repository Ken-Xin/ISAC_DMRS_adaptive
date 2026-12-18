# ISAC-R-13　自車の位置推定から協調観測を指示する実験

[Notionの記録](https://app.notion.com/p/4398fd2101d681a08ba6ed3c00967154) ・ [100 km/hの追試集計](progress100.md)

[結果と解釈](report.md) ・ [独立試験前の条件](protocol.md) ・ [分岐の実装](control.py) ・ [指令と返送の符号化](packets.py) ・ [1試行ずつの判定](test60_trials.csv.gz) ・ [全比較](test60_summary.csv)

2026年12月17日の実験候補。正規設定の変更と採用判断は行っていない。前回のソース、結果、Notionのmasterは保持した。

## 方式と独立性

車間40 mで同速の後車Aが送信し、Aと前車Bが4素子で受信する。5.9 GHz、30 kHz間隔、MCS 10、1スロット0.5 ms、スロット総電力1 W。290 K、NF 7 dBの帯域比例の熱雑音を加える。占有14.4 MHzでは2.890×10⁻¹³ W、7.2 MHzでは1.445×10⁻¹³ W。狭帯域では電力密度も上がる。送信機や対象の位置・アンテナ校正・時刻同期は前回のシミュレーションの仮定を引き継いでいる。歩行者の真の位置と速度は伝搬生成と採点だけに使う。

- Aは自身のDM-RSと送信済みPSSCHデータを参照し、SCI2は除外する。BはAのDM-RSを参照し、各パイロットシンボルで共通する直達成分を落とす。AからBへの通信が成立している前提。完全な自己干渉除去や残留周波数ずれの実証は含まない。
- 8 ms時点のAの受信波から直線状クラッタと点反射を交互推定。モデル上の直線の傾きは5候補、横切片は2.40〜4.40 mの0.02 m刻み。探索範囲は前方約44〜100 m、左右5 m、道路方向速度±2.5 m/s。点反射1個の仮説で、一般の複数物体追跡・人物認識には対応していない。
- Aの相対スコアは点反射追加で説明できた電力を残差で割り、開発用人なし36件の中央値を0 dBとした量。横・縦の不確かさは、白色化した単位テンプレートを位置・速度で微分し、未知の複素係数の方向を除去した後のグラム行列の逆行列から計算する。局所の曲率に由来する目安で、正解確率や誤警報率とは異なる。異なる位置にある複数ピークを取り違える場合は過信しうる。
- Aの早期判断は control.py の8変数だけで行う。Oresは柵のない場合に備えた単一点モデルの残差、Oqはその点のスコア。位置の不確かさと、推定点からA、Bへの水平距離の比を併用する。比はBから見た角度感度の近似であり、遮蔽やBの実際の受信SNRを事前に知る必要はない。
- 新しい主方式は前半Aと依頼後のBの複素利得を別々に推定し、各位置・速度仮説で説明できる電力を加算する。同じ8 msでもAとBの観測時刻がずれるので、移動を補正して共通の位置に戻す。開発用残差の中央値で重みを規格化。Bの柵誤差の補正幅を従来の4倍、A対Bの重みを0.25対1とした。固定3の4車速比較の prior16_adapt は長い依頼だけ従来のA16＋B8を使う別方式。
- MATLABでは同一乱数の別グリッドをスロット単位で先に生成。毎スロット独立のTBを使い、後半の条件に前半の受信結果を混ぜない。D4と20 RBの先頭16スロットは未生成。実際に波形を切り替えた場合に相当する区間だけを再生し、制御信号そのものは無線送信していない。反射の乱数は揃えたが異なるリソースマップの雑音実現値はRE単位には一致しない。
- Bの観測量は割当RB数×依頼スロット数で測る。これはAの通常の通信にも使う時間周波数領域であり、全てが通信から失われるわけではない。別指標としてAが常に32スロット送信すると仮定し、依頼時だけ割当を変えた場合のTBSの差を計算。実効スループット、端末消費電力、スケジューラの競合は未評価。20 RBを選んだ際に残り20 RBを他車に割り当てる効果も未算入。
- 指令例は通番2バイトと、観測開始スロット・スロット数・RB数・DM-RS数・量子化ビット数・基底数の各1バイト。Bは16サブバンド×4素子×4時間基底を返す。12 bit量子化では実部・虚部の512個と単精度スケールで772バイト。ヘッダ、制御符号、FEC、実装遅延は別途必要。早期方式は6 msまでのAだけで依頼し、待機中もAを観測。未依頼のケースはA単独で終える。

## 再現手順

プロジェクト直下の既存環境（MATLAB、5G Toolbox、vendor/uwicore、fast、config、src）を使う。元波形が存在する場合はMATLAB工程を省略できる。再生成には、既存分析を上書きしないようリポジトリの作業コピーで [前回の手順](../B_mono_first/README.md) を先に実行する。前回の既定保存先は results/ISAC-R-13/B-mono-first-20261217-2023。今回の保存先は同階層の B-budget-20261217-2203。異なる条件に変える前には別の作業コピーを用意する。計算済みのファイルは再利用される。

```matlab
runBudgetStudy();
```

Python 3.9、NumPy 2.0.2、pandas 2.3.3、SciPy 1.13.1、Matplotlib 3.9.4。プロジェクト直下で実行する。Pythonは上位ディレクトリの B_mono_first、B_unified の受信機も使用する。holdout.py は波形が未完成なら待機する。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
cd analysis/B_budget
shasum -a 256 -c lock.sha256
python3 study.py
python3 gate.py
python3 mix.py
python3 refine_mix.py
python3 delays.py
python3 receive.py
python3 experiment.py
python3 uniform.py
python3 factorial.py
python3 holdout.py 60
python3 early.py
python3 three_views.py
python3 packets.py
python3 packets.py test60
python3 comparisons.py development test60
python3 holdout.py 100
```

## ファイルの読み方

- confidence.csv はA単独延長の基準。speeds_d3.csv は全区間DM-RS 3の4車速、factorial.csv はその融合条件の比較。road6_d3.csv は追加道路6。速度間は同じ反射乱数のため独立標本として合算しない。
- development は探索道路4・5。test60 は独立道路7・8・9。repeat100 は旧道路4・5の100 km/h。test100_7〜9は追加道路別。*_early は6 msの先行依頼、*_three は後半Aを別の複素利得で追加した探索。後二者は主方式を固定した後に加えた。
- *_summary.csv は通信資源を含む総合表。*_roads.csv は道路別、*_geometry.csv は真の配置別。*_pairs.csv は対応比較、*_matched.csv は同じ依頼数・軽量回数での比較。ランダム割当は全依頼から軽量枠を一様抽出したときの期待値。順位方式は一括割当用の参考で、リアルタイム制御の結果とは分ける。
- K3_d2 と K3_d3 は前回方式。normal は主方式、same は新しい依頼判断で従来の2固定融合、long と short は新しい判断で依頼内容だけ固定。original_ は前回の依頼判断を固定し受信処理を変更。末尾の s は強い補正とA重み0.25、n は通常補正とA重み1。lights は40 RB・DM-RS 2・8スロット、pluss は40 RB・3・16スロット、halfSs は20 RB・3・8スロット。late2 は2 ms以上の待機後に6または4 ms観測、late4 は4 ms待機後に4 ms観測。*_packets.csv の指令は送受信テスト済みの16進表現。
- recordings.csv は今回新規生成した各波形の先頭スロットを参照伝搬と照合し、スロット番号16のTB、SCI1、SCI2を一部復号した件数を示す。試験途中の追試ファイルは集計時点で生成済みの分まで含む。comparisons.py で再集計できる。

## 追加実験

主比較の結果を確認した後に加えた試験を再実行する場合は、同じ分析フォルダで次を実行する。

```sh
python3 controls.py
python3 followup.py
python3 deadline.py 3
python3 deadline.py 4
python3 figures.py
python3 timing.py
python3 verify.py
python3 aggregate100.py
```

controls.py は依頼判断を共通化し、依頼後の条件だけを変える。followup.py は6 msで依頼を見送った場合に限り8 msで再度判定する。deadline.py の reserve はさらに1 msの返送用の枠を確保する。at6とat8は依頼機会をどちらか一方に限定。*_deadline4_packets.csv は復元確認済みの指令例。観測は最大15 msまでで、A単独の延長時は16 msまで。システムの実測遅延を保証するものではない。
