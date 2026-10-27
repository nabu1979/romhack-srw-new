# 確認UI閉鎖・元撃破tail接続候補の受入状況

このsourceを収録したv006は分割納品済みで、本人が今回の戦闘スキップを想定通りと確認した。[本人証拠](V006_USER_VALIDATION_20261027.json)。表はsource/modelの個別検証境界を保持し、総合成功報告から未申告の経路/分類試験を推定しない。元flag1は変更せず、既に成功したskip owner一回だけ元no-sceneのpostcommit joinを使う。HP0の瞬間に独自爆発を新設する変更ではない。実時間/全条件の個別計測は未確認。

| 対象 | 現在の根拠 | 残る確認 |
|---|---|---|
| 最終決定□・元計算 | 入力/表示成立はv005本人報告。元計算経路は今回差替対象外というsource根拠（本人報告だけで計算一回性の証明にはしない） | 今回coreでの全3画面、○/取消/連続操作の実試験 |
| 移動後確認UI閉鎖 | 原0E01意味のrecord0 hide、owner照合、次native submit/drainまでHP開始を待つ | 今回coreの実描画。counterは変更しない |
| HP/数字/MISS・返却 | 現coreの[4経路統合](POSTCOMMIT_FOUR_SCENARIOS.json)：HP→返却→実資源guard→原3D00→177A7 | GPU実行はDMA/CLUTモデルと別、[同core全8scenario回帰](POSTCOMMIT_LIFECYCLE_FINAL.json) PASS（2methods、425.967秒） |
| 元結果一回 | 4経路で3D00各1回、原result不変。[同致死record両分岐](LETHAL_COMMIT_FIXTURE.json)の元commit書込み/units一致 | 全特殊分類・音声child・シナリオの結果同値 |
| 再構成省略 | 完全prefix/GEN/SEQ/経路graph/元bytecode/返却資源を再確認、元92の条件bit0だけ一回変更 | 未知child/資源変化時は元再構成を残すため、全戦闘の暗転除去を保証しない |
| 元撃破tail | 別mixedstate・元no-scene枝の[有限native継続](LETHAL_TAIL_CALLBACK_SLICE.json)でqueue33を一回積みA7F1→type33 rootへ。3D00再入0 | mixedstate reader未完で3D01前停止。effect・死亡除去・報酬/イベント完了一回性は未確認 |
| 通常経路/再入 | owner無効時は元分岐、未知dispatch/新admit/root/restoreでtoken破棄。部品試験で再入/ABI/旧owner消費を確認 | 実GPUを含む連続戦闘・保存Continue |
| 表示hold/爆発 | 元holdは変更なし。effect処理を改変/独自追加していないが元tail完走は未確認、独自HP適用/死亡処理なし | HP0→爆発の実時間改善。hold短縮は別評価で未実装 |

未知分類は従来の表示開始前fallback。表示開始後のactive FAULTは待機保持となり、回復は未証明。新joinが失効した場合は表示成功後に元MAP再構成へ進むのであり、93前の通常戦闘fallbackとは区別する。

[進捗・source接続](POSTCOMMIT_JOIN_PROGRESS.md)と[設計](POSTCOMMIT_OWNED_JOIN_DESIGN.md)を併読する。部品テスト数やCHDハッシュを実gameplay全受入の代わりにしない。

局所独立reviewではcore再生成一致、新配線の明白なsource blockerなし。実生成wrapper/token/reset/resource_clear/既存bridgeを用いた無owner dispatch/root/restore比較は全32GPR・HI/LO・pending-loadと非所有memoryが一致、追加書込みはroot/restoreで所有metadataの無効化のみ。これは合成零metadataの有限ABI試験であり、実GPUや撃破tail完走の証明ではない。

最終集約は[386 methods PASS・1既存private helper skip](POSTCOMMIT_AGGREGATE.json)、全8scenarioと4経路joinは別実行。重複テストを含むため合計件数を網羅性へ換算しない。core SHA-256 は全証跡で `22e0de72c76a4aa78ef6d8d4a17c4afdae00a0e1e9dd411c6ff21124d8787b8f` と一致。v006媒体/転送照合と本人試用成功は、それぞれ別の証拠として保存済み。
