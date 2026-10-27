# 戦闘曲準備中の決定入力保持 — 設計・接続候補

基準: 本人確認済み v010 / main `f24900725ff5f364a8299ce572aa461e9d2f928a`。本人 `1793096510.292299`「そのほうが良さそうだね」は、曲切替中に○/□を記憶し、完了後に元最終確認で一度消費する案への承認。**曲処理を決定後へ移す案は採用しない。決定SE追加もしない。** 最初の契約と後述の接続候補を分けて記録する。現候補は未配布。

## 前例との差

SRW3 完成 main `6f8c633f` の `analysis/ps1-ui/battle-skip/chd-native-resumption/resident/input_pair_native.py` は、本物の攻撃/反撃prompt・全stack prefix・mapped release→新Square単独で所有を確定し、再promptで前回pendingを破棄する。これを所有と一回消費の基準とする。ただしその完成実装は NEW の同期音楽読込み中の入力bufferではない。SRW3のアドレスやframe条件を移植しない。

## 元処理と採取境界

- player確認画面作成→`80117316 0F/1B/F9`→必要な曲準備子`80074209..8007424A`→元wait→最終poll `8011731C`。音楽と元戦闘の順序を保持する。
- 元mainは`80031F64` PadRead→remap→`80031FB4`押下/リピート生成→`80031FC8` FE030上書き。このmainframeだけの観測では同期read中の短押しを保証できない。
- 共通CDSync本体`8004C5A4`には外側`8004C610`と内側`8004C700`の反復があり、外側だけの追加採取も完全な説明にならない。
- 実際の既知音楽子は0F/05→34428 cleanup、0F/08 FEでresource分類、0F/0A→32AF8による非同期read開始/32BBC状態待ち、0F/0C→34C2C、0F/0D→34DD8。未完なら元VMへreturn0してframeへyieldする。34170同期音楽workerの34250/34268採取hookは今回の子には不要と判明し、候補から除いた。34DD8は800440E4(a0=0)で非blocking。SDK下位処理の全命令の最大実時間は未確認。
- 初期化はB0/15へ`type=20000001, button_dest=8007A40C`を渡す。BIOSのVBlank pad更新がこの保存先へ現在値を書く仕様を利用し、**保存先の受動読取り＋元純粋remapper `800DCD68`＋専用のnew&~previous**を候補とする。B0/16の重複呼出し、元mapped/repeat globalsへの書込み、IRQ callbackの新規登録はしない。
- 一次参照: https://psx-spx.consoledev.net/ps1/kernelbios/joypad-functions/ 、https://github.com/pcsx-redux/nugget/blob/main/openbios/sio0/pad.c 、同`driver.c`。OpenBIOSは比較用実装であって本人retail BIOSの実traceではない。packed値FFFFはreleaseと未接続を区別しないという元APIの制約も残る。

## 一戦だけの所有

- 攻撃側の正規画面成立後・曲準備開始直前にだけ開始。原○の前画面押下を引き継がず、窓内release→新しい○/□単独edgeを保持する。
- root、既存GEN、MAP epoch、元callerを含む全prefix、既知音楽子と正規復帰先を照合。取消、選択変更、未知script、reset/restore、新promptで前の決定を使わない。
- 同じheld値を待ちloopで何度読んでも一回だけ。mainframecounterだけの重複排除はしない（同期read中に止まるため）。
- 元最終pollまで計算/戦闘開始を進めない。pendingはそこで一度消費し、□だけ既存所有receiptへ接続、○は通常決定、取消は元cancel分岐へ。反撃の既存受付を無断で変えない。
- 方向/混在/取消と決定が競合する場合の優先順位は元最終handlerとの比較で閉じる。未認証の入力や経路は元処理に戻す。

## 配置と検証ゲート

v010先頭64KiBを保持。追加music code領域は`8023D000..80241000`の16KiB予約、現使用8864B/保存10240B。新codeが収まることを実生成で確認し、BIOS readの2048B単位padding・CRC・ISO logical sizeを一体で更新する。metadata現終端`80250C60`から離した専用状態を用い、5MiB raw cache arenaを侵食しない。

先に独立native state machineを負例込みで検証し、次に元main/CD/SPU待ちの実命令と接続する。原wait・CD IRQ・SPU完了を短絡しない。早期○/□/取消/held/混在/短押し/repeat/未知owner/root/restore・同戦一回消費、通常元ABI、v010全機能保持を検証する。BIOS pad入力更新自体はモデル境界として明記し、実端末での捕捉時系列と取りこぼし解消は試用前に成功扱いしない。

## 最初の独立実装チェックポイント

`early_confirmation_buffer.py`（636B/専用状態24B）と `early_confirmation_owner.py`（初稿4588B/144B、その後全mapping照合へ修正）を追加。後者は原remapperを実行し、root/GEN/MAP epoch/全prefix/設定mappingを照合、既知music childのdispatch列だけを許す。原CD/SPU/main/最終handlerへは**まだ未接続**。

`PYTHONPATH=tools python -m unittest test_early_confirmation_buffer test_early_confirmation_owner -q` は11methods/2.506秒PASS。125入力列＋1200操作のbuffer比較、移動有無2caller、音楽子中の短押し保持→正規最終poll一回消費、○/取消、同曲で子無し、到着時held、root/GEN/epoch/prefix/mapping変更と未知dispatch失効、原remapper・ABI・native入力globals不変を有限モデルで確認した。これらはBIOS入力更新や実待ちloopとの結合検証ではない。残工程は採取点/元最終handler/loader接続と統合回帰。

### 接続前の独立reviewでの訂正
原mappingは9語ではなく入力20項目＋0終端と出力20語。元DCC54の生成と本人保存state2件で一致を確認し、全41語をsnapshot/再照合する（owner状態272B）。音楽子7422A..233は0F/08の分岐表であり命令ではないためdispatch許可から除去した。これらの訂正前モデルを完成根拠に流用しない。

## 接続候補（未配布）

[機械証跡](EARLY_CONFIRMATION_CANDIDATE_CHECKS.json)。core SHA256 `dc37a9ffc75381fa0743a2b22abef5de46667e599e7520cb735e56ede45a3491`、81920B。v010旧実行コード74400Bとv007先頭64KiBは全byte保持。拡張codeは既存16KiB予約内16080B、sector保存16384B。system rootは原BOOTと本人state2件で`80072540`、`root+D0+1BF9 = 80074209`を照合し、同根拠の正規子だけに限定した。

- 新規採取hookは元main remap後`31FB4`、共通CDSync外側`4C610`と内側`4C700`。元callee/return/引数とレジスタを保つ前置処理で、IRQ/音源/元入力globalsへ書かない。適用時以外は元処理。
- 既存dispatch/root/restore入口の行先を所有監視wrapperへ接続し、最後は元bridgeへ戻す。
- `BE860`の元cleanup`322F4`を一度実行後、旧postdecodeが公開済みの正しいplayer Jだけを新final adapterへ差替え、FlushCache後に専用READYを公開。元decodecall/RA/CRC契約は変えない。
- 正規最終poll時にだけpendingを消費し、○は通常決定、□は元決定＋既存skip receipt、取消は元cancel結果。**後からの新しい取消で予約済決定を撤回する**のは新bufferの意図仕様であり、元の同時○×入力が○優先であることと混同しない。原SE命令は追加しない。
- hook総数19（既存15のうち3行先をwrapperへ、採取3とpostdecode後1を追加）。v010 loaderは今も従来契約で同じbytesを再生成する。新契約だけ明示profileを識別し、余計なhook/metadata/reader/init/chunk変更を拒否する。

### 確認済みと残る確認

37methods/29.252秒の限定回帰PASS。原mapping initializer→原main input→曲子SPU pollの6frame fixtureでは、未完return0の間の短押し□を保持、完了D001の後に元決定5000→既存receiptへ一回接続。元CDSync loopを使う別fixtureでも完了前の短押しを保持した。○/取消は元結果5000/5002、owner失効時はskipせず元待ちへ。これらのBIOS pad入力・VSync/TestEvent値は明示供給で、実IRQ周期や実音を測ったものではない。

厳格sector読込み＋実cold initの15起動条件では正常19hook公開、14失敗条件0hook。別にCRCをstubせず元命令で1回起動し、32768/32768/16384Bの読込み、init1回、flush2回、19hookを確認。BIOS I/O/FlushCacheはモデル境界。元data/音楽/skip結果と実操作感の全体受入を、この局所数だけで完了扱いしない。新媒体はまだ作成していない。
