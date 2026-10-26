# 全要件版skip：再開時の実証checkpoint

本人 `1793015300.055669` により実装作業を再開。正本は[CURRENT_SCOPE](../requirements/CURRENT_SCOPE.md)の全受入表。未達のv002を修正完了扱いにせず、元コードから表示・入力・結果境界を確定している。今回のcheckpointは調査/モデル、production hookと新CHDは未変更。

## 入力：自機の後段決定待ちを発見

[元命令モデルと根拠](PLAYER_LATER_DECISION_AUDIT.json)、[再現test](../tools/test_player_decision_boundary.py)。v002が受付していたopcode21/IP801173FBより後に、同じ自機攻撃処理内で別の入力判定がある。

- 80117312でmenuC/action3を表示し、80117319で1frame待ち、8011731Cの2A0C01（operandIP8011731D）で入力を判定する。
- 元handler80138184はmode01でmapped○20と取消40だけを判定する。□80は判定しない。
- 元命令8ケース（原版/v002 × 無入力/○/取消/□）で、○は80117331のsetup短callへ、取消は80117325へ、□/無入力は80117319待ちへ戻る。v002はこの境界を受付していない。
- menuC/action3は両者の選択武器と数値を組み立てる元処理800E2B5C。実画面のラベル/見た目を実行確認したわけではないが、コード上「opcode21が最後の入力」とした見立ては誤りだった。

したがって、早いtarget選択で□を記憶する方法を直前決定の仕様へ流用せず、この後段と反撃の別メニューを各々同定する。反撃は既存0E03/menuCの候補を再照合する。通常○、取消→再選択、未対応分岐を維持する。新hookはまだ公開していない。

## 表示・結果・寿命の並行調査

[MAP表示部品の限定モデル](MAP_DISPLAY_COMPONENTS.json)では、元数字root8011A0E1/task8011EC8C、HPゲージroot8011A102/task8011ED38を同定した。gauge処理800F49ECは元unit HP/maxHPから幅を計算し、unit HPを書き換えない。MAP列の3D08表示queue追加と後段3D00の元HP/EN/弾数適用は別。ただし命中0とmissは元3D08/表示rootで省かれるため、NEWの命中/不発可視性をそのまま満たさない。

[寿命監査](MAP_PRESENTATION_LIFETIME.md)で共有queue容量、96×256B task、子孫退役とhandshakeの違いを確認した。表示rootは固定slot00やunit-map表示bit、descriptor pointerにも触れる。HPを変更しないだけで全状態pureとは言えず、pool保存だけでも足りない。palette/VRAM/発行済みGPU packetの返却契約は未確定。

[元commitモデル](COMBAT_COMMIT_NATIVE_FRONTIER.json)では8testsで通常HP/EN/弾数更新、actor継続を含む最大4recordの役割追跡、元補正の致死damage clamp、VM待機→元commit一回の境界を確認した。二回呼出しは実際に二重適用になる。撃墜helper後半/報酬/イベント全部を実行したわけではなく、統合同値性は未証明。

表示のsnapshotは計算直後の不変性を仮定せず、後段の動的シナリオを経た正規3D00直前のownerと元recordを照合する必要がある。beforeHPと実際のcommit対象recordの対応を保ち、単純な「敵味方2本固定」にしない。

## 未達を保持する

実決定画面の実行照合、HPと命中/不発の可視化、元計算/結果適用一回の統合、task退役/復元、通常UI/次戦/保存/音声、実CD/待ち時間は未達・未確認。完成条件を局所試験数や媒体hashに置き換えない。本人試用前に全受入表の状態とsupported/fallback分類を提示し、input-only媒体は繰り返し配布しない。
