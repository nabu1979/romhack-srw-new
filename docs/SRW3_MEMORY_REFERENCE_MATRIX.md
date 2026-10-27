# SRW3完成版を基準にしたNEW拡張RAM対応表

2026-10-27。本人 `1793087556.184229`「何度も言ってるんだけど、メモリ拡張についてもまずは先行しているsrw3を参照してね」。前例の確認から対象選定へつなぐ整理が不十分だったため、本表を追加した。ユーザーの要件不足ではない。NEW v008の追加生成・配布は保留し、既生成raw/bundleと空配布folderを保持する。CHD/ZIP/uploadは未実施。

SRW3正本：`nabu1979/romhack-srw3-rebuild` main `6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45`。component READMEの古い「未統合」ではなくrootREADMEと選択済みbuild経路を優先する。完成本人報告は実装選択の根拠で、全場面のI/O件数・秒数を測った証拠ではない。

| SRW3の方式・選択状態 | NEWの具体的対応 | 採用判断／未確認 |
|---|---|---|
| **音楽raw chunk cache：完成版採用**。`expanded-ram-cache/music-chunk-cache-native/chunk_bridge.py`の2発行site、非decode要求、成功job/世代/全tuple、元lowRAMコピー、元SPU/queue継続 | NEW `34170`→SEQ `34204`、VAB `34240`→同期partialreader `32A8C`。元`34748`のresident検索にmissした場合に要求する。`34428/345F0`でresidentをpop・VAB closeするので、原residentから落ちた素材を拡張RAMに残す価値があり得る | **直接の比較・移植候補**。既存residentがあるだけで不要/後順位とする理由は不十分だった。発行頻度・再利用量は未測定。音楽曲差替とは別変更 |
| **共有5MiB pool/64 extent：採用音楽cacheの基盤**。private reserve→copy→publish、参照中evict禁止、LRU/世代、容量不足原経路 | NEW現行は固定HP素材43,136B pristineとBOM36,864B slot。次段候補は同じ5MiB/64extent poolをportし、NEW音楽のvariable SEQ/VAB chunkを複数保持する。実機未受入 | 94要求/最大span/同期成功返却を確定し候補化済み。旧SPU/allocatorを拡張せず、元resident解放後の再要求を対象とする |
| **MAP開始index-repeat：完成版採用**。file17・3組24B immutable索引、START世代/fullprefix/root/issuer/原pointer/6語、同期成功receiptから公開 | NEW directoryは元`32C08`がRAM `800780AC+24*fileID`参照。scenario file0Bにも原same-scenario再利用あり | NEWで同じ反復索引I/Oを確認していないため直接移植不要。世代/文脈照合・失敗fallbackの設計原則は使う |
| **画像resident/directSDKpointer：完成版不採用**。`image-bypass-diagnostic`で9patch除去、元画像経路維持 | NEW stage1 HP素材cacheは低RAM表示用decode前のprivate pristineで、元renderer/leaseへcopy。SDK pointerを高RAMへ差替えない | 同じ「画像cache」と一括りにしない。stage1本人確認済み、実速度は未測定。画像全般resident化を前例完成と誤認して追加しない |
| **汎用5MiB raw CD controller案：統合停止・未計測、非選択** | NEW BOM slotは全CD要求を横取りせず、2B07の固定file25h/issuer/destinationだけ | 汎用案を完成前例として扱わない。BOMは新作品固有の限定派生であってSRW3の完成機能そのものではない |
| **8MiB内のresident/元結果所有**：skip表示・元commit・元MAPを維持する選択実装 | NEW v007の64KiB codeは不変。BOM候補は別8KiBcode＋metadata/rawへscatter。原read以外の64KiBcopy/撃破/報酬/音源consumerを維持 | source/モデルの接続は確認済みだが、追加RAM用途の採用優先度・実待ち時間利益は別判断。候補生成できたことを採用理由にしない |

## 音楽cacheはどこが同じで、どこを作り直すか

SRW3は2site（`5730C/55A04→5865C`）からの音楽chunkを対象に、backend/mode/decode/offset/len/dst一致、queueとSDK remaining idleを確認する。missは元jobへ渡し、同job/世代/要求の成功を認証してreserve/copy/publish後、元queue減算を一回継続する。採用方式は元SDKへの高RAMpointer直参照ではない。

NEWの相当siteは`34204/34240→32A8C`。これは同期APIで、原`32C08`がdirectoryとoffsetからLBAを作り、`32DA0`がSetloc/read/syncを完了させる。SRW3のjobslot/queueアドレスや非decode完了seamをコピーできない。NEWの同期成功pointer、media/directory identity、要求file/offset/length/destination、sector paddingを新たに認証する必要がある。

例：NEW IDFF18のSEQはfile0C、offset482451、length24110。offset%2048=1171なので13sectorを読み、返却はstaging+1171。BOM候補のoffset0・返却stagingそのもの・18sector固定契約へ無理に載せると壊れる。音楽側は原`34B80`のSEQ lowRAM copy、`34C2C`のVAB header処理＋`43780/43F28`のSPU転送、`34DD8`の完了待ちを残すべきで、rawcacheを作ってもこれらは省かない。

元resident popの有限実行：[NEW_MUSIC_RESIDENT_POP_AUDIT](NEW_MUSIC_RESIDENT_POP_AUDIT.json)。native検索でSEQ/VABが見つかる状態から元popを実行すると両descriptorが消え、次の元`34170`は`34204→32A8C`へ進む。SPU closeだけstub、CD要求入口で停止。曲切替の実頻度や実時間の証明ではないが、「residentがあるから追加rawcache不要」という説明は成立しない。

## BOMを先に試作した理由と、まだ正当化できないこと

BOMはv007でも残る固定18sector readと元F084の64KiBcopyが短い範囲で閉じ、対象identity・成功ABI・失効・範囲外stagingを具体的に比較できた。そのため限定実装の安全性検証を先行した。しかし**音楽より効果が大きい／優先すべきという測定根拠はない**。warmもCRC/copyでCPU命令が45,463→291,240へ増え、実I/O待ちの削減量次第で損益が変わる。

現BOMはroot/GEN/MAPepochが変わると再利用しない。一方、完成SRW3音楽rawは固定media・要求identityでMAP/画面をまたいで保持する。この寿命差は明示する。NEW音楽を採るなら、元resident破棄とraw immutable寿命を分け、scene/MAPをまたぐ要求の再利用を測る設計が必要。BOMの保守的寿命をそのまま全cacheの正解にしない。

次の順序は、完成SRW3音楽契約→NEWの2site/成功/破棄の対応→再読と容量の限定比較→採用対象・寿命の決定。現BOMソースは保全し、無関係な新機能へ広げない。

## 本人確認後の作業優先と実装前ゲート

本人 `1793087862.041519`「そうしてね」により、次の主作業は上表の**完成SRW3音楽raw cacheのNEW適応**。BOMの媒体作業は保留。新しい用途へ移る際には、(1)SRW3で実際に採用されたcomponent/build、(2)NEWの対応producer/consumerと寿命、(3)適用/非適用理由、(4)現行成功基準への回帰範囲を本表に照合してから進む。未確認の効果を局所テストの容易さで補わない。

### 固定した前例根拠

- `analysis/ps1-ui/episode-title/index-cache-repeat/native_cache.py` L54–153（context/世代/失効/同期receipt/6語）。実装a4ce983d。
- `analysis/ps1-ui/expanded-ram-cache/music-chunk-cache-native/chunk_bridge.py` L27–69（限定要求/lowRAMcopy/jobGEN/成功publish/元queuejoin）。実装478057f3。同README L17–45（padding/元consumer/跨MAP保持）。**L30はunaligned offsetを原経路へ落とすため、NEW FF18の1171B offset内ずれはそのままではhitしない。** 原partialreadの調整契約を別に実証する。
- `analysis/ps1-ui/expanded-ram-cache/music-resident-native/shared_pool/README.md` L7–20（容量/key/publish/refcount/LRU）。
- `analysis/ps1-ui/expanded-ram-cache/image-bypass-diagnostic/README.md` L3–10（完成画像元経路、音楽raw保持）。
- NEW `tools/map_asset_decode_cache.py` L55–88、`tools/bom_raw_cache.py` L57–92、`tools/skip_cache_extension.py` L49–79。音楽pop/再要求は本表の機械証跡参照。

現在の適応作業：[音楽raw cacheのNEW契約と未閉鎖点](MUSIC_RAW_CACHE_ADAPTATION.md)。原94要求のpartialread監査と、完成poolのNEW配置での独立試験を分けて保存する。readerへ接続した証拠ではない。
