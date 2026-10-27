# v005 TEST：frame service・退役待機修正候補

**本人の今回試験で主要動作の部分成功、確認画面残留あり。完成版ではない。** [原文と範囲](V005_USER_VALIDATION_20261027.json)。全3経路・MISS等は未確認。 v004では本人から3経路で通常戦闘へ進む報告があり、追加stateについて進行不能の報告があり、保存時点は取得待機だった。この失敗記録を維持し、v005のモデル合格を本人試用成功に置き換えない。

- source：`723e8a80517bce75445b1a61c3be879e09b025e1`
- evidence：`ded47d8887fd03de2bb34b408da179c0a229dc23`
- core SHA-256：`74c41aeec0843ff1724c010cd865b6fa910d0f9d599890538320a42a72dc7e92`
- CHD：`SRW_NEW_MAP_SKIP_v005_TEST.chd`、297,781,267 bytes
- CHD SHA-256：`5b223111dc359c35491fa142f9021830f05e1092b8d05a4c85ad13d5ea0a90b5`

## 変更点と検証境界

元main DrawSync(0)を1回実行した後、通常描画のenqueue前に所有中の表示処理を進めるframe serviceを追加。元queue・IRQ・結果commitを偽装して完了させない。task退役と同frameのfenceを禁止し、次frame以降の確認を待つ。通常weapon selector1を元recordのまま認証し、未検証のselector2/3は引き続き拒否する。入力方式は最後の決定画面での□単押しを維持する。

[受入表](PREFENCE_ACCEPTANCE.md)、[native scheduler検証](PREFENCE_NATIVE_SCHEDULING_AUDIT.json)、[lifecycle検証](PREFENCE_LIFECYCLE_CHECKS.json)を参照。これらは媒体作成前の証拠snapshotであり、実GPU画像・可読性・全戦闘結果・後続イベントの合格を示さない。[媒体検証](MAP_SKIP_V005_MEDIA_VALIDATION.json)は両track再抽出byte一致、named ISO files、変更sector EDC/ECC、CHD SHA1、分割ZIP CRC/hashを確認したもの。ゲーム動作保証ではない。

## 配布状態と結合

**4partとmanifestのDrive保存・全内容再取得・ZIP CRC/CHD hash一致を確認済み。** [配布記録](MAP_SKIP_V005_DELIVERY.json)。 Colab結合成功や単一CHDのDrive保存を主張しない。

保存先：`My Drive/Projects/romhack-srw-new/agent-work/SRW_NEW_MAP_SKIP_v005_TEST_20261027T0244`

結合方法：

1. `SRW_NEW_MAP_SKIP_v005_TEST.zip.001`～`.004` と `manifest.json` を同じフォルダへ取得する。
2. partを**001→002→003→004の順にバイナリ結合**し、`SRW_NEW_MAP_SKIP_v005_TEST.zip` を作る。各partの個別展開・拡張子変更だけでは結合にならない。
3. 結合ZIPを展開する。収録ファイルは上記CHD 1本。manifestの `parts`、`archive`、`source` のサイズ・SHA-256を順に照合する。

Windowsコマンドプロンプト（同名ZIPがない新しい作業フォルダ）：
```bat
copy /b SRW_NEW_MAP_SKIP_v005_TEST.zip.001+SRW_NEW_MAP_SKIP_v005_TEST.zip.002+SRW_NEW_MAP_SKIP_v005_TEST.zip.003+SRW_NEW_MAP_SKIP_v005_TEST.zip.004 SRW_NEW_MAP_SKIP_v005_TEST.zip
```
macOS/Linux（同名ZIPがない新しい作業フォルダ）：
```sh
cat SRW_NEW_MAP_SKIP_v005_TEST.zip.001 SRW_NEW_MAP_SKIP_v005_TEST.zip.002 SRW_NEW_MAP_SKIP_v005_TEST.zip.003 SRW_NEW_MAP_SKIP_v005_TEST.zip.004 > SRW_NEW_MAP_SKIP_v005_TEST.zip
```

## 試用条件と停止条件

- 元メモリーカードsaveをバックアップし、原版・旧候補を残す。
- **8MiB RAM設定でcold boot。旧savestateは使用禁止。** 診断用stateも修正版起動には流用しない。
- 最後の攻撃決定画面で□を単押しする。自機攻撃と反撃は別画面。まず1戦のMAP復帰を確認し、最終的に **移動なし自機攻撃／移動後自機攻撃／反撃** の全3経路を確認する。
- 見る項目：演出戦闘に入らずMAP上でHPバー・数字・命中0／MISS等の結果が出るか、表示後に通常操作へ戻るか。通常○・取消の動作も確認対象。
- 未対応条件は表示取得前に通常戦闘へ戻す。通常戦闘への遷移だけで入力失敗とは断定しない。一方、所有開始後の不一致やGPU不確実状態は **FAULTで資源を保持し、停止する可能性がある**。
- 停止・表示崩れ時は連続操作や強制commitで先へ進めず、画面・直前操作を記録して試用を止める。成功扱いでsaveを上書きしない。自動復旧は未保証。
