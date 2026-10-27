# v006 TEST：確認UI閉鎖・元MAP維持handoff候補

**今回の本人試用で「確認した。戦闘スキップが想定通り動いた」と確認済み。** [原文と確認範囲](V006_USER_VALIDATION_20261027.json)。全campaign/全経路/全特殊効果の網羅的確認には広げない。 v005で本人が確認したHP/敵味方数字表示・戦闘終了を基準に、次の2点だけを変更する。

1. 自機攻撃の最終確認UIを、成功skipのHP表示開始前に元record0 hideの意味で閉じる。元描画の提出/退役を1frame以上確認し、他text recordやcallback全体は消さない。反撃の確認UIは変更しない。
2. 成功したskip一回のownerと資源返却を再確認し、元結果commit後に元no-sceneの正規joinへ進む。sceneに入らなかったのに元MAPを再構成する不整合を解消する候補。global flag1、元結果/死亡/報酬/シナリオを改変しない。

**表示holdは短縮していない。独自の爆発をHP0時点へ追加・前倒ししていない。** 元MAPを保持して元撃破tailへ渡す方法であり、今回の本人試用は想定通りとの総合報告を得たが、HP0→爆発の時間計測や暗転除去の全条件試験を個別に完了したとは扱わない。

- source接続：`f76d1b2b67ea5a58292c4c4d48a0a521f51e4ca2`
- 最終source/evidence：`de542966d3226eee6d3f70eace2d0d653df81c80`
- core SHA-256：`22e0de72c76a4aa78ef6d8d4a17c4afdae00a0e1e9dd411c6ff21124d8787b8f`
- CHD：`SRW_NEW_MAP_SKIP_v006_TEST.chd`、297,782,926 bytes
- CHD SHA-256：`c8612b8e24dd2ad142ea4b83b87b4c496da50f89f9e19c0680416b0e9a066bd8`

[全受入状況](POSTCOMMIT_ACCEPTANCE.md)を参照。4経路HP→返却→元3D00一回→正規join、同core全8scenario、386 methods集約はCPU/DMA/CLUTモデルの証拠。元撃破tailは別mixedstateでqueue33/type33入口まで到達したが、素材reader以降の3D01/撃破・報酬・後続イベント完了は未閉鎖。局所独立reviewも実GPUやgameplay保証の代わりではない。

## 分割納品と結合

**4part＋manifestのDrive保存・全byte再取得・各SHA/ZIP CRC/CHD hash照合を確認済み。** [配布記録](MAP_SKIP_V006_DELIVERY.json)、[媒体検証](MAP_SKIP_V006_MEDIA_VALIDATION.json)。媒体検証は54sectorのEDC/ECC、原ISO/audio保持、CHD verify、両track全byte再抽出一致であり、実ゲーム成功とは別。

保存先：`My Drive/Projects/romhack-srw-new/agent-work/SRW_NEW_MAP_SKIP_v006_TEST_20261027T0434`

`SRW_NEW_MAP_SKIP_v006_TEST.zip.001`～`.004` と `manifest.json` を同じフォルダへ取得。001→002→003→004の順に**バイナリ結合**してZIPを作り、そのZIPを展開する。各partを単独で展開・改名するだけでは結合にならない。ZIP内はCHD1本。manifestのparts/archive/sourceのサイズ・SHA-256を照合する。

同名ZIPのない新しいフォルダで実行する。

Windowsコマンドプロンプト：
```bat
copy /b SRW_NEW_MAP_SKIP_v006_TEST.zip.001+SRW_NEW_MAP_SKIP_v006_TEST.zip.002+SRW_NEW_MAP_SKIP_v006_TEST.zip.003+SRW_NEW_MAP_SKIP_v006_TEST.zip.004 SRW_NEW_MAP_SKIP_v006_TEST.zip
```
macOS/Linux：
```sh
cat SRW_NEW_MAP_SKIP_v006_TEST.zip.001 SRW_NEW_MAP_SKIP_v006_TEST.zip.002 SRW_NEW_MAP_SKIP_v006_TEST.zip.003 SRW_NEW_MAP_SKIP_v006_TEST.zip.004 > SRW_NEW_MAP_SKIP_v006_TEST.zip
```

Colab操作は再開しない。Drive上の単一CHD結合を主張せず、検証済み分割ファイルを納品する。

## 試用条件

- 原版・旧CHD・元メモリーカードsaveを保全する。
- **8MiB RAM設定でcold boot。旧savestate/診断用stateから起動しない。**
- 最後の攻撃決定画面で□を単押し。まず以前の移動後攻撃を1戦だけ、確認UIがHP表示前に消え、表示後通常操作へ戻るか確認する。
- 撃破する場合は、HP0→元爆発までMAPが保たれるかと待機時間を別々に確認する。今回の変更を待機時間ゼロと解釈しない。
- 移動なし/移動後/反撃、通常○、取消、連続skip、命中0/MISS/致死/報酬/後続イベントは引き続き受入対象で、今回モデルPASSだけでは合格にしない。
- 未対応条件は表示開始前に通常戦闘へ戻る。表示成功後に新joinのowner/資源検査が失効すれば元MAP再構成を残す（通常戦闘へのfallbackとは別）。
- 表示開始後の不一致はFAULTで資源を保持し、停止する可能性がある。停止・崩れなら試用を止め、成功扱いでsaveを上書きせず画面/直前操作を記録する。自動復旧は未保証。
