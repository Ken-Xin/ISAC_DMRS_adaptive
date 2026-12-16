# ISAC-R-13　実験のチェックリスト

[README](../README.md) ｜ [配置と評価方法](PLAN.md) ｜ [数式とコード](MODEL_GUIDE.md) ｜ [研究課題](https://app.notion.com/p/4248fd2101d680608c7fe015735ca2cb)

上から順に確認し、確認日・Mac番号・担当番号・実測値を末尾に書く。最初の2節は送信波形を生成する前に確認できる。

## 1　両Macの担当と環境

MATLABで `runMac.m` のあるフォルダを開く。次の例では両方の担当を表示する。

```matlab
a = runMac(1,"plan");
b = runMac(2,"plan");
assert(isempty(intersect(a.id,b.id)))
assert(sum(a.conditions)==126 && sum(b.conditions)==135)
assert(sum(a.waveforms)+sum(b.waveforms)==2708000)
which nrOFDMModulate
system('git -C vendor/uwicore rev-parse HEAD')
system('git -C vendor/uwicore status --porcelain --untracked-files=no')
```

- [ ] 両方のMacで `which runMac` が今回のフォルダを指す。MATLABと5G Toolboxのバージョンも照合する。
- [ ] Mac 1が15件・126条件、Mac 2が16件・135条件。合計31件の担当番号がすべて異なる。
- [ ] UWICOREの版が `8c2f55fd0c86878d15b97d9255b8dd3bab725e1a` で、最後のGitコマンドの変更一覧が空。
- [ ] [担当表](../config/experiments.csv) と [配置表](PLAN.md) で場面、速度、リンク、乱数の起点を照合する。M08とM25は同じA2・40 km/h・受信車A・seed 50013。送信がAからBに切り替わる。
- [ ] [common.m](../config/common.m) で受信4本、車体5点、ガードレール4,096点、MCS 10、基準SNR 10 dBを確認する。

## 2　座標から経路長を検算する

M01の初期状態を開き、歩行者反射が往復する距離と周波数変化を表示する。

```matlab
addpath(genpath("config"),genpath("src"))
c = studySettings(struct('scenes',"A1",'layouts',"front",'links',"AA",'speeds',40));
p = experimentPlan(c);
s = buildScenario(table2struct(p(1,:)),c);
z = scatteringDraw(s,c,10013+99999);
a = pathTruth(s,0,c,z,true,true);
disp(a.state.elements)
disp([a.centre.relative(2),a.centre.hz(2)])
```

| 確認箇所 | 期待値 |
|---|---|
| M01のAからPへの往復長 | 2 × √(56² + 6.5² + 0.1²) ≈ 112.752 m |
| M01のドップラー周波数 | 約 +434.42 Hz。近づく方向が正 |
| 4素子の間隔 | 約0.02541 m。東向きの車はy座標が順に増える |
| M42のBB、同じ時刻 | 約34.540 m、+405.17 Hz |
| M02・M09の柵 | B1の始点x=8、B2の始点x=32。横板は長さ32 m、各区間の中央が計算位置 |
| M04とM32の壁 | D1のAAでは反射点が壁外、BAでは (20, 9, 1.6) m が受信中心に対する反射点 |

- [ ] アンテナ中心と個々の素子を区別し、経路長は±0.001 m、周波数は±0.02 Hzを目安に照合する。
- [ ] [vehicleScatter.m](../src/channel/vehicleScatter.m) で送信側と受信側の両方から見える面を選ぶ。裏面の反射電力は0。
- [ ] C4・G1の時刻0ではB側が遮られる。`BB` と `AB` の `txBlocked`・`rxBlocked` を確認し、1区間につき20 dBの損失を反映する。
- [ ] 柵の強度はB2の基準配置で平均電力比を+20 dBに合わせる。各試行の瞬間電力は位相により変動する。

## 3　自動テスト

次のコマンドは、テスト用の小さな送受信計算を含む。結果の出力先は一時フォルダ。

```matlab
r = runtests("tests");
assertSuccess(r)
```

- [ ] [testDesign.m](../tests/testDesign.m) で座標、周波数、可視面、遮蔽、柵、射影と通信集計を照合する。
- [ ] [testFastStudy.m](../tests/testFastStudy.m) で全45件の重複と担当件数、4段階の条件数、受信波の再利用前後の一致を確認する。
- [ ] 40 RBなら1スロットの格子は480 × 14。`linkResources.m` でデータ、制御、DM-RS、AGC、ガードの割当を確認する。
- [ ] 間隔1・2・4の送信回数は20 msで40・20・10。送信時刻は元のスロット番号に従う。

## 4　実行後の集計

Mac 1でM01が完了したら、次のように集計表を開く。

```matlab
folder = fullfile(pwd,"results","ISAC-R-13","Mac1","M01");
summary = readtable(fullfile(folder,"job1","summary.csv"),"TextType","string");
assert(height(summary)==12)
assert(all(summary.nYes==100 & summary.nNo==100))
assert(all(summary.nMatched+summary.nMiss==100))
disp(summary(:,["dmrs","slots","pd","pfa","rmseM","nMatched"]))
```

- [ ] `manifest.json` の `status` が `complete`。`progress.csv` の全行も `complete`。
- [ ] M01のjob1はDM-RS 3水準 × 観測窓4水準で12行。job2〜5は各1行。M25のjob1では協力の4方式で48行。
- [ ] `thresholds.csv` のしきい値が、対応する校正100試行の最大スコアを昇順に並べた99番目と一致する。
- [ ] `evaluation.csv` のPありで `pScore > gamma` の比率が `pd`、Pなしで `maxScore > gamma` の比率が `pfa` と一致する。背景にも一致する候補は `ambiguousRate` で確認する。
- [ ] `rmseM` は単独で往復長、協力で超過経路長。対応付けできた試行数 `nMatched` を併記する。
- [ ] 協力時は `communication.csv` のPありで、TB失敗数と成功ビット数を集計する。goodputの分母は無送信時間を含む。単独の通信指標は `NaN`。
- [ ] 単独と協力を比較するときは場面、配置、速度、評価用seed、試行番号、窓、波形を合わせる。抑圧方式間の比較は同じ受信データを使う。
- [ ] 作図後に `figure_index.csv` を開き、`skipReason` に `error:` で始まる項目があれば該当ファイルを確認する。

## 5　確認記録

| 日付 | Mac・担当番号 | 確認項目 | 期待値 | 実測値・保存先 | 判定 |
|---|---|---|---|---|---|
| | | | | | |
