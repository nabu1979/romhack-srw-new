# 高速化第1段：候補判断表

現在：cacheを含むv007は[今回の本人試用で想定通り](V007_USER_VALIDATION_20261027.json)。第1段はその範囲で完了。以下はcache単独source時点の検証記録で、実待ち時間/CD削減の実証ではない。

不変の本人確認基準はv006（core `22e0de72c76a4aa78ef6d8d4a17c4afdae00a0e1e9dd411c6ff21124d8787b8f`）。新cache source候補はcore `7073ac0b7380aad40e60aec425576e63f6566790432b8638846a14f3122f5e4f`。合体scene2短縮は別作業で、この候補には含まれない。

| 条件 | 現在の証拠 | 限界 |
|---|---|---|
| 元素材/所有一致 | fresh packed prefixCRC＋5group出力CRC、root/GEN/MAPepochを照合 | 全未知素材を対応対象へ拡大しない |
| MISS加工とpristine分離 | 原5decoderの出力43,136Bを独立領域へ保存、実MISS addon後warmで復元 | 元asset以外は原preflightへ |
| cold/warm効果 | 原命令比較1,448,107→cold1,476,622/warm906,477、CRC/copy費込み | 実待ち時間・CD短縮ではない |
| 次MAP/中断復帰の失効 | epoch更新/飽和、root/restoreの実wrapper→元bridge比較、busy保持 | 次MAP/Continueの実操作は未確認 |
| 非alias/初期化 | 旧ENDより後へstate/pristine追加、linker検証、全owned冷初期化 | emulatorは引き続き8MiB設定が必要 |
| 同MAP連続skip | cold命中→warm MISS、decoder5→0、原3D00各一回、177A7join各一回 | 入力/元MAPloaderは明示境界、GPU/CLUTはモデル |
| v006回帰 | 集約406 tests PASS（既存Colab helper不在1skip、継承重複あり）、8scenario＋4join PASS（663.554秒、3test methods） | テスト件数を全ゲーム受入に置換しない |
| 通常経路/失敗 | busy元拒否、破損/世代不一致は原5decoder、未知sourceは元admission拒否 | 既存unsupported classの通常戦闘fallbackを維持 |
| 結果/音/CD | 元計算・commit・I/O・音経路の変更なし、限定モデルの元結果維持 | 実全経路/全音声/全campaign/CD実測は未受入 |

## 試用前に固定するもの

[全回帰の最終core/sourcehashと結果](ASSET_CACHE_FULL_REGRESSION.json)、[集約](ASSET_CACHE_AGGREGATE_CHECKS.json)、[独立失効配線](ASSET_CACHE_RESET_WIRING_AUDIT.json)を固定した。同じcoreのloader契約・媒体検証は生成時に別記する。現時点で新媒体は未生成。v006は保管し、候補へ成功確認を引き継がない。将来の試用は8MiB cold boot、旧state不使用、元save保全を前提とする。

実試用では同じMAPで成功skipを複数回行い、HP/数字/MISSと通常操作/次戦闘、MAP移行・中断復帰を確認する。実時間の比較は同条件のv006との別測定で、モデル37.4%をゲーム全体の速度向上と呼ばない。既存active faultの安全待機・未証明復旧限界は変わらない。
