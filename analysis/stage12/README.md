# ISAC-R-13　Mac 1・2の段階1・2をまとめた分析

2026年12月16日のM01〜M31が対象です。最初に [ISAC-R-13_report.pdf](ISAC-R-13_report.pdf) を開いてください。9ページのうち、1ページに送信車を替えた効果、2〜3ページに波形、4〜5ページに背景と受信処理、6ページに通信、7〜8ページに選定結果としきい値、9ページに追加検証の案をまとめました。

[Notionの分析メモ](https://app.notion.com/p/4388fd2101d681b1a604eced1db49afa) は研究課題ISAC-R-13の下にあります。段階3・4は集計対象外です。

## 掲載図

| ファイル | 内容 |
| --- | --- |
| [cooperation.png](cooperation.png) | 検証7場面で、単独と協力のどちらが見逃しを補ったか |
| [heatmap.png](heatmap.png) | 単独観測の24場面と16設定。枠が基準設定 |
| [background.png](background.png) | 反射と遮蔽を切り替えた対照と、歩行者の候補が残った試行数 |
| [tradeoff.png](tradeoff.png) | A2・E4における協力観測の検出率と通信goodput、E4のBLER |

## データを確認する

CSVの割合は0〜1で保存し、PDFに%で表示しました。例として0.26から0.92への変化は+0.66、すなわち+66ポイントです。基準設定はDM-RS 3、40 RB、送信間隔1スロット、観測窓40スロット（20 ms）、全背景。通信は協力観測時に評価しています。

| ファイル | 読み方 |
| --- | --- |
| [inventory.csv](inventory.csv) | 実験ID、Mac番号、場面、種、実行時ソースのSHA-256、MATLAB・UWICOREの版。31件 |
| [all_settings.csv](all_settings.csv) | 場面・波形・窓・処理方式ごとに1行。段階1の417行と段階2の492行 |
| [reference.csv](reference.csv) | 基準の波形について各方式と背景対照を収録。background=fullが道路環境を含む主結果 |
| [communication.csv](communication.csv) | 4方式が共有する通信結果を条件と観測窓ごとに1行に集約。123行。nTBは歩行者ありでの分母 |
| [reference_trials.csv](reference_trials.csv) | 同じ場面・試行番号の単独と協力を1行に対応付け。monoHit=0かつcoopHit=1は協力だけが検出した試行 |
| [paired_cooperation.csv](paired_cooperation.csv) | 送信車切り替えの比較。bothは両方式で検出、gainedは協力だけ、lostは単独だけ、neitherは両方式とも見逃し |
| [factor_contrasts.csv](factor_contrasts.csv) | 波形の1項目を変更した平均差。単独は24場面、協力は検証7場面。対象の違いに注意 |
| [paired_parameters.csv](paired_parameters.csv) | 場面ごとの1項目変更と基準との差。検定の補正対象は279比較 |
| [paired_methods.csv](paired_methods.csv) | 共同射影と直達波抑圧の各対照との差。補正対象は21比較 |
| [paired_background.csv](paired_background.csv) | 全背景から対照を引いた差。補正対象は44比較 |
| [miss_diagnosis.csv](miss_diagnosis.csv) | 対応する固有候補がない試行、候補がしきい値以下の試行、検出した試行に分解。合計100 |
| [policy_detail.csv](policy_detail.csv) | どの選定場面でどの波形を選んだか。localは検証場面で再校正、frozenは単独で選定場面のしきい値を持ち越した場合 |
| [policy_mean.csv](policy_mean.csv) | 7場面平均。fixedは固定、commonは共通、groupは群別。singleは1項目、jointはDM-RSと観測時間の同時変更も許可 |
| [tradeoff.csv](tradeoff.csv) | 20 msに固定した協力・共同射影。nondominatedは推定値の検出率・誤警報率・goodput・BLERの4指標で判定したパレート最適点 |

## 解釈上の注意

- 同じ受信車、同じ観測時刻で送信車を替えた比較です。単独で見逃した後、別の時刻に協力を要請する手順は今後の検証対象です。
- 1条件で複数の受信処理・観測窓を評価します。送信データが重なるため、通信のTB数と試行数を窓や処理方式の間で合算すると重複します。
- 同じ乱数系列と試行番号を共有する場面はまとめて再抽出し、10,000回のパーセンタイル法で95%区間を計算しました。比較の検定は正確McNemar検定に相当する二項検定を行い、各表内でHolm補正しました。95%区間は個別の区間です。
- 0/100の場合、試行を再抽出した区間は0に縮みます。検出率と誤警報率の解釈には各行のWilson区間（pdLow、pdHigh、faLow、faHigh）を使ってください。通信の区間は同じ試行に属するTBをまとめた再抽出によります。観測エラー0件のときに誤り確率の上限をこの方法で評価することはできません。
- 99番目と最大値の再判定は、保存したピークのスコアで行いました。pdMax・pfaMaxは100番目の校正値を使った場合です。pScoreの負の無限大は、歩行者に一意に対応する候補がなかったことを示します。SCNRは真値を利用した診断用の量です。
- 観測窓と送信間隔を変えると総送信エネルギーも変わります。検出率と誤警報率のほか、窓長と送信回数を一緒に比較してください。検出時だけ計算する経路長RMSEの定義は単独で往復長、協力で超過経路長です。
- 波形の共通選択では、選定7場面平均の誤警報率に基準＋1ポイントの上限を置きました。群別の選択は各選定場面にこの制約を適用しました。単独で選んだ波形を協力に移した成績も収録しました。次の制御を最終検証する際は、この分析で見ていない配置・乱数を使います。

## 再集計・作図

以下は既存の実験１コードのルートで実行します。再集計には config/experiments.csv と results/ISAC-R-13/Mac1・Mac2 の元データ一式が必要です。配布用ZIPには解析結果、図、スクリプト、依存パッケージ一覧を収録し、元のMATLAB試行ログはプロジェクトの保存先に残しています。

```sh
python3 -m venv /tmp/isac13-analysis
/tmp/isac13-analysis/bin/python -m pip install -r analysis/stage12/requirements.txt
/tmp/isac13-analysis/bin/python analysis/stage12/analyze.py
/tmp/isac13-analysis/bin/python analysis/stage12/report.py
```

分析はPython 3.9で実行しました。analyze.py は既存の記録を読み取り、このフォルダのCSVを再作成します。report.py は今回の結果に合わせた解説を含むため、別の実験データを使う場合は文章と比較条件も見直してください。今回のZIPを単独で開いた場合、収録済みのCSVから report.py だけを実行して図表を再生成できます。標準の日本語フォントはMacのArial Unicodeで、ISAC_JP_FONT に日本語TrueTypeフォントのパスを指定できます。

