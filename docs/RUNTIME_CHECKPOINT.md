> **現行状態：v013本人確認済み・完成。** 本人 `1793144360.018799`「確認した。これで完成とする」。[確認記録](V013_USER_VALIDATION_20261027.json)。以下の未実施/進行中/待ち表記は各時点の技術的検証経過として保持し、追加作業の待機状態を意味しない。実測していない性能や網羅試験を合格へ変更しない。

## 現在：v010本人確認済み

本人 `1793095588.266409`「よし。全部入ってる」と統合を確認。現在は[V010本人検証](V010_USER_VALIDATION_20261027.json)が正本。攻撃側□受付時期の質問は別に調査し、入力コードを変更していない。以下のv009/過去版記録は経過。

> **現状訂正（2026-10-27 09:40）**：本人 `1793094026.479499`「9にはそれらは入ってなかったよ」により、v009の戦闘skip・デモ短縮を含む全機能統合完了という扱いを撤回した。先の音楽試用への好評は保持するが、全機能受入へ拡張しない。確認済みv007を基礎に統合の起動契約を修正・再検証中。改名だけで納品しない。 以下のv009基準化記載は直前の判断経過であり、現在の全機能合格を意味しない。

## 現在の受入基準

v009は本人 `1793093605.606239` により今回の試用範囲で確認・統合指示済み。[本人検証](V009_USER_VALIDATION_20261027.json)と[固定build](CURRENT_INTEGRATED_BUILD.json)が現行。以下は過去のエミュレーター環境・版別調査の記録で、現行失敗や試用待ちを意味しない。

> **現在（2026-10-27）**：v007は[今回の本人試用で想定通り](V007_USER_VALIDATION_20261027.json)。現行基準はv007。以下は過去runtime/候補の履歴で、v002時点の未実装・停止を現在へ適用しない。本人確認とdot側のGPU実行制約・未計測範囲は別に保持する。

# 原版runtime・8 MiB診断（2026-10-26）

**8 MiB有効化の機構はエミュレーターのゲストCPUで確認済み。本人から診断CHDで第1話へ進めたとの報告を受けた（下記）。dot側の正常表示baseline・戦闘実行は未確認で、戦闘skip/cache完成版ではない。** 原版・Drive共有設定は変更していない。

## 使用環境

本人の明示承認を受け、[公式PCSX-Redux Linux配布](https://distrib.app/pub/org/pcsx-redux/project/dev-linux-x64) build 497（`c015d426`）をこの作業の`private/runtime/`へ取得・展開した。システム全体のインストール・追加依存パッケージ導入なし。

- ZIP: `PCSX-Redux-c015d426-linux-x86_64.zip`、91,395,540 byte、SHA-256 `0979f7bb97d01bdfe22558bad81178d006d2c42894799ca25c5501027b23994e`。公開MD5/SHA1/SHA3-256と一致、ZIP entry CRC正常。配布metadataのCRC32欄はzlib値と異なり、同欄の方式は未確認。
- AppImage: 92,051,960 byte、SHA-256 `0b3dfd53b9ebbeeea9b96c119abacabaea3655a2162ecc03277ae18e521ec4e7`。
- bundled OpenBIOS: SHA-256 `bc36eb489efc42a08559e50daf5d9307056fc6f31253f37b1b912ff28fb731c9`。
- 既存の非公開SRW3 project入力からread-onlyで取得した`scph7000.bin`（524,288 byte）: SHA-256 `e900504d1755f021f861b82c8258c5e6658c7b592f800cccd91f5d32ea380d28`。公開配布サイトからBIOSを取得していない。GitへBIOS本体を保存しない。

実行ごとに新規directory・設定・memory cardsを使う。CLI/software GPUを使用し、更新確認、GDB、web server、PCdrvを無効化。GDBは公式実装で全interfaceへのbindとなるため使わず、ローカルLuaで観測する。最小controlのsocket FD監視でsocketは観測されなかったが、監視は全ネットワーク動作の証明ではない。

## 原版の読込み・未解決の表示

本編CUEの両trackが認識され、原版entry`0x80031A18`へ到達した。entryで読んだ`0x80030000..0x80116800`の944,128 byteは、検証済みBOOTのpayloadと**全byte一致、mismatch 0**。両SHA-256は`5fc3facc829dfe98f69f847482d79619101b555d1ea58c388039199c088c0a3a`。この試験では実行ファイルの部分読込み破損はなかった。

| 試験 | 観測 |
| --- | --- |
| OpenBIOS、interpreter、2/8 MiB、debuggerあり | main読込み後のResetGraph付近でDMA bus error、黒画面。初期のframe counter停止は後述の観測不備で判定不可 |
| ユーザーBIOS、8 MiB、標準shell | main entry前にhostのunknown exceptionで終了。原因未確定 |
| ユーザーBIOS、8 MiB、fastboot | main entry/SetMemまで到達するが同様のDMA error・黒画面 |
| ユーザーBIOS、2 MiB、fastboot、debuggerなし、途中capture/breakpointなし | interpreter/dynarecとも同様のDMA error・30秒時点で黒画面。後の120秒確認も黒画面 |

したがって、BIOSの差替え・CPU backend切替だけでは解決していない。初期のLua event listenerがGCで解除され得たため、そのframe counter停止をVsync停止やdebugger起因のfreezeの証拠として使わない。以後はlistener/breakpointを明示的に保持する。表示未成功の原因をゲーム改修や8 MiBだけに帰属させず、CLI/renderer/runtime条件を調査する。これら数条件から「ゲームを検証できない」と結論しない。

初期のaddress-only breakpointはOpenBIOS shellとのアドレス重複を拾ったため、以後は原BOOTのentry・SetMem siteの実byte一致を確認してから診断する。上の全payload照合は実本編entryで実施した。

## エミュレーターのゲストCPUでのRAM alias・有効化試験

原版`SetMem(2)`の復帰直後で一時停止し、元状態を保存。ローカル`PCSX.callGuest`のfull isolation内で短いMIPSコードを実行し、低位`0x80080000`/高位`0x80280000`へ異なる値を書いてCPUで読み戻した。デバッガの8 MiB配列が存在するだけでは判定しない。

1. emulatorの`-8mb`だけでは両読み戻しが`0x2468ACE0`となり、**同じRAMへのalias**だった。
2. 別の可逆診断で、元のBIOS stub`0x800574BC`へ`a0=8`を渡す。RAM controlは`0x00000888`→`0x00000B88`、BIOS戻り値1。
3. 同じCPU probeの読み戻しが`0x13579BDF`/`0x2468ACE0`となり、**独立したRAM**を確認した。
4. 元状態を復元すると同probeは再びaliasする。全8 MiB RAM、CPU registers、CPU cycle値が診断前と一致した。

serialized savestateファイル全byteの一致は主張しない。比較・復元確認の対象は上記RAM/CPU項目。診断の書込みは復元し、ディスクpatchは行っていない。

続いて、disc内の引数1 byteだけを変更した[v001診断候補](DIAGNOSTIC_V001.md)を作成。原版と候補を同条件で起動し、probe自身が`SetMem`を呼ばない比較でも、原版alias／候補独立を確認した。上記の一時的な関数呼出し実験とは別の検証である。

これはこのruntimeでの有効化機構の確認であり、cache用領域の専有、他emulatorの互換性、ゲーム動作、cache実装・高速化の証明ではない。原版の起動heap/stack算術は2 MiBを基準としており、単純に全allocatorを8 MiBへ伸ばす案は採らない。

## 次の判定

同一条件の原版を120秒まで観測したところ、60/90/120秒の320×232画面は全byte黒で同じhash、待機関連globalも不変だった。これは当該条件・観測期間の結果であり、永久hangとは断定しない。原版表示が正常に進むbaselineを先に確立する。成立したら、同一計算済み戦闘recordから局所returnを使うA/B比較へ進む。cacheは独立RAMと所有範囲を確認し、初回fill・cross-overlay hit・同overlay・音声・skip併用を別々に検証する。既存失敗ログ、snapshot、原版はprivate領域に保持する。

公式は同buildの[headless GPU-DMAテスト](https://github.com/pcsx-redux/pcsx-redux/blob/c015d426/tests/pcsxrunner/gpu-dma-dreq.cc)を持つため、CLI全般が未対応とは扱わない。最初のDMA linked-list要求を観測した。[共通DMA側の終端検査](https://github.com/pcsx-redux/pcsx-redux/blob/c015d426/src/core/psxhw.h#L79-L124)とGPU側のbit23終端の扱いに差があり、[公式PR396](https://github.com/pcsx-redux/pcsx-redux/pull/396)も広い終端条件を認めている。実観測では正常な要求のheaderは`06FFFFFF`、後の要求は`MADR=000FE738`からheader`00000000`→address 0のheader`00000003`→self-loopとなり、直後にDMA errorが出た。したがって非`FFFFFF`の合法終端による誤警告、という仮説はこの要求には当てはまらない。emulatorの検査を緩める根拠はない。なぜ原版がこのchainを渡すか、黒画面との因果は未確定で、呼出し元・初期化経路を調査する。証拠なしにemulator/原版を修正しない。

## SPU完了通知の欠落

後続のrooted observerによる一回の実待機traceで、黒画面時のpollはCD待ちではなくSPU転送完了待ちと特定した。[機械可読結果](SPU_NOTIFICATION_RESULTS.json)。

- DMA4 callback登録、`OpenEvent(F0000009,20)`、`EnableEvent`は成功。
- 1,152 byteのSPU DMA4転送を観測。開始後にbusyが消え、DICRのchannel 4完了flag（bit28）が立った。
- しかしDMA IRQ（I_STAT bit3）が立たず、callback `0x8003DA40`と`DeliverEvent`は0回。15秒・約4.76億guest cycleで`TestEvent`は2,579,333回とも0。
- 先行GPU error後のDICR bit31が既に1だった。使用buildの`dmaInterrupt<4>`は旧bit31が0の時だけIRQ mask `0x08`を通知し、実測の`84948000`→`94948000`と通知欠落に一致する。原版error ISRはerrorを出力するがDICR bit15をclearしない。

この条件での欠落箇所は「DMA4完了flag→DMA IRQ dispatch」まで絞れた。イベントを強制完了させたりゲームの待機を飛ばしたりして正常baselineとは扱わない。実hardwareに整合する対処・別runtimeでの比較はまだ未実施で、emulatorへのpatchも行っていない。


## 限定した因果試験（08:27 UTC確認）

[機械可読結果](DMA_CAUSAL_RESULTS.json)。最初のDMA error dispatch、`PC=8004B2B8 / DICR=00908000`（完了flagなし）で全状態を保存し、ゲストCPUの通常MMIO書込みで**force-error bit15のみ**を一度clearした。ROM・エミュレーターbinary・ゲームの待機処理は変更せず、完了イベントも注入していない。

- `00908000`→`00900000`を実測。短いprobeのRAM・CPU状態は直ちに戻し、DICR変更だけ残した診断枝で25秒観測。
- native DMA4 callback、`DeliverEvent`、`TestEvent=1`が各2回成立し、元のSPU待機を脱出した。先行error状態と通知停止との因果を、このruntimeの限定条件で裏付ける。
- 画面は640×240で非黒になったが、緑系ノイズ状の画像であり、正常タイトルやプレイ可能性の確認ではない。
- 終了時に元のfull savestateを再読込みし、全8 MiB RAM・CPU registers・cycles・hardware 4 KiBが保存時と一致。DICRも`00908000`へ復元、process exit 0。保存stateのserialized全byte一致は主張しない。

最初の試行ではcallback内のsafe-loadが遅延し、直後比較は復元前を読んだ。次の試行ではpause中のnextTickが進まずtimeout。両ログは保持し、最終試行はpause後の独立timerでloadと比較を分けて復元確認した。これは**状態を変えた因果診断であり、無改変原版の正常baselineではない**。通常MMIOでclearできないという一時的なソース読解仮説は、実測により棄却した。

この区切りでRedux固有の修理追跡は止め、正常baselineは別runtimeでの原版比較を優先する。公式DuckStationとDebian Xvfbのworkspace内取得・実行は本人の追加承認を受けた（下記）。


## 別runtime準備と実行環境の障害（08:34 UTC）

[取得・障害記録](DUCKSTATION_SETUP.json)。本人の`いいよ`（Slack `1793003532.274749`）を受け、公式DuckStation x64 AppImage 94,519,584 byteとDebian公式Xvfb 3,198,660 byteをprivate作業領域へ取得。両SHA-256は配布元と一致し、workspace内へ展開した。Xvfbの必要shared librariesは既存で全解決。システムinstall、原版・BIOS変更なし。

ただし`Xvfb :97 -screen 0 1024x768x24 -nolisten tcp -noreset`はlocal/unix socket作成不能で終了した。最小の`socket(AF_UNIX, SOCK_STREAM)`作成でも`EPERM`となるため、仮想画面の起動は現在のsandbox制約でblocked。エスカレーション実行もsandbox構築時のread-only pathエラーで開始前に失敗した。禁止pathへの許可や外部TCPによる回避は求めていない。

**DuckStationでの原版起動・表示比較は未実施。** `-help`も表示なしではQt初期化でabortしたが、ゲーム互換性の失敗とは扱わない。公式`-nogui`は主windowを隠す指定で、Linux Qt native windowはxcb/waylandが必要。`offscreen`が正常表示の代用になるとは仮定しない。次に必要なのは、承認済みのlocal Unix socketと仮想画面を使用できる実行環境である。ユーザーの追加ゲーム操作や再ログインが不足しているわけではない。


## 本人によるMEM8診断版の第1話到達確認

[本人報告の確認範囲](USER_MEM8_VALIDATION.json)。本人から「動作確認したよ1話へ進めた。1話の冒頭はしばらく自動操縦のデモ画面が続くよ」と報告があった。提供した`SRW_NEW_MEM8_DIAGNOSTIC_v001.chd`を次の試作のbaseとする。第1話冒頭の自動進行が続くことだけをhang扱いしない。

これは本人からの実行結果で、dotが画面録画や全進行を直接観測した結果ではない。音声・操作・全戦闘条件・skip・cacheの合格まで拡張しない。本人が次の操作を**単押し**で進めるよう選択したため、held試作は比較用に留め、最終候補にはper-battle requestと消費・無効化を組み込む。

## 単押し試用版の実装段階（2026-10-26）

本人指定 `1793005694.863979` に従い、押し続け方式ではなく最終確認での□単押しを採用。`tools/skip_single_press.py` は生入力の押下端を記録し、既知の確認・計算・演出呼出しの順序だけで1回消費する。キャンセル、別経路、VM初期化・復元では破棄し、未知条件は元処理へ戻す。`skip_core.py` の押し続け実験は比較用であり、この試用版へは組み込まない。

`tools/resident_loader.py` は元ファイルと常駐コードをCRC確認し、拡張RAM検査、初期化成功、全フックの元命令照合後に公開する。`tools/build_single_press_trial.py` が元BOOT/MAPの完全SHAを要求し、専用 `NEWBOOT.EXE` と `NEWCORE.BIN` を生成する。元BOOTは本人確認済みMEM8版と同一で、常時skipの診断パッチは使わない。`tools/new_media.py` は元トラック完全SHA・空き領域所有・XA整合・音声不変を検査して媒体を構成する。

89件のオフライン試験が成功。実際の元命令を使ったモデルで、単押し→確認→離す→既知経路→一度だけskip、通常入力、キャンセル、世代変更、別経路、押下端の周回条件を確認した。BIOS/CDはモデル化しており、統合起動、実ゲーム戦闘結果、RNG、音声、全操作の同等性は未確認。読み込みキャッシュはまだこの試用版に入らない。媒体生成・本人試用は別段階として結果を追記する。

## 単押し試用CHDの配布検証

[生成媒体の差分・ハッシュ](SINGLE_PRESS_MEDIA.json)、[Colab再結合とDrive確認](SINGLE_PRESS_DELIVERY.json)。`SRW_NEW_SINGLE_PRESS_v001.chd` は297,766,438 B、SHA-256 `920863a9bc92cc8d06cad8da6e18a32eb480aa3286430eb94448c1f235047583`。原版54 sector以外と音声の不変、逆差分の原版SHA、全raw出力読戻し、CHD raw/overall SHA1 verifyが成功した。容量節約のためCHD全展開の重複コピーは作らず、未実施として区別する。

`split_trial_zip.py` は結合ZIPの中間コピーを作らず4partへ直接書き、仮想連結でZIP CRCと原CHDハッシュを照合する。全95オフライン試験成功。全4part・manifestを非公開Driveへ保存後、Colabで全part/ZIP/CHDを再照合し、同じSHA-256/MD5の単一CHDを生成した。既存ランタイムは通常再接続で復帰し、Drive再認証は不要だった。

場所：`マイドライブ / Projects / romhack-srw-new / agent-work / JOINED_CHD_20261026T093632Z_18cab8a5 / SRW_NEW_SINGLE_PRESS_v001.chd`。
[試用CHD](https://drive.google.com/file/d/13dVdt9ZSPlCX2fYuSctUvY5I3135ZXg_/view?usp=drivesdk)。8MB有効でコールドブートし、旧savestateは使わない。既知のプレイヤー攻撃の最終確認で□単押し後に離せる設計。新BOOT名によるゲーム識別の変化があり得るため既存メモリーカードを保持する。**このv001は後の本人試用で入力・skip不具合が判明した旧版。最新のv002修正・試用状況は下記を参照。cache未搭載。**

## 配布後の単押し経路検証と未配布cache試作

[実bytecode経路の追加検証](SINGLE_PRESS_VM_PATH_CHECKS.json)：元MAPと元VMを使い、確認選択→閉じる→30＋90frame待機→stock return→jump→戦闘準備39入口まで、IPやcounterを手動で進めず検証した。119回のVM-frame復帰後も単押し要求を保持。UI/audioの5箇所のみ明記して代用した。39/50/3C/70の戦闘処理は代用して通過したことにせず、未検証境界として残す。配布済みCORE/CHDのSHAは不変。

[読込み関数の調査](CACHE_NATIVE_READ_FRONTIER.json)で、同期読込みの戻り値がbyte数ではなくdestination pointerと確認。読込み省略の根拠にはしない。次の[MAP展開cacheのnativeモデル](MAP_DECODE_CACHE_NATIVE_CHECKS.json)は**毎回の通常CD読込みを残したまま**、既知MAPの入力CRC・保存したpristine展開像のCRC・文脈/領域条件が一致した場合だけ展開を省略する。CRCは通常破損の検出で、暗号学的認証ではない。

元MAPローダーとBSS処理を含めた命令数は通常3,078,407、初回保存5,585,175、再利用2,541,703。暖機後約17.4%少ないが初回は重く、5回の再利用で初回増分を回収するモデル結果。CD読込みは全て1回であり、ディスク読込み削減や実際の待ち時間短縮とは表現しない。全registerと許可領域外メモリ、same-ID時のlive overlay/BSS、通常miss/hitを比較済み。破損分岐試験のCRC結果代用など検証上の限界はJSONに明記した。

[小さい統合bundle](MAP_DECODE_CACHE_BUNDLE.json)は単押し＋cache＋両初期化を64KiB常駐へ配置し、13 patch word、metadata・payload所有範囲を検査した。元12 wordの単押しhookとdelay命令は維持。合成initは実MIPSモデルで両状態初期化・ABI保持・失敗時拒否を確認した。**ローカル未配布bundleのみ。新CHDは作っていない。配布済み単押し版は差し替えない。** 統合後のI-cache、CD/audio、実ゲーム結果・実時間は未検証。

## 本人試用で判明したv001不具合と修正範囲

本人から移動後攻撃の□開始不可、反撃での□開始可・skip不可の報告を受けた。[報告と実コードの再現](SINGLE_PRESS_V001_FAILURES.json)。自機側は別のopcode21入力で、v001のhookが対応していなかった。反撃側は元の3F前処理がシナリオ子scriptを呼ぶと受付記録を消していた。また対象外の93命令でも受付を先に消していた。元のraw/mapped入力とSquare maskの検査では、この二段入力自体が押下端を消す欠陥は再現しなかった。

修正は単押し機能のみ。計算・シナリオ前処理を省略せず、既知の確認画面とその親stack・世代・処理段階に結びつける。既知の新しい最終確認は旧受付を必ず破棄し、その場の新しい□押下だけを採用する。○や取消で旧受付を次の選択へ継承しない。MAP展開cacheは混ぜない。

[承認済み容量整理](WORKSPACE_CLEANUP_20261026.json)：本人の明示許可後、前に提示したMEM8診断用の生成BINと再展開BIN4本のみをhash再照合して削除し、1,364,489,280 byteを確保した。原版、診断CHD、配布済みCHD、source、検証記録、Drive上の既存成果は保持。許可された他案件ファイルにも不要な追加削除はしていない。

## v002単押し修正の実装・回帰試験

[修正版の元命令検証](SINGLE_PRESS_V002_NATIVE_CHECKS.json)、[生成契約](SINGLE_PRESS_V002_BUILD.json)。v001を改変せず、`skip_single_press_v2.py`と`build_single_press_repair.py`を追加した。自機側はBOOT内opcode21のdispatch pointerを、既知の2 callerと確認IPだけを受け付けるresidentへ差し替える。□受付時の戻り値・registerを元の○確定経路と比較し、通常○・取消・優先入力・押しっぱなし・期限切れのfallbackを確認した。MAP本体は変更しない。

受付は親stackのprefix・世代・counter/player種別と、確認→計算→同一3F入場の段階に結び付ける。元の70前処理とその子scriptはそのまま実行し、親の既知戻り先が残る間だけ保持。対象外93では消さず、同じ3Fの指定93だけで一度消費する。depth1の空prefixも対応し、未知・壊れたstackは元処理へ戻す。既知の新しい最終確認では旧受付を破棄し、○・取消・新しい押下なしを次戦へ持ち越さない。未知の会話入力は受付先にしない。

[自機入力の比較](PLAYER_SQUARE_REPAIR_CHECKS.json)、[反撃result0と3C終了経路](COUNTER_RESULT0_AND_3C_EXIT.json)も検査。全143テスト成功、独立レビュー成功。UI/audio代用、任意の有効な合成子script、計算本体未実行部分などの境界は各JSONに明記しており、全戦闘結果の同値性や実ゲームでの成功を保証しない。cacheは未搭載。既存v001/原版を保存して新規v002媒体を生成する。

## v002修正版CHDの配布検証

[媒体の差分・ハッシュ](SINGLE_PRESS_V002_MEDIA.json)、[Drive/Colab配布記録](SINGLE_PRESS_V002_DELIVERY.json)。`SRW_NEW_SINGLE_PRESS_v002.chd` は297,767,107 B、SHA-256 `60beb8d11f5edc50431c207b0946c71692acf374b08b446e68657b71d338e862`。54 sectorの変更、音声不変、raw全読戻し・逆差分の原版SHA、CHD raw/overall SHA1 verify、4part仮想ZIP CRC/CHD hash、Colab再結合後のSHA-256/MD5が一致。容量節約のためCHD全展開の重複コピー検証は未実施。

[修正版CHD](https://drive.google.com/file/d/1hh0MiKOfylMX4O-54oOl8Dt_bqWxUXCB/view?usp=drivesdk)。場所：`マイドライブ / Projects / romhack-srw-new / agent-work / JOINED_CHD_20261026T110258Z_ab1f3ab2 / SRW_NEW_SINGLE_PRESS_v002.chd`。既存Colab接続で結合し、Drive再認証は不要だった。全4part・manifest・結合CHDのmetadataを再取得し、サイズ・親folder・非共有を確認した。

**v002は今回、本人から仕様逸脱と不足を指摘された制御試作。HPバー/命中結果表示は未実装であり完成版ではない。以下は配布時の試用条件の記録**。8MB有効のコールドブートで、旧savestateを使わず、移動後攻撃・非移動攻撃・反撃の□単押し、○通常開始、取消→再選択を区別して確認する。通常進行・全戦闘結果・報酬・音声の同値性は保証しない。元媒体・MEM8診断CHD・不具合再現用v001を保存したまま、修正版を別名配布した。cache非搭載。
