# HP・数字だけを借りる最小lease案

2026-10-26。実装候補の設計でありproduction完成ではない。元root全体の再実行を避ける。[寿命解析](MAP_PRESENTATION_LIFETIME.md)、[GPU fence](MAP_GPU_FENCE.md)、[素材manifest](MAP_PRESENTATION_ASSET_MANIFEST.json) と併せて扱う。

## 使える通常MAP素材の根拠

原MAP開始script `80116401`、復帰側 `80117C8D` 等に2B0700がある。2B07 handler8014D770は引数に0x22を加え、8014F084へ渡す。file34の原filename table entry8005785Cは `MAP/ANIME.DAT`。8014F084は読込み先801B0000から先頭64KiBを80178000へcopyする。file自体は49,381Bなので64KiB全体のhashは使わず、必要な連結group0..7が終わる18,691Bを照合する。

原discからreadonly取得・解凍した必要groupは下表。全packed/decoded hashと長さはmanifest。通常MAPで現存することの根拠は上記元load経路であり、どの瞬間も同じという保証ではない。例えば別の演出fileへの切替後は再確認が要る。

| group | 展開bytes | この部品での用途の根拠 |
|---|---:|---|
| 0 | 28,800 | graphics24でtexture upload。type0の60×240×2Bと一致 |
| 1 | 2,048 | graphics28 palette bank0 |
| 2 | 8,192 | graphics26でsprite metadata pointer登録 |
| 3 | 2,048 | graphics27で別metadata pointer登録 |
| 7 | 2,048 | HP rootの2B02/84/07→descriptor4→graphics28 palette bank1 |

必要展開合計43,136B。prefix SHA256 `ec968ffea11bce5af8309143ce5ef5374fd6a0185a708e55466776b6514f581b`、CRC32 `d491568d`。CRCはtrusted original内の破損・取り違え検出であり認証ではない。BOM0_0.DATのgroup0..7はANIMEと一致することも別途確認したが、名前だけで互換認定しない。

## 前置・本体・後置の分離

| phase | 必要な最小操作 | 避ける元副作用 / guard |
|---|---|---|
| 1. source取得 | 80178000のprefixを全照合後、専用highRAMにcopyし必要5groupだけnative decoderで専用bufferへ解凍。各出力長/CRCも照合 | 原2B07を呼ばず新規CDreadなし。未知prefixは通常演出へfallback。元64KiB copyに合わせてpaddingを読む必要なし |
| 2. snapshot | descriptor0..4の120B、arena pointers801160F0/F4、palette banks0/1、metadata pointers各0/1、mapping0/1、texture owners0/1+occupancy32B+RECT0/1、palette backing先頭1024B、表示共有state/counterを保存 | 原2B00は全pool/owner初期化するので呼ばない。snapshot前にcallback/overlay/queue/slot/texture状態を照合 |
| 3. task owner | 専用highRAM scriptで数字EC8C・HP ED38のnative部品だけを呼ぶ。pool全体をredirectする案より、元80 allocatorで選んだ空きslot32..95を使う案を第一候補にする | fixedslot0開始は使わない。空きslotの親子リンク/active/F0/F4不在を確認。全pool redirectは既存taskを隠す・巻戻す問題があり採用根拠不足 |
| 4. native前置の代替 | 展開済み5groupをdescriptor0..4のdecoded pointersへ張り、元graphics22の再decodeを避ける。元26/27/28/29/24と同じ形式のmetadata/texture/paletteを設定する | slot番号だけ変えて完了とはしない。他のactive taskが共有bank/textureを使う間はborrow不可。元primary31のunit-map bit16変更、queue全体のshift/pop/HP適用を実行しない |
| 5. 本体 | 計算済みrecordからdisplay-only recipient/amountを別途用意。7C09/0A数字、7C0D/0Eゲージと元終端を利用 | counter・width・format scratchと元queue current slotは共有依存。元commitは呼ばず、元HP自体は不変。実際の命中/回避/0damage分類は別監査を使用 |
| 6. 退役 | 正常終端FFで自slot/owned descendants退役を確認。mainVMは次frameで観測。復元前に元DrawSync(1)==0を照合 | readybitだけで返却しない。queue/drain/DMA/GPU状態が未完なら待機。timeoutを成功扱いしない |
| 7. restore | GPU使用終了後、旧texture RECTとpaletteを戻し再fence、その後metadata/state/pointersを戻し、元commit continuationへ一度だけ復帰 | snapshotを取ったownerだけ復元。非ownedの新規仕事が生じた場合の復元衝突は別guard。unitHP/EN/弾薬/報酬は元経路のみ |

### 専用scriptで省くもの

type50の追加effect、type54前段effect、MAP兵器全queue consumer、原2B00、primary31、原2B11(unit HP writer)は不要。数字/ゲージのtask前置と本体は分離可能だが、graphics23によるarena戻しは専用buffer所有に合わせて置換/省略する必要がある。元taskをbyte単位で複製すること自体を安全性の証拠にしない。

## VRAM旧内容はStoreImageを第一候補

`80037B70` の元owner source pointerを保持している場合に再uploadする案は、pointer非zeroだけでは旧内容同一・寿命を証明できない。StoreImageのbounded snapshotの方がowner/source解放に依存しないため、親担当が検証した元GPU APIで**表示開始前に対象RECTをbackup**する案を優先する。

通常type0のpage0/1が各60×240なら2RECT57,600B。owner設定から計算したx/yを使い、framebuffer/他texture/CLUTと重複しないことを検査する。旧ownerが未設定または別typeの場合に、推測でこのRECTを使用しない。専用空きpageへ新規配置する案も可能だが、32byte occupancyだけでVRAM全ownerが分かるとは未証明。初回は元owner0/1の境界を検証して借りる方が監査範囲を小さくできる。

RAM枠はpacked18,691B、decoded43,136B、VRAM backup57,600B、palette1,024B、metadata/scratch/scriptで合計約121KiB以上。align・所有metadata・追加snapshotを含め**専用192KiB以内を目安**にlayoutを設計できるが、これは割当承認済みaddressではない。親の統合loaderで既存core/stateと重ならない明示ownerを定義する。

## 実装前に閉じる残り

1. 通常MAPで既存active taskが使うbank/textureを分類し、借用中の競合を止める最小guardを決める。全task常時拒否する空の実装にはしない。
2. source group2/3 metadataの参照上限とsprite0/1の実entryを確定。素材そのものはprivateのみ。
3. native本体が使うDCxx文字列/width scratch、counter、queue current8B等の完全write-setと復元順序をモデルで照合する。
4. 原decoder・task・GPU APIをstubの有無を明記して統合検証し、本人試用では通常MAP可視性/数字/gauge/退役/元結果一回適用を確認する。
