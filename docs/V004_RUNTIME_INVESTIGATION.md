# v004：本人失敗後の原因調査

配布済みv004媒体は変更していない。原因の根拠が得られたため、現在は下記の未配布source修正を統合検証中。全3経路の通常戦闘遷移と、追加stateの取得待ちを別の観測として扱う。

## 配布物と実行中コード

CHD SHA-256 `e5fa7534ddc246481a698f452e7c041cefcb98cc36b5ab57052846dcb4b6b990` を再確認。再抽出済みISOのNEWBOOT/NEWCORE/SLPS全byte、現sourceから再生成したwrapper/core、11語のBOOT契約が凍結候補と一致する。追加state両方でも64KiB core hash `cb40e4645cb9b2739349fc930d93a54d0759eaac4621cddff7952553398c5fa1`、11 BOOT hook、MAP player hookが一致。ローカル成果物と追加stateについて、別版の取り違えを示す証拠はない。

## 取得待ちの証拠と未確定範囲

[追加state比較](V004_CAPTURED_FREEZE_20261027.json)では、state2が93で有効receipt・master・planを持ち、controller ACQUIRE / transaction BACKUP / GPU未発行 / lease未取得。記録上のFAULTや元戦闘へのclean fallbackではない。元VSync内のCPU snapshotだけでは、永久停止箇所を確定できない。

- 新state1の実core/BOOT/metadataを変えない限定CPU再生でもadmit=1。入力Square80と明示BIOS LCGだけを外部モデルとし、1,736,710命令で入場戻りまで。外側frame/GPUは対象外。
- state2の元master.integrityをRAMコピーで実行すると75,860命令、v0=1。normal guard・snapshot/actor sealはこの捕捉時点で一致。これもGPU進行証明ではない。
- GPU helperの80207860はqueue非空、80207880はDrawSync(1)非0でpendingへ戻る。queue/DMA/GPUbusyをそれぞれ明示した局所モデルは同じBACKUP/GPU0状態を作り、idleモデルだけ元StoreImage入口へ進む。
- 8004ABACは実際にI_MASK swapで、原BOOT/RAMの命令一致、既知出口のmask復元を確認。保存stateのI_MASK=1D、GPU busy=0で、IRQ API取り違えやmask持越しの証拠はない。

元mainloopはCLUT upload（31F20）とDrawOTag（31F5C）を投入してからVM（32078→B6E90）へ進む。現取得処理がその位置でidleを要求しbusyならframe全体をyieldするため、毎frameの新規投入が取得を妨げる可能性がある。元enqueue/queue callback/DrawSync/93を接続した有限serviceモデルで、進行性の反例を確認した。1命令=1抽象tick、DMA wordあたりcost1では元StoreImage入口へ進む。一方cost100では4frameのBACKUP/GPU0待機を反復し、8件のDMAと8回の元IRQ callbackが自然完了しても取得未開始。最後に元DrawSync(0)でdrainした同じpending履歴のまま、次のenqueueより前の診断呼出では元integrity/acquireからStoreImage入口へ進んだ。result160Bと全unit recordは不変、load hazard0。これは元fence後・新規enqueue前という候補窓の根拠であり、新hookの安全性・実装完了の証明ではない。モデルはGTE/raster/残りrender callbacksを省略し、IRQ入口だけABI境界で代用する。実GPU速度や本人状態の連続traceを取得したとは扱わない。待機解除・queue clear・forced commitは行わない。

## 結果分類による別の拒否

新state1には現在のparticipant13/1とは別の、前の7/5組に対応する結果recordが残る。record0 flags=00041C70、weapon ID486はunit7 slot7 ID486/属性0A09と一致。record1 flags=00241870、ID530はunit5 slot6 ID530/属性0509と一致する。両方のbit1000は現allowlist240C70外で、これらのrecordは結果分類で拒否される。

元MAP（SHA-256 `32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab`）の80141938..801419BCは、weapon IDをrecord+1Cへ、選択weapon-slot+26hの下位2bitをflags12..13へコピーする。このfieldは今回修正した効果selector bits4..6とは別。高位の武器種別名や特殊効果名を推測で付けない。

既知の元commit consumer8014200C..42020、80142328..42338、撃墜helper80142568..42578はfield==2だけ別枝を選び、0/1は同じ枝。ただし全副作用・表示同値性を証明したものではなく、0x3000の一括許可は根拠にならない。前snapshotのparticipants7/5・MAGIC0とも整合するが、本人の全3件がこの理由で拒否されたとは確定できない。

次段階は実wait点と進行性の証拠、weapon selector1を保全した元結果処理・表示の検証を分ける。新媒体を推測で配布しない。


## 根拠に基づくsource修正（未配布）

1. `skip_result_plan.py` / `skip_live_snapshot.py`：weapon-slot由来field12..13は0/1だけを許可し、2/3は拒否。効果なしfield4..6は引き続き7のみ。元recordを変更・正規化せず保全する。分類・snapshotの限定検証と元commit同枝の証拠は、全戦闘副作用の合格ではない。
2. `skip_frame_service.py`：80031B84の既知JAL一語だけを置換し、元DrawSync(0)を一回実行した成功直後・新規CLUT/OT投入前に、所有中のcontrollerを一回進める。通常時は元呼出後register/HI/LOを保持して戻る。queue clear、IRQ完了の捏造、元計算/commit呼出は行わない。wrapperの非成功・非対象呼出ではserviceしない。
3. VM93は入場・待機・terminal受渡しに限定。全prefix/IP/GEN/SEQとmaster integrityを毎回検証。controller RESULTは0/1/-1のみ、未消費terminalを次ownerへ渡さない。成功時もtransaction DONE / GPU RESTORED / lease・task退役 / sequence DONEを確認した元VMだけがreceiptを一度消費する。途中owner喪失は通常戦闘へ逃がさずFAULT待機。
4. task退役を見たframeでは次taskへ進まない。次frameの元DrawSyncを跨いだfence後に進め、まだ送信されていないOT bankと資源再利用の競合を避ける。同frameはpending、未来epochはFAULT。palette返却→元合成→次CLUT送信→drain→texture返却の既存分離frameを短縮しない。

原main enqueue込みの進行性と、表示→退役→復元→元commitの統合回帰を分けて検証する。元GPU/raster、実操作、全結果/音声/イベントは引き続き未確認であり、source修正だけで新媒体の成功を宣言しない。最新成果物は失敗報告のあるv004のまま、新候補の配布は統合検証・全受入レビュー後に判断する。


## 新しい位置の限定native検証

[元位置の反例](V004_NATIVE_ENQUEUE_SCHEDULING_AUDIT.json)と[新位置の回帰](PREFENCE_NATIVE_SCHEDULING_AUDIT.json)、[診断source archive](../analysis/research/battle/README.md)を保存した。候補core SHA-256 `74c41aeec0843ff1724c010cd865b6fa910d0f9d599890538320a42a72dc7e92`。

新候補のowned RAMを元cold initializerで初期化し、本人state由来のsealed receipt/READYだけを明示境界として与え、元VM93からmaster/admissionを再生成した。旧controller/master/leaseをコピーしていない。速い/遅い有限DMA serviceとも、入場frameのVMからacquireを呼ばず、次frameの元DrawSyncで前のnative queueを自然にdrainしてから元StoreImage入口へ到達。原result160Bと全unit recordは不変、load hazardなし。元IRQ callbackはモデルの許可時に実命令で実行し、queue編集やframe末の強制完了は行わない。

所有なしの同queue条件でも元31B84呼出と新wrapperを比較し、元DrawSync各一回、全32register/HI/LO/SP/RA一致、候補owned state/data全不変を速い/遅いservice両方で確認。wrapper分の136抽象命令tick差はあり、実時間性能値ではない。

この診断は最初のStoreImage入口で止まり、backup画素・転送完了・退役/復元・実GPUを証明しない。後半は別の元task/VM/commitと明示DMA/CLUTモデルによるlifecycle試験で照合し、実画面の受入とは分離する。
