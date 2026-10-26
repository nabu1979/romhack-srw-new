# NEW MAP表示queue・task寿命の現在地

確認日2026-10-26。原BOOT SHA256 `72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50`、展開MAP SHA256 `32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab` の静的解析と限定native命令モデル。production hook・CHD変更なし。描画/GPU/実プレイの成功証拠ではない。

## queueは既存の共有owner

- append `8014F030`：a0=recipient、a1=type、a2=signed amount。count `8015BCDC` を先にincrementし、`8015BA9C + 8*count` の半word recipient・byte type・word amountへ格納。関数内に容量guardなし。
- queue baseからcountまで0x240=72 slots。slot0は処理中項目、pendingはslot1..71。count71から追加するとslot72とcount自体が衝突する。skip専用の安全な空き領域とは扱わない。
- MAP `2B/0C` → `8014DD08`：slot1以後をslot0側へshift。並列recipient列 `8015A07C` もshift。先頭type bit80の場合には関連recipient置換・count増加の特別処理がある。
- `2B/04` → `8014D5B8`：current typeのbit80を取り除き、前type `80159BB8` と比較、countを減らし、残数に応じてVM return stackへ継続を積む。queue count=0だけでは描画taskが退役したとは証明できない。
- `2B/0B` → `8014DCF8` はcountだけを0にする。表示taskのキャンセル関数ではない。

## task開始・待機・退役は別々

- task pool pointer `80116328`。96 slots、各0x100B。
- `2B/01` → `8014CDF0` は `800E934C` でslotを選択後、`800E92E0` でそのslot全体をzeroする。+F0=graphics script IP、+F8=wait、+4 bit0=active、+9=描画関連値を設定する。指定00は固定slot0を上書きする。指定80は32..95でactive bit0の空きを探す。その他通常番号は96剰余への写像でありfree確認ではない。
- main表示root `8011A0E1` → task `8011EC8C`（数字）、`8011A102` → task `8011ED38`（HPゲージ）。個別部品判定は別担当のgraphics7C09/0A/0D/0E解析と照合済み。これらは固定slot0開始を含むため、既存slotを保護せず直接再実行しない。
- graphics runner `800E8AE4` の通常loop `800E8E18..800E914C` は96 slotsの+F0/+F4と各waitを更新。graphics opcode table `800FCF2C` を使用し、`800FEB96` が非0になるまで同taskの命令を続行する。
- graphics72 → `800F0FB0` は共有bitfield `800FEB3C` を更新。main `7F/0F` → `800EBE10` は同bitのhandshake：80はbit0が立つまでreturn0で待ち、成立時はbit0をclearして6002を返す。**これはGPU完了・slot退役の照合ではない**。
- graphicsFF → `800EA78C` はactiveかつ親リンクbit29を持ち親index一致する子slotを辿り、子孫と自分を0x100Bずつzeroし、`800FEB96=1`, return0で終了する。単純な親active bit clearだけでは代用できない。
- ED38終端はbit0 set後にFF、EC8C終端はbit1 set後にFFを実行する。ただし途中のhandshakeもあるため、bit0成立だけを退避領域復元の許可にしない。

## 通常登録状態でのframe順序

- callback登録 `80032764` はtable `80115EAC[index]` を書き、解除 `8003277C` は指定slotまたは全16slotをzeroする。
- `800EAAC4..800EAAE0` はslot1にgraphics runner `800E8AE4`、slot2にrenderer `80037F84` を登録する。MAP `8013B73C..8013B770` にも同じ登録/解除経路がある。
- main loop `80031BDC` は先に `80031E40`（この中の `80032078` でmain VM `800B6E90`）を実行し、続く `80031BE8..80031C0C` で16 callbacksをindex昇順に実行する。
- 従ってこの通常登録が維持され、graphicsのready更新後にyieldを挟まない終端であれば、FF退役はrenderer slot2より前、main VMがreadyを観測するのは次frameになる。復元設計に利用できる根拠だが、callback table置換・pause等を無視してよい根拠ではない。発行済みGPU packet完了は依然別の照合事項。

## 画像・metadata・UIへの副作用

- pool以外にも共有描画bitfield `800FEB3C`、counter群 `800FEB40`、runner一時値 `800FEB94/96` を使用する。
- graphics23 → `800EE12C`：operand bit80の場合、descriptor `80101C98 + index*24` の+0x14を `801160F4` へ移し、そのdescriptor fieldをzeroする。数字/ゲージtaskにはindex2に対するこの処理が含まれる。つまり表示後のresource-pointer退役もあり、poolだけを保存すれば十分とは言えない。
- `2B/00` → `8014CCD8` はpool pointerの付替え、全96slot初期化を含む `80037D64`、palette/画像関連の既存設定を呼ぶ大きな初期化。表示部品の準備として無条件に呼ばない。
- renderer側 `800380C0` はslot active bitと表示bit31を併せて判定し、double-buffer側のprimitiveへ変換する。slotzeroが直ちに発行済みGPU packetを消すことは証明していない。
- main rootの `31/81` → `8013B97C` はrecipientのmap-record `80100E44 + unit*32` bit16をsetする。待機命令ではない。HP本体を変更しない部品でもmap表示フラグまで無副作用とは言えない。
- palette/CLUT、VRAM rectangle、double-buffer packetの正確なlease境界と次frameへの安全な返却条件は未確定。現段階で任意slot・palette・VRAMを借用するproduction実装へ進める根拠は不足。

## 限定モデル

[`test_map_presentation_lifetime.py`](../tools/test_map_presentation_lifetime.py) 5 tests PASS。

1. 実append命令でcount0/70からslot1/71への格納とcount更新。
2. main7F0F80のpending/ready、他bit保存。
3. graphics72のbit set/clear、他bit保存。
4. 実graphicsFF命令で親slot0→子2→孫3を退役し、無関係slot4を維持。

5. native callback登録のslot1/2と、元mainloop/VM呼出し順序を照合。

4はBIOS memsetを明示的stubとし、他は対象範囲のnative命令を実行。全ケースload-delay hazard0。fixture poolはテスト専用の合成アドレスで、production配置提案ではない。GPU/SPU、frame dispatch、実asset読込み、MAP兵器全script、戦闘結果同値性は実行していない。

## 次に必要な証明

表示開始前にqueue・slot・descriptor・共有counter・palette/VRAMの既存ownerを検査し、表示後はgraphics task/子孫/packetの使用終了を照合して復元する。判断不能時は通常経路へ戻す。HP/EN適用は元commit所有のまま保ち、MAP兵器queue全体を再実行しない。

## HP/数字限定のlease候補（追加の静的確認）

「minimal」は現時点では実測確定ではなく、元rootをそのまま動かす場合に少なくとも触る範囲の下限。taskが参照する実asset内容と通常MAPの既存ownerはまだ照合が必要。

| 対象 | 元処理で確認した範囲 | 注意 |
|---|---|---|
| palette RAM | HP task前置graphics28が `*800F0E38 + [0,1024)`、数字は先頭512B | 通常type枝。動的ゲージ更新だけの32B保存では前置の上書きを戻せない |
| palette bank pointers | `801160F8` のindex0/1 | graphics28が再登録。index32は元palette backingへのpointerとして保持を確認する |
| sprite metadata pointers | `800843D8` index0/1、`80081FC8` index0/1 | graphics26/27がdescriptorの展開済みpointerを登録 |
| sprite mapping | `80080DB0` のindex0/1（各3B） | graphics29→80037E08 |
| resource descriptors | `80101C98` のindex0..4（各24B）をまず監査対象 | root前置2B02は全24Bをzero後再設定。graphics22はdecodeとarena更新、23は退役。一部未使用fieldだけの保存では足りない |
| arenas | `801160F0/801160F4` と実decode/copy先 | pointer復元だけでは先の旧contentsを戻せない。独自owned RAMへのredirect候補だが、全参照の証明前に実装しない |
| texture metadata | `800851AC` index0/1（各8B）、occupancy `80081498` 32B、rect cache `80079BC4` index0/1（各8B） | owner状態を保存してもVRAM旧内容は戻らない |
| graphics task | `*80116328` slot0とそのlinked descendants、共有handshake/counters | FFは子孫もzeroする。開始時に既存親子関係がないことを検査する必要 |

### palette更新とVRAM転送の切分け

`800F55A4` はpalette keyを `800DC900` で解決し `800DC8BC` で**RAM halfword copy**するだけで、GPU uploadではない。解決式は `table801160F8[key>>13] + 2*(key&0x1FFF)`。

原HP config28とdescriptor bytesから、widthが0..16の正常範囲なら動的更新先はpalette bank32のoffset `0xE2..0xF1` と `0x102..0x111`（各16B）。一方、task前置graphics28はbank0/1の256halfwordsずつをpalette backingへcopyするため、root再利用では1024Bが対象になる。実VRAM palette転送はmain frameの `80031F20`→`80052150` に別途存在する。

### texture領域の算出

graphics24→`800EE17C` は `8003799C` でtexture ownerを探し、`80037B70` でRECTを作り `80052150` へ渡す。allocatorは既存owner一致を優先し、なければoccupancyのFF空きを探す。既存owner一致は「元imageと同一」の保証ではなく、同じtexture pageを上書きし得る。

- packed ownerのpageXはbits1..4、pageYはbit5、texture typeはbits6..7。
- type0かつ通常sprite：x=pageX*64+2、y=pageY*256+8、width60、height240。
- type1：xに+4、width120。type2：xに+8、width240。他は同じy/height。
- sprite render type5/7の場合はx=pageX*64、y=pageY*256、width64、height256。
- 元2B00のowner0→page5/owner1→page6/type0設定が現在も成立し、通常sprite枝なら2RECT合計57,600B。ただし**この旧初期化値だけをlive所有権にしない**。

### 最小構成の設計判断

HP数字のみなら50の追加effect等を避け、数字EC8C・ゲージED38の限定機能を利用する余地がある。だが元rootの前置を残せば上記metadata/palette/texture書込みも残る。前置を省く場合は、同じ形式の素材・metadataを独自領域に用意し、slot/descriptor/bank参照を一貫してredirectする必要がある。palette bankやsprite番号だけ変更して完了とはならない。

開始条件は固定原版/overlay、計算済みrecord、empty queue、未使用task/子孫、元callback登録、texture/palette ownerが照合できること。復元条件は全描画task退役、packet/GPUが旧leaseを参照しないこと、先にmetadataとVRAMの旧内容が再現されること。現段階でGPU fenceとVRAM旧内容の保存復元経路を閉じていないため、これを満たすproduction hookはまだ作らない。不一致時は元の通常演出へ戻す方針を保持する。
