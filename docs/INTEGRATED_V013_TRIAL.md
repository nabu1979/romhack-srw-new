# v013 本人確認済み完成版：演出内の枠と固有起動名

本人 `1793144360.018799`「確認した。これで完成とする」により完了。[確認範囲](V013_USER_VALIDATION_20261027.json)。TESTを含む配布名・媒体bytesは変更せず、この配布物を完成版とする。

v012の別素材だったBATTLE/ボルテス合体panelをダークグレー化。同一部品を持つ3箇所の2色、計12バイトだけを変更した。銀の内線・顔・背景を保持し、定義済み全256frame（非空11）の走査で「ボルトイン」等の文字部品は変更色を使わないことを確認した。実stateのVRAM再構成と原decoder実行モデルによる確認で、新媒体の実画面確認ではない。

起動名をEXの8.3形式前例に合わせて `SRWNEW.EXE`、派生識別子を `SRWNEWEXE` に変更。wrapper/core、戦闘skip・HP表示、合体短縮、素材/音楽cache、2曲差替、先行決定入力はv012と全バイト一致。実媒体の差はroot/CNFとpalette3sectorだけ。

## 保存先
`My Drive/Projects/romhack-srw-new/agent-work/SRW_NEW_INTEGRATED_v013_TEST_20261027T2300`

`SRW_NEW_INTEGRATED_v013_TEST.zip.001`〜`.004` と `manifest.json`。順結合ZIP内は `SRW_NEW_INTEGRATED_v013_TEST.chd`。

## 配布時の確認対象と識別子の注意
- 合体演出panelの外枠が灰色、銀の内線と顔・文字が元のままであること。
- 新しい識別子のため、エミュレータのゲーム別8MiB設定・メモリーカード選択が以前の設定を自動継承しない場合がある。元カード/旧CHDは残し、必要なら同じカードを選択する。ユーザーのsave/state名をこちらで変更していない。旧stateで新媒体の起動を代用しない。

[配布hashと検証](INTEGRATED_V013_DELIVERY.json)／[palette原素材の照合](BATTLE_PANEL_PALETTE_SOURCE_CLOSURE.json)／[識別子の前例と影響](BOOT_IDENTITY.md)。実媒体抽出後の19hook/14失敗時0hook・CRC、CHD検証・両track往復一致は確認済み。その後本人がv013を確認し完成とした。本人の包括的な報告を、個別save移行・全画面/全campaign・全音声の網羅試験へ広げない。
