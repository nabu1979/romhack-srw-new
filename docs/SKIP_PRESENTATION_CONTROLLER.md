# 93表示controller

**現在（2026-10-27）：** この部品はproduction sourceへ結合済み。v004本人試用は未成立で、未配布の後続sourceではactive進行を元DrawSync直後へ移し、VM93は入場・待機・一度だけterminal消費を担当する。RESULT=0/1/-1をownerに紐付け、未消費terminalの再admitを禁止する。[最新設計・限界](V004_RUNTIME_INVESTIGATION.md)。以下の「未統合」「5試験」は初期部品段階の記録であり、現在の完成主張ではない。

`tools/skip_presentation_controller.py` は元opcode93の協調waitに接続するためのMIPS状態機械。production hook・媒体へは未導入。`test_skip_presentation_controller.py` の5試験は明示したcallback fixtureによる制御契約の検査で、元描画/GPU/実画面の成功ではない。

`(generation, request sequence)` が一戦のownerで、同MAP世代だけでは同じslotの次戦を区別しない。外側93 hookは毎回VM operand・全stack prefix・元result/participantの一致を確認しなければならない。

状態は admission → acquire → start → run → restore → normal frame → consumed。admissionはscene bypass前、未知分類はまだleaseを持たない状態で拒否する。acquireのclean rejectは未借用または自分の完全rollback済の場合に限定。active後の負返値はFAULTを保持し、偽の完了・元commit呼出し・他owner解放をしない。同じframeの二回目呼出しではcallbackを重ねない。復元後に普通frameを一つ置き、同じrequestの完了は一回だけ返す。

## 実callbackへ接続するための未閉鎖条件

- admit: 正しい最終決定receipt、72件unit境界/recipient非alias、結果plan、素材・表示layout・callback資源の受理。
- acquire: GPU producerの原SDK相当排他、元VRAMの成功が確定したbackup、CPU binding lease、owned素材upload。失敗後の転送不確実性をclean rejectと扱わない。
- start: 元MAP表示専用scriptの起動。元戦闘計算やHP適用を呼ばない。
- step: 親readyだけでなく96slot全ての子/active/IP退役、発行済みpacketとGPUの完了。
- restore: 自分のVRAM・CPU field・palette・metadataを戻し、他ownerを変更しない。

このmoduleだけで結果一回・HP可視性・通常MAP復帰の受入を満たしたとは判定しない。GPU原primitiveの負返値を捨てるwrapperは利用しない。原primitive直接使用にも元SDKと同じ短時間IRQ排他と全exit復元が必要で、frameを跨いでIRQを止めない。
