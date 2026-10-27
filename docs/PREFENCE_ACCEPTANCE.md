# Prefence修正：試用候補の判断表（未配布）

source checkpoint `723e8a80517bce75445b1a61c3be879e09b025e1`、core SHA-256 `74c41aeec0843ff1724c010cd865b6fa910d0f9d599890538320a42a72dc7e92`。
[全要件正本](../requirements/CURRENT_SCOPE.md)を縮小しない。これは完成判定ではない。

| 項目 | 今回確認できた範囲 | 未確認・制限 |
|---|---|---|
| 直前決定□/通常入力 | 既存の経路別adapter・receipt検査を維持、今回入力hookは変更なし | 全3実画面でskip成立、通常○/取消/押しっぱなし/連続操作は実受入前 |
| 分類 | mode0、効果field7、weapon field0/1、異なるunitの1/2record。field1を元recordのまま保存し元commit比較 | 特殊mode/未知flag/field2,3/多段等は表示前に元戦闘へfallback。全3既報fallback原因をfield1だけで確定しない |
| HP/結果表示 | 元taskのHP/数字、自作MISS、命中0、2record・field1をCPUモデルで完遂 | 実GPU・可読性・描画位置・全結果分類未受入 |
| GPU取得の進行 | 元queue/IRQ/DrawSyncを有限serviceで接続。fast/slowとも次frameのpre-enqueue窓からStoreImage入口へ。所有なしABI/owned RAM保持 | 実PS1 cycle・転送画素・GPU raster・本人停止の連続traceは未検証 |
| 退役/復元 | 退役frame barrier、未送信OTを跨ぐfence、palette複数frame返却を維持。7scenarioでVRAM/CLUTモデル・CPU資源復元 | scheduler実native監査とlifecycle明示DMA/CLUTモデルは別fixture。実GPU全復元/通常UI/保存未受入 |
| 元結果適用 | 同一resolved recordのHP/EN/弾数比較、自機/反撃音声子無しで原3D00一回。表示中result/unit不変 | 入力から計算までの全接続、音声子、致死の報酬/イベント/後続会話全経路は未受入 |
| 異常時 | terminal一回受渡し、owner/GEN/SEQ喪失で偽完了・native fallbackを禁止。成功時も退役不変条件照合 | active FAULTは安全保持の待機であり、自動復旧未証明。進行不能の可能性を隠さない |
| 演出専用I/O | 認証済み93で元無演出returnを選ぶ構造を維持 | 実CD件数/byte/待ち時間は未測定 |

根拠：[検証一覧](PREFENCE_INTEGRATION_CHECKS.json)、[7scenario lifecycle](PREFENCE_LIFECYCLE_CHECKS.json)、[native scheduler](PREFENCE_NATIVE_SCHEDULING_AUDIT.json)、[12語BOOT契約](PREFENCE_BOOT_CONTRACT.json)。351 methodはimport重複を含み、Colab helper不在1件はskip。総数を独立の実ゲーム合格数としない。

追加CHDはまだ作成していない。配布済みv004の本人失敗記録と原本を維持し、試用版が作られた場合も8MiB設定・cold boot・旧state不使用を必要条件とする。今回のstateは診断入力であり新媒体の起動へ流用しない。
