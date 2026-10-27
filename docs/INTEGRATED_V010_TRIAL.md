# 現在の統合基準 v010（配布名TESTを保持）

v009のBIOS CD読込み単位不備を直し、確認済みv007の機能と音楽変更を**一つのCHD**にまとめた修正版。[原因と検証の訂正](V009_INTEGRATION_FAILURE.md)。単なる改名ではなく、末尾zero padding／格納長／CRC／ISO logical sizeを統一して起動時の追加処理公開を修正した。

## 同じCHDに含める機能

- 戦闘直前の□単押しスキップ、マップ上HP・ダメージ／命中結果表示。
- 確認UI閉鎖と元結果確定・撃破tailへの接続。
- 8MiBを利用したHP表示素材の展開再利用。
- ボルテスV合体②のカット：集合・声→白転1回→合体後表示・元帰路。
- SRW3完成方式を適応した音楽raw cache。
- サウンドテスト25→Evil Machine、35→Intermission（作戦立てる？）のnative2曲差替。

v007先頭64KiBの全命令とv009の音楽拡張命令・2曲データは保持。BOM cacheは含めない。元v007/v009は保全する。

## 新しい確認点

同じv010を起動して、**戦闘skipとHP表示、合体②短縮、差替え2曲の再生**が併存すること。従来版の音楽だけの確認を、全機能統合の成功へ広げない。本人 `1793095588.266409`「よし。全部入ってる」と統合を確認した。[原文と範囲](V010_USER_VALIDATION_20261027.json)。攻撃側□の受付時期について別に質問があり、現在の条件を調査する。変更は行わない。

## 媒体と起動検査の区別

CHD `SRW_NEW_INTEGRATED_v010_TEST.chd`、297,812,635B、SHA256 `89e37827bede1b338f4496212099e1de61fdb9198b8acf3fcab8883997b05021`。旧版の単なるファイル名変更ではない。

媒体からの実抽出NEWCORE論理サイズ75,776B、旧74,400B保持＋zero1,376B。BIOS要求は32,768/32,768/10,240B。全CRC・全hook公開の起動モデル、媒体往復・転送整合、実ゲーム本人確認は別証拠とする。BIOS I/O/FlushCache等の境界はモデルで、実端末の全GPU/SPU条件や性能測定まで保証しない。

保存場所：`My Drive/Projects/romhack-srw-new/agent-work/SRW_NEW_INTEGRATED_v010_TEST_20261027T0950`。4partとmanifestの最終保存結果は[配布記録](INTEGRATED_V010_DELIVERY.json)を参照。

4partとmanifestは保存後に全再取得し、番号順ZIPのCRC・内包CHDの全SHA一致を確認済み。実CHD抽出3fileを使った[起動再検証](V010_ACTUAL_EMBEDDED_STRICT_STARTUP.json)でも、全CRC原命令・init1回・flush2・15hook公開を確認した。これは実ゲーム本人試用の代わりではない。

現在の統合基準として採用するが、上記のモデル/実機検証の区別と網羅未確認範囲は保持する。code・CHD・分割ファイルは変更しない。
