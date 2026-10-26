# 93 gateとcontrollerの結合（未配布）

`tools/skip_display_gate.py` は正規93/IP80074046の受付を表示controllerへ接続するMIPS部品。旧raw/早期21入力hookや旧無条件bypassを公開しない。ROM/CHD/loaderにはまだ接続していない。

各呼出しでMAP identity、receipt有効/世代/request sequence/stage、CAP+1=anchor、全stack prefix、player/counter別の元return、元conditionを照合する。active時はcontroller ownerと独立integrity callback（元result・unit・資源のseal照合が必須）も確認する。整合が失われたactive leaseを原戦闘fallbackで隠さず、FAULT保持・return0で待機する。未借用時の未知文脈またはadmission拒否だけを元93へ戻す。

controllerが全表示/退役/復元/normal-frame完了を返した時だけreceiptを消費し、元93無演出側と同じoperand変更をして元08へ戻る。元3C計算/3D00結果確定は呼ばない。表示後の元帰路を保持し、結果適用はその元所有者に任せる。

## 確認範囲

`tools/test_skip_display_gate.py` の4testsは、実BOOT/MAP VM＋新gate＋新controllerを実命令で接続。player/counterそれぞれ複数frame待機→元08を一回だけ通過、record/HP/participants/prefix不変、3C再計算/3D00先行呼出し無しを確認した。○相当の未受付/古い世代/壊れたprefixは原93へ、active整合喪失はcommitにも原演出にも進まない。

native frame counterは800FE024で、元80031C18..31C3Cがcallbacks後に一度増加し下位bitをdoublebuffer indexへ反映する命令を確認した。**表示callback・integrityと各testでのframe進行は明示fixture**。この試験はGPU/表示成功やframe進行を伴う実GPU完了を証明しない。実callbackへ結合し、自己完了fixtureを残さないことが媒体化の必須条件。実行時停止のUI/復旧方法も未完成で、FAULTは安全な通常復帰を保証しない。
