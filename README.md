# ISAC-R-13 ｜ NR-V2Xサイドリンクによる歩行者センシングの適応協調

後続車Aが送った通信波を使って、ガードレール脇の歩行者の位置と速度を推定する。Aの観測から協調の要否を判断し、40 m前方の車Bに依頼するときはDM-RS数と観測スロット数を選ぶ。

[NotionのIssue](https://app.notion.com/p/4248fd2101d680608c7fe015735ca2cb) ・ [実験記録](https://app.notion.com/p/4398fd2101d681a08ba6ed3c00967154) ・ [制御の実装](analysis/B_budget/control.py) ・ [モデルと評価方法](analysis/B_budget/README.md)

## 12月18日発表の結果

**スライド13の主試験**では、60 km/hで走行し、8 msの観測後に即時切替を仮定した。道路7・8は柵あり、道路9は柵反射ゼロ。歩行・静止・人なしを各96試行ずつ評価した。

| 方式 | 歩行成功 | 静止成功 | 総合成功率 | 誤警報 | B利用 | 協調時の平均観測終了時刻 |
|---|---:|---:|---:|---:|---:|---:|
| A単独 16 ms（A16） | 94 | 30 | 64.6% | 3 | 0 | — |
| 常にA＋B（always3late） | 96 | 72 | 87.5% | 0 | 288 | 16.00 ms |
| 必要時のみ標準依頼（long） | 96 | 92 | 97.9% | 0 | 107 | 16.00 ms |
| 提案手法（normal） | 96 | 92 | 97.9% | 0 | 107 | 14.92 ms |

提案手法は標準依頼と同じ試行で成功し、107件中29件の観測を4 ms短縮した。総合成功率の分母は歩行と静止の計192件。誤警報は人なし96件、B利用は全288件で数える。

**スライド18の16 ms制約試験**では、依頼2 ms・返送1 msを仮定し、6 msで依頼しなかった場合に8 msで再判定した。歩行96件、静止94件で成功し、誤警報は0件、B利用は114件。DM-RS 4は主試験の結果を見てから追加した探索条件で、実機の遅延は未測定。

[主試験の集計](analysis/B_budget/reference/test60_summary.csv) ・ [16 ms制約試験](analysis/B_budget/reference/test60_deadline4_summary.csv) ・ [100 km/hの追試](analysis/B_budget/reference/test100_summary.csv) ・ [付録17の予備実験](analysis/B_budget/reference/preliminary.csv)

## 保存済みの結果を検算する

リポジトリ直下で実行する。検算にはPythonだけを使う。再現確認に使った環境はPython 3.9と[固定したライブラリ](requirements.txt)。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python analysis/B_budget/verify.py
```

判定境界と返送データをテストし、続いて試行別CSVから各表を再集計する。正常なら主試験1,728行、16 ms制約試験288行、追試1,440行に対してそれぞれ `OK` が出る。行数は比較方式ごとに同じ試行を含む。

## 波形から再現する

### 1. MATLABで受信データを生成する

既に12月17日の受信データがある場合は手順2へ進む。新規に生成する場合はMATLAB R2026b、5G ToolboxとUWICOREを用意する。次の取得操作は `vendor/uwicore` がないときに限り行う。

```sh
git clone https://github.com/uwicore/NR-V2X-SL-LinkLevelSimulator.git vendor/uwicore
git -C vendor/uwicore checkout --detach 8c2f55fd0c86878d15b97d9255b8dd3bab725e1a
```

MATLABの現在のフォルダーをリポジトリ直下に合わせる。

```matlab
assertSuccess(runtests("tests/testBudgetStudy.m"))
runBudgetStudy()
```

[runBudgetStudy.m](runBudgetStudy.m) が道路1〜3の校正用データと道路7〜9の評価用データを生成する。保存先は `results/ISAC-R-13/B-budget-20261217-2203/`。存在するMATファイルは再利用する。パラメータを変えた場合は `runBudgetStudy("results/new-run")` のように空の保存先を指定する。

### 2. Pythonで推定・制御・集計を行う

上の仮想環境で実行する。出力先は空のディレクトリか未作成のパスを使う。新しいMAT保存先を指定した場合は、最初のPythonコマンドに `--input results/new-run` を追加する。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python analysis/B_budget/study.py --output results/replay
python analysis/B_budget/verify.py results/replay
```

60 km/hだけなら両コマンドの末尾に `--speed 60` を付ける。検算では保存済みの試行別データと比較する。条件を変えた実験では差が出る。

## コードを読む順番

| 処理 | ファイル |
|---|---|
| 物理定数・配置・試行条件 | [common.m](config/common.m)、[車両配置](src/scenario/buildScenario.m)、[道路と歩行者](runBudgetStudy.m) |
| 送信波形・伝搬・受信 | [通信](src/communication/)、[チャネル](src/channel/) |
| 位置と速度の推定 | [受信処理](analysis/B_budget/receive.py)、[点反射](analysis/B_budget/signal_model.py)、[柵](analysis/B_budget/rail.py)、[融合](analysis/B_budget/fusion.py) |
| 協調の判断・依頼内容 | [control.py](analysis/B_budget/control.py)、[packets.py](analysis/B_budget/packets.py) |
| 試験の実行・採点 | [study.py](analysis/B_budget/study.py)、[evaluation.py](analysis/B_budget/evaluation.py)、[verify.py](analysis/B_budget/verify.py) |

旧シナリオや探索実験のコードはGitの `0682f43` で参照できる。発表時の研究上の位置づけはNotionのISAC-R-13に従う。
