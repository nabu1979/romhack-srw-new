# 高速化第1段：成功skipの表示素材展開を再利用する

本人のv006成功報告 `1793078640.853719` と、次の主作業を高速化とした案内への `1793078800.710699`「では進めて」に基づく。v006を不変の比較基準として保全する。フレーム/BGM素材差替・Special Disc研究は今回は行わない。

## 対象を選んだ根拠

- 旧MAP decode cache（`map_decode_cache.py`）はCD読込みを維持し、モデルbaseline 3,078,407命令、cold 5,585,175、warm 2,541,703（warm17.4%減、初回負担回収にwarm5回）。実時間の測定ではない。v006が既に省くscene→MAP再構成にはhook自体が来ず、第一優先にしない。
- 旧試作の予約 `80220000..80280000` は現v006の表示pool/backup `80223000` 以降と重複する。旧bundleを直接結合しない。
- 原reader `80032C08` はRAM file table `800780AC+24*fileID` を参照してsector計算する。初期directory検索は別 `8003293C`、初期化caller `800BD0C8`。各要求で索引をCD再読する前提は確認できない。
- scenario file11は同scenarioなら元からread/decodeを省く。MAP20/02のfile13/header154h、BANKDAT/header50hは索引readだが、v006が避ける17C66再構成内なので効果を過大評価しない。
- **成功skip毎に残る仕事**：`skip_presentation_master.py` のassets段→`map_asset_preflight.py` は、SOURCE `80178000` のANIME prefix18,691Bをcopy/CRCし、原decoder `800DC570` で5group計43,136Bを毎回展開する。既存原命令モデル再測定は全体1,448,107命令、うちdecoder432,517命令（29.9%）。CD/GPU/実時間は含まない。

## 完成前例から継承する方法

SRW3 main `6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45` の選択済み索引cacheは `analysis/ps1-ui/episode-title/index-cache-repeat/native_cache.py`。開始世代、VM文脈/root、正確な発行site・file/index・元索引内容、同期完了を認証し、未知要求は原経路。SRW2 main `f24a5b130d9b2c3268012328ad1bc5c77d1992e3` の `analysis/map-start-index/native_cache.py` も限定24Bで、最新SRW3はpending世代/同期frameの照合を加えている。旧汎用5MiB proposal・画像resident不採用方式を完成品扱いしない。

今回借りるのは限定identity/所有・世代・valid-last・不一致時の元経路という設計。別作品アドレスや索引番号は移植しない。今回の対象はCD要求ではなく、既に取得した不変表示素材の展開なので、元CD/I/O完了/queue/音声経路は変更しない。

## 最小実装案と寿命

現decoded `80218000..80222880` はMISS addonがgroup0/1/2/3の一部を書き換える。従って現decodedをpristineと誤認せず、別owned領域に43,136Bのpristineを保存する。既存表示と非重複の予約・冷初期化をmanifestで検証する。

新wrapperは元preflightの外側に限定する。

1. busyなら旧仕様通り0を返し、原decoderへ再入しない。
2. fresh SOURCE→PACKED copyと元固定CRCを維持。PACKEDは後のpostcommit資源照合も使用するため省略しない。
3. cache有効かつ同root/VM世代/MAP展開epochならpristine→既存decodedをcopyし、**全5groupの従来出力CRC**で検証。コピー先の全CRC照合をcache内容検証にも使い、同じ43KiBを二重CRCして効果を打ち消さない。公開前の所有bufferだけが変更される。
4. cache無効/破損/世代不一致は元preflightの5decodeへ戻す。成功した元pristineをMISS addonより前に保存し、context再確認後cacheVALIDを最後に公開。元failureを成功へ偽装しない。
5. 元preflight戻り、callee/SP/RA・decoder bookkeeping5語、既存MISS addon以降の表示・元commitを維持。未知SOURCE/CRC不一致は元の表示admission拒否を維持する。

root/restoreでは既存VM世代、MAP再展開では専用epochを更新し、oldkeyを再利用しない。epoch0/最大値はcache不使用にしてwrap再一致を避ける。cold initは新state/dataを初期化する。[source配線checkpoint](ASSET_CACHE_INTEGRATION_CHECKPOINT.json)では既存hookのまま24componentsへ接続。新state80231000/pristine80232000..8023C880は旧表示終端以後に分離し、初期化終端8023D000。root/restoreの既存wrapperでcacheVALIDを明示無効化、元GEN更新は変更しない。通常battle毎にroot初期化する証拠はなく、本人state2組でもGEN据置・要求連番のみ更新だった。

## 比較・停止条件

- 同一原入力のcold/warm、MISS addon後warm、世代/root/MAPepoch変更、cache破損、busy、未知SOURCEを比較。原decoder回数、命令数、出力全byte、元globals/ABI、許可write範囲を記録。
- 第1段のCD要求回数は不変が設計要件。命令数減少を実待ち短縮と呼ばない。
- 統合後はv006の入力/HP/結果/通常○・取消・反撃・連続skip・返却・元commit回帰を維持。cold/warm/次MAP/中断復帰を分け、実時間は別試験。
- warmでdecoder5回を省けても、コピー/検証費用で総命令数が悪化するなら採用しない。安全性を落として数字を合わせない。
- [単体原命令比較](MAP_ASSET_DECODE_CACHE_CHECKS.json)ではbaseline1,448,107/cold1,476,622/warm906,477（warm37.4%減、warm1回でcold増分回収）。fresh入力copy/CRC＋5group出力CRC込みで、word-unroll copy改善も含む。元decoder globals/ABI/範囲・破損fallback・途中resetを確認。[同MAP/同GENの連続戦闘比較](ASSET_CACHE_LIFECYCLE_CHECKS.json)はcold命中→warm MISSでdecoder5→0、両戦の元3D00各一回・元177A7joinを確認。pristine不変と表示資源返却も確認した。入力/元MAPloaderは明示境界、DMA/CLUTはモデルであり実画面ではない。[広域回帰](ASSET_CACHE_FULL_REGRESSION.json)は8scenario＋4join PASS。[候補判断表](CACHE_STAGE1_ACCEPTANCE.md)に残る実試用範囲を明記し、新媒体はまだ生成していない。


### 独立の接続確認

[cache失効の実配線監査](ASSET_CACHE_RESET_WIRING_AUDIT.json)では、実生成wrapper→reset→元bridgeを直接比較。dispatch/root/restore×BUSY0/1の6caseで、root/restoreだけcacheVALIDを消し、BUSY・pristineを保持しながら元GEN更新へ戻ること、全GPR/HI/LO/pending-load・非所有メモリの一致を確認した。元decoder/MISSを使う局所3testも独立PASS。[再現脚本](../analysis/cache-stage1/scripts/audit_asset_cache_reset_wiring.py)は自己作成で、原BOOT/素材はprivate入力を要求する。実MAPloader・画面/GPU・全間接呼出の証明ではない。
