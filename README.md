# 実験1　5G NRの車車間通信を使った歩行者検出

道路環境ごとに、**帯域・送信間隔・DM-RS数・観測時間**のどれを変えると歩行者を見つけやすくなるかを調べる。まず自車で送受信し、次に受信車を固定して送信を別の車に任せる。歩行者がいるときの検出率と、いないときの誤警報率を両方比べる。

[研究課題 ISAC-R-13](https://app.notion.com/p/4248fd2101d680608c7fe015735ca2cb) ｜ [実験計画・初期座標](docs/PLAN.md) ｜ [数式とコード](docs/MODEL_GUIDE.md) ｜ [手動チェックリスト](docs/MANUAL_CHECKLIST.md)

## 今回の実験　A1のモノスタティック観測

[PLAN2.md](docs/PLAN2.md) の手順で、40・60・80 km/hの3車速をMac 1台で試す。最初に `assertSuccess(runtests("tests/testPhase1.m"))`、続いて `[report, folder] = runPhase1("quick");` を実行する。結果は出力先直下の `summary.csv` にまとまる。

以下は実験1のA〜Gを再現するための手順。

## 1　2台で実行する

両方のMacで同じコードを使う。MATLABの「現在のフォルダー」を **`runMac.m` が見えるフォルダ** に合わせる。各MacでMATLABを1つ開き、下のコマンドをそれぞれ実行する。先に起動した方から計算を始められる。

| 実行する場所 | 担当を表示するだけ | 基本実験を開始・再開 | 担当量 |
|---|---|---|---|
| Mac 1 | `runMac(1,"plan");` | `runMac(1);` | 15件、126条件 |
| Mac 2 | `runMac(2,"plan");` | `runMac(2);` | 16件、135条件 |

**基本実験は段階1と2の計261条件。** 単独観測24場面と、同じ受信車を使う協力観測7場面を調べる。各Macは [担当表](config/experiments.csv) の自分の行を順に処理する。例としてMac 1は `M01` のA1、Mac 2は `M08` のA2から始まる。

### 初回の準備

- MATLAB R2026b、5G Toolbox、Gitを両方のMacに用意する。計算中は電源につなぎ、スリープを避ける。
- Mac 2へは `dist/ISAC-R-13-Mac2.zip` を転送して展開する。実行に必要なコード、文書、UWICOREを同梱している。展開後は `ISAC-R-13` フォルダを開く。
- Gitから自分で用意する場合は、下の手順でUWICOREを取得する。2台で [担当表](config/experiments.csv) とコードが一致していることを確認する。

<details>
<summary>vendor/uwicore が空の場合の導入手順</summary>

プロジェクトの先頭フォルダで、ターミナルから実行する。

```sh
git clone https://github.com/uwicore/NR-V2X-SL-LinkLevelSimulator.git vendor/uwicore
git -C vendor/uwicore checkout --detach 8c2f55fd0c86878d15b97d9255b8dd3bab725e1a
```

</details>

最初に [手動チェックリスト](docs/MANUAL_CHECKLIST.md) の第1節で両Macの環境と担当件数を確認できる。

### 途中で止まったとき

同じMac、同じMATLABバージョン、同じコードで開始時のコマンドをもう一度実行する。保存済みの受信条件を読み込み、計算途中だった組から再開する。進捗の目印は画面上の `M番号`、現在の計算組、`P-/P+ pairs`。最後の数字はその組で評価した歩行者なし・ありのペア数を表す。

### 追加比較を含めるとき

段階3で協力観測の設定を選び、段階4で車速・送受信方向・車間配置を比較する。次のコマンドは基本実験の完了分も確認するので、最初から全段階を実行する場合にも使える。

| 範囲 | Mac 1 | Mac 2 | 合計 |
|---|---|---|---:|
| 段階1〜4 | `runMac(1,"run",1:4);` | `runMac(2,"run",1:4);` | 410条件 |
| 追加分だけ | `runMac(1,"run",3:4);` | `runMac(2,"run",3:4);` | 149条件 |

## 2　どの条件を比べるか

車A・Bと歩行者Pを使う。リンク名の1文字目が送信車、2文字目が受信車。`AA`・`BB` は自車で送受信する単独観測、`AB`・`BA` は2台で行う協力観測。例えば `BB → AB` は受信車Bを固定して、送信車をBからAに替える比較になる。

| 変更する項目 | 基準 | 比較する値 |
|---|---|---|
| 使用帯域 | 40 RB | 20・30・40 RB（7.2・10.8・14.4 MHz） |
| 送信間隔 | 毎スロット | 1・2・4スロット（0.5・1・2 ms） |
| PSSCH DM-RSのシンボル数 | 3 | 2・3・4 |
| 観測時間 | 20 ms | 1・8・40・100スロット（0.5・4・20・50 ms） |

DM-RS数と観測時間の12通りに、帯域2通り、送信間隔2通りを追加し、各場面で16設定を比べる。背景の反射・遮蔽は基準設定で切り分ける。協力観測では同じ受信波に対して、抑圧なし・遅延LS・空間ヌル・共同射影を試す。

**共通条件**は搬送波5.9 GHz、SCS 30 kHz、MCS 10、送信1本、受信4本、車両1台あたり反射候補5点。基準SNRは10 dB、雑音はAWGN。歩行者なし100試行で判定しきい値を決め、別の100組で歩行者なし・ありを評価する。

## 3　計算の流れとUWICOREの役割

```mermaid
flowchart TD
    A["担当表から場面と車速を選択"] --> B["UWICOREと5G Toolboxで送信波を生成"]
    B --> C["道路上の直達波・反射波・遮蔽と雑音を計算"]
    C --> D["5G ToolboxでOFDM復調"]
    D --> E["DM-RSから歩行者を検出"]
    D --> F["協力観測でUWICOREと5G Toolboxを使って通信を復号"]
    E --> G["検出率・誤警報率・推定誤差"]
    F --> H["TB-BLER・goodput"]
    G --> I["結果をCSVに保存"]
    H --> I
```

| 読みたい部分 | ファイル・フォルダ |
|---|---|
| 2台の担当、段階、開始・再開 | [runMac.m](runMac.m) と [config/experiments.csv](config/experiments.csv) |
| 固定値と道路上の座標 | [config/common.m](config/common.m) と [config/scenarios/](config/scenarios/) |
| 設定の組み合わせ、波形の再利用 | [fast/fastPlan.m](fast/fastPlan.m) と [fast/runFastBundle.m](fast/runFastBundle.m) |
| 進捗保存と再開、作図の呼び出し | [runFastStudy.m](runFastStudy.m) |
| 座標更新と伝搬 | [src/scenario/](src/scenario/) と [src/channel/](src/channel/) |
| 送信波形、復調、通信復号 | [src/communication/](src/communication/) と `vendor/uwicore/` |
| 歩行者検出、採点、作図 | [src/sensing/](src/sensing/)、[src/evaluation/](src/evaluation/)、[src/visualization/](src/visualization/) |
| 同じ試行番号での条件比較 | [compareStudies.m](compareStudies.m) |
| 自動テストと照合用の実装 | [tests/](tests/) |

## 4　結果を見る

両Macの `results/ISAC-R-13/` の下に、それぞれ `Mac1/` と `Mac2/` ができる。まとめるときは2つのフォルダを同じ `ISAC-R-13/` の下に並べる。識別には **Mac番号・M番号・job番号・条件ID** を使う。

例えば `results/ISAC-R-13/Mac1/M01/` には次のファイルが入る。

| 場所 | 読み取れること |
|---|---|
| `plan.csv`、`progress.csv`、`manifest.json` | 予定、計算の進み具合、全体の完了状態 |
| `job1/summary.csv` | DM-RS数と観測時間ごとの検出率 `pd`、誤警報率 `pfa`、推定誤差など |
| `job2/`・`job3/` | 20 RB・30 RBの帯域比較 |
| `job4/`・`job5/` | 送信間隔2・4スロットの比較 |
| `job6/` | 背景の対照。対象はB・C・D・F・G |
| 各 `job番号/C番号/` | `thresholds.csv` に判定しきい値、`evaluation.csv` に試行別の結果。協力観測の `communication.csv` に復号結果 |

**グラフ**は計算完了後に作成する。まず1場面を確認するならMac 1で次を実行する。

```matlab
runFastStudy("plot",fullfile(pwd,"results","ISAC-R-13","Mac1","M01"));
```

基本実験の担当分をまとめて作図するコマンドは `runMac(1,"plot");` と `runMac(2,"plot");`。各jobの `figures/` にPNG・PDF・FIGと `figure_index.csv` ができる。標準実行では集計表と試行別スコアを保存する。生波形を使う図や連続走行を前提とする図は、索引の `skipReason` で対象外と分かる。
