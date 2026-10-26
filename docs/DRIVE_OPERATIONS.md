# Google Drive単一CHD入出力 — 実行・検証規則

## 目的

CHD/BINをGitHubやチャットの添付・コネクターのサイズ上限を経由させず、所有者の非公開Driveと改修用実行環境の間で**単一ファイルのまま**受け渡す。Colabの採用は必須ではない。アップロードの成功をDrive APIの応答・サイズ・サーバー計算チェックサムで確認し、従来の分割ZIP配布と全量読み戻しを標準工程から除外する。

## 保存先（固定識別子）

- `game-images`（原本・読取専用運用）：`1NEoXeO4FuLSEcWD8dVgv7va5hpcjXcP2`
  - main: `13EUUDyqJqI-bWUStel9rpH-zDmUitwOh` — `Shin Super Robot Taisen (JP).chd`、297,583,058 B
  - special: `1QmO_wuxQWFc2CcKGiLU6dQSGXnHb4Hwx` — `Shin Super Robot Taisen - Special Disc (JP).chd`、318,490,244 B
- `agent-work`（試験・成果）：`16Yvum-_8-d_QGkbUGwy_GjLzXqJDLNQB`
- `tools/drive_chd_io.py`にこれらのIDを固定。ファイル名だけによる曖昧な検索で原本を選ばない。DriveフォルダとファイルのID・親・サイズ・アクセス状態を実行時に再確認する。

既存の`agent-work/IO_TEST_DRIVE_COPY_ORIGINAL_MAIN_20261026.chd`はDriveサーバー側複製のテスト用。保存先とサイズ・非公開状態は確認済み。**このコピーをPythonの取得／保存テスト成功と混同しない。** 既存ファイルを無断で上書き・改名・削除しない。

## dot／外部環境での開始条件

dotがクラウドのPythonを実行できても、ChatGPTのGitHub/Driveコネクターの認証がそのPythonプロセスへ渡るとは限らない。開始時に次を確かめる。

1. リポジトリの最新mainを取得し、READMEと本書と実装を確認する。実行環境はdotのクラウドコンピューター・他のPythonホスト・Colabのいずれでもよい。
2. Python 3.10以降を準備し、`google-api-python-client`と`google-auth`を導入する。作業領域には両CHD（計約616 MB）のほか、展開・生成・ハッシュ計算の余裕を確保する。展開済みBINはCHDより相当大きくなる可能性がある。
3. 実行環境に、原本を読む権限と`agent-work`へ新規作成する権限を持つGoogle認証（DriveスコープのADC）を**正規の手段で**確保する。接続済みChatGPTプラグイン認証の流用や、OAuthトークンの推測・転記を前提にしない。秘密鍵・OAuth JSON・アクセストークンをGitHub、会話、ログに載せない。
4. 最初は書込みを行わず、`inspect`でフォルダと両ディスクへのアクセス、サイズ、共有状態、チェックサム取得を確認する。ID一致、`shared=false`、`trashed=false`、原本の`canDownload=true`、成果フォルダの`canAddChildren=true`を要求し、値が欠落している場合も停止する。これはメタデータ上の事前確認であり、実際の転送成立を保証しない。実行できなければ「dotの認証が未成立」として報告して止め、Python転送に成功したとは扱わない。

```bash
python3 -m pip install google-api-python-client google-auth
# 実行環境に正式に許可されたADCがあることが前提
python3 tools/drive_chd_io.py inspect
```

`gcloud`を使う一般的な手動環境では、認証済み利用者が`gcloud auth application-default login --scopes https://www.googleapis.com/auth/drive`を行う選択肢がある。これはdot環境にその機能や認証があることを意味しない。サービスアカウントを使う場合も共有・権限の設定が別途必要。

## 処理フロー

### A. 入力取得

```bash
python3 tools/drive_chd_io.py pull --disc both --workdir /tmp/srw-new
# 本編だけ取得する場合：--disc main
# ファンディスクだけ取得する場合：--disc special
```

`get_media`によるチャンク取得。保存されたローカルファイルのサイズとハッシュ（SHA-256/MD5）を算出し、Driveが返すチェックサムと一致させる。CHDヘッダーの`MComprHD`も確認する。既存のローカル同名ファイルは破壊的に上書きしない。これは**転送照合**であり、ディスク内部の整合性・対象ゲームの版識別や実動確認は別途必要。

### B. 単一CHD出力の経路確認（必要時だけ）

```bash
python3 tools/drive_chd_io.py roundtrip --disc main --workdir /tmp/srw-new \
  --output-name IO_TEST_ROUNDTRIP_MAIN_20261026.chd
```

原本を取得した作業領域から**別名の1ファイル**として`agent-work`へresumable uploadする。初回の経路検証にのみ使い、すでに同等の転送が実証された後は毎回複製しない。書込み後、Drive `files.get`メタデータのサイズとチェックサムをローカルと比較する。Driveの保存済み全バイトを改めて取得しない。結果は`roundtrip_main_proof.json`としてローカル保存し、必要に応じて**コード・ID・hash・集約記録だけ**をrepoへ反映する。

同一名・同一内容の既存出力は照合のうえ再利用し、同一名の内容不一致やチェックサム欠落なら拒否する。新しい成果を既存ファイルへ上書きする方法は標準手順にない。

### C. 改修成果の保存

CHD生成・`chdman verify`・元入力を維持したことの確認後、必要な実動チェック対象として別名で保存する。

```bash
python3 tools/drive_chd_io.py push --input /tmp/srw-new/SRWNEW_MOD_v1.chd \
  --output-name SRWNEW_MOD_v1.chd
```

Drive APIのresumable uploadを使い、Drive上には単一CHDを新規作成する。通信チャンク8MiBはファイル分割ではない。転送完了後は**応答・保存先ID・親フォルダ・非公開・サイズ・Driveが生成したチェックサム**を再取得・照合する。可能な場合にはSHA-256とMD5の両方を、片方だけ返された場合はその値を照合する。**チェックサムがどちらも返らない場合は検証不成立**として扱い、正常終了を主張しない。

## 検証レベルの分離

| 区分 | 成功条件 | 代替できないこと |
| --- | --- | --- |
| Drive内サーバー側コピー | API成功、目的フォルダ・サイズ・非公開の確認 | Python環境の読込・書込の成立、独立した内容ハッシュ一致 |
| Drive APIを使った外部転送 | 元ファイル取得時のローカルハッシュ一致、出力のAPI成功・サイズとDrive計算チェックサム一致 | CHDの構造検査、プログラムの正常動作 |
| CHD媒体検証 | `chdman verify`、必要なBIN/CUE/track/BOOT・差分の照合 | ゲームの操作・音声・画面・イベントの正常性 |
| 実ゲーム検証 | DuckStation（必要なら8MiB設定）の実機能を試し、確認した経路を記録 | 全MAP・全戦闘分類・全端末への保証 |

MD5はGoogle側がバイナリに付ける転送整合性のチェックサム。悪意ある改変への防御証明ではない。元／改修成果の再現識別にはローカルSHA-256を記録する。Google DriveがSHA-256を返す場合はそれも照合する。異常や不一致がある場合に限り、元・先の調査と必要に応じた全量再取得を行う。

## 作業の禁止事項と失敗時の扱い

- ROM/CHD/BIN・私的抽出素材・セーブ・ステート・raw RAM・秘密情報をGitHubへ保存しない。公開共有やダウンロード用公開URLの作成で認証の問題を回避しない。
- 原本・既存成果・テストコピーの無断削除、移動、改名、上書きはしない。容量不足の場合も自動削除しない。
- ChatGPTのDriveコネクターで本編が256MiB上限により取得できなかった事実と、Google Drive APIの転送限界を混同しない。
- 認証失敗、フォルダ/元データ不一致、容量不足、サイズ/チェックサム不一致、出力名の衝突があれば停止・原因を記録する。完了と表明せず、すでに正常な原本・成果は保持する。
- インストール・準備・合成テストの成功を、外部PythonとDriveの実データ往復成功と扱わない。未試験のフリーバトル、画像キャッシュ、ゲーム実動を成功扱いしない。

## 既知の確認範囲（2026-10-26）

Drive本編・Special Discの名前・サイズ・親・非公開を確認。ChatGPTのDriveコネクターで本編の直接ダウンロードは256MiB超過のため失敗。Drive内の本編単一CHDサーバー側コピーは成功し、保存先・サイズ・権限を確認した。**外部PythonがDrive APIへ認証できるか、`pull/roundtrip/push`が実ファイルで成功するかは未確認**。dotはこの境界を最初の実行課題として扱う。

