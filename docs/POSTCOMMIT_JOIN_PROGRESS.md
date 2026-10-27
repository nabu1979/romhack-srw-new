# 所有付きpostcommit join：統合中

配布v005は変更していない。今回のsource候補は確認UIclose修正と、sceneへ入らなかった表示成功ownerだけの元MAP再構成省略を結合した。このsourceのv006媒体を納品し、本人は今回の戦闘スキップを想定通りと確認した。[原文と範囲](V006_USER_VALIDATION_20261027.json)。全条件のHP0→爆発/死亡報酬tailの計測済みとは拡張しない。

## 接続したもの

- 成功93 terminalの所有/完全返却を確認した後だけ、独立one-shot tokenをmint。通常開始/clean reject/取消には権利を与えない。
- 原VMの全dispatch graph、GEN/SEQ/script-table base、全stack prefixと経路別pop、元critical bytecodeを照合。未知音声/読込みchildや順序逸脱で権利を破棄する。
- 元3D00が一回実行され、その次の元8B→92まで来たことを確認。現在のactorHPを昔のsnapshotへ戻さない。
- 保存済みtexture sourceを基準にnormal guard・資源bindings・arena/descriptor・認証packed prefixを再確認。controller/transaction/GPU/lease/task/sequenceは同ownerの完全返却状態を要求。
- exact92だけCONDITION bit0を元no-scene分岐相当へし、元92で177A7へ進む。global flag1・VMIP・stack・原commit/後段queueは変更しない。
- 既存dispatch/root/restoreの外側wrapperで元bridgeへ必ずtail-jumpする。新しいBOOT hook siteやGPU待機を追加しない。所有が成立しない場合は元MAP再構成を残す。これは93後の通常演出fallbackではない。

## 現在の証跡

[部品/linker 37 methods](POSTCOMMIT_JOIN_COMPONENT_CHECKS.json) PASS。tokenの資源callback mock、資源helperの合成positiveと実preprompt negative、native primitive＋明示DMAモデルのGPU返却契約は分けている。[4経路の連続統合](POSTCOMMIT_FOUR_SCENARIOS.json)はPASS（自機非移動・移動後・反撃・自機致死）。各ケースでHP→全返却→実資源guard→元3D00一回→正規177A7まで通過し、元flag1を変更せず17C66へ入らない。初期状態とDMA/CLUTは明示モデルで、実入力・GPU・177A7以降のtailは別範囲。[同coreの既存8scenario回帰](POSTCOMMIT_LIFECYCLE_FINAL.json)はPASS（2methods、425.967秒）。hit/MISS/命中0/2record/weapon1/確認UI閉鎖/反撃no-child/同machine連続hit→MISSを含む。[部品集約の最終再実行](POSTCOMMIT_AGGREGATE.json)は386 methods PASS（重複あり、既存private Colab helperの1件skip）。初回runnerのprivate同名旧test優先importを修正して全件再実行したもので、production修正による帳尻合わせではない。

最初の統合では追加ownership adapterがRESTORED後もbackup-valid=1を期待してmintを拒否した。元GPU transactionは復元完了時にbackup-validを0へ消費するため、その実装に合わせて0へ訂正し、実生成transaction/原native primitiveを経由する回帰を追加した。合成fixtureの自己一致だけを正常状態の証拠にしていない。

[致死recordの元3D00対照](LETHAL_COMMIT_FIXTURE.json)では同じbefore actor/recordの両元分岐で結果・kill-helper書込みが一致した。これは明示mixedstate fixtureであり、全実入力/全後段scenario/3D01・報酬queueの受入とは別。後段には通常frame callbackによるrecipient更新があり、VMだけ進めた結果をそのまま撃破tail成功/失敗とは扱わない。

表示holdの短縮、爆発追加、元死亡処理の再実行はしていない。統合結果と未確認範囲を明示したv006試用は本人の今回成功報告を得て区切りとし、追加実装を止める。

## 元撃破tailの有限確認

[通常frameのrecipient callbackを加えた継続](LETHAL_TAIL_CALLBACK_SLICE.json)は、元queue33を一回積み、A7F1→type33 rootまで到達した。元3D00再実行は0回。VMだけを進めた以前のrecipient固定は、原12638C callbackを実行して解消した。

3D01前の2B07/03素材readerで停止：明示mixedstateの元state1ではreader gateが4、実暗転state2では0。未完readerを0へ書き換えたり読込み完了を偽装していないため、3D01・撃破effect終了・報酬一回性は未閉鎖。strictモデルのsource0読取り停止を実機例外や新しいgame bugと同一視しない。これは元no-scene分岐の有限調査であり、生成tokenを含む4経路統合と同一のfixtureではない。
