# 拡張RAM用途第2段：BOM候補の保存記録

**現在は配布保留。本人の再指示により次の主作業は[SRW3完成音楽raw cacheのNEW適応](SRW3_MEMORY_REFERENCE_MATRIX.md)。以下は保存済みBOM候補の根拠であり、用途拡大の優先順位確定ではない。**

本人 `1793084565.209179`「メモリ拡張の用途拡大について進めてね」。現在の不変基準は本人確認済みv007、main `f5f43a769f0ef8ff73bf53e8d23e05b6176ee975`、core `b6037bcce6d0c3d563c894a380be61cc00654c443b834bbde72c86b36257bba5`。本段は調査・限定実装の着手で、媒体変更・効果確認はまだない。

## 候補比較（2026-10-27）

| 対象 | 原sourceの事実 | 判断 |
|---|---|---|
| directory索引 | `80032C08`はRAM `800780AC+24*fileID`参照。検索`8003293C`は初期化caller`800BD0C8` | 各readで再読する前提はなく除外 |
| scenario file0B | `800C621C`は同scenarioなら元read/decode省略 | 既存cacheと重複、後順位 |
| 戦闘scene/MAP再構成 | v007の受理skip/owned後段joinでは省く | 既に消えたreadの最適化はしない |
| BGM/音声resource | `349E0/34A38`が`823C8`の16B descriptor群を検索。`34748`は不在時だけFFFE/FFFDを返し`34170`がread。`342D4`のFFFE側はRAMから取得 | 元resident破棄/再読頻度が未閉鎖。file0CはBGM_SEQでありvoiceと断定しない |
| **MAP/BOM0_0.DAT** | **file0x25（十進37）、35,761B、18sector。`8014D770`の2B07→F084は無条件同期read、既存cache/decoderなし** | **固定raw素材を第一候補**。実頻度/時間は未測定 |

原BOOT SHA `72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50`、原MAP SHA `32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab`。元BOOT filename table `800577D4+4*0x25`と原ISO inventory、提供stateの24B directoryを照合。`2B0703`はoperand3+22h=25hであり十進25ではない。

`8014D78C`は2B07のcaller、F084のもう一つの直接caller`8014E968`は別profile。元no-rebuild死亡tailの`8011AC78`から要求へ進む限定証拠は既存`LETHAL_TAIL_CALLBACK_SLICE.json`にあるがbusy時転送前停止であり、全撃破の実read回数を示さない。

## 元ABIと必要条件

- `80032A18`はbusy `800785EC!=0`なら0、成功時は調整済destination pointerを返す。byte数ではない。`80032C08`のdirect-CD mode20hはdirectoryの長さとLBAからsector要求を作る。`80032DA0`はCdRead/CdReadSync成功後state5としてbusybit200hを落とす。非CD backendは別契約なので初段対象外。
- `8014F084`はread後、返却pointerから`80178000`へ**64KiBコピー**する。実転送は18sector=36,864B。hitでstaging全64KiBを補完すると原転送範囲外の古いbyteまで変えるため禁止。元copy/後続描画は維持する。
- まず固定issuer/file/destination、disc/directory identity、VMroot/世代、MAPepoch、元I/O idle/成功帰路を閉じる。失効/abort/restore/未知要求は元read、fill中entry非公開・成功確認後VALID-last。元SDK queue/IRQ/CD位置/streamへの影響は未閉鎖であり、単にRAMcopyできるだけでread省略を実装済みとはしない。
- 初回元readとwarmの全転送範囲・範囲外staging・元return/ABI・原caller64KiB結果を比較する。原計算/HP/死亡/報酬/Voltescut/cache第1段は変更しない。物理CD/実時間はモデル命令数と分離する。

## code/data配置の先行制約

v007は64KiB code枠`80200000..80210000`に432Bしか残らず、直後は既存metadata。上限だけ伸ばすと衝突する。既存25component/全stateを保持し、現予約終端`8023D000`以後へ必要量だけ追加code/dataを分離する案を検証する。元loaderは最大64KiB・2chunk・連続copy/CRC、媒体builderも32sector固定。別spanへのscatter load、file-offsetとdestinationごとのCRC、全preimage後の公開、失敗時未patch、initのcode非破壊を別契約で検証しなければならない。旧MAPcache予約の流用は禁止。

対象cacheの効果/安全条件が成立する前に汎用poolや大量code移動へ広げない。現段階では実装成功/納品/実速度改善の主張なし。

[追加spanの独立契約](../tools/resident_scatter_contract.py)と[4つの限定テスト](../tools/test_resident_scatter_contract.py)を追加した。旧64KiB＋追加code最大16KiBのfile連結/別RAM配置、32KiB以下のchunk、code非zero・metadata/payload非重複・file/extent/chunk/copy後CRCを検査する純manifest/copyモデル。production loader対応・CD read cache実装ではない。16KiBは検証上限で、実予約は必要量のみ。

## 限定実装 checkpoint（2026-10-27、媒体未生成）

上の純manifest段階から、`skip_cache_extension.py`で固定BOM raw cacheを接続した。v007の64KiBは全byte同一のまま、追加code `8023D000..8023F000`（使用6096B）、metadata `8023F000..8023F100`、payload `8023F100..80248100`へ分離。連結fileは73728B。loaderはscatter manifest指定時のみ3chunk・各extent CRCに対応し、未指定なら旧出力を保持する。cold initは旧初期化後に新metadata/payloadだけをzeroする。媒体builderは実file長でsector数を算出するが、今回媒体はまだ作成していない。

元MAP decoderの戻りアドレス認証を壊さないため、そのhookは変更しない。追加BOOT hookはBSS call `800BE860`（原JAL800322F4）で、元BSS実行後、既存READYと原MAP命令/delayの一致を確認してF090の限定readを置換する。原BSS return・全register/HI/LO保持、必要時のみFlushCache。root/restoreはraw VALIDを落として既存bridgeへ戻す。

raw helperは発行元RA8014F098・親8014D794・file25h・dst801B0000・directory6語・固定raw CRC32・VMroot/GEN/MAPepoch・SDK mediaepochを照合。fill中非公開、元成功後のみVALIDを公開。hitも18sectorだけcopyし、後続の元64KiBcopyと範囲外stagingを変えない。未知要求は元read。

SDK idle guardは既知の完了status/callback/modeとpending IRQ/DMAを確認し、CRCを割込禁止区間の外で行う。割込禁止区間は再確認＋36KiBcopyのみで、元read/poll/waitを入れない。CD status58hのDRQ残りは元仕様なので拒否/消費せず保持する。mediaepochは原shell-open IRQ producerに従って照合。原イベント発行は偽造しない。元CDイベントの間接consumerまでの全称証明や実hardware待ち時間は未確認。

### 現在の証拠と未完

- `test_skip_cache_extension` 2 tests：元MAP loader/decoder/BSSを実行し、cold/reload各1read/1decode/1BSS、same-IDは0read/0decode/1BSS。旧ABIと全GPR/HI/LO一致、load hazardなし。CD/BIOS境界はmodel。追加flushは初回patch時のみ。
- loader/scatter/media geometry・raw helper/idle guardには個別テストあり。実生成extensionとraw reader、root/restore全bridge、選択した既存回帰34 testsは完了。全repo test suiteや実gameplayの全面PASSではない。詳細は[BOM_EXTENSION_INTEGRATION_CHECKS](BOM_EXTENSION_INTEGRATION_CHECKS.json)。
- 冷状態ではCRCとcopyのCPU費用が増える。warmは原read/readsyncを省ける設計だが、命令数と実CD待ち時間の損益は別。実効果・頻度・速度は本人試験前で未測定。
- cache1・skip・Voltescutの旧codeは不変。ただし新loader/初期化/overlay接続を含む統合検証の代用にはしない。

[元read境界](BOM_NATIVE_READ_BOUNDARY_CHECKS.json)、[元命令identity](BOM_RAW_CACHE_SOURCE_IDENTITY.json)は限定実行と原本照合の証拠。原本データ自体は非公開作業領域のみ。
