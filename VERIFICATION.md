# 実装の確認表

[README](README.md) · [タスクボード](TASKS.md) · [研究課題 ISAC-R-13](https://app.notion.com/p/4248fd2101d680608c7fe015735ca2cb)

実装ごとに、このファイルへ確認項目と結果を追加する。チェック欄は確認した人が記入する。実行できたこと、コードを読んで意図と一致したこと、実験結果を解釈できることをそれぞれ確認する。

## タスク1 通信の基準

### 対象と確認済みの実行結果

- 実行コードは [runCommunicationBaseline.m](runCommunicationBaseline.m)。通信処理の本体は [UWICORE](vendor/uwicore/NRV2XSL-LinkLevelSimulator.m)。
- 既存の実行記録は [summary.json](results/communication-baseline/summary.json) と [crc.csv](results/communication-baseline/crc.csv)。
- AIによる実行ではMATLAB R2026bと5G Toolbox 26.2でOFDM往復誤差が約5.38×10⁻¹⁷、TB CRCエラーが200件中8件、TB-BLERが0.04だった。
- Highway-LOS、383 Hz、MCS 10、SCS 30 kHz、DM-RS 3、4サブチャネル、SNR 8 dB、20フレーム、乱数シード0。これは動作確認用の条件。
- UWICOREの `DelaySpread` はこのチャネル構成では無関係という警告が出た。影響の確認欄を以下に設ける。

### 自分で確認する項目

| 確認 | 対象・手順 | 期待する結果 | 実測・メモ |
| --- | --- | --- | --- |
| [ ] | `runCommunicationBaseline.m` の `upstreamRevision` と `vendor/uwicore` のコミットを確認 | `8c2f55fd0c86878d15b97d9255b8dd3bab725e1a` に一致し、追跡対象ファイルに変更がない | |
| [ ] | 同ファイルの `ver('5g')` と `nrOFDMModulate`・`nrOFDMDemodulate` の呼び出しを読む | 5G ToolboxでOFDM変調・復調を行い、最大誤差が `1e-10` 未満 | |
| [ ] | 同ファイルの実験条件と `summary.json` を見比べる | チャネル、速度に対応する最大ドップラー、MCS、DM-RS、SNR、シードなどが一致 | |
| [ ] | ソースを一時コピーして変更する箇所を読む | SNR・試行数・乱数・直列実行・CRCの取り出し等を設定し、元のUWICOREファイルはそのまま | |
| [ ] | UWICOREで `nrOFDMModulate` → `channel(txWaveform)` → 雑音付加 → `nrOFDMDemodulate` → チャネル推定 → `nrPSSCHDecode` を検索 | データが送信波形から受信・復号まで進む処理を追える | |
| [ ] | UWICOREの `decodeSLSCHLocal`、`TBerr`、`TB_BLER` と実行コードの `tbCRCError` を読む | ブロックごとのCRCエラーを数え、試行数で割っている | |
| [ ] | `crc.csv` のエラー数と行数を数え、`summary.json` と照合 | 既存結果は8 / 200 = 0.04 | |
| [ ] | `DelaySpread` 警告についてUWICOREのチャネル設定と使用するMATLAB版の挙動を確認 | 警告の対象と、採用した経路遅延に与える影響を説明できる | |
| [ ] | UWICOREのSCI1復号と `nrPSSCHDecode` に渡す値を確認 | 送信側のSCI1 CRCを使う箇所があり、このTB-BLERの前提を説明できる | |

### 再実行する場合

MATLABでこのフォルダを開き、次を実行する。

```matlab
summary = runCommunicationBaseline;
```

実行すると、`results/communication-baseline/summary.json` と `crc.csv` は上書きされる。既存結果を残す場合は先に別の場所へコピーする。

| 記録項目 | 記入欄 |
| --- | --- |
| 確認日・確認者 | |
| MATLAB・Toolbox版 | |
| UWICOREコミット | |
| OFDM往復誤差 | |
| TB数・CRCエラー数・BLER | |
| 警告・エラー | |
| 自分の判断・疑問 | |

200 TBという試行数は動作確認用。CRC集計が一致することから、通信モデルの妥当性や低いBLERを十分に推定できたかは別途確認する。

## 今後のタスクで使うひな形

実装単位ごとに次の項目をコピーし、確認対象と期待結果を具体的に埋める。

### タスク名

- **目的・対象ファイル**
- **入力・出力**
- **前提・シナリオ条件**
- **確認に使うコマンドや操作**
- **期待結果と判断基準**
- **実測結果・結果ファイル**
- **確認日・確認者**
- **疑問点・未確認事項**

| 確認 | 対象・手順 | 期待する結果 | 実測・メモ |
| --- | --- | --- | --- |
| [ ] | | | |
