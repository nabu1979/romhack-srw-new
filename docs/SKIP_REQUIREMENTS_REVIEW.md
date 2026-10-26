# 戦闘skipの前例・要求・v002不足の再点検

確認日：2026-10-26。本人 `1793013184.413899` の「SRW3の挙動を参考」「戦闘直前の決定□」「自機攻撃/反撃で別画面」「HPバー・命中結果をマップ兵器部品で表示」、続く `1793013278.233019` の「まず前例を読みrepoを見直す」を反映する。今回の作業は文書見直しだけ。実装/媒体生成はしない。

## 固定して読み直した正本

- SRW3 main **`6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45`**。
- NEW監査開始時 main **`28ca188350d9bac1822132f4fa653512713e88db`**。下記NEW行番号はこのcommitに固定し、今後の文書編集後の番号と混同しない。
- SRW3完成選択版は `analysis/ps1-ui/battle-skip/chd-native-resumption/{resident,display}`。過去のhost/Linux/Android prototypeを完成CHDと取り違えない。root READMEの本人確認と、部品READMEの当時のmodel-only制約を分けて読む。

## 見直しの責任

本人は先行SRW3を参照元として示しており、repoにも必要な設計・移植手順があった。問題は本人の説明不足ではなく、dotが前例を十分に読み、表示・結果確定までを要件化せず、局所returnと入力修正を先行させたこと。以下の不足はその実装・検証範囲の取り違えとして記録する。

## 要求と不足

| 要求 | 前例・既存の根拠 | NEW v002の状態 / 不足 |
|---|---|---|
| 戦闘直前の決定で□単押し。自機/移動後/反撃の画面を区別 | SRW3 [resident README:53–73](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/ps1-ui/battle-skip/chd-native-resumption/resident/README.md#L53-L73)、[input_pair_native.py:21–41](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/ps1-ui/battle-skip/chd-native-resumption/resident/input_pair_native.py#L21-L41)。別caller/別prompt/menuと全prefix、release→fresh mapped□を照合 | [skip_single_press_v2.py:152–214](https://github.com/nabu1979/romhack-srw-new/blob/28ca188350d9bac1822132f4fa653512713e88db/tools/skip_single_press_v2.py#L152-L214) は反撃候補0E/IP174D5と自機候補21/IP173FBを区別。ただし実際の画面と本人の直前決定画面を照合した証拠がない。コード中の`final`という名称だけで適合を断言していた |
| マップ上HPバー・命中結果。元マップ兵器部品の再利用 | SRW3 [display README:7–21](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/ps1-ui/battle-skip/chd-native-resumption/display/README.md#L7-L21)、[native_display.py:61–103](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/ps1-ui/battle-skip/chd-native-resumption/display/native_display.py#L61-L103)。元gauge/number/hit-zero root、renderer/task/paletteを再利用 | **未実装**。[v002:130–139](https://github.com/nabu1979/romhack-srw-new/blob/28ca188350d9bac1822132f4fa653512713e88db/tools/skip_single_press_v2.py#L130-L139) は受付を消費して元return80074048へ進むだけ。新しい表示開始・表示待機・復元処理はない。NEWのMAP兵器表示部品のアドレス/ABI/素材rootの確定資料も確認できない |
| 計算→共有後処理→表示→結果確定。元計算/資源/報酬は一回だけ | SRW3 [移植手順:8–11](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/ps1-ui/battle-skip/chd-native-resumption/PORTING_PROCEDURE.md#L8-L11)、[commit_wrapper.py:21–41](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/ps1-ui/battle-skip/chd-native-resumption/resident/commit_wrapper.py#L21-L41)。表示終了まで元VM wait、消費後に元commit一回 | NEW [NATIVE_PATHS:29–45](https://github.com/nabu1979/romhack-srw-new/blob/28ca188350d9bac1822132f4fa653512713e88db/docs/NATIVE_PATHS.md#L29-L45) は計算3C、演出3F、結果3D00と報酬候補の静的根拠のみ。元結果適用は保持する意図だが、表示とcanonical commitの統合・全結果同値性は未検証 |
| 非同期表示を安全に退役・復元し通常UIへ戻す | SRW3 [native_display.py:39–58/95–108](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/ps1-ui/battle-skip/chd-native-resumption/display/native_display.py#L39-L108)。所有確認、元結果不変、pool2560B/metadata1326B退避復元、次frame待ち | v002はVM受付の世代/prefixを扱うだけ。描画task/callback/VRAM lease、元window packet復元、表示完了待ちは未実装。拡張RAMがあるだけではこの安全性を満たさない |
| 要求全体の受入基準と証拠 | SRW3 requirements/CURRENT_SCOPE は□/数字HP/元結果確定/MAP復帰を一体要件化 | NEW [README:3/42–50](https://github.com/nabu1979/romhack-srw-new/blob/28ca188350d9bac1822132f4fa653512713e88db/README.md#L42-L50) は先行参照を掲げた一方、次工程が局所return/cache中心。143テストは既存局所機能・媒体・cacheモデル等を含む総数で、HP表示受入試験ではない。v002は**要求不足の制御試作**として明示し直す |

## SRW3から持ち込むのは設計・検証の分解

元入力、計算、演出分岐、共有後処理、結果確定を区別し、表示を計算/適用から独立させる。部品の所有と退役を証明してから元commitへ戻す。[移植手順:16–23/36–38](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/ps1-ui/battle-skip/chd-native-resumption/PORTING_PROCEDURE.md#L16-L38) は別titleでの入力/計算/結果layout/recipient/task/renderer/overlayの再発見を要求している。SRW3のroot15B1/133A/16BFや89/04・89/05等を『新』にそのまま使わない。

**前例にも限界がある。** SRW3 `native_display.py:104,191–201` のmiss-onlyは専用MISS文字を出さずcommit-readyとなり、hit-zeroは別root/SEを使う。致死は分類・反撃抑制を扱うが撃墜状態適用は元commit所有。したがって「SRW3は全miss/撃墜専用演出を完成済み」とは書かない。**NEWでは当たったか/当たらなかったかを理解できる可視性が必須**であり、前例の無表示missをそのまま受入仕様にはしない。具体的な命中/回避/命中0/致死等の見せ方は未設計で、元MAP兵器部品と元結果を確認して決める。MAP兵器の結果適用まで丸ごと再実行すると二重適用になり得る。

## 今回の是正

- [現行要件](../requirements/CURRENT_SCOPE.md)を追加し、READMEの次段階と試作位置づけを整合させる。
- v002のhash・source・143テスト・配布記録は事実として保持する。一方「本人試用待ち」だけでなく、**今回本人から仕様逸脱/不足の指摘を受け、HP表示も未実装**と記す。最新発言を特定のPC/IP不具合の実行traceに読み替えない。
- 今回は実装・CHD生成・追加配布をしない。次段階の入力画面/元MAP表示部品/元commit接続/受入比較を文書化するところまで。


## 独立精読との突合

SRW3担当のread-only独立確認で、選択linker・入力adapter・計算/表示/commit分離・前例のmiss/致死の限界が一致した。NEW担当は監査時remoteの6対象blobをlocalと照合し、表示呼出し不在と実画面照合不足を確認した。単なる文書の不在だけでなく、配布生成元のv002 branch実装が局所returnのみであることを根拠とする。

参考：[SRW3元MAP兵器経路の報告](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/linux-native/ps1-map-weapon-flow-20261020/REPORT.md#L145-L176)では表示専用部品とHP適用/撃破処理を分離している。これはNEWの部品位置を確定した証拠ではない。


## 読込み回避についての追加指摘

本人 `1793013873.264109` の指摘に対し、[読込み・展開境界監査](SKIP_IO_REVIEW.md)を追加した。演出専用scene/asset/overlayのread/decode/待機回避も受入項目とし、表示非表示だけで済ませない。有効なv002分岐後の経路排除、残る前段scenario読込み、未知の子script/非同期I/O、実測未実施を分ける。元計算やシナリオを省略する新修正はしていない。
