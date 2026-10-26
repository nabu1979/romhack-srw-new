# 原版コードから確認した経路（2026-10-26）

対象は[識別済みの原版](ORIGINAL_BASELINE.md)。以下のアドレスは、別記しない限り本編 `SLPS_005.50` 専用。**静的解析・限定CPUモデルでの検証であり、改修CHDや実ゲーム検証の成功報告ではない。**

## 1. LZB展開を再現・照合

`tools/lzb.py` は本編の `0x800DC570` を基にした、出力上限・入力切れ・不正参照・終端後データを検出する展開器。元データを含まない。CLIは`private/`配下の新規出力のみを許可し、既存ファイルを上書きしない。

本編・SpecialのMAP/BATTLE/MOVIE全6ファイルについて、最後の終端まで入力を余りなく消費した。各盤自身の元のMIPS命令（本編`0x800DC570`、Special `0x800DDF00`）も限定CPUモデルで実行し、展開全byte、消費長、戻り値、5個のbookkeeping書込みが一致した。各実行で193命令アドレスを通過、load-delay hazardは0。結果は[LZB_RESULTS.json](LZB_RESULTS.json)と[NATIVE_DECODER_RESULTS.json](NATIVE_DECODER_RESULTS.json)。

| 本編overlay | 圧縮byte | sector丸めbyte | 展開byte | 共通展開先からの終端 |
| --- | ---: | ---: | ---: | --- |
| MAP | 122,135 | 122,880 | 266,448 | `0x80157440` |
| BATTLE | 26,880 | 28,672 | 50,320 | `0x80122800` |
| MOVIE | 13,953 | 14,336 | 21,768 | `0x8011B878` |

本編は全種`0x80116370`へ展開する。Specialの展開先は`0x8011AE80`であり、絶対アドレスと処理差分もあるため、LZBをそのまま移植できるとは扱わない。

再現例（抽出済み入力はGit外）:

```sh
python3 -m unittest discover -s tools -v
python3 tools/lzb.py private/BATTLE.LZB private/BATTLE.decoded
python3 tools/verify_lzb_native.py private/BOOT.bin private/BATTLE.LZB
```

`verify_lzb_native.py`は既知BOOTのSHA-256とdecoderのSHA-256を照合し、未対応版を拒否する。`native_mips.py`は先行作業のMIT表記付き小型命令モデルを再利用したもの。branch/load delayを扱うが、CPU時間、キャッシュ、例外、並行処理、CD/GPU/SPUは扱わない。実ゲームの代用ではない。

## 2. 戦闘前スキップの候補は既存のscript return

通常MAPの一経路では、`0x80116F96`で戦闘record計算（opcode`3C`）、続いてresident script `3F`（`0x8007402B`）を呼び、戻った後にMAP側の結果反映へ進む。

script `3F`には、BATTLE読込みより前の**既存return `0x80074048`**がある。前処理後のflag 14/1の条件でこのreturnへ進み、通常のVM戻り先stackを使用する。visual側は後にBATTLEを読み、終了時にMAPを再読込みする。

結果反映のopcode`3D00`は`0x80141FB4`へ進み、unitのHP相当field、EN相当byte、武器弾数相当byteへの減算書込みを確認した。これらのfield名は静的解析からの推定で、実ゲームとの対応は未照合。撃墜・mapからの除去に対応すると考えられる後続処理もあるが、経験値・資金・イベント・全攻撃形態を含む同値性は未確認。

**flag 14を立ててスキップしてはいけない。** 同flagは後続の結果反映も抑止する。候補は格納flagを変えず、その呼出し内だけ既存returnへ進めるもの。BATTLE loaderを無条件returnさせると、呼出し側が未読込みoverlayを実行し得る。別script `3D`を通る演出を通常戦闘`3F`と混同しない。

この段階ではパッチbyte・操作button・戦闘途中の中断処理は確定していない。必要な検証は、同一初期状態での通常/スキップ後のrecord、unit、RNG、報酬、event、VM stack比較と、命中/回避/反撃/防御/撃墜/複数攻撃の確認。

追加確認: 共通結果処理`0x80117794`の後半から、XP残量の減算、資金相当の2つの値（`0x800FEC94`/`0x800FEC9C`）、レベル99上限・次レベル必要量加算を行う処理へ進む。flags 9/14/15の後始末もvisual `3F`の外側。これらは静的な経路確認であり、全シナリオイベントの同値性までは証明しない。

`tools/verify_battle_guard.py`は原BOOTと展開MAPのhashを検証し、元MIPS命令でcall/branch/returnを4ケース確認する。[結果](BATTLE_GUARD_RESULTS.json)。局所的なVM condition bit変更で既存returnを通る2つの呼出し元は、それぞれ元の戻り先へ戻った。格納event flagsとreturn stackのbyte列は不変。前処理・戦闘結果・報酬はこのモデルでは実行していない。

実runtimeのA/B診断候補は、opcode`92`・operand IP`0x80074040`のdispatchで、一度だけtransient condition `0x8010174C:0`をclearするもの。これは操作仕様や配布パッチではない。また本編は時間に基づいてRNGを再seedするため、短縮後のframe/seed全一致を要求するのは不適切。同一の計算済み戦闘recordから現在の結果・報酬・eventを比較し、時間/seed差を別記する。

## 3. 8 MiB候補はoverlayのpacked＋展開済みcache

本編loaderはMAP `0x800BE828`、BATTLE `0x800BE888`、MOVIE `0x800BE8E8`。current ID `0x8010289C`が異なるとfile 8/9/10を`0x80190000`へ同期読込みし、共通領域へ展開する。同IDでは元から読込み・展開を省くが、**BSS zero-initは毎回実行する**。

3種のsector丸めpacked計165,888 byteと、実行前のpristine展開像計338,536 byteを併せて保存すると**504,424 byte**。512 KiB内にmetadata等の余地がある。両方を保持する理由は、cache hitでも元の圧縮staging内容を再現し、後続利用がないとの未証明な仮定を避けるため。

成立条件:

- 本当に独立した拡張RAMが存在し、予約領域を他用途が使わないこと。元の起動コードはBIOS `A0/9F`へ`a0=2`を渡すため、checkboxだけで8 MiB確立とはしない。
- 初回の正常な読込み・展開直後、overlay実行前に完全な像を取得してからvalidを公開する。変更されたlive overlayを保存しない。
- cross-ID hitだけでpacked/展開像を戻し、decoderの5書込み、元のBSS初期化/current ID/戻り値を維持する。同IDでは元のlive状態を維持する。
- 非同期busy、異なる入力/mode、不正cache、未確立RAMでは元経路へ戻す。汎用CD managerや非同期callbackを成功扱いで迂回しない。
- CD位置/IRQ/経過frame/音声stream等はコピーでは再現されない。MAP↔BATTLE/MOVIE、音声中、連続skip、cold/warm restartを実runtimeで確認する。

cache実装・割当アドレス・高速化量は未確定。後続のエミュレーターのゲストCPU診断で、原版`SetMem(2)`後は8 MiB設定でもaliasし、可逆な`SetMem(8)`呼出しで独立することを確認した。[runtime記録](RUNTIME_CHECKPOINT.md)。

## 4. Special比較の追加確証

両盤のnative SEQ offset/length表を照合し、47項目がBGM_SEQ全体を連続して覆うことを確認した。**zero-based index 2のみ相違**（35,584→28,577 byte）、残り46項目はbyte同一。曲名は推定しない。BGM_VAB全体7,950,576 byteは同一で、追加6 MiBに全体を常駐させることはできない。

SpecialのBATTLE差分には描画座標折返し相当の修正がある。戦闘skip実装の証拠ではない。A200の追加資源・SRX動画の存在も、フリーバトル移植の成立を意味しない。


## cache契約の合成モデル（2026-10-26）

`tools/overlay_cache_contract.py`と11件の専用unit testを追加した。**ROM hookでもruntime cacheでもない**。合成byteでcold miss、cross-ID復元、同IDのmutable overlay保持、BSS再初期化、sector padding、decoder bookkeeping、busy/失敗/中断/世代・mode・file mapping不一致/破損時のfallbackを検証する。既存を含む45 tests PASS。

実BOOTの追加確認では、MAP/BATTLE/MOVIE wrapperの戻り値は`0x6001`であり、decoderの展開長ではない。hitはnative tail `800BE860 / 800BE8C0 / 800BE920`へ戻す設計とし、BSS初期化・current ID・epilogueを維持する。またreader `80032A18`はbusy `[800785EC]!=0`で即時0を返すのにwrapperはdecoderへ進む。したがってwrapper/decoderの帰還だけでfresh fill成功としない。実I/Oの完全成功とinputを確認してvalidを最後に公開する。`80032C08`のmode `[800FE2D0]&0x20`もguard/keyに含める。

拡張RAMの予約範囲・hook/code配置・初期化/媒体変更の無効化site・命令cache coherency・CD/IRQ/音声への影響は未確定。容量計算やこのモデルの合格を実機能完成・高速化の証拠にしない。


## 5. 局所returnの1 byte診断候補（実ゲーム未検証）

`tools/build_skip_diagnostic.py`で既知本編BOOT/MAP hashを確認し、BOOT `0x44846`／RAM `0x80074046`の`03`を`02`に変更する候補BOOTをprivateに生成した。[検証結果](SKIP_DIAGNOSTIC_RESULTS.json)。script opcode `93`のsigned16分岐量だけを変え、元のflag14・flag1判定と既存`80074048`の`08` returnを維持する。先に検討した`92→03`案ではなく、条件wordも維持できる小さい差分を採用した。

元native MIPSのflag14判定から開始する8組（両flagの4組×2つの既知caller）の原版／候補比較で、保存event flags・VM return stack内容・transient conditionを確認。原版も早期returnする6組は、patch byte以外のモデル全memoryとCPU registersが一致。演出へ進む2組は、候補だけnative returnでcallerへ戻るという意図した差を確認した。必要なSLLVを限定CPUモデルへ追加し、shift幅・32bit結果・load-delay primitive testsと旧guard4ケース、native BATTLE decoderを再検証。全53 unit tests PASS（private入力を要する実byte比較1testは、入力のない環境ではskip）。

**このBOOTは全resident 3F演出経路を強制returnする診断物であり、ユーザー選択式スキップではない。** ボタン・呼出元guard・セクタ更新・CHD化・実ゲームの結果/報酬/イベント/音声比較は未実施。候補を完成版として配布しない。builderは新規private directoryのみへBOOTとmanifestを出力し、未知hash・既存出力・path escapeを拒否する。

次の選択式実装は、exact BOOT/MAP、MAP overlay ID、valid VM depth、既知caller `80116F99`、明示的なskip入力を全て確認し、他条件では元のopcode93処理へ戻す方針。[実BOOTのpad経路と6モデルケース](CONTROLLER_NATIVE_CHECKS.json)ではheld `800FDE14`とedge/repeat `800FDEE0`を区別する必要がある。後者は設定によりauto-repeatを含み、純粋な押下edgeとは扱わない。物理ボタン名との対応・入力寿命・hook/code領域の安全性は別途確認する。計算済みrecord、commit回数、unit/pilot/資金/event、正常MAP復帰を実ゲームで比較するまで、returnだけで機能正常とはしない。

確認時入力と3F内の入力は同一時点ではない。前処理がframeを進め得るため、「戦闘確定時に押す」仕様にはその時点での明示latchと消費/取消/再実行時の破棄が必要。現時点ではlatch位置を確定していない。


[最初のcallerの確認処理](FIRST_CALLER_CONFIRMATION_CHECKS.json)を実byteで追跡し、短call `80116F6E→801174AD`内の選択値reader（opcode`0E04`、operand IP`801174E5`）で値0を受けた時点を入力capture候補とした。その後に待機・条件処理がある。既存result1のclose/return経路は戦闘計算`80116F96`へつながるが、result0の後続全経路は未確定。別経路`80116F74`は確認処理を迂回して同じ戦闘callerへ来るため、caller一致だけでlatchを認定しない。有効captureがない時、取消・再試行・context不一致は元演出へfallbackする設計が必要。ここでのmask40は再pollであり、全攻撃取消と断定しない。まだ安全な完成hook・操作仕様ではない。
