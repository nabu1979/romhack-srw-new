# v015 表示修正版（本人受入完了）

本人 `1793658498.628359`「とても良くなった。受け入れ完了とする」により完了。[受入記録](V015_USER_ACCEPTANCE_20261103.json)。配布物は変更しない。以下は配布時の検証・試用条件の履歴であり、本人が各条件を個別に検証したという意味ではない。

2026-11-02：修正ソースを先に保存後、媒体を再生成。Drive保存・全4part読戻し・ZIP CRC・抽出CHD hashを確認し配布済み。実画面と本人受入は未確認。中断前とcore/wrapper/CHDが同じhashで再現された。

[配布フォルダ](https://drive.google.com/drive/folders/1-cDFMdScZ4AVPyVQcsoB4HW54CCZ5v1c)／[全hash・検証記録](INTEGRATED_V015_DELIVERY.json)／[ソースcommit](https://github.com/nabu1979/romhack-srw-new/commit/56b2d0c0efb415cac64e25be8ee65d289ce0c13d)。

[本人報告と修正根拠](V014_USER_DISPLAY_FAILURE.md)。v014は未受入、v013受入版は不変。

## 試用条件

- 8 MiB RAMを有効にしてcold boot。旧版のsave stateを持ち込まない。
- Android向けZIP。接続上限により分割する場合、単一ZIPのbyte分割 `.zip.001`〜`.004` であり、raw CHD分割ではない。全4本を同じフォルダへ保存し、分割ZIP対応アプリで `.001` から展開する。
- 確認画面が上部・数値を含め完成した状態で公開されるか、初回○/□、取消・武器再選択、反撃設定、防御・回避・連戦、数字間隔・HPゲージを確認対象とする。
- 実画面未検証。原命令・モデルのPASSでF完全一致を宣言しない。

## 再現

`tools/build_f_style_candidate.py` は認証した原NEW BOOT/MAP、受入v013媒体由来profile、原F EFFECT素材からv015 core/wrapperを生成する。`tools/f_style_media.py` は原媒体から別名の試用媒体を生成する。秘密・私有素材はGit外で供給する。媒体・ZIPのhashと保存先は完成後に追記し、未生成時点で架空の配布記録を作らない。
