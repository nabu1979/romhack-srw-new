# 新スーパーロボット大戦（PS1）改修

## 目的と対象

オリジナルの戦闘・育成・シナリオを保持したまま、戦闘スキップと8 MiB RAMを利用する再読込削減を研究・実装する。フレームとBGMの差替えは別途素材の選定後に扱う。

- 本編：`Shin Super Robot Taisen (JP).chd` — 297,583,058 bytes
- ファンディスク：`Shin Super Robot Taisen - Special Disc (JP).chd` — 318,490,244 bytes

両方とも所有者の非公開Google Drive `Projects/romhack-srw-new/game-images` に配置済み。ファンディスクもデータ形式・素材・戦闘処理の比較対象とする。収録物の本編移植可否は未検証。

## 単一CHDの受け渡し

- 元データ：`game-images`（原本は不変）
- 成果データ：`agent-work`（別名で新規保存）
- `tools/drive_chd_io.py`：任意のPython実行環境から、**Google Drive APIへ直接接続**して単一CHDを転送・検証する。Colab限定ではない。
- 使用API：`files.get(..., alt=media)`、`files.create` の resumable upload。転送は8 MiBチャンクだが、Drive上では単一ファイルのまま。
- 実行者のGoogle OAuth/ADC権限が必要。ChatGPTの接続済みDriveコネクターの認証は、このPython実行環境に自動では引き渡されない。
- 実行環境の一時ディスクへCHDを読み、処理後にDriveへ保存する。Google Drive内のコピーだけなら実行環境は不要だが、CHDバイナリの解析・改修までDriveのストレージAPIだけで完了するものではない。

```sh
python -m pip install google-api-python-client google-auth
# Google Driveにアクセス可能なApplication Default Credentialsを用意する。
# ローカル環境の例（gcloud CLIがある場合）：
# gcloud auth application-default login --scopes https://www.googleapis.com/auth/drive
python tools/drive_chd_io.py inspect
python tools/drive_chd_io.py pull --disc both --workdir /tmp/srw-new
python tools/drive_chd_io.py roundtrip --disc main --workdir /tmp/srw-new
# 完成した独自改修CHDは別名で新規保存
python tools/drive_chd_io.py push --input /tmp/srw-new/new_release.chd --output-name SRWNEW_MOD_v1.chd
```

`roundtrip`は原CHDを一時領域へ取得し、Drive側の元MD5と照合した後、別名で`agent-work`へresumable uploadする。**保存後はGoogle Driveが算出したMD5とサイズを照合し、全ファイルの読み戻しは行わない。** 転送用のchunk分割はDrive上の分割ファイルを意味しない。`push`も同じ保存検証方式を用いる。既存名を上書きせず、衝突時は拒否する。

これは意図しない転送欠損・破損の確認であり、CHDの内部構造の整合性・動作確認まで代替しない。MD5がDriveのメタデータに出ない場合は保存を検証済みと扱わず失敗にする。SHA-256はローカルで記録し、ソースや完成イメージの識別に用いる。疑義・MD5不一致があった場合だけ別途調査する。

### 2026-10-26 確認状況

- 2枚ともファイル名・サイズ・非公開配置をDriveメタデータで確認。
- ChatGPTのDriveコネクターによる本編の直接取得は **256 MiBの上限**により失敗。ストリーミングオプションでも同じ。
- Driveのサーバー側コピーにより、本編CHDを `agent-work/IO_TEST_DRIVE_COPY_ORIGINAL_MAIN_20261026.chd` へ**単一ファイルのまま複製成功**。コピーのサイズ297,583,058 bytes、所有者のみの権限、保存先を再確認。原本は変更していない。
- このコピーは**Drive内複製の検証**であり、内容SHA照合でもColab/任意Pythonからのダウンロード・再アップロード検証でもない。
- `drive_chd_io.py` はコード・構文検査まで。認証された外部Python実行環境がこのチャットのツールにはないため、実データの `roundtrip` **未実行**。

## Git管理

公開・非公開を問わずGitへROM/CHD/BIN/BIOS・抽出素材・raw RAM・認証情報を置かない。自作コード、検証手順、hash、集約結果だけを保存。元画像・既存成果物・共有権限は明示なしに上書き・変更・削除しない。
