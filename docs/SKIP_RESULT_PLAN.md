# 未配布の結果admission部品

> 現在は [全要件版](FULL_SKIP_PROGRESS.md) のsource-only residentへ結合済み。以下の「未統合」「仮単体layout」は部品単体時の説明であり、現行RAM配置は [v004結合layout](MAP_SKIP_V004_LAYOUT.json)、cold init/BOOT契約は [初期化検証](FULL_SKIP_COLD_INIT_CHECKS.json) を参照。v004のローカル媒体検証は[媒体記録](MAP_SKIP_V004_MEDIA.json)を参照。実ゲーム受入やDrive配布完了を意味しない。


2026-10-26。[MIPS生成元](../tools/skip_result_plan.py)と[限定試験](../tools/test_skip_result_plan.py)。production hook、93分岐、表示、元commit、CHDとは未接続。成功戻りだけを使って演出を省略してはいけない。

## 単体契約

aligned owned input112B（magic/count、両者HP/maxHP/ID、40B原record×2）から、別の非重複owned output40Bへ最大2件のrecipient/beforeHP/damage/classを書く。原record/unitへは書かず、最後にvalid=1を公開する。拒否時はvalid/count=0で、途中payloadを利用しない。MIPS leafはcallee-saved全registerを保ち、呼出しなし。

入力のunit IDがbyteに収まることと実unitが有効であることは別。callerは実unit-table範囲/active、関連unitへのrecipient remap、解決済みrecipientのalias無し、snapshot/context所有、buffer非aliasと範囲を別に検証する。最大HP0、HP>max、同ID、未知flags等は単体でも拒否する。

## 初期subsetとfallback

| record | 単体分類 | 限界 |
|---|---|---|
| mode0、0800set、0<=damage<beforeHP | successful（0含む） | 必要な可視表示と元font/素材は別部品。0だけではMISSを示さない |
| mode0、0800clear、damage0、killclear | not-successful | 他modeへ広げて一律MISSと呼ばない |
| mode0、0800+killset、damage=beforeHP、最終record | lethal | 撃墜/報酬は原commit所有。専用撃破演出の完成ではない |
| 連続同actor、未知flags、特殊mode、3件以上、同recipient/不正HP | 拒否 | 未対応理由を保持し、表示開始・scene bypassより前に原経路を選ぶ |

初期allowlistはbit21 visual metadata、bit18終端、bit11確率成立由来、bit10撃墜だけ。bit16..17の継続を拒否するため、この限定subsetのactorは0→1、recipientは1→0となる。全戦闘分類の対応を宣言するものではない。連続攻撃を将来扱う際はcomputed-viewのbeforeHPを表示側へ渡すABIを作り、実unitHPを一時改変しない。

## producer形fixtureとreview修正

初稿はbit21を拒否したため、通常2actor候補まで落とす可能性を独立reviewが発見した。そこで元producer801408C4..80140974を2role×target status0/1で実行し、片方recordに200000を設定すること、元postcalculate80141A34でも保持されることを確認した。visual consumer800EAFAC等が表示copyからbit21を読んで800FEB38へ転記する。元3D00のHP/EN/弾数bodyはこのrecordbitを参照しない。入力bitを改変せずplan側では向き等の高位語義を断定しないまま保全する。

5 tests PASS：参照分類とMIPSの限定matrix、0とnot-successfulの別class、致死/反撃、後半不正recordによるpartialwrite非公開、producer/postcalculate実命令fixture。callee ABI・input不変・output40B限定write・load-delayも確認。private原版が無い環境ではproducer試験はskipする。実GPU/実ゲーム、全元commit副作用同値性、実際の受付率は未確認。

## 93より前のadmissionが必要

93で既にscene読込みを飛ばした後の拒否を「原演出fallback」と呼ばない。元3Cで結果は先に計算され、3F内に動的scenario前処理がある。**その前処理後、93で分岐するより前**にsnapshot/分類/素材/所有権の全admissionを閉じる必要がある。元3D00直前にもsealed record/HP/participantsを再照合するが、不一致は既にbypass後の異常であり通常演出fallbackではない。post-93のcaller帰路と共有3D04を調べ、snapshotの不変境界を実証するまでは統合しない。

## 2026-10-27 実計算recordによる訂正

本人stateからの原3Cは`40C70`を生成した。`flags[6:4]`は効果選択fieldで、原helperの戻り0（選択効果なし）が7へ符号化される。以前の0-filled fixtureのfield0は種別1を意味し得るため通常の根拠にならなかった。現候補は**field7を厳密要求**し、0..6を未対応fallbackとする。maskへ70を足すだけの全種別許可にはしない。原record40Bを全て保存し、表示用snapshotからも70を削除しない。元scenario/visual consumerがこのfieldを使うためである。詳しくは[V003_ADMISSION_REPAIR_EVIDENCE](V003_ADMISSION_REPAIR_EVIDENCE.json)。実画面の成功を意味しない。


## 2026-10-27 weapon-slot分類の限定修正

field12..13は元weapon-slot属性+26hの下位2bitに由来し、効果field6..4とは別である。本人stateに残るfield1の結果を旧maskが拒否したため、原consumerの0/1同枝と局所native commit比較に基づき、未配布sourceでは0/1だけ受理する。2/3は拒否を維持し、recordを変更せず表示planを作る。高位の武器種類名を推測しない。[元producer/consumerと試用限界](V004_RUNTIME_INVESTIGATION.md)。
