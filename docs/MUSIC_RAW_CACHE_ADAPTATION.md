# SRW3完成音楽raw cacheのNEW適応

[前例照合と優先判断](SRW3_MEMORY_REFERENCE_MATRIX.md)を正本に、元音楽residentから破棄されたあとも同じraw要求を保持する方式を進める。BOM候補の配布は保留、v007媒体不変。BGM曲差替は別変更だが、変更後のfile/table identityをcache生成に渡す。

## 対応させる原処理

- SRW3 `music-chunk-cache-native/chunk_bridge.py`：限定2site→低RAM同一要求copy→原SDK/SPUconsumer、共有poolのprivate reserve/publish/refcount/LRUを採用する。旧SDK pointer差替方式は使わない。
- NEW：SEQ `80034204`、VAB `80034240`→同期`80032A8C`。元`80032C08`のsector開始・prefix・paddingと調整済returnを保持する。SRW3の非同期job8/成功seamをコピーしない。
- 元`34428/345F0`pop後はSEQ/VAB resident descriptorが消える。raw保持は元SEQ/VAB/SPU解放を止めず、次のmiss時のCD転送部分だけを省く候補。
- 原consumer `34B80`（SEQ copy）、`34C2C`（VAB header）、`43780/43F28`（SPU transfer）、`34DD8`（wait）は全て継続する。音源のRAM/SPU寿命をrawpoolの寿命と混同しない。

## NEW partialreadの実証

[全94要求の原命令監査](NEW_MUSIC_PARTIAL_READER_AUDIT.json)。原47pair→`34A90/34B08`でrequest取得、原`32C08`とSDK LBA変換を実行し、92要求が非整列だった。raw spanは`ceil((offset%2048+logicalLen)/2048)*2048`、原returnは`dst+offset%2048`。最大raw span264,192B。logical範囲と元CDsector paddingを区別する。

原setupはfile範囲外を拒否しないため、cacheは認証したtuple/catalogとfile logical長・rounded物理範囲を追加照合する。len0は元APIでは残file全量なので初段cache対象外。unknown/backend違いは元APIへ。CD転送/音声/速度をこのsetup監査のPASSと混同しない。

## 独立component（まだreader未接続）

`tools/music_raw_pool.py`はSRW3 main6f8c633fの選択済shared_pool.pyのアルゴリズム/APIを保持し、NEW assemblerと候補配置に適応した。64variable extent、5MiB、private reservation、VALID公開、refcount、未参照publishedだけLRU、stale handle/counter wrap拒否。元の13条件群をNEW emitted-MIPSで再試験済み。poolはSDK pointerを返すのではなく、追加helper内のrawcopy元/先にだけ使う。

候補はcode8023D000以後、metadata80250000、payload80300000..80800000。v007既存予約との非重複を前提とするが、loaderのBOM用64KiB data上限契約を黙って緩めない。音楽用の明示配置/metadata-only init/非公開payloadを別契約で検証してから接続する。BOM slotを同じ媒体へ無断混在させない。

`tools/music_raw_request.py`はbuild認証catalogとdirectoryから得るpartialreadの純粋契約。keyはfile namespace、元offset、logicalLen、media epoch、data revision。immutable rawはMAP/VMroot変更だけでは消さない。data revisionはBGM変更後のtable/file内容に結び付け、旧内容へhitさせない。新曲は原SEQ/VABを使い、試聴MP3をcacheやゲームへ入れない。

## reader接続前に閉じる境界

1. 入力issuer・全tuple・directory identity・lowRAM dst＋raw span・調整済returnをnative helperで照合。
2. main-workerのみがpoolを操作し、refcount pin中はevict不可。同期read中に予約を保持せず、元成功後にreserve/copy/publishする。
3. 最大264KiBcopy全体へBOM用割込禁止区間を広げない。SRW3のmain-worker所有を基に、短いidle/媒体確認をcopy前後で行い、変化時は原readへ戻す設計を検証する。IRQ/DMA callbackが原stagingへ新規転送を開始できない条件をsourceで確認する。これを閉じずにguardを緩めない。
4. 原結果・音源転送・loop・stop・queueを保持。原CDイベントを偽造しない。cold/warm A→B→A、原resident pop、MAP/画面跨ぎ、media変化、容量圧力/abort、unknown requestを比較。
5. 追加loader/初期化・旧skip/cache1/Voltesとの共存と、BGM差替後identityを別々に検証。実秒はCPUモデルから算出しない。

## 接続前bridge checkpoint（2026-10-27）

`music_raw_request_native.py` は94個の認証済み要求を原partial-reader式へ正規化する実MIPS。92要求の非整列offsetをsector spanと返却pointer補正に分け、6word directory／媒体世代／build revisionを再照合する（5 tests）。

`music_raw_reader.py` は完成SRW3の5MiB pool reserve→成功後publish→pin/copy/releaseをNEW同期readerに結合。warm時もSDKには元lowRAMの補正pointerだけを返す。coldの元readは一回、失敗・未知要求・容量不足は元結果／元readへ戻る。MAP/rootだけではimmutable rawを捨てず、媒体とbuild identityで隔離。4テストは実生成pool/plan/readerでcold→別曲→warm、媒体変化・途中idle失敗・native失敗・大きいVABspan・tail保存を確認したが、native CDとidle境界はstubである。

`music_cd_spu_idle.py` は短いIRQ禁止区間でnative CD profileとSPU完了状態を読むだけのprobe。必ずI_MASKを戻してからcopyし、大きいbank全体をIRQ禁止でcopyしない。元SPU `8003DB98..DBCC` はcustom callback `80059E2C` が0なら元event通知のみ。guardはcustom callback0、完了flag59E28=1、DMA mode59E84=0、CD/DMA3/SPU-DMA4非activeとpending IRQを確認する。`440E4` のTestEventは状態を消費するため使用しない。queue書換・FIFO drain・完了注入なし。probe2 testsと実probe＋元I_MASK swap＋readerの1 testが通過（CD transferはstub、MMIO明示model）。実割込み時系列・実SPU転送成功の証拠ではない。

追加領域は `music_scatter_contract.py` の別schema。旧v00764KiB完全一致、追加code最大16KiB、metadata必要量だけzero、80300000..80800000の5MiB payloadは初期zeroせず全pool entry未公開から始める。旧13hooksを維持してBOOT34204/34240のみ追加する契約を6 testsで確認。既存BOM v1契約は緩和していない。

**このcheckpointは未linked部品。loader・cold init・実元consumer・全体回帰・媒体は未完成。** 2曲差替後は新94tuple／directory／revisionで生成し直す。BOM候補配布は引き続き保留。

## 最終profile接続

上の「未linked部品」checkpointから、`music_cache_extension.py` で旧v007 coreを不変のまま結合した。`resident_loader.py` は旧BOM schemaを変えずmusic schemaを明示分岐、追加2hookと旧13hookをsource再生成で照合する。2曲差替版のtargetは `bgm_target_contract.py` の限定2表契約、raw keyは `music_media_profile.py` の新ファイルhash/全tuple/新directoryに由来するrevisionへ更新。[現受入表](MUSIC_RAW_CACHE_ACCEPTANCE.md)を現在地とする。
