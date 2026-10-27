# v005 撃破前の暗転：本人stateとの照合

2026-10-27。調査のみ。原state・RAM・VRAMはprivateで保全しGitへ含めない。新媒体は保留。確認UIをHP表示前に退役させる修正とは別の問題として扱う。

## 本人観測と実データ

本人は「1が□を押す前。2が暗転中。確認画面は表示されたままほかの部分が暗転」と説明した。両stateのresident 64KiBは配布v005 core `74c41aeec0843ff1724c010cd865b6fa910d0f9d599890538320a42a72dc7e92` に完全一致する。

暗転state2はcontroller消費済み/terminal結果消費済み、transaction DONE、GPU RESTORED、lease/task inactive。元計算結果確定3D00後の子 `80117C66` 内で、VM operand `80117C8C`（2B00）、戻り先 `801177A7`。独自HP表示の取得待ち・実行待ち・復元待ちではない。CPU/stackは原pool初期化のmemset途中と整合するが、snapshotだけで永久停止とは解釈しない。

元palette、借用texture矩形、返却backupは比較範囲で一致し、文字textureも不変。一方でframebuffer片bankに新しい黒い領域がある。原palette制御命令13が子に存在するが、fade値は□前/暗転時とも同じで、この2stateだけからfade値の変化による黒化とは断定できない。借用資源の破損や全画面VRAM復元のせいだとする説明も根拠がない。

## 原no-scene経路との対応漏れ

原flag1は2箇所で対になっている。

1. `80074042 8B0100` → `80074045 93+3`：setなら `80074048` のstock08へ戻り、sceneを通らない。
2. `8011779E 8B0100` → `801177A1 92+5`：同じsetなら `801177A7` へ進み、MAP再構成の子 `80117C66` を呼ばない。

v005はglobal flag1を変更せず、認証済み□だけ1のstock08を選ぶ。2は元のままなので、flag1未setの今回状態では通常scene後のMAP再構成へ入る。実暗転stateはその子で捕捉されている。この非対称はコード上確認できるが、flag1の全producer/他の意味は未閉鎖であり、global flagを強制setする根拠にはしない。

子にはMAP状態初期化・描画設定・背景/画像の読込み・unit可視性・window reset・palette制御・pool/texture再初期化・MAP/ANIME再読込みが含まれる。単なる装飾waitではない。特定の黒い画素を生成した命令まで一意に再現したわけでもない。

## 次の設計評価

[SRW3完成版比較](LETHAL_HANDOFF_REFERENCE_COMPARISON.md)に沿い、元結果commit/死亡処理を一回保ったまま、sceneへ入らなかった受理済みownerだけの一回限りのpostcommit continuationを検討する。原flag1を恒久変更せず、exact site・元結果確定・battle世代/owner・MAP資源の保持・未知経路fallback・通常○/反撃/連続戦闘を認証する必要がある。再構成子全体を無条件に消す修正はしない。

HP0から元爆発までの残る表示hold・退役・同期は別に測定/評価する。この調査を「暗転修正済み」「HP0即爆発完成」とは扱わない。

## 再取得可能な証跡

- [捕捉状態/CPU/VM比較](V005_DARK_PHASE_CAPTURE.json)
- [原コード一致・再構成子・flag1対](V005_POSTCOMMIT_RESET_SOURCE.json)
- [palette/VRAM限定比較](V005_PALETTE_VRAM_COMPARISON.json)
- [原VM両分岐6ケース](NATIVE_POSTCOMMIT_JOIN_CONTRACT.json)
