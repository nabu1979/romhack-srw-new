# 自機確認UIの表示前退役（未配布source修正）

本人の追加説明：移動後攻撃では確認画面がHP表示中だけ残り、戦闘終了後は消える。反撃では残らない。[原文](V005_USER_VALIDATION_20261027.json)。全3経路・MISS等の受入へは拡張しない。

## 元の所有と閉鎖順序

- 自機の最終決定後は、通常のscene移行7F0Dが共有text描画callback5を含むcallbackを再構成する。skipはこの処理を通らない。7F0D全体の呼出しやcallback一括削除は行わない。
- 共通postcombatの原3D00後、801177A7の `0E 01 00 00` がrecord0のbit0だけを落とす。前の条件分岐はいずれもこのcloseへ合流。元BF0ACを2回呼ぶ限定モデルで冪等性を確認した。
- 次の自機promptは172C5 hide→172F3 show、反撃は174B3 showを明示する。表示終了時に旧activebitを復元すると古い確認画面を再表示するため、復元しない。元postcombat closeと将来のshowを残す。
- BF0ACはVM operandに依存するhandlerで、93から直接callできる独立APIではない。今回の実装は元head `&~1` の意味を保持する限定SWであり、VMIPを偽装しない。

[元経路](V005_FINAL_PROMPT_CLEANUP_SOURCE.json)、[native hideモデル](V005_NATIVE_PROMPT_CLOSE_MODEL.json)、[callback5 hide/show](V005_CALLBACK5_NATIVE_HIDE_SHOW.json)。後者は捕捉済みv004 RAMコピーの両flipで、元callback5の5packet（2sprite含む）→hide後0packet→show後復帰を実行し、他records/callbacks/palette/pool/results/units不変を確認。v005画素の直接同定や実GPU試験ではない。

## 修正契約

`skip_presentation_master.py` のproduction STARTだけに追加する。全admission/acquire成功後、毎回のreceipt/GEN/SEQ・master integrity認証直後のPLAYERだけが対象。callback5とrecord0の既知3word profileを確認し、元hide相当のhead SWを行う。他3records、callback登録、VRAM、HP/resultは変更しない。

hideしたframe Fではsequenceを開始せずpending。元mainがFの未送信OT bankを通常提出し、F+1の元DrawSync成功後に初めてHP taskを開始する。同frameはpending、未来epochやprofile/owner変化はfail-closed。new admissionごとに専用phase/frameをresetする。COUNTER、callbackなし、既にinactiveは従来経路を維持する。未成立admission/clean fallbackでは先にUIを閉じない。

## 検証の現在地

- 追加7＋既存master4の11 component tests PASS。原hideとのhead一致・他bits/他records保持、F/F+1、再開始拒否、owner drift、new admission resetを確認。callbacksは明示fixture。
- active prompt profileを与えたlifecycleで73frame、first task frame8（hide後）、原3D00一回、load hazard0。元task/VM/commitは実命令、GPU/DMA/CLUTはモデル。callback5実描画は別の上記native診断で扱う。
- 新core `d8ae872d659164fb0dd901bb184c674f49f712f79f0cfd29526a537426cb2f89` で全体358 method（import重複あり、Colab helper不在1skip）と全8scenarioがPASS。[検証一覧](PLAYER_PROMPT_RETIREMENT_CHECKS.json)、[lifecycle](PLAYER_PROMPT_LIFECYCLE_CHECKS.json)。媒体化・本人画面での修正成功はまだない。

撃破時HP0→爆発の希望は別の調査。[元MAP兵器の順序](MAP_WEAPON_LETHAL_ORDER.json)は表示後に原commit/scenario/除去を挟むため、敗北root丸ごとの前倒しやhold/fade削除をこの修正へ混ぜない。
