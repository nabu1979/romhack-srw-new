> **現行状態：v013本人確認済み・完成。** 本人 `1793144360.018799`「確認した。これで完成とする」。[確認記録](V013_USER_VALIDATION_20261027.json)。以下の未実施/進行中/待ち表記は各時点の技術的検証経過として保持し、追加作業の待機状態を意味しない。実測していない性能や網羅試験を合格へ変更しない。

# 外枠ダークグレー化：要件・調査開始

本人 `1793125030.278639` がv011成功を確認し、黄色/金色の外枠を落ち着いたダークグレーへ変更するよう指定。続く `1793125088.475699` の変更前後画像を視覚基準とする。画像本体はprivate保管しGitへ含めない。

## 完了条件
1. 会話、インターミッション、各種メニューの同じ外枠デザインがダークグレーになる。実際の共有asset/palette/draw経路を確認し、仮説だけで全画面への適用を宣言しない。
2. 明るいシルバー系の内線は不変。形状/厚さ/段階陰影による立体感を維持。
3. 濃紺内部、本文、顔、背景は不変。色だけを最小範囲で変更し、既存skip/HP/cache/合体短縮/音楽2曲/先行入力を維持。

## 本人見本
1080×2272の同画面2枚を比較。主な外枠色は RGB(206,206,58)/(148,148,0)/(82,82,0)/(41,33,0) から (97,102,110)/(50,55,63)/(29,34,42)/(16,21,29) へ。PS1の色量子化に合わせる場合も陰影段階を保持する。これは参考画像の比較であり、ゲームパレットの同定・共有の証明ではない。

## 調査中の具体候補
実v011 BOOTには元画像4色と一致するBGR555+bit15の4語 `9F39 8252 814A 8085` が `800B1E04..800B1E0A` に連続する。8byteの最小候補だが、当初はconsumer未確定だったが、下記の原描画と本人2state照合により限定候補を検証した。callback5/D6C64のsheet描画・palette初期化・各window利用者を追う。SRW3前例のtile/CLUT限定同定と枠外pixel不変検査を参照し、アドレス/素材は流用しない。

## 現在の固定基準
v011配布SHA `c347f9b72eb04dca909a276606f920edf7302aa954faeb50337093d297f5a834` をDrive全4part/ZIPCRC/CHD hashで復元。元dataと媒体は変更せず保持。今回のexecutorで旧作業dirが存在しなかったためrepo全379blobをGit SHA照合で復元した。v012候補は8byte配色変更とwrapper CRC期待値更新のみ。全画面実操作の網羅は未完。

## 8byte候補と確認済み範囲（18:36 UTC）
元0E00 initializer BEDB0がB0C40相対tableからpalette B1DF8を解決し512Bを共通source+E00へcopy、元CLUT uploadは行487へ送る。WN4b B0DA0のglyph slot0を共通sheetに展開する。外枠はbank0 indices6..9。本人見本をPS1 5bitへ最寄り量子化し `B58C A0E6 9484 9062`（RGB99/99/107、49/57/66、33/33/41、16/24/33）へ置換する候補を作った。残り252palette語・全glyph/geometryは不変。
原D761Cを全122glyphへ実行し、native自動bankでは18枠部品のみ変化、内線・数字/HP/EN/記号は不変。private比較PNGは元glyph出力を部品表へ配置したもので、実ゲーム画面のスクリーンショットではない。

### 尚残るconsumer条件
共通F7 9080はglyphbank自動、攻撃確認menuC action3のF7 1080は明示bank。動的本文font/queue展開とtileword最終値を原stateなしで仮定しない。共有initとdefault4record CLUTは確認したが、全intermission/menuの上書きと非枠gold文字の不存在はまだ証明していない。会話・intermission/menuの表示中stateを本人へ依頼して確認する。8byteだから全画面安全、という結論にはしない。

### 統合を維持する仕組み
新typed target profileは4語だけを戻すとaccepted v011 BOOTへ完全一致し、その後旧BGM2table契約で元MEM8へ戻ることを検証。新BOOT full-body CRCに合わせwrapperの期待値2即値だけが変わり、全core81,920B・19hook・全曲dataは不変。現generatorで旧v010/v011 wrapperも完全再生成一致。未知schema/追加byte改変は拒否。媒体計画をv011全trackと比較し、BOOT palette sector284とwrapper CRC sector276287の2sector以外は全byte同一、音声track不変。まだCHD作成・配布はしていない。

[候補検査](WINDOW_FRAME_CANDIDATE_CHECKS.json)／[native palette-glyph監査](WINDOW_FRAME_PALETTE_NATIVE_AUDIT.json)／[全CRC原命令起動モデル](WINDOW_FRAME_STRICT_NATIVE_STARTUP.json)。正常19hooks、14故障条件0hooks。これらは実画面の完了条件を代替しない。

### 攻撃側決定本文の追加限定根拠
MAP80117312→menu0C/action3→DFEEC→DA9A8(0C03)→script800B3180。AUTO解除後も、31B7..31BFはF1 base0→F4 foreground1/background0→F7 textmodeを指定し、本文は動的font rendererの色1/0を使う。この本文の色は変更4indicesではない。全122glyphについてAUTOと明示同bankの244 native callsが一致した。一方、実動的queueの変数/数値と他画面のoverrideを未取得stateで仮定しない。表示中state待ちとし、この資料だけで全画面適合や新媒体完成を宣言しない。

## 本人の2実stateによる検証（現行、19:00 UTC）
依頼に応じて渡された2stateを実スクリーンショットで識別：1は上下顔付き会話、2はインターミッション（左メニュー・見出し・中央情報・下説明）。両方の全81,920B residentと公開済み19hookはaccepted v011と完全一致した。
実source paletteとVRAM CLUT487が一致。実8bpp sheetの変更4indicesは会話6,016pixel、intermission8,384pixel。変更を含む438個の8×8cellは元枠glyphの64pixel索引と全一致（元flip許容）、不明cell0。本文/数字/顔を古いRAM tilewordから推定せず、描画後に残る実VRAMと元glyphを照合した。両framebufferで変更maskと元色が一致し、mask外に同4色pixelは0。内線・濃紺内部・文字・顔・背景はこの2画面で不変。intermission背景record3は別CLUT486である。
比較画像は保存済みnative VRAMの索引を使ったパレット差替え再構成であり、エミュレータ再開のスクリーンショットではない。親担当と実pixelを視認し、本人見本の控えめなグレーと銀内線維持を確認。未使用menu/選択状態/上書きまで実操作を網羅したとはしない。
[実state監査](WINDOW_FRAME_ACTUAL_STATES_AUDIT.json)。候補の本体8byte/CRC期待値のみを固定し、統合v012試用媒体の生成・最終検証へ進む。v011本人受入基準を保持し、新色の本人受入は未確認。

## v012媒体・配布検証
[統合試用v012](INTEGRATED_V012_TRIAL.md)を保存、全4partとmanifestをDriveから再取得し全byte・ZIP CRC・内包CHD hash一致。実CHD抽出のBOOT/coreで正常19hook公開、14故障条件0hook、元CRC命令検査に合格。CHD nativeverify・両track全byte往復・変更4110sectorのEDC/ECC、v011比較2sector以外不変を確認した。現在の本人受入基準はv011のまま、新色v012の試用結果を待つ。

## 本人確認後に判明した演出側の取り漏れ
本人 `1793139754.794579` は変更済み部分を良好としたが、Voltes合体演出panelが黄色のままと報告した。新stateではBATTLE overlay2で共通callback5/4windowrecordはinactive、BOOT4色はgrayである。前回と異なるasset paletteがsourceを上書きしており、共通BOOT4wordだけでは全対象に届いていなかった。
実descriptor32はfile2（既存境界監査より`BTT/A200_2FF.BIN`）offset2A800/packed81、decoded80199274を指し、CLUT487と一致。別配列のindex7/8だけが黄2色で、6/9は青/黒のため変更してはいけない。実quad/UVで抽出した2224pixelは両framebufferで一致し、2色だけgrayにする再構成で銀線/顔/濃紺/背景を保った。ただしこのstateの本文はまだ空であり、将来本文の色や他animation利用者は未検証。
[限定監査](BATTLE_PANEL_PALETTE_OMISSION_AUDIT.json)。元archive packed→decoded一致と他参照を確認してから最小asset差分を実装する。新媒体は未生成。実環境再作成後の既存工具復元が承認待ちのため、archive抽出と媒体処理は停止中。推測で別paletteを一括置換しない。

## 演出panelの元データ照合と最小修正（22:58 UTC）
指定工具の復元は本人 `1793141441.596979`「実行してね」により再開。公式配布hashを照合し作業領域内だけへ復元した。元archiveとv012archiveは完全一致。
`A200_2FF.BIN`のpalette129Bは元decoderで2048Bへ展開され、本人stateの全paletteと一致した。圧縮列の4literalだけを変えると復号差分はindex7/8の2語のみで、制御/参照/長さを変更せず再圧縮不要。その他2044Bと銀線/画像geometryは不変。
3つの原BTT/A*.BINの455animation rootを調べ、同じpalette・image・tilemap・frame map全hashを持つ3組（0200/0205/0206）を確認。本人の同デザイン全箇所という範囲に合わせ、3コピー合計12byteを変更する。別archiveの類似色を一括置換するものではない。
全256定義frame（非空11）を調べ、変更はpanel frame0の2224pixelだけ。顔等frames1..5と、白い『ブイトゥゲザー』『レッツ』『ボルトイン』『ボルテスV』『ファイブ』文字frames6..10は変更0。実VRAMと元image全28800B、tile/frame map全8192/2048Bも一致。3コピー×元/新の6ケースで原decoder命令の結果/入力消費/metadata/write-set/load delay照合に合格した。[元asset照合](BATTLE_PANEL_PALETTE_SOURCE_CLOSURE.json)。新媒体の実GPU再生や将来の独自palettebank上書き全てを実証したとはしない。
`tools/battle_panel_palette.py`は完全原archiveSHA、全packed/decodedSHA、12literal以外不変を要求する。`new_window_media`は既存統合媒体計画へ独立3sectorだけ追加し、他ownerとの非重複を検証する。既存BOOT/core/wrapper/曲/合体scriptは全byte不変。固有IDは[SRWNEW.EXE](BOOT_IDENTITY.md)。26局所テストと実原本に対する計画が合格し、最終媒体検証へ進む。
