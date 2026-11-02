> **履歴資料：v014は本人報告の表示不具合により未受入。** [訂正記録](V014_USER_DISPLAY_FAILURE.md)。v014の再現はsource commit `3a851087feeba1544fbf050bb3814ea4b4afac94` を使う。最新mainのbuilderはv015修正作業用。

# v014 F方式統一：実画面未確認の試用候補

本人の追加実装指示に基づくv013からの別版。v013の完成・受入と元配布ファイルを保持する。**この候補を完成版・Fとの実画面完全一致確認済みとは扱わない。**

## 変更

- 攻撃側をBGM等の共通準備→最終確認画面→○／□受付へ変更。同曲省略は維持。
- 敵側は元の準備先行を維持し、反撃・防御・回避の設定変更と最終開始を分離。非zero設定行を□で即戦闘開始する変更はしない。
- F06原数字・ゲージ素材、数字の跳ね・子生成・保持、24段階ゲージ、signal同期、MISSをNEW原graphics engineへ移植。NEWの数字／ゲージ共有scratchを専用script中だけ分離する。
- 原戦闘計算・確定・資源・報酬・イベントへの接続、既存音楽2曲・音源cache・枠・別panel・Voltes短縮・固有boot名を保持する。

## 起動・試用

8MiB拡張RAM設定で**新媒体をcold boot**し、通常のメモリーカードから進める。旧savestateはRAMとhookを旧版へ戻すため、新候補の確認には使わない。元媒体・カード・stateは削除や改名をしない。

通常攻撃／移動後攻撃、初回○／□、取消・武器再選択、連続戦闘、敵攻撃時の反撃・防御・回避、MISS／0damage／撃破を確認対象とする。表示後の通常メニューと次戦、音声・資源・報酬・後続イベントも確認する。

## 検証の区別

コード・原命令モデル・素材一致・媒体／転送整合と実ゲームは別。実行環境で画面表示に必要なlocal socket作成が禁止されており、DuckStation実画面・音声の確認は未実施。この制限を明示した試用配布について本人が了承したが、機能省略や完成受入ではない。

計算済recordから表示→原commitの有限モデルは、入力から原命中計算を含む全ゲーム試験ではない。防御／回避の実選択から原計算を経て採取した専用fixtureは未所持で、汎用hit/MISSの成功をその受入へ拡張しない。

[要件・実装・再現](F_STYLE_UNIFICATION_V014.md)。[検証情報](V014_VALIDATION.json)。CHD SHA256 `382ec2f847f6bdf1ff2aab7bd44d95d1f140065e43d7699be0fcd5eaf8287881`。[配布folder](https://drive.google.com/drive/folders/1V-QT5ULoCN7Xxzq6jUaBlLYgzMvdTCbC)／[配布記録](INTEGRATED_V014_DELIVERY.json)。全4partをDriveから再取得し、結合ZIP CRCと収録CHD SHA256まで一致確認済み。再現source ZIPも同folderへ保存。

## 配布形式

現行READMEの承認済み形式と同じ、**単一ZIPをbyteで4分割した** `.zip.001`〜`.zip.004`。raw CHDの分割ではない。4つを番号順に結合してZIPを開き、CHDを展開する。単体の通常ZIPと取り違えない。各part単独では展開できない。配布folderのmanifestにはpart・結合ZIP・CHDそれぞれのhashを含める。
