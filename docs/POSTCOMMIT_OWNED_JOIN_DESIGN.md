# 認証済みskipのpostcommit join（設計検証中）

[実state](V005_DARK_PHASE_STATE_REVIEW.md)と[元VMの6ケース](NATIVE_POSTCOMMIT_JOIN_CONTRACT.json)を根拠とする。production未接続、媒体未作成。

## 変更したい境界

元flag1がsetならsceneとMAP再構成をともに省く。独自skipでもglobal flag1は書き換えず、成功表示のone-shot ownerに限って、元3D00後の `92` operand `801177A2` を元 `801177A7` joinへ通す。3D00自体・177A7のclose・その後のscenario/敗北queue/3D01/報酬には変更を加えない。hold短縮も別件。

## token案

- 元93の成功terminal消費直前のみmint。正常restore済み、元結果未commitの時点のGEN/SEQ、VM root、全stack、経路、復元資源を封印する。clean reject/通常○/中断/FAULTではmintしない。
- 自機stack `[P…,165B3,17340]`、移動後 `[P…,165A2,171CD,17340]` は元帰路で `[P…,16E3A]` へ、反撃 `[P…,16F99]` は `[P…,16FA2]` へ変換される。P全体とdepthを保存し、末尾だけの一致で認証しない。未知prefixは省略許可を出さない。
- 既存VM dispatchでexact `3D00/1779D` → 次の `8B/1779F` → `92/177A2` の順序を認証する。元handlerが進めたopcode順だけを観測し、計算/commitを代わりに呼ばない。単なる時刻経過でcommit済みにしない。
- 92直前、同GEN/SEQ/root/正規prefix、元scriptのpreimage、返却状態、MAP資源が保持されたことを再確認。成立時だけCONDITION bit0を元flag1set時と同じ0へし、tokenを一回消費して元92をそのまま実行する案。global flag1・VMIP・stackの直接変更はしない。
- new final prompt、new admission、root/restore世代変更、未知owner/経路、順序逸脱でtoken破棄。次戦への持越しなし。資源が変わった場合は元再構成を残す。表示完了後に共有資源を持ったまま待機する仕組みではない。

## 閉じるべき差分

元3D00はunitHP/flagsなどを正当に変えるため、表示中のactor全byte一致をpostcommitで要求してはいけない。一方、通常MAP callback/texture/palette/arena/descriptor/元poolの所有が引継がれることは別に認証する。counterの追加音声/読込み子や未知scenarioが資源を使った場合、元no-scene契約との同値が未証明なら省略しない。

再構成子には元unit表示/scroll/geometry/読込み/pool初期化がある。元flag1setで省かれる事実は存在するが、それだけで全独自skipに対し削除可能とはしない。元no-sceneとの同一resolved record比較、3D00一回、後段3D01・敗北queue/報酬・イベント/通常MAP次操作の維持を検証する。最初のモデルは3経路のhelper-free非致死であり、反撃追加読込み・致死報酬までPASSとしない。

### 局所reviewで追加した必須条件

末端のprefix/資源pointer一致だけでは、途中childがVRAMを書き換えて同じbindingに戻したことを検出できない。成功93→3D00の全dispatchを原VMから採った既知経路で認証し、counter追加音声/読込みchildや未知scenarioへ入った時点でtokenを破棄する。通常経路そのものは実行し、省略権だけを捨てる。3D00→8B→92だけの監視では不十分。

postcommitではnormal_guard.admitを保存済みtexture sourceで再確認し（current値をexpectedとして自己照合しない）、元pool・palette base/source/destination・metadata・texture mapping/owner/RECTの資源bindingをlease保存値と比較する。controller/transaction/GPUの所有付き返却完了とlease/task inactiveを確認する。queue/scratch/位置設定やunit/maprecord全域は正当な結果処理で変わるので資源identityと混同しない。厳密範囲を満たせない場合は元再構成を残す。

92は元frameのGPU新規投入後に実行される。ここへglobal GPU queue空/DrawSync待機を追加すると位置依存の進行性問題を再導入するため、GPU RESTOREDの所有と既知producer寿命を検証し、新しい転送待機を作らない。

[全dispatch 15ケース](NATIVE_POSTCOMMIT_PATHS.json)と[今回の致死record比較](LETHAL_COMMIT_FIXTURE.json)を追加した。後者は□前のunit全324Bとstate2保存actorの同一性を確認した明示mixedstate fixtureで、実入力再現ではない。元3D00各一回、同じ結果書込み・HP/EN/弾数、資源保持を確認。join後3D01/敗北queue/報酬までの受入は別に残る。
