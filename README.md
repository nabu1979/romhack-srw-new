# 新スーパーロボット大戦（PS1）改修

PS1版『新スーパーロボット大戦』の戦闘・育成・シナリオを維持し、**戦闘スキップ**と**8 MiB拡張RAMを利用する再読込み・再展開の削減**を検討・実装する。先行する[第3次](https://github.com/nabu1979/romhack-srw3-rebuild)・[EX](https://github.com/nabu1979/romhack-srwex-rebuild)・[第2次](https://github.com/nabu1979/romhack-srw2-rebuild)のCHD単体改修を設計・検証手順の参照元とするが、アドレス・VM命令・画像形式の一致を仮定しない。

- フレームとBGMの差し替えは素材を別途選定した後に扱う。現時点の作業をその選定で止めない。
- Special Disc（ファンディスク）も解析対象。フリーバトル等を含む収録データと本編を比較し、素材・コードの移植可能性を**実データで検証する**。流用できると確定したわけではない。
- 第3次の正規化画像常駐は実装・試作まで進んだが、実ゲームで不具合があり完成版では不採用。『新』で自動的に成功するとみなさない。初回読込み、繰返し利用、実画面、VRAM/GPU/非同期寿命、戦闘skipとの併用を区別する。

## 原版・作業場所

| 用途 | Google Drive（非公開） | 内容 |
| --- | --- | --- |
| 原本 | [Projects/romhack-srw-new/game-images](https://drive.google.com/drive/folders/1NEoXeO4FuLSEcWD8dVgv7va5hpcjXcP2) | 本編 `Shin Super Robot Taisen (JP).chd`（297,583,058 B）、Special Disc `Shin Super Robot Taisen - Special Disc (JP).chd`（318,490,244 B） |
| 作業・成果 | [Projects/romhack-srw-new/agent-work](https://drive.google.com/drive/folders/16Yvum-_8-d_QGkbUGwy_GjLzXqJDLNQB) | 診断用・改修済みの**単一CHD**および検証結果。既存ファイルは保存し、版ごとに別名とする |

CHD/BIN/BIOS・抽出素材・セーブ・生RAM・認証情報はGitに保存しない。原本、既存成果、Drive共有権限を暗黙に変更・削除しない。

## Drive入出力の正式運用

**ファイルの分割・結合と、アップロード後の全量再ダウンロードを標準手順から外す。** Colabに限定せず、Driveへの認証を持つ任意のPython実行環境で `tools/drive_chd_io.py` を動かす。

1. `game-images`からCHDを単一ファイルのまま取得し、ローカル作業領域で解析・改修する。元ファイルのサイズとDriveのチェックサムを照合する。
2. 新しい名前の単一CHDを、Drive APIのresumable uploadで`agent-work`へ保存する。送信をチャンクに分けてもDrive上のファイルは1本。
3. 完了応答後、**Drive側のファイルサイズとチェックサム（SHA-256が返ればそれを優先し、MD5にも対応）**をローカル値と突き合わせる。全量読み戻しは通常行わず、不一致・異常時だけ追加調査する。
4. 転送整合性、CHD内部の整合性（`chdman verify`等）、エミュレーター上の実動確認を**別の検証項目**として記録する。

Drive APIは保管先であり、CHD内部を直接編集する計算環境ではない。ローカル作業領域はdotのクラウドコンピューター、Colab、その他の実行環境でよい。**dotがPythonを動かせることと、そのプロセスがGoogle Driveに認証済みであることは別**。ChatGPTのDrive接続認証がADC/OAuthとして自動的に引き継がれるとは仮定しない。まず`inspect`で実行環境・権限を確認する。

実行例と停止・検証条件は **[docs/DRIVE_OPERATIONS.md](docs/DRIVE_OPERATIONS.md)** が正本。転送ツール：[`tools/drive_chd_io.py`](tools/drive_chd_io.py)。

## 現状（2026-10-26）

- 本編・Special Discの**名前、サイズ、親フォルダ、非公開状態**をDriveメタデータから確認。
- ChatGPTのDriveコネクター経由の本編取得は256 MiB上限で失敗。これはDrive APIそのものの上限ではなく、試したコネクター経路の制限。
- **Driveサーバー側コピーは成功**：本編297,583,058 Bを`agent-work/IO_TEST_DRIVE_COPY_ORIGINAL_MAIN_20261026.chd`へ単一ファイルで作成し、保存先・サイズ・非公開を確認。元ファイルは不変。これはコピー試験であり、内容ハッシュの独立照合やPython経由の往復ではない。試験コピーは明示承認なく削除しない。
- Pythonコードの構文・ローカル単体テストは可能だが、**認証済みの外部Python環境での`pull`・`roundtrip`・`push`は未実行**。実行結果が確認されるまで、dot経由の転送成立・CHD解析成立・ゲーム実動成立とは記録しない。
- dotクラウドで`inspect`を試行した結果、依存パッケージ不足でDrive要求前に停止。標準ADCの設定も確認できず、Colabブラウザーもログイン前。認証待ちの間に確認状態の欠落を許す不備とローカルファイル競合時の誤改名を修正し、オフライン19テストを通過した。詳細は[実行チェックポイント](docs/IO_CHECKPOINT_20261026.md)。

## 次に実施すること

まず、dot側の利用可能な実行環境でDrive API認証と`inspect`を確認する。成立すれば本編・Special Discを単一CHDとして取得し、原版識別・CHD/ディスク構造を解析する。外部実行環境のDrive認証が不成立なら、接続済みDriveでの**サーバー側コピーだけが確認済み**であることを明示し、無許可の認証情報要求や公開共有による迂回はしない。これらができるまで完了扱いにしない。

