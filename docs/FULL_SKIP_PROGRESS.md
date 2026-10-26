# 全要件版skip：再開時の実証checkpoint

本人 `1793015300.055669` により実装作業を再開。正本は[CURRENT_SCOPE](../requirements/CURRENT_SCOPE.md)の全受入表。未達のv002を修正完了扱いにせず、元コードから表示・入力・結果境界を確定している。現在は18部品のsource結合と限定lifecycleモデルまで進んだ。cold init/BOOT契約の候補builderも追加したが、新CHD・配布は未実施。以下の旧調査段階の記述より、直下の現在地と受入表を優先する。

## 現在地：統合lifecycleとcold init（2026-10-26 14:25 UTC）

[統合証跡](FULL_SKIP_LIFECYCLE_CHECKS.json)は命中/MISS/命中0/2recordの4ケースを、実master・normal guard・snapshot/plan・素材decode・元graphics task/palette callbacks・二段退役復元・元08まで接続して実行した。表示中actor/result/旧poolは無書込み、CPU fields/source paletteとモデル上VRAM/CLUTの返却が一致。モデルframe数は70/56/59/117で、実待ち時間ではない。受付済み93をfixtureとして開始し、GPU/DMA/CLUT転送は明示モデル、実terrain/GTE描画ではない。

元08後、原3D00を別componentとして一回実行し、同一recordの通常側baselineとHP/EN/弾数が一致した。**caller80117341から3D00までの連続VM経路をこの試験で通したわけではない**。元計算を起動しないことと、計算から全結果確定までの一体的な同値性も区別する。撃墜/報酬/イベントの全副作用は未確認。

[cold init/BOOT契約](FULL_SKIP_COLD_INIT_CHECKS.json)は4 tests PASS。全owned RAM初期化、自己作成scripts転送、READY0、callee/SP、6 sites/11 wordsのpreimageと失敗時非公開を確認。source-only候補builderは元BOOT/MAP hashを要求し、private bundleのみ生成する。これはCD実bootやICache/GPUの証明ではない。

残りはreal initと入力→receipt→93→元caller→commitの接続、通常○/取消/連続戦闘の統合回帰、支持class/拒否class一覧、全受入表の実ゲーム確認。normal-map guardの初期profileはfixtureで通るが、実MAPの受理率・見た目は未測定。入力だけの再配布はしない。

## これまでの根拠と段階別記録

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

表示のsnapshotは計算直後の不変性を仮定せず、93までの動的シナリオを経たownerと元recordを照合し、表示完了後の元帰路から正規3D00まで保たれることを検証する必要がある。beforeHPと実際のcommit対象recordの対応を保ち、単純な「敵味方2本固定」にしない。

## 未達を保持する

実決定画面の実行照合、HPと命中/不発の可視化、元計算/結果適用一回の統合、task退役/復元、通常UI/次戦/保存/音声、実CD/待ち時間は未達・未確認。完成条件を局所試験数や媒体hashに置き換えない。本人試用前に全受入表の状態とsupported/fallback分類を提示し、input-only媒体は繰り返し配布しない。

## 未配布の部品実装

[最終prompt adapter](MAPPED_FINAL_PROMPT_ADAPTER_AUDIT.json)を単体MIPSとして追加した。自機は後段2A0C01の局所分岐、反撃は別0E03/choice0を認証し、同じpromptでrelease→mapped□単独の順序を満たした場合だけ元決定入力へ局所○bitを加える。早期21受付やraw時刻を使わない。root/restore resetと毎dispatch observe、EVENTを後続ownerへ受け渡す仕組みは統合側の必須条件で、旧v002へ追加hookしたわけではない。

[表示lease設計](MAP_PRESENTATION_LEASE_PLAN.md)と[素材manifest](MAP_PRESENTATION_ASSET_MANIFEST.json)は元ANIMEの既知resident prefix/必要groupとmetadata範囲を根拠にする。ROM/素材bytesはprivateのみ。原数字で0を生成する[限定試験](MAP_DISPLAY_ZERO_FEASIBILITY.json)、[普通計算の分類監査](COMBAT_DISPLAY_CLASSIFICATION.json)も追加。bit0800は確率成立で立つが特殊modeが後で消すため、単独で全分類をMISSと呼ばない。

[GPU fence](MAP_GPU_FENCE.md)は元APIと通常frame順序を照合した限定根拠。対応class、実資源競合、画面上のMISS/命中0の表示、全退役/復元、元結果一回の一体化はまだ未完成。これらの部品が揃っただけではCHD試用を依頼しない。

[結果admission部品](SKIP_RESULT_PLAN.md)と[素材preflight](MAP_ASSET_PREFLIGHT.md)は未統合の単体実装。初期subsetとcaller必須契約、scene bypass後の拒否が通常fallbackではない点を明記する。入力・分類・素材の各単体PASSを、表示leaseと元結果適用の全体成功へ読み替えない。


[自機/反撃の元帰路監査](POST3F_COMMIT_ROUTE_AUDIT.json)では、自機2caller（分岐5値を含む）と反撃の子無し経路で、元3D00直前までrecord/HP/participantsの不変を限定実命令確認した。反撃の音声resource子には読込み/SPU処理があり、全閉鎖はしていない。これを省略する変更はしない。

[MISS表示の専用copy部品](MAP_MISS_ARTWORK_CHECKS.json)は自作5×7白字/黒縁bitmapを元renderer形式の専用素材コピーへ追加する。元HP/数字のpixels/CLUT/metadataを保ち、元素材bytesはGitへ含めない。元glyphから抽出したMISSではなく今回作った文字である。MIPS addonはpreflight成功後のowned decoded bufferだけに書く。GPU表示/座標/lease統合は未検証。

統合位置は93で全admission→表示lease完了/退役/復元→元08 return、その後に元帰路とcommitを維持する案を検証中。後続音声子へ借用資源を持ち越さないための案で、93の再入・表示中の結果不変・失敗処理が閉じるまでは完成ではない。


## 表示部品checkpoint（13時台、未統合）

- [mapped prompt bridge](MAPPED_PROMPT_RECEIPT_BRIDGE.json)：実決定受付のEVENTを次の正規VM境界でdurable receiptへ渡す。世代だけでなくrequest sequenceを用い、旧raw/早期21hookは公開しない。
- [表示script](MAP_DISPLAY_SCRIPT_COMPONENT.md)：元数字とHP task、命中0用静止bar、自作MISSを専用scriptへ構成。原task runnerで子の退役まで限定実行し、HP適用命令は含めない。実GPU renderingではない。
- [93 wait](SKIP93_WAIT_CONTRACT.json)：元VMが同じ93で待ち、再計算せず元returnへ戻る限定実命令確認。表示を93内で完結させ、後続反撃audio childへ共有資源を持ち越さない設計。
- [unit admission](UNIT_RECIPIENT_ADMISSION_FRONTIER.json)：元unit容量72、未使用sentinelとrenderer除外bit・linked recipientを確認。linked/未対応は初期subsetから拒否する。単にbyte幅256件で受理しない。
- [VRAM layout](DISPLAY_RECT_LAYOUT_FRONTIER.json)：実doublebufferと共通CLUTの位置を確認。対象RECTとの非重複は通常layout限定であり、全GPU producer排他を証明したわけではない。
- [controller](SKIP_PRESENTATION_CONTROLLER.md)：事前拒否・一戦owner・active fault・退役復元後normal frame・完了一回の状態機械。callback fixtureの成功は実lease成功ではない。

### 現在の統合阻害

[VRAM transfer部品](MAP_VRAM_TRANSACTION_CHECKS.json)は原primitiveと原I_MASK swapを使い、短時間IRQ排他/全exit復元・負返値保持をモデル確認した。実GPU転送の成功確定と全callback/packetの所有契約は未閉鎖で、master93へはまだ接続しない。StoreImage/LoadImageの元enqueueは直接実行時のprimitive負返値を捨てるため、wrapper返値0とqueue idleだけでbackup成功としてはいけない。転送が不確実ならbackup有効化・blind再発行・scene skip完了をしない。CPU leaseとVRAM転送部品は別責任で、片方のPASSを全体復元の証明にしない。

結果planと実unit/renderer admissionをscene bypassより前に統合し、未対応特殊mode/同recipient連撃は元経路へ戻す。これは最終要件の削減ではなく段階実装の安全境界。完成には実画面・全受入表の統合確認が依然必要。


[callback/palette監査](CALLBACK_PALETTE_GUARD_FRONTIER.json)で、callback0は一般にはworld helperも呼ぶこと、CLUT uploadがmainVM/93より前でpalette callbacksが後であることを確認した。保守的guard下のnative palette合成はsource復元後にCPU出力全4000Bがbaseline一致するが、同frameのGPU CLUTはまだ借用中である。従って[CPU lease](MAP_DISPLAY_LEASE_COMPONENT.md)はpalette-only返却を独立entryにし、pool/bindingsを保持したままcallback→次frame CLUTupload/fenceを経てfinal restoreする。単に『restore後1frame待つ』だけでoldpoolを先に公開しない。


[93 gate結合](SKIP_DISPLAY_GATE_COMPONENT.md)は実VM＋controllerを接続して、待機中に再計算せず完了時だけ元08へ戻る制御を確認した。ただしdisplay/integrity callbacksはfixtureで、実GPU完了の代用にしない。[taskdriver](MAP_TASK_DRIVER_CHECKS.json)は元2B0D/2B01を直接callしDC48を復元、VM return-frameを作らず元graphics taskのみ起動。全4kindとdetached数字の子が自然退役し、全poolzeroとなることを原runner接続で確認した。[live snapshot](SKIP_LIVE_SNAPSHOT_CHECKS.json)は原unit72境界とHP/max算出を使い、元unit/resultsを変更せずMAGIC最後で112Bを確定する。

資源guardの正常適用範囲は引き続き未閉鎖。poolの元生成式はroot+8000で、256byte alignmentを要求する根拠はなかった。元rootのruntime所有権とpalette source/dest/textureの出自を追加確認しており、現在の保守的部品が通常93を受理できると断言しない。production/媒体は未変更。


後続allocation監査では、元initのroot80061504からpalette dest=root、source=root+4000、pool=root+8000という出自を実命令で確認した。[元allocation](PRESENTATION_ALLOCATION_ORIGIN.json)。旧texture sourceはupload後0に退役することがあるため、元VRAMをStoreImageで保管する設計では旧sourceを参照せずopaque値として復元する。[資源guard部品](MAP_PRESENTATION_RESOURCE_GUARD.json)はこの限定契約へ修正したが、purepalette-onlyのpredicateは完成版の通常MAP描画を保証しない。

**新たに確定した統合課題**：callback0の24F64は約21×16セルのMAP描画、259A4もDrawEnv/packet処理を行う。これらを実行しない条件だけを受理しても、通常MAP背景/ユニットを残す実用条件とはいえない。元のterrain描画を維持したcallback資源契約が必要。現guardはflagを変更して描画を止めるものではなく、不一致を拒否する研究部品である。HP表示部品の局所PASSから、この描画継続を満たしたと判断しない。


## 普通MAP profileとmaster結合

[normal-map guard](NORMAL_MAP_PRESENTATION_GUARD_CHECKS.json)は元terrain＋unitのdrawingを維持する別profileとして実装した。元init由来TPage/CLUT/packet、実表示22×17セルの全descriptor、旧96task退役を照合。特殊cursor/MoveImage/palette animation等はflagを変えず元経路fallbackとする。fixtureでadmissionを通過することは確認したが、実93での受理率/画面は未確認。

[master](SKIP_PRESENTATION_MASTER.md)で全real部品を結ぶ作業へ進んだ。[MAP postdecode](MAP_POSTDECODE_HOOK_CHECKS.json)は再読込みごとに新player局所hookを適用し、不一致時はREADYを出さない。両adapter/bridgeのREADY失効モデルも追加した。[sequencer](MAP_EVENT_SEQUENCER_CHECKS.json)は元runnerまで接続し、数字/HP/MISS/0/致死と2eventsの自然退役を確認。[transaction](MAP_PRESENTATION_TRANSACTION_CHECKS.json)は実CPU leaseと元GPU primitiveを接続し、二段返却とfault保持を確認。ただしDMA/frameやGPU completionのモデルと実ハードは区別する。

現在は入口→real master→表示→復元→元08/commitの一連モデルを構築中で、個別PASSの足し算を全体成功とはしていない。初期化/BOOT公開・CHD生成にはまだ進んでいない。
