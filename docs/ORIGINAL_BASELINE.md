# 原版識別・比較（2026-10-26）

## 取得・媒体検証

ColabでDrive上の原本をそれぞれ4分割ZIPにし、接続済みDriveからdotの作業領域へ全8partを取得した。全partのサイズ・SHA-256、結合ZIPのSHA-256とCRC、展開CHDのSHA-256が一致。両CHDの`chdman verify`でRaw SHA1・Overall SHA1が成功し、全trackを抽出した。原本・既存成果・共有設定は変更していない。

[入力・hash・Drive ID一覧](INPUTS.json)。元CHDのSHA-256はColabが読んだ元ファイルから算出し、dotで再構成したCHDと一致した値であり、外部の原版データベースでの照合を意味しない。

| 項目 | 本編 | Special Disc |
| --- | --- | --- |
| BOOT | `SLPS_005.50` | `SLPS_007.87` |
| Volume ID | `SLPS_00550` | `SLPS_00787` |
| BOOTサイズ | 946,176 B | 964,608 B |
| EXEロード先 | `0x80030000` | `0x80030000` |
| EXE開始PC | `0x80031a18` | `0x80031a18` |
| Track 1 | MODE2/2352、276,420 frame | MODE2/2352、287,872 frame |
| Track 2 | AUDIO、13,650 frame | AUDIO、13,650 frame |

Track 2は両盤で全32,104,800 BのSHA-256が一致。INDEX 00からINDEX 01までの150 frameを残している。ISOにはTrack 1外の`NULL.DA`が登録されるため、これをForm1データファイルとして誤抽出しない。

## Special Discとの実比較

[ファイル単位の比較一覧](FILE_COMPARISON.json)。共通名69ファイルのうち56が一致、12が相違、`NULL.DA`はTrack 1外として別扱い。BOOT名が異なるため、実行ファイルは別途比較対象とする。

- 一致：全`MAP/*`、全`MWA/*`、`BTT/A000_0FF.BIN`、`BTT/A100_1FF.BIN`、`BTT/BTTBG.BIN`、`BTT/UNTDATA.BIN`、`BGM_VAB.BIN`、`SE_SEQ.BIN`、`SE_VAB.BIN`、`VCE/XA0.STR`〜`XA7.STR`など。
- 相違：3本のLZB、`BGM_SEQ.BIN`、`BTT/A200_2FF.BIN`、`BTT/BTTMES.BIN`、辞典2本、`SBDATA.BIN`、`SCEDATA.BIN`、`MOV/BAM_S.STR`、`SYSTEM.CNF`。
- Specialのみ：`MOV/SRX_MOV.STR`（20,578,304 B）。`BTT/A200_2FF.BIN`も1,361,920 Bから4,221,469 Bへ拡大している。
- **`BTT/BTTMES.BIN`は同サイズでも内容が異なる。** 名前やサイズだけで同一素材と判断しない。

通常Form1ファイルはISO上の長さの論理データを比較。XA/Form2はsectorの形式・subheader・全payloadを保持した正規化hashで比較し、配置LBAに依存するraw addressとEDC/ECCを除く。音声・動画を2048 B/sectorだけに切り詰めた比較ではない。

この一致は共有資源の範囲を絞る根拠になるが、コードの呼出し関係や移植後の正常動作までは証明しない。Specialのフリーバトル、追加資源の意味、移植可能性は引き続き実コードと実動で確認する。

## 次の解析対象と確認境界

`BATTLE.LZB`・`MAP.LZB`・`MOVIE.LZB`の展開処理とロード先を、BOOT内の呼出しから特定する。戦闘スキップでは結果計算・消費・報酬・後処理を残す経路を確認する。8 MiB利用では読み込みの重複だけでなく、初回／再利用、書換え、非同期寿命、戦闘skip併用を別々に検証する。

ここまでで確認したのは入力転送、CHD内部整合、ISO/BOOT識別とファイル比較。**ゲーム起動・戦闘スキップ・8 MiB改修・Special機能移植・改修成果のColab再結合はまだ未検証。** 全sectorのEDC/ECC網羅検査も未実施。

## ローカル再現

```sh
chdman verify -i original.chd
chdman extractcd -i original.chd -o private/disc/original.cue -sb
python3 tools/inspect_disc.py 'private/disc/original (Track 1).bin' private/identity
python3 -m unittest discover -s tools -v
```

出力先は新規のprivateディレクトリを指定する。`inspect_disc.py`は標準Mode2/Form1のsector・ISO・BOOT形式を検査し、私的作業領域にBOOTを抽出する。これはCHD verifyや実動試験の代替ではない。
