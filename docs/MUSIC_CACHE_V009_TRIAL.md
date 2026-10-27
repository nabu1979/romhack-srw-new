> **現状訂正（2026-10-27 09:40）**：本人 `1793094026.479499`「9にはそれらは入ってなかったよ」により、v009の戦闘skip・デモ短縮を含む全機能統合完了という扱いを撤回した。先の音楽試用への好評は保持するが、全機能受入へ拡張しない。確認済みv007を基礎に統合の起動契約を修正・再検証中。改名だけで納品しない。 以下のv009基準化記載は直前の判断経過であり、現在の全機能合格を意味しない。

# v009：本人確認済み統合基準（配布名TEST維持）

今回の構成：音楽cache＋確定2曲

2026-10-27に分割納品、全Drive partの再取得・再結合・内包CHD hashを確認済み。本人 `1793093605.606239`「確認した。とても良い。では統合して」により今回の確認範囲で受入、現在基準へ昇格。[原文と限定](V009_USER_VALIDATION_20261027.json)。byte・配布名は変更しない。受入済みv007を保持し、v008 BOM候補とは別版である。

## 今回の差分

1. SRW3完成音楽raw cacheをNEWの2同期読込みsiteへ適応。元低RAM／SEQ・VAB・SPU consumerを維持し、成功した同一要求を5MiB poolから再利用。未知条件は元read。
2. サウンドテスト25 Get The Funk Out → PS1第3次 **Evil Machine**、35 In Chains → **Intermission（作戦立てる？）**。本人が確認した原native SEQ/VABを使用。

BOM cacheは含まない。v007のskip／HP素材cache／Voltescut coreは不変。音楽領域確保のため完全同一SEQ10/45のbyteを共有し、内容不変のSE_SEQだけ移設した。track長・audio track・他owner内容は保持。

## 保存先

`My Drive/Projects/romhack-srw-new/agent-work/SRW_NEW_MUSIC_CACHE_v009_TEST_20261027T0908`

- `SRW_NEW_MUSIC_CACHE_v009_TEST.zip.001`
- `SRW_NEW_MUSIC_CACHE_v009_TEST.zip.002`
- `SRW_NEW_MUSIC_CACHE_v009_TEST.zip.003`
- `SRW_NEW_MUSIC_CACHE_v009_TEST.zip.004`
- `manifest.json`

各part74,453,205B。番号順に結合したZIPの内包は `SRW_NEW_MUSIC_CACHE_v009_TEST.chd` 1本、297,812,640B。SHA-256 `8163596057a014b682a2fb8a3ae9dc6344e48bb5bee7fd6dcdd51d1315b780d7`。[全hashと検証](MUSIC_CACHE_V009_DELIVERY.json)。8MiB cold boot・旧state非流用・元save保全の既存条件を維持する。

## 本人確認時に提示した対象（項目別測定報告ではない）

- 25／35の曲が確認済みの2曲で鳴ること。
- 別曲へ切り替えて戻した時にも再生・SEが正常なこと。元residentが残る場合とraw cache再利用は別で、体感だけでcache hit数を確定しない。
- 可能な範囲で曲のloop、音量、切替時の不自然な停止／破損がないこと。旧skipと合体cutの正常進行も維持する。

原consumerへのbyte／ABI比較は済んだが、実CD/SPU・IRQ時系列・全場面SPU空き・全曲の再生音量／loopの厳密計測・待ち時間は未確認。転送検証だけをゲーム受入合格としない。停止や音声崩れがあれば試用を止め、その場面を調べる。
