# 戦闘skipの読込み・展開境界の監査

確認日2026-10-26。本人 `1793013873.264109`：「今の挙動を見ると戦闘シーンが裏で読み込まれてないだろうか。SRW3はそれもスキップしてるはず。」

**結論は条件付き。v002の受付・所有条件が成立して局所returnを選んだ場合、通常3Fの後段の戦闘資源要求・BATTLE読込み/展開/実行・演出後MAP再読込みは通らない。一方、判定以前のシナリオ読込み等は残り、受付不成立なら通常経路へ戻る。本人の体感から、今回実際にどちらの経路を通ったかは判定できない。** 実CD回数・待ち時間を測定した記録はない。

今回は原コードの読込み監査・限定モデル・要件/現状記録のみ。production source、CHD、Drive成果物は変更しない。HP/命中表示が欠けたv002を完成版に戻す根拠ではない。

## 固定入力と確認方法

- NEW実装監査基準：`28ca188350d9bac1822132f4fa653512713e88db` の `tools/skip_single_press_v2.py`。現行要件見直しcommitは `d8e4012b45598c559d0b3f30cb1c028e02b97499`。
- 原本BOOT SHA256 `72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50`、展開MAP `32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab`。private原本命令/dispatch table/scriptを再読し、以下のアドレスを確認した。ゲームbyteを本書へ収録しない。
- 既存根拠：[NATIVE_PATHS](NATIVE_PATHS.md#2-戦闘前スキップの候補は既存のscript-return)、[読込み関数の制約](CACHE_NATIVE_READ_FRONTIER.json)。新しい限定モデルの範囲は下記で区別する。

## 通常開始と有効skipの分岐

[生成元:130–139](https://github.com/nabu1979/romhack-srw-new/blob/28ca188350d9bac1822132f4fa653512713e88db/tools/skip_single_press_v2.py#L130-L139) は3F内93/operandIP `80074046` の認証済み要求だけを一回消費し、既存return `80074048` へ進める。通常側の最初の7Fは `80074049`。次の命令列は分岐より**後**にある。

| 後段の位置 | 原処理 | 有効skip時 | 確認範囲 |
|---|---|---|---|
| 74049以後の7F12/0C/0D | descriptor/poolの初期化、計算済みrecordに基づくfile5/6/7等の資源descriptor組立 | 経路を通らない | 元dispatchと関数の静的確認。資源の全意味・全サイズは未分類 |
| 7404D以後の7F02 14箇所 | descriptor index6C,6D,75,76,6E,6F,60..67を要求 | 経路を通らない | 14命令であり、14実CDreadの実測ではない |
| 74082の0D0E | BATTLE loader800BE888。current IDが2でなければfile9を同期read80032A18→decode800DC570→BSS80032340 | 通らない | MAP ID1からの通常遷移に該当。同ID2では原版もread/decodeを省く |
| 74087のlong call | 展開BATTLE script80116450を実行 | 通らない | 裏で通常アニメを終了まで動かす方式ではない |
| 74094の0D0D | MAP loader800BE828、file8の再読込み/展開、元BSS処理 | この復帰経路を通らない | 他のcaller・別script・後続イベントのMAP要求までゼロとはしない |

### 資源要求からCD待機への接続

7F02→`800EAB7C`→`800EDB60`。descriptorは `80101C98 + index*24` でfile/offset/lengthを参照する。同期側 `800EDD10`→`80032A8C`、非同期側 `800EDC6C`→`80032AF8`、完了poll `800EDBC8`→`80032BBC` に接続する。長さ0等で読まない条件もあり、命令数を実ディスク回数に置き換えない。

同期reader `80032A8C` は `80032C08` の要求発行後、`80032DA0` の状態が5になるまで `8004BA04` を呼んで待つ（`80032AA8..32AD4`）。BATTLEの同期reader80032A18にも完了待機がある。後段要求へ入らなければ、その要求に属する待機・展開も発生しない。ただし既に発行済みの別非同期jobや音声streamの消失を意味しない。

## skip判定より前に残る処理

| 前段 | 判明した役割 | read/decodeの扱い |
|---|---|---|
| 元3C | 戦闘record計算 | 結果維持のため保持。全calleeのI/O網羅監査ではない |
| 7F19（2回） | `800EAE40..800EAF60`：record800FDD00から800FDC50/7C等へコピー、関連値設定 | 当該関数内にcall命令はなく、ここ自体はCD readerではない |
| 70 FF0B | 現在scenarioのscript blockを選択 | cached scenarioと不一致ならfile11区間read＋展開。下記参照 |
| 70 FFFB / FFF8 | 選択した子scriptを元VMで実行 | 動的script内容による台詞/イベント等を保持。全子経路のI/Oは未網羅、演出専用として一律削除不可 |
| 22/00 | MAP `801368C0` のflag更新 | このoperand0経路ではreader呼出しを確認しない |
| 72/14 | `800C3FB0..800C4068`：参加者/位置関連値、helper800CE9A4 | 当該helper終端800CEA74までreader呼出しはない。値の全ゲーム意味を断定しない |

70 FF0Bは `800C621C` で現在scenarioとcached値を比較。同一なら `800C62AC` のtable選択へ進む。不一致なら `800C6274` で `80032A8C(file11, destination801D0000, offset,length)` を呼び、`800C628C` で `800DC570` により801E0000へ展開してから選択を続行する。read関数内のbusy/失敗条件もあり、callに到達しただけで実転送成功・byte数を確定しない。

このscenario blockは後続子scriptが使用する元データ。計算そのものの必須loadとまでは断定しないが、シナリオ/台詞/イベントを維持するための前段として現実装は保持している。「戦闘前に読んだ」ことと「BATTLE映像資源を裏で読んだ」ことを区別する。無条件に省く修正はしていない。

## 実I/Oについて未確認のこと

- 本人の試用でv002受付が成立したか、未知文脈fallbackだったかのtraceはない。
- 読込み要求から実セクタI/Oへの換算、全子script・既存非同期job・音声stream、cold/warm/エミュレーター内部cache、実待ち時間は未測定。
- 通常○と有効□を同じ計算済みrecordから比較し、scene/asset/overlay要求、read/decodeの入口、開始/完了/待機を区別して記録する必要がある。時間経過によるRNG差と結果同値性も別に扱う。

[現行要件](../requirements/CURRENT_SCOPE.md#演出専用の読込み展開も省く)へ、演出専用I/O回避の受入を追加した。必要loadの存在を理由に演出専用loadを放置せず、逆に総I/Oゼロを目標に計算・シナリオ・結果表示まで壊さない。

## 限定モデルで確認した呼出し列

追加の2 tests（内部8ケース）を実行してPASS。productionコードは変更していない。**通常経路全体とskip全体のread回数差の実測ではない。**

- [局所分岐モデル](SKIP_IO_BOUNDARY_CHECKS.json)／[自作test](../tools/test_skip_io_boundary.py)：原BOOT/MAPとv002命令で93判定から開始。受付なしは自機/反撃とも168命令で通常側最初の7F直前へ到達。受付ありは元08を通り、自機559命令・反撃549命令で元callerへ復帰。監視reader/decode入口は区間内では全ケース0、load-delay hazard0。通常側も資源要求を実行する前で停止しており、「通常0回とskip0回でI/Oが同じ」とも「全読込みを消した」とも解釈しない。
- [前段70モデル](SKIP_PRELUDE_IO_MODEL.json)／[自作test](../tools/test_skip_prelude_io.py)：原版/v002 × cached同一/変更の4ケース。原70・dispatchを実行し、readとdecoderは明示的stub。呼出し列は両版一致。同一scenarioは `[]`、変更scenarioは `read80032A8C(file11,dst801D0000,synthetic offset0x2400,size0x120) → decode800DC570(src801D0000,dst801E0000)`。stub成功条件下で各1回、物理read数・転送成功・実scenarioの実offsetではない。

この結果は「v002は前段scenario loadを除外していない」「認証済み分岐は通常映像側へ流れない」を支える。計算/子script全体・CD装置・非同期・GPU/SPUをモデルで完走した証拠ではない。

## SRW3完成選択版との照合

参照main `6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45`。

- 完成CHD選択source [d0_gate_compact.py:12–24](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/ps1-ui/battle-skip/chd-native-resumption/resident/d0_gate_compact.py#L12-L24) は認証済みD0要求で元無演出枝800B9F04を選ぶ。
- 元経路の[分岐根拠:118–139](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/linux-native/ps1-native-no-animation-v1/README.md#L118-L139)と[通常側経路:9–12](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/linux-native/ps1-map-presentation-v1/FALLBACK_PLAN.md#L9-L12)：無演出F0から80011E64→89/0Aへ合流。通常側91/02/00→演出root800183EC→演出後MAP再構成root8001385Eを通らない。
- MAP再構成側には[同期read58FE8→decode54538/画像処理](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/linux-native/visual-skip-postrestore-cost-design-v1/postrestore-source-cost.md#L50-L59)、[B3/B4/B5要求→ready待機→decode→install](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/linux-native/visual-skip-postrestore-cost-design-v1/postrestore-source-cost.md#L65-L79)がある。完成無演出枝はこの再構成rootを経由しない。

後2資料は過去研究に含まれる**元経路の静的な根拠**として参照し、旧host実装や旧「setup494VSync」の測定値を完成CHDの性能へ流用しない。SRW3も単に非表示で裏アニメを待つ方式ではないが、完成版の実CD件数/時間/全asset inventoryや全I/Oゼロは未証明。元画像residentは完成版から除去されており、「画像を全部cacheしたから読まない」とは説明しない。
