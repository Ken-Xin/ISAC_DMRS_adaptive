# DM-RSアダプティブ 

[タスクボード](TASKS.md) · [実装の確認表](VERIFICATION.md)

NR-V2X sidelinkのPSSCH DM-RSを2・3・4シンボルに変え、同じ受信波形で**通信のBLER**と**バイスタティックセンシングによる歩行者検出率**を比較する。車間の相対速度と周辺物体の反射によって、必要なDM-RS数がどう変わるかを調べる。

**実装状況**　設計段階。以下のMATLABファイル名と実行手順は実装予定。

## 実験条件

| 実験 | 周辺の反射物 | 歩行者と反射経路の条件 |
| --- | --- | --- |
| A1 | ガードレール・トラックなし | 歩行者は停止 |
| A2 | ガードレール・トラックなし | A1と同じ位置から歩き始める。初期案は1.5 m/s |
| B1 / C1 | Bは固定ガードレール。Cは移動トラック | 歩行者の反射と周辺物体の反射に遅延差がある |
| B2 / C2 | Bは固定ガードレール。Cは移動トラック | 歩行者は歩行。反射の遅延が近い配置でドップラー差を調べる |
| B3 / C3 | Bは固定ガードレール。Cは移動トラック | 歩行者は停止。反射の遅延とドップラーが近づく配置を使う |

- **PSSCH DM-RS**　2・3・4シンボル。
- **送受信車の相対速度**　0・30・60 km/hを暫定値とする。両車の位置と速度ベクトルを設定し、経路ごとの長さの変化からドップラーを求める。Cではトラックの速度と進行方向も設定する。
- **初期モデル**　送受信アンテナ各1本、直達波あり、各物体を代表反射点で近似、1スロット観測。SNRは直達波基準とし、比較するDM-RSパターン間で割当帯域と送信電力をそろえる。

## 処理フロー

```mermaid
flowchart TD
    R["runExperiment.m ｜ 実験実行"] --> A["buildScenario.m ｜ 実験条件と車両軌跡"]
    A --> B["runLink.m ｜ PSCCH・PSSCH波形とDM-RS生成"]
    A --> C["applyChannel.m ｜ 直達波・反射波の合成"]
    B -->|"送信I/Q"| C
    B -. "既知DM-RS・スロット設定" .-> D["runLink.m ｜ 時刻同期・OFDM復調"]
    C -->|"雑音を加えた受信I/Q"| D
    D -->|"受信グリッド"| E["runLink.m ｜ チャネル推定・等化・復号"]
    D -->|"受信グリッド"| F["scorePedestrian.m ｜ DM-RS抽出・直達波抑圧"]
    F --> G["scorePedestrian.m ｜ 遅延探索・検出スコア"]
    E -->|"CRC結果"| H["evaluateResults.m ｜ BLER・検出率・誤警報率"]
    G -->|"検出スコア"| H
```

| ファイル・ディレクトリ | 役割 |
| --- | --- |
| `runCommunicationBaseline.m` | タスク1の実行入口。5G ToolboxのOFDM変復調を確認し、UWICOREの標準チャネルで通信のCRCとBLERを測る。実験シナリオA1〜C3の評価に先立つ動作確認に使う。 |
| `runExperiment.m` | 実行入口。シナリオ、DM-RS数、SNR、速度、乱数シード、試行番号を設定する。 |
| `buildScenario.m` | シナリオIDから両車・歩行者・散乱点の位置、軌跡、反射強度を組み立てる。 |
| `runLink.m` | UWICOREと5G Toolboxを使い、送信波形生成、チャネルの適用、同期・OFDM復調、通信復号を接続する。受信グリッドとCRC結果を返す。 |
| `applyChannel.m` | 送信I/Qに分数サンプル遅延と時変の複素振幅を適用し、直達波と反射波を合成する。経路の真値を評価用に返す。 |
| `scorePedestrian.m` | 受信グリッドのPSSCH DM-RSを既知系列で割り、直達波を推定・抑圧する。横断歩道に対応する遅延範囲で検出スコアと推定超過遅延を求める。 |
| `evaluateResults.m` | CRCと検出スコアを集計する。歩行者なしの校正試行で閾値を決め、独立した試行で誤警報率と検出率を測る。 |
| `vendor/uwicore/` | UWICOREの再利用コード。実験に使う版を記録する。 |

### UWICOREへの接続

1. **OFDM変調直後**に `applyChannel.m` を呼び出し、経路を合成する。AWGNは合成後に一度だけ加える。
2. **OFDM復調直後**の受信グリッドを、通信復号とセンシングに使う。初期版ではPSSCH DM-RSの配置・系列を既知として受信側に渡す。通信では受信信号からPSSCHを復号し、TB CRCで成否を判定する。
3. 経路の真値と歩行者の有無は評価用に保存する。検出器には受信グリッド、DM-RS情報、横断歩道に対応する探索範囲を渡す。

## 環境と検証順序

MATLAB、5G Toolbox、UWICOREのNR-V2X sidelinkリンクレベルシミュレータを使用する。初期版の道路チャネルはMATLABで実装する。Phased Array System Toolboxを利用できる場合は、`phased.ScatteringMIMOChannel` で同じ入出力を構成できる。

### 通信の基準点を再現する

UWICOREを初めて用意する場合は、このフォルダで以下を実行する。

```bash
git clone https://github.com/uwicore/NR-V2X-SL-LinkLevelSimulator.git vendor/uwicore
git -C vendor/uwicore checkout --detach 8c2f55fd0c86878d15b97d9255b8dd3bab725e1a
```

5G Toolboxを追加したMATLABでこのフォルダを開き、`runCommunicationBaseline` を実行する。OFDM変復調の往復を確認してから、UWICOREのHighway-LOSチャネルで1条件を実行する。

| 条件 | 基準点 |
| --- | --- |
| 最大ドップラー | 383 Hz（UWICOREのRunnerで約70 km/hに対応） |
| PSSCH | MCS 10、SCS 30 kHz、DM-RS 3シンボル、4サブチャネル |
| SNR・試行 | 8 dB、20フレーム、乱数シード0 |

実行が完了すると、`results/communication-baseline/crc.csv` にスロットごとのTB CRC結果、`summary.json` に実行条件とTB-BLERが保存される。基準点は動作確認のために選んだ条件で、A1の道路モデルは次のタスクで接続する。

### 実験全体の検証順序

1. UWICOREの標準チャネルで、代表条件のBLERを確認する。
2. A1の1試行を通し、CRC結果と遅延プロファイルを出す。歩行者反射のピークを、車両と歩行者の配置から計算した超過遅延と照合する。
3. B1・C2で強い反射を追加する。歩行者なし試行でもガードレール・トラックの反射を含め、検出閾値を校正する。
4. A1〜C3でDM-RS数と速度を振り、初回送信のTB-BLER、同じ誤警報率での歩行者検出率、反射を分離・検出できた試行の超過経路長RMSEを比較する。超過経路長は直達波と反射波の到達時間差に光速を掛けて求める。

## 参照

- [実験条件と実装構成（ISAC-R-13）](https://app.notion.com/p/4248fd2101d680608c7fe015735ca2cb)
- [UWICORE NR-V2X Sidelink Link-Level Simulator](https://github.com/uwicore/NR-V2X-SL-LinkLevelSimulator)
- [MathWorks Scattering MIMO Channel](https://www.mathworks.com/help/phased/ref/phased.scatteringmimochannel-system-object.html)
