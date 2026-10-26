# 専用HP・数字scriptと共有write-set

2026-10-26。自作 `tools/map_display_scripts.py` とprivate原命令検証 `tools/test_map_display_scripts.py`。未統合。ゲーム表示・GPU成功・安全なlease全体の完成を意味しない。

## script ABI

`generate(base,end)` は明示highRAM範囲へlinkできる自作bytecodeとlabel表を返す。元scriptのraw copyではない。主入口は `main_number`, `main_gauge`, `main_gauge_zero` の**別々の呼出し**。元VMの正規subroutine return frameを持つcallerだけが08returnを使える。任意IP差替えだけでは成立しない。

主scriptはready clear→元2B0D config→元2B01 selector80（空きslot32..95）→元7F0F80 wait→08return。固定slot0、原main2B00、primary31、queue consumer、HP writerはない。task本体にもgraphics22 decode/23 arena release/24 uploadは無く、専用展開済み素材のbindings/VRAMは外側leaseが事前設定する。

数字は元7C09を2counterに使い、元18 allocator80でdigit childを作成、元7C0Aがdigit frameを決める。文字glyphを偽装する代替formatter/rendererはない。親はbit1を待ってreadybit0→FF。子は元EAのworld-coordinate detach、digit保持、readybit1→FF。bounce動作は省き、5frame間隔・20frame保持の明示簡略表示。**EAが親子linkを解除するため、親のready/FFだけでは全子の退役証明にならない。外側が全ownedslotのF0/F4・activeとGPU fenceを確認してから次phaseへ進む。**

HPは元7C0D/0Eとcounter減算を使う。通常版は元同様の幅step loop。damage0には別 `gauge_zero` を使う：初期palette draw一回→frame65静止hold→FF。通常loopへ0を渡すと余分なstepを描くため不可。0版の内部DC14はdraw後変化するが、再drawしないのでpaletteは不変HPのまま、lease終了時scratch復元。

正確なconfig：数字は元type55 `8011ADB8` の `(00,00,01,00,01,00,01,00)`、HPは元 `8011A11A` の `(28,00,71,01,01,00,08,00)`。config/palette内容とassetownerを照合してから実行する。未分類/specialは通常経路。

## 狭いconfigでのwrite-set

ここでの『完全』は**この固定config・正常admission値・実行したcomponent経路**内。BIOS/全renderer/別configを含む無条件な全ゲームwrite-setではない。

| 原処理 | 書込み | 読込み依存 |
|---|---|---|
| 7C dispatcher `800F3028` | DC20 byte clear、stack | subtable800FD5F8、script operand |
| 09 `800F4714` | DC18 word signed amount、DC14 byte digits、EB40+2*counter halfword、palette bank32+2の2B、stack/formatbuffer | queueBAA0、config98AC、descriptor9B80..86、pointertable801160F8、decimal format80086250 |
| 0A `800F4800` | ownslot+6 halfword spriteframe、EB96 halfword wait、stack/formatbuffer | DC18/DC14、counter0、ownslot frame、script wait |
| 0D `800F49EC` | DC14 byte width、counter0 halfword（HI/LOも計算で破壊） | queueBA9C recipient/BAA0 signedamount、maprecord associated bit/index、unit table pointer801028B4、unitHP/maxHP、config98AC |
| 0E `800F4C5C` | DC14 byte、palette bank32 offsets E2..F1 /102..111、stack（HI/LO計算） | config98AC、descriptor9B80..86、palette sourcebank1、pointertable801160F8、queueBAA0 |
| native task runner `800E8E18..800E9150` | ownedpool slot state/positions/IP/wait、EB38..EB97 scratch、DC14..DC20、上記palette、stack | poolpointer80116328、speed801028B0、graphicsop table、trig tables |
| main2B01 `8014CDF0` | selected256Bslot、98A0..98AB computedposition、CEE4/CEE8 scroll-copy bytes、stack | poolpointer、queue recipient、mapunit coords/association、scroll1878/1880、terrain table/camera |

元F55A4→DC900→DC8BCはRAM palette copyでありGPU uploadではない。0D/0EのHP最大値はpositiveを要求し、admissionは0<=damage<=beforeHP<=maxを守る。固定config総幅16で小さな範囲に収まる。設定を書き換えるとこのwrite-setは成立しない。queuecurrent8B、config8B、DC14/DC18/DC20、EB38..97、palette backing、pointerbindings、main2B01 position globalsをlease対象に含める。

## この新scriptに限定した最小binding

元root前置を丸ごと再実行しない場合、全spriteはmapping0/metadata bank0だけを使う。原group2のHP frame65 tilewordsは `086C,076D,086E,086F`（palette selector8/7/8/8）、digit53は0001。MISS拡張はselector15。よってpalette bank0 first512B（16 CLUT×16 colors×2B）に収まる。group7はdynamic colorのRAM copy**source**としてpointerbank1へ張るが、表示textureowner1/metadata bank1は不要。

直接bindingを作るdriverは metadata pointer `800843D8[0]`=group2、`80081FC8[0]`=group3、mapping `80080DB0[0:3]`=(textureowner0,palette0,metadata0)、RAM pointerbank0=group1、bank1=group7、bank32=palettebackingを所有する。必要textureはgroup0一枚、type0 RECT60×240halfwords=28,800B。palette backing snapshotはfirst512Bへ縮小できる（親側fade/upload callbackが追加範囲を変える場合は別）。MISSのself-authored patchは専用group0..3 copyにのみ反映。

このscriptはdescriptor0..4を一度も読まないので、driverが直接bindingを張るなら原descriptor/arenaを変更する必要はない。元2B02/graphics26等を呼ぶ実装へ変更する場合はこの省略条件を再評価する。元owner0に同じtype0 RECTを借りる手段か専用texturepage配置かはdriverのVRAM guard次第であり、この縮小だけで表示安全を認定しない。

## free-slotとpoolredirectの比較

元runnerはactivebitにかかわらずF0/F4非zeroを実行する（800E8E4C/8EEC）。従ってslot+4 bit0だけの空き判定は不十分。元allocator80はactivebitしか見ないため、外側は貸与可能slotのF0/F4もzeroと確認してから呼ぶ。

free-slot共存案では、別slotのscriptIP非zeroは共有counter/palette/bindingを書けるため、明示既知script以外は拒否が必要。static表示taskはslot+6上位byteのmetadata bank（80038F90..3917C）とword0に格納されたtexturepage/depth（800381EC..38218）、CLUTbase（8003821C..38234）を照合できる。bank0/1・借用page・CLUT overlapに触る表示は共存不可。metadata bankが別でも同texturepageの可能性があるのでbank判定だけでは足りない。通常MAPでこの条件が成立する率は未確認。

専用poolredirect案は、元pool256×96Bを**一切変更せず**pointer80116328だけを専用empty poolへ替える。元taskの時間は意図的に停止し、復帰時に同pointerへ戻す。これなら元taskをsnapshotから巻戻す必要はない。ただしmainVMの協調待機、callbacktable全体の照合、他producer停止、共有palette/fade callbackの隔離/復元、旧packet退役とGPU fenceが必要。poolを替えただけではpalette/texture/metadataの旧ownershipは消えない。callback1/2だけを許すguardでは通常MAPを拒否する可能性があり、親側の0/10 palette callback等の監査と統合する。

この段階ではfree-slotもredirectも無条件採用しない。renderer callback2の起動前lease admissionが未完成なのでproductionには未接続。

## 検証の停止境界

元7C09/0A/0D/0E、元sprintf、RAM palette copy、native taskrunner、free allocator、child creation、FFを実原命令で実行。モデルは診断限定DIV/DIVU/MULTUを追加し、BIOS A0 strlen/memsetだけ明示service modelを使う（shader/rendererはstubしない）。原unitHP不変、許可write範囲、相対分岐、slot0不変、digit250と0/1/10/99999/131071桁数を検証。

新number/gauge/gauge_zeroを元runner `800E8E18` から各frame実行し、全owned IP退役まで確認。停止は `800E9150`、**実renderer callback80037F84へは進めていない**。0版はdistinct palette値を用い元HP幅8のpalette結果維持も照合。GPU、VRAM、CD、全mainVM caller frame、割込み、実画面位置、同時callback競合は未検証。

## MISS専用入口（追加）

`main_miss` / `miss` を**末尾へ追加**。既存number/gauge/gauge_zeroの命令・入口配置は変更しない。default base80530000時、main_miss=805300D6、miss=805300F1、全262B。借用済みmapping0・metadata bank0の自作frame127を用いる。`map_miss_asset.build_owned_copies` / MIPS addonによる自作glyph、CLUT row15の設定が必須。元assetのframe127で代用してはいけない。

mainはready0clear→既存NUMBER_CONFIG→空きslot80→ready0wait→正規08return。taskはmapping0、F4でbank0、sort33、E5/E6でanchorから(-16,-16)pixel、F0可視化、F6 frame127を20frame保持→72/80→FF。32×16の文字列をanchor上方へ中央寄せする**暫定local配置**であり、実画面の重なり・camera・反転配置は未確認。ダメージ0の数字loopやHP gauge処理は一切呼ばない。

`test_map_display_scripts.py` 全7tests PASS。元graphics runnerでMISSは21回のframe実行、frame127の20回保持、readybit0、元FF、全slot IP退役を確認。保持中のslot+14/+18は-4096（fixed8の-16px）。元7C09/0A/0D/0EをMISSでは通らず、unitHP不変と既存限定write-setを確認。元main2B01 allocatorもMISSの実相対先・free32選択・busy slot0保持を確認。

元frame geometryとUV/CLUT形成の独立原命令モデルは `MAP_MISS_ARTWORK_CHECKS.json` を参照。**今回もtask runner停止境界800E9150を越えてrenderer callbackは実行していない。** 全renderer入口80037F84は最初のhelper8004FE04（8004FE0C/10）からCOP2/GTEを設定し、現診断CPUはGTE非対応。shader/transformを偽装して最初のpacket成功と扱うことはしない。GPU描画・packet生成全経路・画面位置の確認は引き続き未完了。

今回source SHA256:
- `tools/map_display_scripts.py`: `759173d4427cf85d4587eb573cd65cd1cabb79275bb1cfcf3a15171174026ec7`
- `tools/test_map_display_scripts.py`: `add2b1d6dd5495fd1424f5a33efa6ae19affc99aba381a9afc17e7d2f7f22d00`
- default generated script SHA256: `ed3b061ef1e572806172b58c948bbf45b0bba91dabe0566fc1cf55fc2a6d9340`
