# v003 MAP表示込み試用候補 — 完成版ではない

`SRW_NEW_MAP_SKIP_v003_TEST.chd`。v002のinput-only制御試作とは異なり、後段□入力・元MAP数字/HP・命中0用静止bar・自作MISS・退役復元を一つのresidentへ結合した候補。実GPU/実ゲーム確認はまだ無い。全要件の正本は[CURRENT_SCOPE](../requirements/CURRENT_SCOPE.md)。

## 保存先

[CHD](https://drive.google.com/file/d/1nBm8hGXonOjhjnlItQcM8kv_QeLnG950/view?usp=drivesdk) / [フォルダ](https://drive.google.com/drive/folders/1KOPkkY-MRlNN_uflnWY8qiHyCwkybA7A)

My Drive / Projects / romhack-srw-new / agent-work / JOINED_CHD_20261026T150130Z_045d072b。

297,780,303 B、SHA256 `6d99f78846f5e301123d3323c649eb29d5579d089e54f478dabca9ac38628bfe`。

## 試用前の保全と操作

- 元CHD、既存memory card/通常saveを保持し、試用では別copyを使う。
- 8 MiB expanded RAMを有効にしてcold boot。旧savestateは使わない。wrapperの起動名変更でemulatorのgame identityが変わる可能性があり、元cardを消去/上書きしない。
- 自機は攻撃直前の最後の決定待ち、反撃は別の最終決定待ちで、いったん□を離してから**□だけを単押し**。□後の追加○や演出開始まで長押しは仕様ではない。
- 通常○、取消、手動反撃/防御/回避選択は元処理を維持する。

## 初期subsetと拒否

初期対応はnormal mode0、異なる有効unit、元計算済み1/2record。命中/MISS/命中0と2record、同一machine二戦、自機/反撃音声子無しの帰路を限定CPUモデルで確認した。終端致死はplanner/task部品で扱うが、今回の連続commit試験では撃墜/報酬/イベントの全副作用を閉鎖していない。

特殊mode、3record以上、同recipient継続、linked recipient、未知flag・資源/描画profile・busy条件などは**表示を始める前に通常戦闘へfallback**する。実MAPでの受付/受理率は未測定で、□で通常演出へ進んでも原因を一律に入力不具合と断定しない。未対応を最終要件から削ったわけではない。

表示開始後のowner変化・GPU転送不確実などは、他ownerの復元/二重commitを避けるためownershipを保持して待機する。**実ゲームで復旧未証明、フリーズしたように止まる可能性がある。** その際に正常完了とみなさず、状況を記録して試用を中止する。常に通常経路へ安全復帰できるとの保証はない。

## 今回の確認と未確認

| 項目 | source/model | 実ゲーム |
|---|---|---|
| 自機2caller/反撃の□→receipt→93入口、通常○/取消/未release/READY0 | 接続試験。計算/preludeとMAP postdecode成功は境界fixture | 未確認 |
| 命中/MISS/命中0/2recordの元task、可視terrain/unit/shadow packet | 限定native CPU実行 | 可読性・位置・HP geometry・GPU/GTE未確認 |
| 全task退役・二段palette/VRAM返却・次戦再利用 | 明示DMA/CLUTモデルで一致、両bank guard。frame実行は固定flipbank0 | 両bank連続表示・次UI/次通常戦闘/保存未確認 |
| 自機165B3・反撃音声子無し→元3D00一回、HP/EN/弾数 | 同一record baseline一致、表示中再計算/actor/result書込なし | 反撃音声子、撃墜・報酬・イベント全経路、通常進行未確認 |
| 演出専用読込回避 | 有効93分岐は後段scene/assets/BATTLE要求へ入らない。必要scenario/元後処理は残る | CD件数・転送量・時間未測定 |
| 媒体と転送 | [媒体検証](MAP_SKIP_V003_MEDIA.json)・[4分割manifest](MAP_SKIP_V003_TRANSPORT.json)。検証結果はgameplayと別 | 正常動作の代用ではない |

入力から計算・演出・全結果までを一つの完全fixtureで通した試験ではない。入力→admissionと、受付済み93→表示→元caller/commitは別の試験。renderer37F84は `ctc2 @8004FE0C` が既存モデル境界で、実表示を描画して確認したわけではない。

本人確認では、まず自機の非移動/移動後/反撃を区別し、押した画面、□単押しで開始したか、HP/数字/MISSの見え方、MAPへの復帰を記録する。その後に通常○・取消・連続skip/通常戦闘・保存/Continue、撃墜/防御/回避・資源/報酬/イベントへ広げる。未実施を成功扱いにしない。
