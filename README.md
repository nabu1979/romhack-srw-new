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

1. 入力の全4partを取得し、番号・サイズ・SHA-256を確認する。`.001`から`.004`の順にバイナリ結合し、ZIPのCRCと展開後のCHDのサイズ・SHA-256を照合する。各partを単独のZIPとして扱わない。
2. 原本を保持した作業領域でCHDを解析・改修する。CHD内部検証、ディスク構造・版識別、差分検証を行う。
3. 成果CHDをZIPにまとめて4分割し、版を付けた別名で`agent-work`へ保存する。各part・結合ZIP・収録CHDのサイズとSHA-256を記録する。
4. 保存後は全4partをDriveから読み戻し、全内容のSHA-256一致、再結合ZIPのCRC、展開CHDのハッシュ一致を確認する。原本や既存成果を上書きしない。

転送・再結合の整合性、`chdman verify`等の媒体検証、エミュレーターでの実ゲーム確認は別々に記録する。媒体検証だけで戦闘・画面・音声・イベントの正常動作を保証しない。

## 現状（2026-10-26）

- 本編・Special Discの名前、サイズ、親フォルダ、非公開状態をDriveメタデータから確認済み。
- 現在の原本CHDはどちらもコネクターの256 MiB上限を超える。解析用の4分割入力はまだ受領していない。
- 原版識別・ディスク解析、Special Disc比較、戦闘スキップ・8 MiB最適化の実装、実ゲーム検証は未実施。

## 次に実施すること

本編・Special Discの4分割ZIPを受領し、取得・結合・展開後の整合性を確認する。その後、原版とディスク構造を識別し、本編とSpecial Discの実データ比較、戦闘スキップと8 MiB拡張RAMの利用箇所の調査を進める。
