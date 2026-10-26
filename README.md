# 新スーパーロボット大戦（PS1）改修

PS1版『新スーパーロボット大戦』の戦闘・育成・シナリオを維持し、**戦闘スキップ**と**8 MiB拡張RAMを利用する再読込み・再展開の削減**を検討・実装する。先行する[第3次](https://github.com/nabu1979/romhack-srw3-rebuild)・[EX](https://github.com/nabu1979/romhack-srwex-rebuild)・[第2次](https://github.com/nabu1979/romhack-srw2-rebuild)のCHD単体改修を設計・検証手順の参照元とするが、アドレス・VM命令・画像形式の一致を仮定しない。

- フレームとBGMの差し替えは素材を別途選定した後に扱う。現時点の作業をその選定で止めない。
- Special Disc（ファンディスク）も解析対象。フリーバトル等を含む収録データと本編を比較し、素材・コードの移植可能性を**実データで検証する**。流用できると確定したわけではない。
- 第3次の正規化画像常駐は実装・試作まで進んだが、実ゲームで不具合があり完成版では不採用。『新』で自動的に成功するとみなさない。初回読込み、繰返し利用、実画面、VRAM/GPU/非同期寿命、戦闘skipとの併用を区別する。

## 原版・作業場所

| 用途 | Google Drive（非公開） | 内容 |
| --- | --- | --- |
| 原本 | [Projects/romhack-srw-new/game-images](https://drive.google.com/drive/folders/1NEoXeO4FuLSEcWD8dVgv7va5hpcjXcP2) | [本編](https://drive.google.com/file/d/13EUUDyqJqI-bWUStel9rpH-zDmUitwOh/view) `Shin Super Robot Taisen (JP).chd`（297,583,058 B）、[Special Disc](https://drive.google.com/file/d/1QmO_wuxQWFc2CcKGiLU6dQSGXnHb4Hwx/view) `Shin Super Robot Taisen - Special Disc (JP).chd`（318,490,244 B） |
| 作業・成果 | [Projects/romhack-srw-new/agent-work](https://drive.google.com/drive/folders/16Yvum-_8-d_QGkbUGwy_GjLzXqJDLNQB) | 改修CHDの4分割ZIP、ハッシュ一覧、検証結果。既存ファイルを保存し、版ごとに別名とする |

CHD/BIN/BIOS・抽出素材・セーブ・生RAM・認証情報はGitに保存しない。原本、既存成果、Drive共有権限を暗黙に変更・削除しない。

## 分割ファイルの受け渡し

第3次・EXと同様、**ZIPを4分割した `.zip.001` ～ `.zip.004`** を接続済みDriveで受け渡す。各partはコネクターの上限256 MiB未満とし、本編とSpecial Discは別の組にする。

**dotがColabを操作してDrive上の原本を分割し、dotの作業環境で取得・改修する。改修成果も分割してDriveへ保存し、Colabで再結合したCHDを本人がダウンロードする。** [作業ノートブック](https://colab.research.google.com/drive/1UwbwhAmL-KsBVamnivEf14CSEjr26fQs)。必要なログイン・アクセス許可は、その時点の確認に従う。

1. 入力の全4partを取得し、番号・サイズ・SHA-256を確認する。`.001`から`.004`の順にバイナリ結合し、ZIPのCRCと展開後のCHDのサイズ・SHA-256を照合する。各partを単独のZIPとして扱わない。
2. 原本を保持した作業領域でCHDを解析・改修する。CHD内部検証、ディスク構造・版識別、差分検証を行う。
3. 成果CHDをZIPにまとめて4分割し、版を付けた別名で`agent-work`へ保存する。各part・結合ZIP・収録CHDのサイズとSHA-256を記録する。
4. 保存後は全4partをDriveから読み戻し、全内容のSHA-256一致、再結合ZIPのCRC、展開CHDのハッシュ一致を確認する。原本や既存成果を上書きしない。

転送・再結合の整合性、`chdman verify`等の媒体検証、エミュレーターでの実ゲーム確認は別々に記録する。媒体検証だけで戦闘・画面・音声・イベントの正常動作を保証しない。

## 現状（2026-10-26）

- 本編・Special DiscともColabで4分割ZIPを作成し、dot側へ全8partを取得済み。全part・結合ZIP・展開CHDのSHA-256とZIP CRCが一致した。
- 両CHDの内部verifyと全track抽出が成功。本編BOOTは`SLPS_005.50`、Specialは`SLPS_007.87`。両盤の音声Track 2は全byteのhashが一致。
- 共通名69ファイル中56が一致、12が相違、1がTrack 1外。Specialの追加動画と拡大資源を実データで確認した。これは機能移植の成功ではない。
- [入力・検証一覧](docs/INPUTS.json)／[原版識別・Special比較](docs/ORIGINAL_BASELINE.md)。原本・既存成果は保持。
- 6種のLZBを展開し、各盤の元decoder命令を使った限定CPUモデルとの全byte一致を確認。[戦闘return・overlay cache候補と検証範囲](docs/NATIVE_PATHS.md)。
- [8 MiB診断候補v001](docs/DIAGNOSTIC_V001.md)を実装。1 byteの引数変更による原版alias／候補独立の差を、同条件のエミュレーターのゲストCPUで確認した。媒体verify・全Track round-trip・34 unit tests・独立レビューPASS。
- 診断CHDの4分割Drive保存→全part再取得・hash/CRC確認→Colab再結合まで成功。**診断版であり戦闘skip/cache完成版ではない。本人からこの診断CHDで第1話へ進めたとの報告あり（[確認範囲](docs/USER_MEM8_VALIDATION.json)）。**
- [原版runtimeの未解決事項](docs/RUNTIME_CHECKPOINT.md#spu完了通知の欠落)は、先行DMA error状態の後にSPU DMA完了通知が届かず待機すること。戦闘skip・cache・プレイ可能性は未検証。cache契約の合成モデルを追加し、契約モデル11 tests PASS（実runtime hookではない）。さらに[1 byte強制return診断](docs/NATIVE_PATHS.md#5-局所returnの1-byte診断候補実ゲーム未検証)のprivate BOOT候補を生成し全53 tests PASS。選択式skip・CHD完成版ではない。

## 次に実施すること

限定したDICR因果診断ではnative SPU完了通知と待機脱出を確認したが、無改変原版の正常baselineは未成立。承認済みDuckStation/Xvfbは取得・hash検証済みだが、現sandboxのlocal socket禁止で仮想画面を起動できず、原版比較はblocked。その上で通常戦闘scriptの局所returnのA/B比較、予約領域を明確にしたpacked＋pristine overlay cache、音声・報酬・イベント・連続skipを検証する。ゲームの待機や結果反映を根拠なく迂回しない。

## 最新試用版

[単押し修正版v002の配布・確認範囲](docs/RUNTIME_CHECKPOINT.md#v002修正版chdの配布検証)。v001の本人報告「移動後の攻撃が□で開始できない」「反撃は開始するがskipされない」を受け、入力経路と受付の寿命管理を修正した。全143件のオフライン試験と独立レビュー成功。**v002の実ゲーム試用は未確認**であり、オフライン合格を戦闘結果・通常進行の保証とは扱わない。8MB有効・コールドブート、旧savestate不使用。cacheは未搭載。

単押し版の配布後、[MAP展開cacheの未配布試作](docs/MAP_DECODE_CACHE_NATIVE_CHECKS.json)も追加した。通常CD読込みは維持し、nativeモデルで再利用時のCPU命令数は約17.4%減、初回負担の回収は再利用5回。実時間やCD読込み削減の実証ではない。配布済みCHDへの反映はしていない。
