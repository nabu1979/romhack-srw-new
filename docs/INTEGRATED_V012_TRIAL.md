# v012 統合試用版：外枠のダークグレー化

本人確認済みv011に外枠4色の変更だけを加えた一つのCHD。戦闘skip/HP表示、合体短縮、素材・音楽cache、2曲差替、先行決定入力を保持する。本人は変更済み部分を確認済み。ただし別素材の合体panelに取り漏れがあり、[v013](INTEGRATED_V013_TRIAL.md)で修正。全画面合格とはしない。

## 保存先
`My Drive/Projects/romhack-srw-new/agent-work/SRW_NEW_INTEGRATED_v012_TEST_20261027T1900`

`SRW_NEW_INTEGRATED_v012_TEST.zip.001`〜`.004` と `manifest.json`。順結合したZIP内は `SRW_NEW_INTEGRATED_v012_TEST.chd`。

## 今回の確認対象
会話、インターミッション、普段使用する同じデザインのメニューの外枠が控えめなダークグレーになり、銀の内線、文字、顔、背景が元のままであること。

[配布hash・検証](INTEGRATED_V012_DELIVERY.json)／[2実stateの照合](WINDOW_FRAME_ACTUAL_STATES_AUDIT.json)。2画面は実VRAMのパレット再構成で確認したが、新媒体をエミュレータで再開した結果ではない。未使用画面まで網羅したとはしない。起動・旧state・元saveの扱いは従来の統合試用条件を継承する。
