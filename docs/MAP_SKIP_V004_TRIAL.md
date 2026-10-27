# v004 TEST：入場判定修正候補

**本人試用失敗：移動後攻撃・反撃・移動なし攻撃すべて通常戦闘へ遷移。要求したskipは実現していない。新媒体配布を停止し原因調査中。** 分割物の媒体・転送整合は確認済みだが、実ゲーム成功を意味しない。Colab結合は再開せず、単一CHDのDrive保存は未確認。 v003で本人が報告した「□で決定するが通常戦闘が始まる」を修正する候補。入力方式やcacheは変更しない。

## 変更したこと

- 元MAPの登録済みcallback5/8を一律拒否せず、確認できた描画資源・inactive条件で認証。callbackを無効化しない。
- 通常MAPのcallback0だけのpalette合成を認証し、存在しないcallback10を必須としない。
- 検証済みのMAP animationは、全位相で借用texture/CLUTと非重複を認証して維持。未知profileは通常戦闘へ戻す。
- 元描画と同じ符号付きスクロール座標を使用。負のスクロールを異常値として拒否しない。
- 元計算の効果なしselector7を正しく認証。元recordを変更しない。従来の人工fixtureにあったselector0を通常扱いせず、選択効果0..6は未対応として通常戦闘へ戻す。

## 確認範囲

| 受入項目 | 現在の証拠 | 未確認 |
|---|---|---|
| 直前の□単押し→受付 | 本人v003報告でtiming改善。本人の移動後攻撃stateから元入力/計算/前処理→93を再生 | 修正版実画面、移動なし・反撃の実state |
| 通常描画状態で入場 | 状態を合格値へ上書きせず、修正code/hookだけを入れた本人RAMで3seedともadmit=1 | 実GPU取得以降 |
| HP・命中結果 | HP/数字/MISS/命中0の既存native表示taskが限定CPU lifecycleで退役・復元へ進む | 実GPU・文字可読性・見た目 |
| 元計算・元commit各1回 | 計算済recordを変更せず計画化。既存lifecycleで元commit各1回・HP/EN/弾数一致 | 全報酬・全イベント・反撃音声子 |
| 演出専用read回避 | 受理したgateが原無演出枝へ戻る構造は維持 | 実CD回数・待ち時間 |
| 退役・復元・MAP継続 | task自然退役、GPU/CLUTモデル、palette/texture/所有資源返却、次frame→元callerを回帰確認 | 実hardware、全画面状態 |
| 拒否・障害 | 未対応は表示開始前に原戦闘へ。表示開始後の不確実状態は所有資源を保持して待機 | active faultの自動復旧（停止し得る） |

[修正証拠](V003_ADMISSION_REPAIR_EVIDENCE.json)にはBIOS乱数モデル、CPU入口、GPU未実行等の境界を記載。本人RAMからの入場試験と、合成状態での表示lifecycleは別fixtureであり、1本の実ゲーム成功とは扱わない。

## 配布後の試用

8MiB設定でcold bootし、古いsavestateはロードしない。元saveを保全。最後の攻撃決定画面で□を単押しし、通常戦闘画面へ入らずMAP上のHP/結果表示→次操作まで進むかを確認する。まず移動後攻撃、次に反撃。停止時は操作を重ねず状況を残す。未対応条件は通常戦闘へ戻るため、通常戦闘になったことだけで入力不成立と断定しない。

[媒体検証](MAP_SKIP_V004_MEDIA.json)：CHD verifyと独立再抽出後の両track全byte一致を確認。これを実ゲーム受入と混同しない。

[選択core・RAM配置](MAP_SKIP_V004_LAYOUT.json) はこのv004に対応する。旧部品検証JSONのhash/アドレスは旧段階の証拠であり、この媒体の現在配置へ流用しない。

[配布状態](MAP_SKIP_V004_DELIVERY.json)：4partとmanifestをDriveから全内容再取得し、結合ZIP/CRC/収録CHDのhashを確認済み。単一CHDのColab保存成功とは別。

## 分割版の取得と展開

本人 `1793064147.405409`「分割ファイルでもいいよ」により、今回の配布は分割版で完了とする。Colabの停止操作は再開しない。

保存先：[SRW_NEW_MAP_SKIP_v004_TEST_20261027T0055](https://drive.google.com/drive/folders/1UtCtwKjrqD0KO9tlBqexZoGB4UHyyhnP)

パス：`My Drive/Projects/romhack-srw-new/agent-work/SRW_NEW_MAP_SKIP_v004_TEST_20261027T0055/`

1. `SRW_NEW_MAP_SKIP_v004_TEST.zip.001` ～ `.004` と `manifest.json` を同じフォルダへダウンロードする。
2. 4partを番号順にバイナリ結合して `SRW_NEW_MAP_SKIP_v004_TEST.zip` にする。各partを別々に展開したり、単に拡張子を変更したりしない。
3. 結合ZIPを通常のZIPとして展開する。収録ファイルは `SRW_NEW_MAP_SKIP_v004_TEST.chd` 1本。
4. manifestのサイズ・SHA-256と照合する。manifest形式は `srw-zip-parts-v1`、`parts` が各分割物、`archive` が結合ZIP、`source` がCHD。

Windowsのコマンドプロンプト（既存の同名ZIPがない場所）：
```bat
copy /b SRW_NEW_MAP_SKIP_v004_TEST.zip.001+SRW_NEW_MAP_SKIP_v004_TEST.zip.002+SRW_NEW_MAP_SKIP_v004_TEST.zip.003+SRW_NEW_MAP_SKIP_v004_TEST.zip.004 SRW_NEW_MAP_SKIP_v004_TEST.zip
```

macOS/Linux（既存の同名ZIPがない場所）：
```sh
cat SRW_NEW_MAP_SKIP_v004_TEST.zip.001 SRW_NEW_MAP_SKIP_v004_TEST.zip.002 SRW_NEW_MAP_SKIP_v004_TEST.zip.003 SRW_NEW_MAP_SKIP_v004_TEST.zip.004 > SRW_NEW_MAP_SKIP_v004_TEST.zip
```

展開CHDは297,780,891 B、SHA-256：
`e5fa7534ddc246481a698f452e7c041cefcb98cc36b5ab57052846dcb4b6b990`。

**8MiBを有効にしてcold boot。旧savestateは使用しない。** 提供された2個のstateは原因診断用入力であり、修正版の起動へ流用しない。元のメモリーカードsaveは保全する。

## 本人試用結果と再調査（2026-10-27）

本人 `1793065509.159129`：「移動後攻撃、反撃、移動せず攻撃すべて戦闘シーンに遷移したよ。むりなのかな」。全3経路でskip不成立。診断状態からの限定CPU admission成功を、実ゲームの入場成功へ一般化できない。

前回再生は旧v003のRAMへ候補coreと11 BOOThook語を入れ、元入力からmaster.admitの戻りまで実行した。外側scheduler、per-frame callback、IRQ/DMA/GPUは実行せず、実BOOT cold initや新MAPロードを通した試験でもない。3seedは乱数差だけで、frame進行差を試していない。入場後のacquireも対象外。これらを実経路との差として監査する。

新stateでは配布core/BOOTpatch/MAP再ロードの同一性を先に検査し、receipt生成→世代/文脈→93→normal guard/snapshot/plan/assets→clean acquire拒否の順で最初の拒否を探す。通常戦闘へ戻るclean fallbackと、active faultの待機を区別する。根拠のないguard緩和や推測修正版の再配布はしない。

### 別観測：□後に進行不能

本人 `1793065719.039429` の追加stateは別フォルダで保持。両stateの配布v004 core/11 BOOThook/MAP player hook一致を確認した。state2は93・有効receiptと表示計画を保持し、controller ACQUIRE / transaction BACKUP / GPU未発行 / lease未取得。入場拒否ではなく取得開始前のpending状態で、保存時点のFAULTではない。保存CPUは元VSync待ち内であり、1枚のsnapshotから永久停止や毎frame starvationを確定しない。先の通常戦闘遷移3経路との原因共通性も未証明。[比較証拠](V004_CAPTURED_FREEZE_20261027.json)。
