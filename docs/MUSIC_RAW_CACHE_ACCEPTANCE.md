> **現状訂正（2026-10-27 09:40）**：本人 `1793094026.479499`「9にはそれらは入ってなかったよ」により、v009の戦闘skip・デモ短縮を含む全機能統合完了という扱いを撤回した。先の音楽試用への好評は保持するが、全機能受入へ拡張しない。確認済みv007を基礎に統合の起動契約を修正・再検証中。改名だけで納品しない。 以下のv009基準化記載は直前の判断経過であり、現在の全機能合格を意味しない。

# 音楽raw cacheと2曲置換：統合基準の受入境界

基準は本人 `1793093605.606239` により今回の確認範囲で受入済みのv009。v007は保全。BOM単独v008候補は保留のまま。今回の2変更は **SRW3完成音楽cache方式のNEW適応** と **本人確認済PS1曲2つのnative pair置換**。合体cut・HP素材cache・戦闘結果/スキップcodeは旧64KiBと完全一致する。

## 固定統合成果物

- core `df70c88f0dda16c01e2e7271e7fc93b504e3bca8c60d54de67c3fd0e97d0011e`、追加code8,864B。
- wrapper `c1dc1d9b224ab6fee48b5c994d36877dc2f1f3ad1cd09de1a1af039a558b894f`。
- target `71c9794bb0c45c643e4ac12b70352a50da4a7b3965f0b478598043f5f31be0e0`。
- 旧13hooks保持、BOOT34204/34240のJALだけ追加。5MiB poolは80300000..80800000、metadata80250000から必要範囲のみ初期化。旧init一回、未公開payloadはzero不要。
- 新SEQ/VABの全94表row、93unique tuple、ISOから得る6word CdlFILE、media epoch、build revisionを認証。元低RAMへsector spanを戻し、非整列offsetの補正pointerを返す。MAP変更だけではimmutable音楽rawを破棄しない。

## 確認済みと未確認

| 項目 | 現在の証拠 | 限界 |
|---|---|---|
| pool所有 | SRW3と同reserve/publish/pin/ref/LRU/stale handle契約、原13case群移植 | 独立する別owner/resetを許可しない |
| 原consumer保持 | 最終曲profile6ケースでuncached/cold/warm要求1/1/0、補正pointer・元SEQコピー・VABheader・descriptor・SPU呼出引数一致 | CD SDK配送、BIOS memcpy、SPU転送は明示stub。本人の総合再生確認は別証拠。loop等の厳密測定は未実施 |
| IRQとstaging | 短いCD/SPU idle probeのみI_MASK制御し、copy中は解除。前後tuple再照合、不成立は元read | 全hardware IRQ競合の実測ではない。custom callback/未知profileはfallback |
| loader/初期化 | 15fault境界＋成功時の実candidate init、旧init一回、全preimage照合、codeCRC後のhook公開、payload書込みなし | BIOSとCRC API境界はモデル。本人v009確認あり。全端末を網羅しない |
| 既存機能 | selected68 methods PASS135.236s、v007 core完全一致、Voltescut/HP cache lifecycle含む | guard継承テストの重複を含み、全repo/全campaign/全経路数ではない |
| BGM配置 | 2曲本人試聴確定。2表以外BOOT不変、SEQ10/45同byteだけalias、SE_SEQ内容不変で移設。virtual ISO3file全byte一致 | 本人v009総合確認あり。全呼出・全場面SPU空き/fragmentationは未確認 |
| 実速度 | warm要求で原reader呼出1→0を確認 | モデル命令数/CD要求数を秒数やゲーム速度率としない |

2曲の試聴同定合格はゲーム内load/play合格ではない。v009の媒体EDC/ECC・CHD両track roundtrip・分割readbackは[配布記録](MUSIC_CACHE_V009_DELIVERY.json)で閉じた。本人試用は2曲の再生、曲切替→同曲への再訪、元SEと既存skip/合体の確認が対象。元v007は保持する。

本人のv009報告「確認した。とても良い。では統合して」を[別証拠](V009_USER_VALIDATION_20261027.json)として記録し、試用待ちを解消した。総合成功を各項目の計測済みへ展開しない。現在の再現profileとartifactは[固定表](CURRENT_INTEGRATED_BUILD.json)を参照。
