# CPU binding lease単体

2026-10-26。`map_display_lease.py` は未統合prototype。GPU/VRAM transactionや完成版skipではない。[snapshot表と原命令hash](MAP_DISPLAY_LEASE_MANIFEST.json)、[script/write-set](MAP_DISPLAY_SCRIPT_COMPONENT.md)。

## API

`generate(**layout)` は `(code, asm, layout)` を返す。指定可能な所有領域はbase/state/pool/texture/palette0/tiles/frames/palette7/end。全体highRAM範囲、alignment、各span非重複を検査。デフォルトは単体test用仮配置で、実loader所有宣言ではない。state先頭2wordsは初期zero、専用pool24576Bも全zeroを要求。

- `setup(a0=nonzero owner token,a1=期待する元pool pointer,a2=期待する元palette base,a3=期待する元textureowner0 flags)`。
- `restore(a0=setupと同じowner token)`。
- v0=1成功、0拒否。callee-saved/stackは使わずcaller-savedのみ破壊。呼出しはcallerがserializeする。

setupは元pointer一致、lowRAM bounds、alias無し、type0 owner flags、元cachedRECTがnative式と一致、専用pool全zeroを検査。拒否時はstateも元stateも一切書かない。全検査後にmanifestの各fieldとpalette512Bを専用stateへsnapshotし、pointerbanks0/1・metadata0両tables・mapping0・textureowner0 sourcepointer・palette512Bを設定。元poolを一切書かずpointerだけ専用poolへ最後に替え、有効flagをpublishする。

restoreはowner token、有効flag、現在poolpointer、palettebase/bank32、textureflags/source、metadata/palette sourcebindings、mapping0、cachedRECTを照合し、専用pool全bytes zero（全task退役）を要求する。snapshotからpaletteと各fieldを戻し、元poolpointerを最後に復帰する。valid/tokenをclearする。**restore拒否後は借用中のまま**なので、v0=0を『元に戻った』扱いして通常処理へ進めてはならない。外側ownerが原因を判定し、状態を維持して待機/正規中断する。

## 変えるもの・変えないもの

- 元palette base pointerは変更せず、そのbufferのfirst512Bのみ借用。bank32が同baseを指すことを前提にする。全palettebufferを512B専用領域へ誤ってredirectしない。
- owner0の物理page/flags/RECTは変更しない。新source pointerだけ張る。texture occupancyは変更しない。
- 専用poolは元96slot形式。元pool内容をsnapshot/巻戻しせず、そのまま一時停止してpointer復帰する。
- 元descriptor・arena、unitHP/EN、resultrecords、CD等には触れない。
- queue current、position/config、scroll-copy、graphics interpreter/number scratchはmanifestの実証範囲をsnapshotする。

## callerが先に成立させる必須条件

1. 原BOOT/MAP/asset identity、assetpreflight成功、owned各素材pointerの長さ・hash・寿命。bitmapMISS使用なら専用copy patchの検証。
2. mainVM世代/93等の正規owner、callbacktable/別producerの整合、協調待機。単なるtoken整数一致だけでゲーム文脈を認証しない。
3. 旧GPU仕事をdrainし、借用RECTの旧VRAMをbackup。RECTがframebuffer/他texture/CLUTと重ならないこと。type0 flags照合だけではVRAM領域の用途は証明できない。
4. palette callback0/10等のsource/destination/fadeがこのbufferに対して安全に共存するか隔離すること。この部品はそれらのglobalsを全部snapshotしていない。
5. setup後、素材textureを正規LoadImage経由でupload/fenceし、scriptを開始。paletteの通常upload経路も確認する。
6. 全ownedtask退役後、GPU fence→旧texture/CLUT VRAM復元→再fence。**その後**にこのCPU restoreを呼ぶ。snapshotを持っているだけでVRAM安全とはしない。

GPU packet/ordering table、callback registrations、palette fade globals、fullVM stack/IPは本部品の対象外。親driverの表と結合して漏れを閉じる。原poolの時間が表示中停止するのは意図的な表示上の差であり、元unit結果の改変ではない。

## モデルの証拠

7 tests PASS。CPU setup/restoreの全fieldとpalette512Bはbyte完全復元、元pool24576Bは全byte不変。busy/未知pointer/不正RECT/type/alias/owner mismatch/未退役/変更されたbindingを無書込みで拒否。

private原BOOT全体をpinし、元 `80037B70` が5種類のtype0 flagsからRECT `(pageX*64+2,pageY*256+8,60,240)` を生成する命令を実行、`80052150` LoadImage入口直前で止める。元 `80037E3C` とGetClut/GetTpageも実行し、mapping0・page5・SDK GPU mode0 fixtureからCLUT7800/texturepage5を得ることを確認。GPU送信・描画・実機動作を確認したものではない。

元palette base pointerの所在は `80100E38`。原callback `800EAB30/34` と原2B00 `8014CDAC/B0` のLUI/LWからeffective addressを機械復元し、後続DC8E4のbank32設定もregressionで照合する。fixture自己整合だけではaddressの証明としない。
