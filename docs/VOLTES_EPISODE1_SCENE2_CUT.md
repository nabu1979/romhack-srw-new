# ボルテスV合体：中間場面だけの短縮

現行v007は[今回の本人試用で想定通り](V007_USER_VALIDATION_20261027.json)。以下のsource/model証拠と実計測限界は別に保持し、全利用場面の確認へ拡張しない。

## 現行要件

本人 `1793079616.646359` が、第1話冒頭の演出を以下の3場面として指定した。

1. 先頭機のフェードインから5機が順番に集合し、「ボルトイン」の音声へ進む：保持。
2. 先頭から順に5機が結合する中間場面：カット。
3. 合体後のボルテスVが表示され、元MAP/会話へ戻る：保持。

追加指示 `1793080298.776069`「白転はどちらかのみ残してね」に従い、**ボルトイン音声→白転1回→合体後表示**とする。さらに `1793081756.994129`「演出の識別だけでいいよ」に従い、**話数・scenario・VM callerで制限しない**。同じ演出が別場面で再利用されても対象とし、異なる演出には適用しない。高速化cache、戦闘結果skip、UI/BGM素材変更とは独立した変更。

## 原資源と境界

[本人の白転2stateと原資源の監査](VOLTES_SCENE_BOUNDARY_AUDIT.json)。本人 `1793080230.055999` はstate1を「②直前の白転」と指定。state2は会話で②→③白転として依頼したものだが個別の本人断定とは分ける。両resident64KiBはv006と一致。

- `BTT/A200_2FF.BIN` offset1000/packed65Dを展開した2673B全体と、両stateの演出script `80190000` が一致。
- `SCEDATA.BIN` table index1の展開7473B全体も両stateに一致。原caller `801E1BA1` がliteral animation0200を設定する。
- [全128登録scenarioの限定参照調査](VOLTES_SCENARIO_REFERENCE_AUDIT.json)では、対象0200の指定は実stateで確認した第1話1箇所のみ。他話再利用は発見していない。未確認の再利用を事実として扱わない。現行実装は本人の指示どおり、このcallerへ依存しない。

元task `801901A1` から `801901E1` へ渡すことで、①の音声完了待ち・最初の白転・cleanupを保持し、②の資源/結合task/待機と第二白転を通らず、③自身の準備へ接続する。

## 必要な③準備と白転

③はgroup0/1/2を再設定する。元1Aが子の生成座標を指定し、最初の背景子は表示前E0で自分の位置を上書きする。親task0の位置をそのまま継承するという説明は誤りで、原命令に基づき訂正済み。

共通slot12は背景スクロールの位置/速度を持つ。②を削った経過時間分を固定座標で注入せず、①から自然に継続し、③の元BE速度指定を通す。元③と全pixelの位相一致は主張しない。本体位置・背景の自然な継続は実試用で確認する。

③準備には資源readとは独立した元20tick待機 `80190242` があり、白解除 `80190258` より前にある。元task更新倍率1..19（本人stateは2）だけを許可し、即readyでも同callbackで待機を全消化して白転が消えない条件を維持する。新しいdelayや白転命令は足さない。実画面の提示時間は未計測。

## 実装方式と検証境界

[source接続checkpoint](VOLTES_SCOPED_CUT_CHECKPOINT.json)。元graphics20関数表1語だけをresident wrapperへ接続し、共通原handler/primary7F02は変更しない。[原dispatch ABI監査](VOLTES_HOOK_ABI_AUDIT.json)を基に以下を照合する。

- 当該演出script全体CRC、animation0200とdescriptor identity。
- 正確なscene2 operand、元graphics dispatch呼出し、task0/元pool/owner profile。
- 白状態と、上記の更新倍率安全条件。

一致時は次pointerを③準備へ返すだけ。不一致は全入力registerを戻して原handlerへ。script/archive、taskIP保存欄、音声flagを変更しない。話数、scenario本文CRC、VMroot/VMprefix、呼出し元parameterの照合は現行仕様から除去した。別scenario/VMcallerでも同演出を受理するテストを追加した。

16局所/loaderテストを確認。元dispatch→helper→③の元resource handler入口、各guard拒否、全register/HI-LO/stack、cold init/13word全preimage後の公開を検証した。完全なopening再生ではなく、本人RAMの明示されたopcode境界からの原命令モデルである。[battle/cacheの限定回帰](CACHE_VOLTES_CANDIDATE_ACCEPTANCE.md)は、環境切断前の完了証拠と同sourceの残り再実行に分けて完了。実opening再生の受入ではない。

**[v007 TEST](MAP_SKIP_V007_TRIAL.md)を分割納品済み、実画面は未確認。** ①集合/声→白転1回→③本体/元MAP会話の見た目、GPU/SPU同時進行・task退役は本人試用で別に確認する。cacheの成功をこの演出の成功に流用しない。ゲーム素材・state本体はrepoへ保存しない。
