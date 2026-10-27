# 高速化＋合体中間場面カット：統合候補の判断表

本人確認済み媒体v006は不変で保管する。新候補coreは `b6037bcce6d0c3d563c894a380be61cc00654c443b834bbde72c86b36257bba5`。変更は以下の2点だけで、[v007 TEST](MAP_SKIP_V007_TRIAL.md)の媒体/分割転送検証は完了し、本人 `1793084321.248759` が今回の試用範囲で想定通りと確認した。[原文・範囲](V007_USER_VALIDATION_20261027.json)。v007を現在基準とし、cache第1段はこの範囲で完了。表のsource/model証拠と未計測項目は本人報告で包括的に埋めない。

1. 成功skipで使う表示素材のpristine再利用。元CD readは変更しない。
2. ボルテスV合体の②だけを省き、①集合/声→白転1回→③完成形/元帰路を保持。同じ演出を識別し、話数やscenario/callerで制限しない。

| 項目 | 確認済み | 未確認・限定 |
|---|---|---|
| cache本体 | cold5decode/warm0、CRC/copy込みwarm命令数37.4%減、root/restore/MAPepoch失効、pristineとMISS加工の分離 | 実待ち時間・CD短縮・実次MAP/Continue |
| v006由来の表示/結果経路 | cache基準24componentsの全位置/サイズ/hash不変、追加helperは末尾、cold init/13word事前照合公開を試験 | 全campaign/特殊分類/実GPUの新候補受入ではない |
| 合体対象の識別 | 演出全CRC、animation/descriptor、正確なgraphics20 site/task/白状態、対象外は原handler | 完全なopening再生は未実施 |
| episode制限撤去 | 別scenario/VMcaller/parameterでも同演出を受理、同演出の別siteは原経路 | 全scenario参照調査では第1話1箇所のみ。他話利用を確認したわけではない |
| 白転1回・声 | 元①の音声完了/白/cleanupと③準備/元wait20/白解除を保持。倍率1..19で同callback内に白待ちを消化しない | GPU/SPUでの実表示時間・音声連続性は未測定 |
| ③の配置・元帰路 | 元資源/座標準備を保持。背景位相は①から自然継続し、固定座標注入なし | 実画面の本体/背景/元MAP会話の連続感 |
| メモリ/ABI | 64KiB内で432B残。追加stateなし。全入力register/HI-LO/stack、通常graphics20/7F02維持を局所確認 | 異常時の既存active fault待機/復旧未証明は変わらない |
| 集約・表示回帰 | 413 tests PASS/1privateColabhelper skip。8lifecycle scenariosは完了okログと同sourcehash確認 | 集約は重複あり。中断したrunner全体をPASSとはしない |
| 元join＋連続cache | 4join＋同GEN cold/warm2戦再実行PASS（337.158秒、2methods、全source前後一致） | 実入力/実GPUとは別の限定モデル |

## 証拠の分離

- [cache単独受入](CACHE_STAGE1_ACCEPTANCE.md)、[既存24component完全一致](VOLTES_COMPONENT_IDENTITY.json)
- [新候補の集約](VOLTES_ANIMATION_AGGREGATE.json)、[中断前に完了した8scenario](VOLTES_LIFECYCLE_RECOVERED.json)
- [合体source/境界と本人指定](VOLTES_EPISODE1_SCENE2_CUT.md)、[現在checkpoint](VOLTES_SCOPED_CUT_CHECKPOINT.json)

実行環境の一時切断で残りの検証を別runへ分けた。未完の4join/連続cacheは同じ固定sourceで再実行し、元の途切れたrunの完了を捏造しない。[再実行最終結果](VOLTES_REMAINING_FINAL.json)は4join/2戦cacheともPASS、全source前後/現在hash一致。

## 本人へ依頼した試用範囲（今回総合成功報告あり）

8MiB有効でcold boot、旧版stateを読み込まず、元memory-card saveを保全する。第1話冒頭で「5機集合・ボルトイン声・白転1回・完成形・MAP/会話」を確認。次に同じMAPで複数回のskipを試し、HP/数字/命中結果と戦闘終了・次操作を確認する。停止/描画崩れ時は中止して状態を保存する。

[媒体hash・EDC/ECC・両track roundtrip](MAP_SKIP_V007_MEDIA_VALIDATION.json)と[分割全byte読戻し](MAP_SKIP_V007_DELIVERY.json)を別記し、ゲーム受入と混同しない。Colab停止を維持し、納品は4分割ZIP。repoの新配布記録にDrive URL/IDは含めない。
