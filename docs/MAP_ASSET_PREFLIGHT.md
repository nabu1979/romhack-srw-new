# MAP素材の専用buffer事前展開

> 現在は [全要件版](FULL_SKIP_PROGRESS.md) のsource-only residentへ結合済み。以下の「未統合」「仮単体layout」は部品単体時の説明であり、現行RAM配置は [結合layout](SKIP_COMPONENT_LAYOUT.json)、cold init/BOOT契約は [初期化検証](FULL_SKIP_COLD_INIT_CHECKS.json) を参照。実ゲーム受入・新CHD配布の完了を意味しない。


2026-10-26。`tools/map_asset_preflight.py` は未統合MIPS部品。hook・loader・媒体・VRAMには未反映。runtime画面は未確認。

## ABIと所有

- entry `80500000`。`a0=80178000`、`a1>=18691`（読めるbytes）、`ra`へ戻る。`v0=1`だけ成功。caller-saved破壊、callee-saved/stack維持。
- 仮単体layout: code `[80500000,80510000)`、state32B at80510000、packed `[80511000,80515903)`、decoded43136B at80516000。最終loaderのowner宣言ではない。
- state: valid+0、busy+4、saved ra+8、元decoder globals保存+12..31。初期busy0が必要。busy中は一切writeせずv0=0で返す。既存ownerのvalidをclearしないため、consumerは自callのv0とその世代を必ず照合する。
- callerは元decoder利用の排他、原MAP/VM文脈、source寿命、state/出力所有、8MiB有効を保証する。busyはこの部品の再入防止にすぎず、元decoder全体のlockではない。

## 処理

1. 引数と容量を検査。既知prefix18691Bだけを専用packedへcopyし、copy先全体CRC32を照合。sourceは書き換えない。
2. group0,1,2,3,7のみ、元decoder800DC570へ専用src/dstを渡す。既知manifest由来の固定boundsを使用。
3. 各戻りでv0長、a0入力端、a1出力端、5bookkeeping値、出力CRCを照合。全成功時だけvalid=1を最後に保存。
4. 成功・異常とも元bookkeeping5word `[80101C84,80101C98)` を復元。失敗payloadは残るがvalid0なので使用不可。fallback自体の呼出しはcaller責任。

CRCはtrusted originalの取り違え/破損検出であり認証ではない。未知・攻撃者入力を受け入れる汎用安全decoderではない。元decoder自体にはruntime bounds-checkを追加しておらず、元BOOT pinと既知packed CRC/manifestの前提が必要。パッチされたdecoder・並行変更・hardware faultへの防護は別問題。ソースをcopyしてからCRCを行い、そのcopyだけをdecodeするため、CRC後の元resident変更は入力を変えない。

## 検証

`PYTHONPATH=tools python -m unittest tools/test_map_asset_preflight.py -v`

private原BOOT全体/decoder span/素材prefixのSHA256を検査してから、実元decoder命令をbounded MIPS modelで実行する。生成物は自作命令だけでゲームbytesを含まない。

- 5group全43136Bと独立host decoder出力の全byte一致。
- 実write先はstate/packed/decoded/元bookkeeping20Bだけに限定。原source全bytes、callee-saved、元bookkeeping復元、load-delay hazard無しを確認。
- prefix先頭/末尾破損は元decoderを一度も呼ばず拒否。短input/誤pointerも読込み前拒否。
- packed/decoded不足・領域重複/上限越えは生成時拒否。
- 元decoder戻り長異常、出力1byte破損、bookkeeping異常を注入し、valid0・元globals復元を確認。
- busy既存ownerは無変更。

GPU・CD・割込み・cache整合・実際のframe併走・描画lease・結果commitを検証したものではない。
