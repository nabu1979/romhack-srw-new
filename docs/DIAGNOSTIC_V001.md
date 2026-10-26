# 8 MiB有効化・受け渡し診断 v001

**診断用。戦闘スキップ・RAM cacheを実装した完成版ではない。プレイ可能性を保証しない。**

## 実装と実測

本編の元BOOTをhashで固定し、`0x80031AEC`のnative `SetMem`呼出しのdelay slotだけを変更した。

- RAM `0x80031AF0` / BOOT file `0x22F0`: `ori a0,zero,2` → `ori a0,zero,8`。
- logical dataは1 byte (`02`→`08`) のみ。Track 1全650,139,840 byteの比較では37 byte差で、残る36 byteは同じLBA 28のEDC/ECC。独立したECC計算でも照合した。
- Track 2は完全同一。CUEのtrack型・INDEX・長さを維持。元画像は変更していない。
- `tools/build_mem8_diagnostic.py`は原Track/BOOTの完全hash・命令・sectorを確認し、新しい`private/`出力だけを作る。既存出力や未知の原版を拒否する。

同一のPCSX-Redux build497、ユーザーBIOS、hostの8 MiB設定で原版と候補を比較した。各runのentryで**全944,128 byteの実読込みpayload**をexpected BOOTと照合し、disc自身の`SetMem`復帰後にゲストCPUでprobeした。probe側は`SetMem`やRAM controlを変更していない。

| | 原版 | v001候補 |
| --- | --- | --- |
| discの引数命令 | `34040002` | `34040008` |
| RAM control | `00000888` | `00000B88` |
| low/high CPU読戻し | 同値＝alias | 異値＝独立 |
| probe後のRAM全8 MiB・registers・cycle・control復元 | PASS | PASS |

これはこのruntimeでの有効化差の証明に限る。cache領域の所有、性能、他emulator、ゲーム全体の互換性は未検証。

## 媒体・往復転送の検証

`chdman 0.276`で作成し、Raw/Overall SHA1 verify成功。再抽出した両Trackはbuilderの候補Trackと全hash一致した。

| CHD | 内容 |
| --- | --- |
| 名前 | `SRW_NEW_MEM8_DIAGNOSTIC_v001.chd` |
| サイズ | 297,764,508 byte |
| SHA-256 | `8e0daa57e55f81cac09edbbb75d0d4f29cbd0f716a6f3d3f52e6ee7e0d5cba9c` |

1. dot側でZIPを4分割（各約74.4 MB、256 MiB未満）。
2. 指定private Driveへ版別の新規folderで保存。
3. **全4partをDriveから再取得**し、SHA、再結合ZIPのSHA/CRC、CHDのサイズ/SHAを確認。
4. 接続済みの[Colab notebook](https://colab.research.google.com/drive/1UwbwhAmL-KsBVamnivEf14CSEjr26fQs#scrollTo=srw-new-7)でdotが再結合。追加ログインなしで完了し、出力CHDの同じサイズ/SHAを確認。
5. Drive connectorでも結合済みfileの存在・サイズ・非共有・親folderを確認。本人のダウンロード操作自体は未観測。

[結合済み診断CHD](https://drive.google.com/file/d/10ErUPxT42B3WVCQaYOvdyoeJ3F_6slVt/view?usp=drivesdk)／[4分割package](https://drive.google.com/drive/folders/1ksfo1UxxLG3bzw2bgSRDTk4FNq1mS_J9)。注意書きも同じ出力先に保存した。原本・既存成果・共有権限は維持。

機械可読のpatch/媒体/paired実測/転送記録: [DIAGNOSTIC_V001.json](DIAGNOSTIC_V001.json)。34 unit tests、原版・候補の独立レビュー、媒体round-trip照合がPASS。

## 残っているゲーム側の課題

原版が現runtime条件でSPU転送完了の通知を待ち続け、黒画面となる。[通知経路の記録](RUNTIME_CHECKPOINT.md#spu完了通知の欠落)を参照。診断v001はこの問題を修正しない。

原版の正常baselineを確立してから、戦闘前の局所returnのA/B比較、packed＋pristine overlay cache、音声・イベント・連続skipを検証する。媒体・RAM mapping・往復転送の成功を、ゲーム完成の代わりに数えない。
