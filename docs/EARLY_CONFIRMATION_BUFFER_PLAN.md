# 戦闘曲準備中の決定入力保持 — 実装前契約

基準: 本人確認済み v010 / main `f24900725ff5f364a8299ce572aa461e9d2f928a`。本人 `1793096510.292299`「そのほうが良さそうだね」は、曲切替中に○/□を記憶し、完了後に元最終確認で一度消費する案への承認。**曲処理を決定後へ移す案は採用しない。決定SE追加もしない。** 本書の段階では未接続・未配布。

## 前例との差

SRW3 完成 main `6f8c633f` の `analysis/ps1-ui/battle-skip/chd-native-resumption/resident/input_pair_native.py` は、本物の攻撃/反撃prompt・全stack prefix・mapped release→新Square単独で所有を確定し、再promptで前回pendingを破棄する。これを所有と一回消費の基準とする。ただしその完成実装は NEW の同期音楽読込み中の入力bufferではない。SRW3のアドレスやframe条件を移植しない。

## 元処理と採取境界

- player確認画面作成→`80117316 0F/1B/F9`→必要な曲準備子`80074209..8007424A`→元wait→最終poll `8011731C`。音楽と元戦闘の順序を保持する。
- 元mainは`80031F64` PadRead→remap→`80031FB4`押下/リピート生成→`80031FC8` FE030上書き。このmainframeだけの観測では同期read中の短押しを保証できない。
- music `80034204/34240`→`80032A8C`→`80032DA0`＋`8004BA04`待機。CDSync本体`8004C5A4`には外側`8004C610`と内側`8004C700`の反復があり、外側だけの追加採取も完全な説明にならない。
- VAB処理の`8003424C`再試行、`80034268`転送待ちもmainへ戻らない。後者`80034DD8`は`800440E4(a0=0)`の非blocking TestEvent側であり、その外側loopを保持する。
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

`early_confirmation_buffer.py`（636B/専用状態24B）と `early_confirmation_owner.py`（4588B/専用状態144B）を追加。後者は原remapperを実行し、root/GEN/MAP epoch/全prefix/設定mappingを照合、既知music childのdispatch列だけを許す。原CD/SPU/main/最終handlerへは**まだ未接続**。

`PYTHONPATH=tools python -m unittest test_early_confirmation_buffer test_early_confirmation_owner -q` は11methods/2.506秒PASS。125入力列＋1200操作のbuffer比較、移動有無2caller、音楽子中の短押し保持→正規最終poll一回消費、○/取消、同曲で子無し、到着時held、root/GEN/epoch/prefix/mapping変更と未知dispatch失効、原remapper・ABI・native入力globals不変を有限モデルで確認した。これらはBIOS入力更新や実待ちloopとの結合検証ではない。残工程は採取点/元最終handler/loader接続と統合回帰。
