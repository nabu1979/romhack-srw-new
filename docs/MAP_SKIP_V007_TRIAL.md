# v007 TEST：表示素材cache＋ボルテスV中間場面カット

**本人 `1793084321.248759`「試した。全て想定通り動作している」により今回の試用範囲で確認済み。現在基準をv007へ更新し、v006も保管する。** [本人報告と範囲](V007_USER_VALIDATION_20261027.json)。以下の手順は実施を依頼した試用対象の記録で、全項目の個別計測済みを意味しない。 変更は2点だけ。

1. 成功した戦闘skipで使うHP/数字等の表示素材5groupの展開結果を、原入力/出力CRC・root/世代/MAPepoch確認付きで再利用する。MISS加工前のpristineを独立保存。原命令モデルのwarm前処理は37.4%減だが、**実ゲーム速度や待ち時間が37.4%改善した意味ではない。CD readは変更していない。**
2. ボルテスV合体演出の②「5機が順に結合する場面」だけを省く。①集合・ボルトイン音声→白転1回→③完成形・元MAP/会話帰路を保持する。同じ演出自身を識別し、話数/scenario/callerで制限しない。異なる演出・対象外命令は元handlerへ戻す。

- sourceコード：`56273d64992dfaea5766b0bdee1310f915a338e9`
- 最終source/evidence：`dc922fd9547be7659a30e9c25c4abd47657dcd07`
- core SHA-256：`b6037bcce6d0c3d563c894a380be61cc00654c443b834bbde72c86b36257bba5`
- CHD：`SRW_NEW_MAP_SKIP_v007_TEST.chd`、297,783,637 bytes
- CHD SHA-256：`1af529fff5f9e0c714f0a43034c4a2ce03808249bcdce612d03ce0a38a437d5d`

[統合候補の判断表](CACHE_VOLTES_CANDIDATE_ACCEPTANCE.md)を参照。413集約（重複あり/1skip）、8lifecycle完了ログ、同じ固定sourceの4join＋連続cache再実行は限定モデルの証拠。実GPU/SPU・冒頭の見た目・実速度・全進行を保証しない。環境切断で検証を分割した経過も記録し、途切れたrunner全体の成功を捏造しない。

## 分割ファイル

保存先：`My Drive/Projects/romhack-srw-new/agent-work/SRW_NEW_MAP_SKIP_v007_TEST_20261027T0640`

**4part＋manifestのDrive保存・全byte再取得・ZIP CRC・実CHD再構築hash照合を確認済み。** [配布記録](MAP_SKIP_V007_DELIVERY.json)、[媒体検証](MAP_SKIP_V007_MEDIA_VALIDATION.json)。54sectorのEDC/ECC・原本逆照合・CHD verify・両track全byte roundtripは媒体整合の証拠であり、実ゲーム成功とは別。

`SRW_NEW_MAP_SKIP_v007_TEST.zip.001`～`.004` と `manifest.json` を同じフォルダへ取得。001→002→003→004の順にバイナリ結合し、ZIPを展開する。各partを単独展開したり拡張子を変えるだけでは結合にならない。ZIP内はCHD1本。manifestのparts/archive/sourceのサイズ・SHA-256を照合する。

同名ZIPのない新しいフォルダで実行する。

Windowsコマンドプロンプト：
```bat
copy /b SRW_NEW_MAP_SKIP_v007_TEST.zip.001+SRW_NEW_MAP_SKIP_v007_TEST.zip.002+SRW_NEW_MAP_SKIP_v007_TEST.zip.003+SRW_NEW_MAP_SKIP_v007_TEST.zip.004 SRW_NEW_MAP_SKIP_v007_TEST.zip
```
macOS/Linux：
```sh
cat SRW_NEW_MAP_SKIP_v007_TEST.zip.001 SRW_NEW_MAP_SKIP_v007_TEST.zip.002 SRW_NEW_MAP_SKIP_v007_TEST.zip.003 SRW_NEW_MAP_SKIP_v007_TEST.zip.004 > SRW_NEW_MAP_SKIP_v007_TEST.zip
```

Colab停止を維持し、Drive上の単一CHD結合は行わない。新配布記録はフォルダ名/ファイル名/hash/検証結果だけとし、Drive URL/IDは載せない。

## 試す順序

1. 原版・v006・元memory-card saveを保全。**8MiB有効でcold boot。旧savestate/診断用stateを読み込まない。**
2. 第1話冒頭で「5機集合→ボルトイン声→白転1回→合体後ボルテスV→元MAP/会話」を確認。中間の順次結合だけが省かれることを確認する。
3. 同じMAPで通常の直前決定□によるskipを複数回試し、HP/数字/命中結果・戦闘終了・次操作を確認する。初回coldと次回warmを区別する。実速度は別測定で、今回の体感を命令数へ換算しない。
4. 必要に応じ通常○・取消・反撃・MAP移行/中断復帰も確認する。未対応条件では原経路へ戻る。

表示開始後の不一致は従来どおり資源を保持したFAULT待機になり、停止する可能性がある。停止/描画崩れ/音声異常時は試用を止め、元saveを上書きせず画面と直前操作を記録する。自動復旧は未保証。合体側の識別/安全条件が一致しなければ元の全演出へ戻る。
