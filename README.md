> **完成・本人受入：v015。** 本人 `1793658498.628359`「とても良くなった。受け入れ完了とする」により追加改修を終了。[受入記録](docs/V015_USER_ACCEPTANCE_20261103.json)。配布済ZIP・CHD・ソースZIPは変更しない。以下のv013受入・v014不具合・v015試用時の記述は履歴であり、現在の受入状態を上書きしない。個別試験の全通過やFとの画素完全一致をこの発言から推定しない。

> **2026-11-02 更新：v014は本人試用で表示不具合が判明し未受入。v015表示修正版を配布・全読戻し確認済み。本人受入と実画面成立は未確認。** [不具合・原因と修正](docs/V014_USER_DISPLAY_FAILURE.md)／[v015の検証境界](docs/INTEGRATED_V015_TRIAL.md)。v013受入版・v014旧試用成果物は保持する。

> **新規作業（2026-11-02）：本人の追加実装指示により、F方式の戦闘準備・結果表示統一を別版v014の試用候補として実装・検証。** [要件と検証境界](docs/F_STYLE_UNIFICATION_V014.md)。下記v013の完成・受入記録と既存配布物は保持し、新候補の受入済みを意味しない。

> **完成基準：v013。本人 `1793144360.018799`「確認した。これで完成とする」により本改修を完了。配布済みCHD・名前・hashは変更しない。** [本人確認と範囲](docs/V013_USER_VALIDATION_20261027.json)。以下の旧版記録は当時の経過で、現行状態を上書きしない。

> **v009時点の訂正記録（現行は末尾のv010）**：本人 `1793094026.479499`「9にはそれらは入ってなかったよ」により、v009の戦闘skip・デモ短縮を含む全機能統合完了という扱いを撤回した。先の音楽試用への好評は保持するが、全機能受入へ拡張しない。確認済みv007を基礎に統合の起動契約を修正・再検証中。改名だけで納品しない。 以下のv009基準化記載は直前の判断経過であり、現在の全機能合格を意味しない。

# 新スーパーロボット大戦（PS1）改修

PS1版『新スーパーロボット大戦』の戦闘・育成・シナリオを維持し、**戦闘スキップ**と**8 MiB拡張RAMを利用する再読込み・再展開の削減**を検討・実装する。先行する[第3次](https://github.com/nabu1979/romhack-srw3-rebuild)・[EX](https://github.com/nabu1979/romhack-srwex-rebuild)・[第2次](https://github.com/nabu1979/romhack-srw2-rebuild)のCHD単体改修を設計・検証手順の参照元とするが、アドレス・VM命令・画像形式の一致を仮定しない。

- 完成版は配布済み[v013：演出内panel＋固有起動名](docs/INTEGRATED_V013_TRIAL.md)。既存統合機能のruntimeファイルと音楽はv012と全バイト一致。
- 外枠のダークグレー化はv012統合試用版を配布済み（[差分と保存先](docs/INTEGRATED_V012_TRIAL.md)／[要件と検証](docs/WINDOW_FRAME_RECOLOR.md)）。BGM2曲はPS1第3次の本人試聴で確定し、nativeデータ差替をv009へ統合し本人確認済み（[対応と配置](docs/BGM_REPLACEMENT_PLAN.md)）。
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

## 保管済み過去候補：v005（2026-10-27）

[v005 TEST](docs/MAP_SKIP_V005_TRIAL.md)をprivate Driveの `My Drive/Projects/romhack-srw-new/agent-work/SRW_NEW_MAP_SKIP_v005_TEST_20261027T0244`へ保存し、4part＋manifestの全再取得・ZIP/CHD hashを確認した。[配布記録](docs/MAP_SKIP_V005_DELIVERY.json)。元描画の新規投入前に所有付き表示処理を進める修正と、weapon field1の限定受理を含む。7scenarioの限定lifecycleと元queue/IRQを含むscheduler検証は通過したが、**本人の今回試験では演出省略・HP/敵味方ダメージ表示・戦闘終了を確認したが、確認画面が残る不具合があり完成版ではない**。8MiB cold boot・旧state不使用、元save保全を前提とし、停止/崩れ時は試用を止める。Colabは再開していない。[本人報告と未確認範囲](docs/V005_USER_VALIDATION_20261027.json)。追加説明では移動後攻撃のHP表示中だけ確認画面が残り、戦闘終了後は消える。反撃では残らない。全3経路やMISS等の合格へ拡張せず、自機表示前の元UI閉鎖順序を最小修正中。

## 現在の要件と位置づけ

正本は[現行要件](requirements/CURRENT_SCOPE.md)。本人の指摘を受け、[SRW3前例とv002の不足](docs/SKIP_REQUIREMENTS_REVIEW.md)を再点検した。要求する戦闘skipは、**戦闘直前の決定画面で□単押し（自機攻撃・反撃は別経路）→演出省略→元マップ兵器部品を利用したマップ上HPバー・命中結果表示→元結果確定・MAP復帰**まで。局所returnによるアニメーション省略だけでは完成ではない。演出専用の戦闘scene/asset読込み・展開・待機も省き、計算/シナリオ/結果表示に必要なloadと区別する。

- v001は本人が入力/skip不具合を報告。v002は入力候補と受付寿命を修正したが、**HPバー/命中結果表示を実装しておらず、要求不足の制御試作**。今回本人から挙動と不足の指摘を受けた。完成版・要求適合版として扱わない。
- v002の入力候補はコード上自機/反撃を区別したが、本人の実際の直前決定画面との対応は未照合。既存資料の`final`表記だけで確定したとは扱わない。
- 全143件のオフライン試験・独立review・媒体/転送hash照合は限定証拠。HP表示・全戦闘結果・通常進行の受入合格ではない。sourceと旧媒体は再現用に保持する。
- [v002媒体と配布記録](docs/RUNTIME_CHECKPOINT.md#v002修正版chdの配布検証)は履歴であり、完成版の推奨ではない。新しい試用を要件整理の代わりに依頼しない。

[追加の読込み監査](docs/SKIP_IO_REVIEW.md)：v002の有効受付なら後段の資源要求・BATTLE読込/展開・MAP再読込へ進まない根拠がある。一方、前段scenarioのcold loadは保持され、受付不成立なら通常経路へ戻る。本人の観測だけで裏読込みを確定せず、実I/O数・待ち時間は未測定と区別する。

## 前基準：v006（本人確認済み・保全）

本人が「確認した。戦闘スキップが想定通り動いた」と確認した。[原文・対象媒体・未確認範囲](docs/V006_USER_VALIDATION_20261027.json)。今回の本人確認範囲で想定通り動作したv006を前基準として保持する。現在基準は下記v009。全campaign・全経路・全特殊効果の試験完了とは広げない。v006媒体は上書きせず保全し、本人の続行指示による追加変更は下記の別source候補として扱う。

### v005で見つかった表示問題とv006の修正

移動後攻撃の確認UIがHP表示中だけ残る点は、元record0 hideと1frameの提出/退役境界を使うsource修正を保存した。[現coreの8scenarioモデル証跡](docs/POSTCOMMIT_LIFECYCLE_FINAL.json)。[v006 TESTの4分割を保存・全内容再取得確認済み](docs/MAP_SKIP_V006_TRIAL.md)。確認UI前closeと成功ownerの元MAP再構成省略を含むが、hold短縮・独自爆発前倒しではない。

本人提供の暗転中stateは、独自HP表示/復元が完了した後の元postcommit MAP再構成内だった。[state/source照合](docs/V005_DARK_PHASE_STATE_REVIEW.md)。元no-sceneは「scene省略」と「MAP再構成省略」を同じflagで対にしているが、v005は前者だけを選ぶ。global flagを書換えず、成功したskip一回のownerに限って元正規joinを使う[設計](docs/POSTCOMMIT_OWNED_JOIN_DESIGN.md)を実装し、4経路モデルと[受入表](docs/POSTCOMMIT_ACCEPTANCE.md)を保存した。元結果・撃破・報酬・シナリオを保持する方針で、上記の本人成功報告を得た。v005のUI残留・暗転観測は旧版の記録として保持し、v006の現行未解決問題とは断定しない。個別項目の試験範囲は本人報告を越えて広げない。

## v003本人試用結果（2026-10-27）

[本人報告](docs/V003_USER_FAILURE_20261027.json)：□を押せるタイミングは正しくなったが、**移動後攻撃・反撃とも通常戦闘へ進み、期待したskipは成立していない**。HP/MISS表示込み候補の受入成功ではない。入力hookの動作、receiptの維持、93での表示admissionを分離して原因調査を再開した。人工的なnormal-map fixtureのPASSを実ゲーム入場の証拠にしない。[本人RAMによる拒否点再現と修正証拠](docs/V003_ADMISSION_REPAIR_EVIDENCE.json)を保存。修正候補は本人RAMからのadmissionと限定表示回帰を通過し、[v004 TEST](docs/MAP_SKIP_V004_TRIAL.md)は媒体・Drive全part再取得検証を終え、分割納品後、本人試用では移動後攻撃・反撃・移動なし攻撃すべて通常戦闘へ遷移し、skipは成立しなかった。実画面受入は失敗。この結果を受けて原因調査を行い、下記v005では根拠を得た2点だけを修正した。

## 前基準：v007（今回の本人試用で確認済み）

本人 `1793084321.248759`「試した。全て想定通り動作している」。合体短縮・白転1回と同MAP複数skipを対象とした今回の試用範囲で受入済み。[原文・媒体・範囲](docs/V007_USER_VALIDATION_20261027.json)。cache第1段はこの範囲で完了し、読込み高速化全体の完了や実速度の計測済みを意味しない。code・媒体は変更しない。

本人 `1793078800.710699` の続行指示と追加演出指定に基づく、独立した2変更。

- **表示素材の展開再利用**：[高速化第1段](docs/CACHE_STAGE1_PLAN.md)。成功skip毎に必要な5groupのpristineを8MiB内で保持し、元入力/出力CRCとroot/世代/MAPepochを照合。cold5decode→warm0、元命令モデル全体のwarm37.4%減。**CD読込みや実待ち時間の短縮を測定した値ではない。** cache単独の統合回帰は完了、v006媒体は不変。
- **ボルテスV合体の②だけをカット**：[要件・原資源・検証](docs/VOLTES_EPISODE1_SCENE2_CUT.md)。①集合/ボルトイン音声→白転1回→③合体後表示/元MAP帰路を保持。本人 `1793081756.994129` に従い、話数/scenario/callerではなく当該演出そのものを識別する。異なる演出や対象外siteは原処理。

[現在sourceの固定hashと制限](docs/VOLTES_SCOPED_CUT_CHECKPOINT.json)。合体用graphics20表1語を追加した統合coreの限定回帰は完了。[統合候補の判断表](docs/CACHE_VOLTES_CANDIDATE_ACCEPTANCE.md)に、環境切断前の完了ケースと同sourceでの残り再実行を分離して記録した。[v007 TEST](docs/MAP_SKIP_V007_TRIAL.md)を生成し、4分割ZIP＋manifestのDrive保存・全内容読戻し・実CHD再構築hash照合を確認した。上記の本人試用成功を別証拠として記録した。全GPU/SPU条件・白転時間の厳密計測・実速度は未確認。モデル試験と本人の確認範囲を混同しない。Colab停止は維持し、次の納品も許可済み4分割ZIPを使う。

## 残作業と後回しの項目

戦闘スキップと追加2変更は今回の本人確認範囲で想定通り動作したv007を保全し、現在はv009を統合基準とする。未申告の全経路・全分類まで試験済みにはしないが、未確認項目をすべて新たな必須改修へ膨らませない。

1. **主作業：8 MiBを使う再読込み・再展開削減。** 表示素材cache第1段はv007の本人試用範囲で完了。旧MAP展開cacheは別の未配布試作で、成功skipが省くMAP再構成より残る表示素材を優先した。実時間/次MAP・中断復帰の確認、CD読込み削減は今後の範囲。
2. **BGM 2曲の置換はv009へ統合済み。** 本人選定により[25 Get The Funk Out→SRW3 Evil Machine、35 In Chains→SRW3 Intermission](docs/BGM_REPLACEMENT_PLAN.md)へ差替済み。フレーム素材は未決で後回し。
3. **検証拡大・限定対応。** [現在の受入表](docs/POSTCOMMIT_ACCEPTANCE.md)の特殊分類/未知音声child、全経路・連続利用・報酬/イベント/保存等は未確認範囲を保持する。未対応時の安全な元経路維持を、成功済みskipの失敗とは混同しない。
4. **別盤研究：Special Disc。** [両盤識別/比較](docs/ORIGINAL_BASELINE.md)から、フリーバトル等の素材・コードの転用可能性を調べる作業が残る。移植成功とは未確定。

古い[全要件版checkpoint](docs/FULL_SKIP_PROGRESS.md)やv003試作資料は再現のため保持する。現在の媒体・本人受入の正本はv009と[現行要件](requirements/CURRENT_SCOPE.md)。本人の追加指示で[拡張RAM第2段](docs/CACHE_STAGE2_PLAN.md)と上記BGM置換の調査へ着手。v007媒体は不変。

## 保存済みの調査・確認範囲

- [入力・検証一覧](docs/INPUTS.json)／[原版識別・Special比較](docs/ORIGINAL_BASELINE.md)：両盤4part/ZIP/CHD照合、track抽出、BOOT識別、音声Track2一致。素材移植成功ではない。
- [元decoderと戦闘経路](docs/NATIVE_PATHS.md)：LZB展開照合、局所return/結果反映候補。MAP表示部品の完成解析ではない。
- [MEM8診断](docs/DIAGNOSTIC_V001.md)／[本人の第1話到達](docs/USER_MEM8_VALIDATION.json)：この診断版の限定確認。skip表示完成を意味しない。
- [runtime制約](docs/RUNTIME_CHECKPOINT.md)：承認済みエミュレーターの表示環境制約を記録。今回この環境調査を再開しない。
- [未配布MAP展開cache試作](docs/MAP_DECODE_CACHE_NATIVE_CHECKS.json)：通常CD読込みを維持したnativeモデル。暖機後命令数約17.4%減、初回負担回収は再利用5回。実時間やCD読込み削減の実証ではなく、配布CHDへ未反映。これは現行の表示素材cacheとは別方式であり、その数値を新候補の効果に流用しない。

## v004追加診断state（2026-10-27）

本人から追加されたstateでは、□後に通常戦闘へ入らず進行不能との別症状が報告された。[読取り専用の状態比較](docs/V004_CAPTURED_FREEZE_20261027.json)で配布coreとBOOT/MAP hook一致、表示admission通過、取得前BACKUP待機を確認。保存瞬間はFAULTではなく、永久停止箇所の確定でもない。先の全3経路通常戦闘報告とは分けて調査した。続くv005の根拠・未確認範囲は上記リンク参照。

原因調査とsource修正は[現在の調査記録](docs/V004_RUNTIME_INVESTIGATION.md)を参照。元GPU投入後にidleを待つ設計の進行性反例と、weapon-slot field1の拒否を確認し、元fence直後の所有付きserviceと限定分類修正を限定モデルで統合検証した。本人の全3失敗・追加停止の完全な再現や実GPU成功は未証明。

### 現在の拡張RAM作業順序

[SRW3完成実装との対応表](docs/SRW3_MEMORY_REFERENCE_MATRIX.md)を判断基準に、**音楽raw cacheのNEW適応を修正統合中**。元音楽residentのpop後に再読する原経路を確認した。BOM候補は保全・配布保留、旧受入媒体v007は保全。前例→NEWの具体site/寿命/採否を照合する前に別用途の媒体へ進まない。

## v009音楽試用と全機能統合の訂正

本人の音楽試用への好評を、戦闘skip・デモ短縮まで含む全機能統合の受入へ広げた判断は撤回した。本人 `1793094026.479499`「9にはそれらは入ってなかったよ」に従い、確認済みv007を基礎として統合し直す。[不備と修正根拠](docs/V009_INTEGRATION_FAILURE.md)。

v009は末尾8,864BのBIOS readがCDの2,048B単位に合わず、仕様準拠境界で全hook未公開のまま元ゲームへ戻る。修正は末尾の明示zero padding・格納長・CRC・ISO logical sizeの統一。従来の命令と2曲データは保持する。コードが媒体に存在することと起動時に有効化することを分け、実抽出artifactで全15hook公開まで再検証する。

現在の修正候補は **v010：戦闘skip／マップ上HP・命中表示／確認UIと元撃破tailへの接続／HP素材cache／ボルテスV合体②cut／音楽raw cache／確定2曲** の一体構成。BOM単独v008は含めない。v007とv009は保全、v010は今回の本人確認範囲で統合を確認済み。現在artifactは[固定表](docs/CURRENT_INTEGRATED_BUILD.json)で区別する。

[v010修正統合版](docs/INTEGRATED_V010_TRIAL.md)を上記の一体構成で分割保存・全内容読戻し済み。保存folderは `SRW_NEW_INTEGRATED_v010_TEST_20261027T0950`。実媒体から抽出した起動処理で15hook公開を再検証した。本人 `1793095588.266409`「よし。全部入ってる」と確認したため、v010を現在の統合基準に採用する。[原文と範囲](docs/V010_USER_VALIDATION_20261027.json)。攻撃側□の受付開始と○との差は[現行入力契約](docs/PLAYER_SQUARE_ACCEPTANCE_TIMING.md)で説明し、変更はしていない。

### 現在の本人受入基準 v011
戦闘曲の準備中に攻撃側○/□を記憶し、元の最終確認で一度消費する[入力buffer候補](docs/EARLY_CONFIRMATION_BUFFER_PLAN.md)を[v011 TEST](docs/INTEGRATED_V011_TRIAL.md)として分割保存・全読戻し済み。音楽順序とSEは変更しない。本人 `1793125030.278639`「正しく動作した」によりv011を現在の統合基準とする。[確認範囲](docs/V011_USER_VALIDATION_20261027.json)。code・媒体byteは不変。

## v012本人確認と演出panel/boot ID
本人は変更済み部分を確認したが、Voltes合体演出のpanelは黄色のままと報告した。共通windowの全画面対応を完了扱いしない。[本人結果](docs/V012_USER_VALIDATION_20261027.json)／[EXを参照した固有boot ID](docs/BOOT_IDENTITY.md)。既存v012/旧saveは保持し、取り漏れの別assetを最小修正する。
