# 全要件版skip：現在地

本人 `1793015300.055669` により実装再開。正本は[CURRENT_SCOPE](../requirements/CURRENT_SCOPE.md)の全受入表。v002はHP/結果表示のない制御試作であり完成版ではない。現在は新しいsource-only候補を結合・検証中。**v003 TEST CHDとprivate Drive再結合は検証済みだが、本人試用でskip不成立**。[試用範囲](MAP_SKIP_V003_TRIAL.md)と[配布記録](MAP_SKIP_V003_DELIVERY.json)を参照。

## 最新source checkpoint（2026-10-27）

v004も全3経路の通常戦闘遷移と別stateの取得待機を本人が報告し、全体受入は未達。[原因調査とsource修正](V004_RUNTIME_INVESTIGATION.md)ではweapon field0/1の限定受理、元main DrawSync(0)直後の所有付きservice、VM terminal一回受渡し、task退役のframe barrierを統合検証中。現在のBOOT契約は従来11語に31B84の1語を加えた12語であり、下の保存済みJSON/6 sites・11 wordsの記載はv004以前の証拠。新媒体未生成、実GPU/画面成功は未確認。

## 本人試用で判明した未成立（2026-10-27）

[本人報告](V003_USER_FAILURE_20261027.json)では、タイミング改善のみ確認、移動後攻撃と反撃で通常戦闘へ進みskip未成立。以下のsource/model証拠は実ゲームの受入合格ではなかった。最新調査はreceipt維持→93→normal-map/snapshot/plan/assetsの最初の拒否点に絞り、元初期化/前処理由来の実値とfixtureの盲点を照合する。本人のstateを取得し、[同RAMの限定CPU再生](V003_CAPTURED_RAM_ADMISSION.json)でreceipt有効のままcallback5登録を理由に最初の拒否へ到達した。続いて通常の効果なしfield70をsnapshotが拒否する点も確認。[修正根拠](V003_ADMISSION_REPAIR_EVIDENCE.json)に基づき、元描画を維持する条件付きadmissionとsigned scroll、selector7の認証を修正中。実GPU・全経路受入は別であり未完了。

## 入力と元帰路

- [後段決定待ち](PLAYER_LATER_DECISION_AUDIT.json)：旧opcode21より後の2A0C01が自機の決定待ち。自機2callerと反撃0E03の別経路を[adapter](MAPPED_FINAL_PROMPT_ADAPTER_AUDIT.json)で認証し、同promptでrelease→mapped□単独の場合だけ元決定へ局所○bitを加える。raw入力全般の置換はしない。
- [入力接続試験](FULL_INPUT_CHAIN_CHECKS.json)：実cold init、新hook、native入力判定、bridge生成receipt、元dispatch/07、93から実master admission入口を接続。自機2caller/反撃と、通常○・取消・未release・READY0・root/restore/escapeの拒否を確認。計算/setup/prelude境界とpostdecode成功は明示fixture。実画面との照合は未確認。
- [MAP postdecode](MAP_POSTDECODE_HOOK_CHECKS.json)：元MAP専用decode後の全体CRC/preimageが一致するときだけ局所player hookを適用し、FlushCache後にREADYを公開。cold init/不一致時はREADY0。cache機能ではない。
- [元帰路監査](POST3F_COMMIT_ROUTE_AUDIT.json)：自機2caller/分岐5値と反撃子無し経路で3D00直前まで結果不変を確認。反撃音声resource子は元のまま残し、全経路の閉鎖は未実施。

## 結果・表示・資源

- [分類](SKIP_RESULT_PLAN.md)と[live snapshot](SKIP_LIVE_SNAPSHOT_CHECKS.json)：normal mode0かつ効果なしselector7の1/2record、異なる有効unitを初期subsetとする。命中/MISS/命中0、終端致死の計画を作る。特殊mode、同recipient連続攻撃、3record以上、linked recipient、未知flag等は**表示lease前**に通常経路へ戻す。最終要件をこのsubsetへ縮小したわけではない。
- [元MAP部品](MAP_DISPLAY_COMPONENTS.json)の数字/HP taskを[専用script](MAP_DISPLAY_SCRIPT_COMPONENT.md)へ構成。命中0は元の「1減る」演出と混同しない静止bar、自作[MISS bitmap](MAP_MISS_ARTWORK_CHECKS.json)は専用copyへ追加。元HP/数字素材はprivateのみでGitへ含めない。
- [normal MAP guard](NORMAL_MAP_PRESENTATION_GUARD_CHECKS.json)：元terrain/unit drawingを維持し、TPage/CLUT/packet、表示22×17セル、旧96taskの退役を認証。cursor/未知状態はflagを変えず通常fallback。今回の修正では、本人MAPの検証済みMoveImage/palette animationとcallback5/8/10の正常profileを条件付き認証する。旧initializer fixtureの合格だけでなく、本人RAMから前処理を経た入場を確認。実GPU以降および一般的な受理率は未測定。[前処理flag監査](NORMAL_MAP_ADMISSION_FLAGS.json)では共通22/00が93前にcursorを消すが、MoveImage/palette/secondaryとunit描画flagの全継承状態は未閉鎖。
- [master](SKIP_PRESENTATION_MASTER.md)：owner GEN/SEQ、結果112B、両unit/maprecord712Bをsealし、毎回再照合。元HP/結果を表示のために変更しない。元計算/commitは表示側から呼ばない。
- [transaction](MAP_PRESENTATION_TRANSACTION_CHECKS.json)：原GPU primitiveとI_MASKの短時間排他、CPU lease、元task自然退役/fence、palette-only返却、元palette合成と次frame CLUTupload/fence、元texture復元/fence、bindings/旧pool返却を接続する。その後normal frameを経て元08へ戻る。
- 表示開始前の拒否とactive faultを区別。転送不確実・owner変化等のactive faultはownershipを保持して待機し、他ownerの復元・偽の完了・二重commitはしない。active faultからの実ゲーム復旧は未証明で、待機が続きフリーズしたように見える可能性がある。これを「必ず通常へ安全復帰」と案内しない。

## 現在の統合証跡

[統合lifecycle](FULL_SKIP_LIFECYCLE_CHECKS.json)は命中/MISS/命中0/2record、同一machineの二戦目、反撃音声子無しの計6ケースを、実cold init→受付済み93 fixture→master/guard/素材decode→元graphics task/palette callbacks→二段退役復元→元08→自機165B3または反撃16F9Aの元VM帰路→元3D04→元3D00 returnまで連続実行した。commitへ手動jumpせず一回だけ到達し、同一recordの通常baselineとHP/EN/弾数が一致した。表示中actor/result/旧poolは無書込み、CPU fields/source paletteとモデルVRAM/CLUTの返却が一致。

これは**実GPU/GTE/CD/画面の検証ではない**。GPU/DMA/CLUT転送・timer・一部BIOSは明示モデル。入力/計算から全区間が一つに繋がった試験でもない。後段反撃audio child、致死/報酬/イベント全副作用、postcommit後の通常進行は未確認。モデルframe数を実待ち時間へ換算しない。元terrain・可視unit/shadow packet生成は実行し、actor/maprecord不変を確認した。元sprite renderer37F84はctc2命令8004FE0Cが既存モデルの未対応境界。glyph/HP geometryの実表示は未確認。5ケース224.289秒と追加counter45.734秒は別runで、各fixture source hashを証跡へ記録した。

[cold init/BOOT契約](FULL_SKIP_COLD_INIT_CHECKS.json)は全owned RAM初期化、自己作成scripts転送、READY0、callee/SP、6 sites/11 wordsのpreimageと失敗時非公開を確認。coreは64 KiB、メタデータ/作業bufferは別の限定high RAM範囲。source-only候補builderは元BOOT/MAP hashを要求し、private bundleのみ生成する。これはCD実bootや実ICacheの証明ではない。

## 配布前の残りと受入の限界

1. 同一machineの命中→MISS再利用はcold/pool resetなしで確認済み。通常○/取消と実操作・長い連続戦闘は引き続き未確認。
2. 元可視unit/shadow packet経路を含むCPUモデルは通過。実GPUの共存、両flipbank連続表示、可読性は未確認。
3. [全source回帰](FULL_SOURCE_REGRESSION_CHECKS.json)はlifecycleを別枠として323 unittest項目PASS。importされたTestCase重複を含みunique scenario数ではない。支持class/拒否classと未実施範囲を全受入表で本人試験前に示す。
4. 実画面での自機非移動/移動後/反撃の□、HP/数字/MISS/命中0、通常MAP/次戦/保存/音、全結果/撃墜/報酬/イベントは本人実機試験が必要。ローカル表示環境の既知制約をモデルPASSで置換しない。
5. [I/O監査](SKIP_IO_REVIEW.md)により有効93では後段のscene/assets/BATTLE overlay要求へ進まない根拠がある。必要scenario/共有後処理は維持する。全CD数・転送量・待ち時間は未測定。

input-only媒体を再配布せず、未達項目をテスト数・媒体hash・転送成功で完成扱いにしない。

現修正候補の受入表は [v004試用範囲](MAP_SKIP_V004_TRIAL.md) を参照。元入場の本人RAM再生と表示lifecycleは別fixtureであり、実ゲーム全体成功として合算しない。


## Prefence修正の統合回帰（未配布）

[検証一覧](PREFENCE_INTEGRATION_CHECKS.json)：新core `74c41aee…` で全体351 method（import重複あり、Colab既存helper不在1件skip）と別lifecycle 7scenarioがPASS。後者は反撃音声子無し、命中、同machine次戦MISS、MISS、命中0、2record、新weapon field1を、元task→退役barrier→復元→元caller/commit一回まで実行。GPU/DMA/CLUTは明示modelであり、実画面・実時間・全音声/撃墜報酬/eventは未確認。[元enqueueの独立検証](PREFENCE_NATIVE_SCHEDULING_AUDIT.json)は実原queue/IRQ bodyを含むがStoreImage入口で止まる。この2種類の証拠を合算して実機成功とは扱わない。
