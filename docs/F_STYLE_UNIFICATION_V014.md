> **履歴資料：v014は本人報告の表示不具合により未受入。** [訂正記録](V014_USER_DISPLAY_FAILURE.md)。v014の再現はsource commit `3a851087feeba1544fbf050bb3814ea4b4afac94` を使う。最新mainのbuilderはv015修正作業用。

# F方式への統一：v014作業記録（2026-11-02）

## 指示と基準

- 本人の実装指示：`slack:D0CB4KXATJS:1792986354.615719:1793627027.124809`「では実装すること」。詳細要件は同thread `1793623277.424399`。
- 完成・本人受入済みの **v013を変更せず、新しい別版**を作る。Fリポジトリは読取基準であり書換えない。
- 最終確認前にBGM等の共通準備を完了。公開後の○／□を即時受付し、同曲継続の準備省略を維持する。通常演出専用素材は通常決定後のみ。
- 自軍攻撃・移動後攻撃に加え、敵攻撃時の反撃／防御／回避、取消・武器再選択・連戦を対象とする。
- 原作の計算・前処理・結果確定を維持し、スキップのマップ表示と計算を混同しない。HP／EN／弾数・報酬・撃破・イベントの処理を作り直さない。
- HPゲージと数字はFの字体・色・位置・サイズ・同期・速度・持続・消失を基準とする。待ち時間だけの変更を「完全一致」としない。既存MISSとの整合を確認する。
- v013の枠（共用および別BATTLE panel）・2曲差替・音源cache・Voltes短縮・固有boot名を保持する。保留BOM cacheやSpecial Disc移植は再開しない。

## 入力順序の実装

元MAPの `80117312` の7byteを、原MAPのCRC／SHAを確認した後のRAM上でのみ入れ替える。

```
旧: 0e 02 03 0c | 0f 1b f9   UI作成 → 共通曲準備
新: 0f 1b f9 | 0e 02 03 0c   共通曲準備 → UI作成
```

後続のwait・poll・計算・receipt位置は移動しない。曲準備childの帰路だけ `80117319 → 80117315`。
敵側は元から共通準備後に確認UIへ進む構造を使う。選択値1／2／3は設定・再選択後に確認を再構成し、最終開始は値0。これを「□を全rowで通す」変更にしない。

旧先行入力queueとCD/mainサンプリングhookは新候補に含めず、公開直前の所有を捕捉するadapterへ置換する。押しっぱなしの持越しは決定へ変換しない。MAP installerの呼出元RA条件をwrapperで厳密に保持し、対象外callerは後処理せず旧installerへ戻す。コード・MAPを書き換えた後はFlushCache完了前にREADYを公開しない。

## 検証の境界

- 原BOOTの選曲handlerを命令モデルで実行し、異曲準備・同曲省略の選曲結果と帰路を比較する。これは実音声や実画面の測定ではない。
- UI主要calleeと選曲read集合は静的に非交差。命中率helperはread-only。間接UI interpreterの書込みは有効な原UI profileを前提とし、全ての間接aliasの形式的証明ではない。
- loaderの原byte確認・CRC・全hook同時公開／失敗時0hookと、媒体/ZIP転送検証を分ける。
- 現環境ではローカルsocket作成がEPERMで、実画面に必要なDuckStation/Xvfb実行は未実施。本人 `1793627498.458749`「それでよい」はこの制限を明示した試用版の承認であり、機能の省略やF完全一致の受入ではない。
- **現時点で新候補の実画面・本人受入は未確認。** 過去v013受入を新候補へ自動適用しない。

## 再現入力

原NEW BOOT SHA256 `72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50`、原MAP decoded `32efe62514e7f78bd99c54489b6818c5bb349445f56fa9a4d74fbd3802beeeab`。
既存v013 ZIPの全4part・ZIP・CHD既知hashを照合してから、音楽・枠・panel素材を抽出。v013 resident81920byteを現行sourceから再生成し全byte一致確認。元媒体を変更しない。
ゲーム本体・抽出素材・音声・秘密URLはGitに含めない。

## F表示の固定参照

同時進行のF音楽改修へ追随せず、`SRWF_F_SS_BATTLE_SKIP06_TRIAL01.chd`（SHA256 `8672a82f38123b63b9bea66c5b904e867110f1cdaa363e0d02a82ceddec1ee62`）を表示基準とする。保存済み4partの全SHAとZIP CRCを検証して読取専用抽出。

- FCORE SHA256 `e5ff5e82a0c520b798425a8e2063ad6cff8c37a99388ac82897135c801f5690b`
- FCORE内offset `0x38d000`、782byteの表示meta SHA256 `97cf3ed6c712958f6ec3ed1126f54d04b218e93f7cbd5b5baa8b285b8893ab7b`
- 先頭238byteは17×14byte descriptor、後544byteは元palette。数字12glyphの8×8・anchor(4,4)、ゲージ5descriptorを原byteから照合する。

meta・texture・原実行ファイルはprivateのみ。原Fのscriptには数字の縦移動・子spawn・ゲージsignal同期があり、NEW旧scriptのwait値だけを変える実装では要件を満たさない。

## 描画資源の寿命

F06の独自rendererは専用packet領域を使う。一方NEW候補は原graphics task／原rendererを維持するため、Fのpacketアドレス配置そのものをコピーしない。保持するNEW側の根拠は [native frame順序](MAP_PRESENTATION_LIFETIME.md)、[GPU fence](MAP_GPU_FENCE.md)、`skip_frame_service.py` と `map_vram_transaction.py`。元DrawSync(0)の成功を確認した後でのみcontrollerを進め、software queue・API pointer・DMA/GPUの限定pollが成立するまで資源を返さない。単にtaskのactiveが消えた、frameが1つ進んだという理由で復元しない。

Fの数字／ゲージ同時進行をNEWの旧number/gaugeへ直列のまま渡しても一致しない。さらにNEWの両handlerが `800FDC14` 等のscratch/configを共有しているため、並列起動だけでも破壊する。候補では専用script範囲の状態分離を必要とし、通常ゲームscriptは元handlerへ通す。ここも実GPU検証とは区別する。

## 最終色の訂正（公開前）

候補Aでは数字とcontrollerのパレットを同一行へ写していた。原Fの `8005E0C8` と `8005BC74..84` を再照合し、数字childのCLUT base `100` + descriptor `13` = **10D**、controllerの `1100/1102` は別行と確認した。候補Bでは数字NEW行10=F行13、非描画controller NEW行11=F行16へ分離した。F原命令実行回帰と独立レビューで同じ結果。**候補Aは未配布で、最終配布対象はBのみ。**

## 再現コマンド

原版の自分用抽出データ、変更していない配布済みv013 raw媒体、原F `EFFECT.BIN` をprivateに置く。元データSHAが違えばbuilderは停止する。

```sh
python tools/build_f_style_candidate.py \
  --original /path/to/private/SLPS_005.50 \
  --map /path/to/private/MAP.decompressed \
  --v013-raw /path/to/private/v013.bin \
  --f-effect /path/to/private/F/EFFECT.BIN \
  --output private/candidates/v014-rebuild
```

`f_style_media.plan`→その完全plan hashを照合した`f_style_media.write`で原NEW両trackから新媒体を作る。通常ISO ownerの不変・XA parity・全track読戻しを検査する。`chdman createcd/verify/extractcd`後の両track照合、実媒体内のcore/wrapper抽出→起動hook試験を別途実施する。

公開リポジトリには再現コードと検証情報のみを保存し、ゲームbytesを保存しない。
