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

今回のv004は本人 `1793064147.405409`「分割ファイルでもいいよ」に従い、検証済み4partとmanifestをそのまま納品する。Colab結合は再開せず、単一CHDのDrive保存成功は未確認のまま。これは今回の納品方法の変更であり、過去の結合結果を変更しない。[保存先・結合手順・試用条件](docs/MAP_SKIP_V004_TRIAL.md#分割版の取得と展開)を参照。

1. 入力の全4partを取得し、番号・サイズ・SHA-256を確認する。`.001`から`.004`の順にバイナリ結合し、ZIPのCRCと展開後のCHDのサイズ・SHA-256を照合する。各partを単独のZIPとして扱わない。
2. 原本を保持した作業領域でCHDを解析・改修する。CHD内部検証、ディスク構造・版識別、差分検証を行う。
3. 成果CHDをZIPにまとめて4分割し、版を付けた別名で`agent-work`へ保存する。各part・結合ZIP・収録CHDのサイズとSHA-256を記録する。
4. 保存後は全4partをDriveから読み戻し、全内容のSHA-256一致、再結合ZIPのCRC、展開CHDのハッシュ一致を確認する。原本や既存成果を上書きしない。

転送・再結合の整合性、`chdman verify`等の媒体検証、エミュレーターでの実ゲーム確認は別々に記録する。媒体検証だけで戦闘・画面・音声・イベントの正常動作を保証しない。

## 最新の試用候補（2026-10-27）

[v005 TEST](docs/MAP_SKIP_V005_TRIAL.md)をprivate Driveの `My Drive/Projects/romhack-srw-new/agent-work/SRW_NEW_MAP_SKIP_v005_TEST_20261027T0244`へ保存し、4part＋manifestの全再取得・ZIP/CHD hashを確認した。[配布記録](docs/MAP_SKIP_V005_DELIVERY.json)。元描画の新規投入前に所有付き表示処理を進める修正と、weapon field1の限定受理を含む。7scenarioの限定lifecycleと元queue/IRQを含むscheduler検証は通過したが、**本人の今回試験では演出省略・HP/敵味方ダメージ表示・戦闘終了を確認したが、確認画面が残る不具合があり完成版ではない**。8MiB cold boot・旧state不使用、元save保全を前提とし、停止/崩れ時は試用を止める。Colabは再開していない。[本人報告と未確認範囲](docs/V005_USER_VALIDATION_20261027.json)。追加説明では移動後攻撃のHP表示中だけ確認画面が残り、戦闘終了後は消える。反撃では残らない。全3経路やMISS等の合格へ拡張せず、自機表示前の元UI閉鎖順序を最小修正中。

## 現在の要件と位置づけ

正本は[現行要件](requirements/CURRENT_SCOPE.md)。本人の指摘を受け、[SRW3前例とv002の不足](docs/SKIP_REQUIREMENTS_REVIEW.md)を再点検した。要求する戦闘skipは、**戦闘直前の決定画面で□単押し（自機攻撃・反撃は別経路）→演出省略→元マップ兵器部品を利用したマップ上HPバー・命中結果表示→元結果確定・MAP復帰**まで。局所returnによるアニメーション省略だけでは完成ではない。演出専用の戦闘scene/asset読込み・展開・待機も省き、計算/シナリオ/結果表示に必要なloadと区別する。

- v001は本人が入力/skip不具合を報告。v002は入力候補と受付寿命を修正したが、**HPバー/命中結果表示を実装しておらず、要求不足の制御試作**。今回本人から挙動と不足の指摘を受けた。完成版・要求適合版として扱わない。
- v002の入力候補はコード上自機/反撃を区別したが、本人の実際の直前決定画面との対応は未照合。既存資料の`final`表記だけで確定したとは扱わない。
- 全143件のオフライン試験・独立review・媒体/転送hash照合は限定証拠。HP表示・全戦闘結果・通常進行の受入合格ではない。sourceと旧媒体は再現用に保持する。
- [v002媒体と配布記録](docs/RUNTIME_CHECKPOINT.md#v002修正版chdの配布検証)は履歴であり、完成版の推奨ではない。新しい試用を要件整理の代わりに依頼しない。

[追加の読込み監査](docs/SKIP_IO_REVIEW.md)：v002の有効受付なら後段の資源要求・BATTLE読込/展開・MAP再読込へ進まない根拠がある。一方、前段scenarioのcold loadは保持され、受付不成立なら通常経路へ戻る。本人の観測だけで裏読込みを確定せず、実I/O数・待ち時間は未測定と区別する。

## v006 TEST：確認UI閉鎖・元MAP維持候補

移動後攻撃の確認UIがHP表示中だけ残る点は、元record0 hideと1frameの提出/退役境界を使うsource修正を保存した。[現coreの8scenarioモデル証跡](docs/POSTCOMMIT_LIFECYCLE_FINAL.json)。[v006 TESTの4分割を保存・全内容再取得確認済み](docs/MAP_SKIP_V006_TRIAL.md)。確認UI前closeと成功ownerの元MAP再構成省略を含むが、hold短縮・独自爆発前倒しではない。

本人提供の暗転中stateは、独自HP表示/復元が完了した後の元postcommit MAP再構成内だった。[state/source照合](docs/V005_DARK_PHASE_STATE_REVIEW.md)。元no-sceneは「scene省略」と「MAP再構成省略」を同じflagで対にしているが、v005は前者だけを選ぶ。global flagを書換えず、成功したskip一回のownerに限って元正規joinを使う[設計](docs/POSTCOMMIT_OWNED_JOIN_DESIGN.md)を実装し、4経路モデルと[受入表](docs/POSTCOMMIT_ACCEPTANCE.md)を保存した。元結果・撃破・報酬・シナリオを保持し、HP0→爆発の完成や暗転解消をまだ主張しない。

## v003本人試用結果（2026-10-27）

[本人報告](docs/V003_USER_FAILURE_20261027.json)：□を押せるタイミングは正しくなったが、**移動後攻撃・反撃とも通常戦闘へ進み、期待したskipは成立していない**。HP/MISS表示込み候補の受入成功ではない。入力hookの動作、receiptの維持、93での表示admissionを分離して原因調査を再開した。人工的なnormal-map fixtureのPASSを実ゲーム入場の証拠にしない。[本人RAMによる拒否点再現と修正証拠](docs/V003_ADMISSION_REPAIR_EVIDENCE.json)を保存。修正候補は本人RAMからのadmissionと限定表示回帰を通過し、[v004 TEST](docs/MAP_SKIP_V004_TRIAL.md)は媒体・Drive全part再取得検証を終え、分割納品後、本人試用では移動後攻撃・反撃・移動なし攻撃すべて通常戦闘へ遷移し、skipは成立しなかった。実画面受入は失敗。この結果を受けて原因調査を行い、下記v005では根拠を得た2点だけを修正した。

## 今回の作業境界と次段階

前例・要件見直しを保存後、本人 `1793015300.055669`「進めてね」により**全受入条件を対象に実装作業を再開**した。まず元MAP兵器表示・結果ABI・task寿命・実決定入力を確定する。局所returnだけの不完全な媒体を再配布せず、本人試験を依頼する前に全受入表の達成/未確認を示す。

次に実装を進める段階では、(1)自機非移動/移動後/反撃の実決定画面と入力・計算・共有後処理・結果確定の対応、(2)『新』の元MAP兵器HP/数字/命中部品と結果形式、(3)task/metadata/palette/VRAMの所有・退役・復元、(4)表示完了後の元結果適用一回を先に確定する。未知分類は安全な元経路へ戻し、通常○、取消、連続戦闘、結果/報酬/イベント、通常UI復帰を分けて検証する。具体的な受入項目は[要件](requirements/CURRENT_SCOPE.md#再開後の実施順序)を参照。

[全要件版の現在地](docs/FULL_SKIP_PROGRESS.md)：後段の実決定入力、元MAP数字/HP＋自作MISS、資源退役/復元をsource-only候補へ結合した。限定CPUモデルでは表示から元caller/commitまで連続実行し、同一結果のHP/EN/弾数一致を確認。実GPU・入力画面・全結果/通常進行は未確認。HP/MISS込みの [v003試用候補](docs/MAP_SKIP_V003_TRIAL.md) をprivate Driveへ保存し、[配布/再結合](docs/MAP_SKIP_V003_DELIVERY.json)を検証した。完成版ではない。

## 保存済みの調査・確認範囲

- [入力・検証一覧](docs/INPUTS.json)／[原版識別・Special比較](docs/ORIGINAL_BASELINE.md)：両盤4part/ZIP/CHD照合、track抽出、BOOT識別、音声Track2一致。素材移植成功ではない。
- [元decoderと戦闘経路](docs/NATIVE_PATHS.md)：LZB展開照合、局所return/結果反映候補。MAP表示部品の完成解析ではない。
- [MEM8診断](docs/DIAGNOSTIC_V001.md)／[本人の第1話到達](docs/USER_MEM8_VALIDATION.json)：この診断版の限定確認。skip表示完成を意味しない。
- [runtime制約](docs/RUNTIME_CHECKPOINT.md)：承認済みエミュレーターの表示環境制約を記録。今回この環境調査を再開しない。
- [未配布MAP展開cache試作](docs/MAP_DECODE_CACHE_NATIVE_CHECKS.json)：通常CD読込みを維持したnativeモデル。暖機後命令数約17.4%減、初回負担回収は再利用5回。実時間やCD読込み削減の実証ではなく、配布CHDへ未反映。今回の要件見直しへcache実装を混ぜない。

## v004追加診断state（2026-10-27）

本人から追加されたstateでは、□後に通常戦闘へ入らず進行不能との別症状が報告された。[読取り専用の状態比較](docs/V004_CAPTURED_FREEZE_20261027.json)で配布coreとBOOT/MAP hook一致、表示admission通過、取得前BACKUP待機を確認。保存瞬間はFAULTではなく、永久停止箇所の確定でもない。先の全3経路通常戦闘報告とは分けて調査した。続くv005の根拠・未確認範囲は上記リンク参照。

原因調査とsource修正は[現在の調査記録](docs/V004_RUNTIME_INVESTIGATION.md)を参照。元GPU投入後にidleを待つ設計の進行性反例と、weapon-slot field1の拒否を確認し、元fence直後の所有付きserviceと限定分類修正を限定モデルで統合検証した。本人の全3失敗・追加停止の完全な再現や実GPU成功は未証明。
