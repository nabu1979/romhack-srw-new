> **現状訂正（2026-10-27 09:40）**：本人 `1793094026.479499`「9にはそれらは入ってなかったよ」により、v009の戦闘skip・デモ短縮を含む全機能統合完了という扱いを撤回した。先の音楽試用への好評は保持するが、全機能受入へ拡張しない。確認済みv007を基礎に統合の起動契約を修正・再検証中。改名だけで納品しない。 以下のv009基準化記載は直前の判断経過であり、現在の全機能合格を意味しない。

## 現在の採用状態

確定2曲は音楽rawcacheと共にv009へ統合済み。本人 `1793093605.606239`「確認した。とても良い。では統合して」により今回の試用範囲で受入。[固定build](CURRENT_INTEGRATED_BUILD.json)。以下の調査・モデル限界を全campaign合格へ広げず保持する。

# 選定済みBGM 2曲の置換調査

本人 `1793084650.860779` が指定。番号はNEWオプションのサウンドテスト表示番号であり、内部resource IDと同一とは仮定しない。

| NEW表示番号・曲名 | 置換先SRW3曲名 |
|---|---|
| 25. Get The Funk Out | Evil Machine |
| 35. In Chains | Intermission |

メモリcache拡大とは別変更・別検証とする。勝手な編曲、他曲差替、フレーム変更は対象外。原本/既存媒体を保全し、ゲーム音声・SEQ/VAB・素材binaryはGitへ入れない。

初期調査ではNEWはBGM_SEQ.BINとBGM_VAB.BINに分かれる。SRW3は原曲recordのSEQ・bank header・sample bodyの組を使う資料がある。従って曲名表だけの書換えではなく、表示番号→内部ID、SEQと使用音色/sampleの対応、loop/volume/元呼出先、各形式の互換性を原コード/素材で確認する。古いSRW3音楽resident試作の形式資料を、完成版がそのresident方式を採用した証拠へ転用しない。

本人試聴でPS1原曲2つが確定し、native pair置換builderと限定容量検証を実装済み。ISO再配置・実SPU再生は未完。素材の選定待ちはこの2曲について解消、フレーム素材は未決のまま。

## NEWの表示番号・元形式を確認

原soundtest描画 `800D30DC..D30E8` はselection`800FD888`+1を表示。`800D3844..D385C` はtable`800F818C[selection]`、D3884/88でFF00をORし`80034170`へ渡す。今回の2項目はtable恒等で、表示25→selection24→**FF18**、35→34→**FF22**。table全体は恒等ではない。

元音楽pair表`800862C8`は47組(seqindex,bankindex)、今回の2組は同番号。SEQ表`800863EC`、VAB表`80086568`。ID24はSEQ offset482451/length24110、bank offset4233408/length176640。ID34はSEQ offset658795/length8459、bank offset6018544/length110080。元volume/priority表`80086388`の両値は72/127。

両対象はSEQ `pQES` version1、VAB `pBAV` version7。bank24はheader7712＋sample168928（10program/21tone/11sample）、bank34は5664＋104416（6/11/8）。sample-size表合計とbody長が一致。SRW3も同系の容器だが、loop/SDK/programmap/SPU容量まで互換確定ではない。

元内部ID/play/stop/呼出先を維持して該当SEQ＋bank pairだけを差し替え、offset/length表とISO領域を再構築する案。SRW3 record先頭の容器用8BはNEW SEQへ混入させない。SRW3原byte/曲名indexは復旧済み原媒体と本人試聴を照合済み。これらは調査値であり置換媒体未生成。

## 曲名同定の訂正（2026-10-27）

本人 `1793086468.962469` はPS1 record13/05の試聴に「全然違うので私が持っている曲順が違うようだ。ネットで調べられるはず」と回答。両候補を対象から除外し、14/6をPS1内部順へ結び付ける推測を停止した。

公開SFC版曲順の14/6一致は希望版の証拠ではなかった。SFC変換案は不採用。

### 本人による版の確定

本人 `1793087040.927159`「PS1版の該当の曲だよ。SFC版じゃない」。対象はPS1版で確定した。SFC公開曲順14/6との一致を希望版の根拠にはできず、SFC変換案は停止する。PS1曲の別名・実場面のBGM発行・原SEQ recordを照合し直す。曲名表に同名がないことを曲の不存在と扱わない。否定済みrecord05/13の再送や根拠の薄い候補の連続試聴は行わない。

## 確定したnative置換（2026-10-27）

本人 `1793088328.515719`「どちらもこれであっている。進めてね」。直前の試聴はPS1 SRW3 record60（Evil Machine、投稿1793088261.124119）とrecord49（作戦立てる？／Intermission、1793088266.560969）。従って **NEW FF18/record24←SRW3 record60、NEW FF22/record34←SRW3 record49** を確定とする。

`tools/bgm_replacement.py` は原SEQ/VABそのものを使い、試聴用MP3は使用しない。原tempo/PPQN/events、NEW play/stop/loop呼出、音量/優先度を保持。他45曲の内容は不変。6 tests PASS（うち2はprivate原archiveを使う統合検査）。音声binaryは保存しない。

- 新SEQ archive747,082B（−20,425B）、VAB8,008,768B（＋58,192B）。BOOT変更はSEQ/VAB offset/length表のみ。
- 2曲のVAB header RAMサイズは元対象と同じ7,712B／5,664B。sample bodyは176,720B／154,816B。
- 全47曲の最大sector転送spanはSEQ51,200B／VAB264,192Bで元最大を超えない。
- 本人RAMコピー上の元SPU allocatorは両新sample bodyを確保成功（各677命令、強制解放なし、load hazard0）。全場面のfragmentation・実転送・再生・loop・音量は未検証。

VAB増量のため元extentへの上書きではなくISO再配置が必要。最終音楽cacheのcatalog、directory identity、revisionを再構築後の実ファイルへ合わせる。現時点で媒体差替・配布はしていない。試聴同定成功とゲーム内置換成功を区別する。

## ISO配置の最小契約

末尾空きは149sectorのみで、8MBの新VAB全体は置けない。`compact_equal_seq=True` の時だけ、元から完全同一だったSEQ index10/45（15,559B）を同じoffsetへ参照させる。曲内容は変えず、他の重複は統合しない。compact出力731,523B／358sector。元native getter94件で非単調offsetでも各要求の正しいtupleを取得することを確認した。

配置はSEQ LBA1046、VAB LBA1404（終端5315）、元内容不変のSE_SEQ22,639BだけLBA276407..276419へ。SE_VAB以降・track長・音声track2・PVD/path tableは維持。元初期化は55filenameをCdSearchFileで検索し24B CdlFILEをRAM directoryへ置くため、SE_SEQの確認済み読込みはISO記録から新位置を得る。全overlayの隠れ固定LBA参照を網羅した証明ではない。

`bgm_target_contract.py` はBOOTの2×47行offset/length表だけを許可し、逆patchでexact MEM8 hashに戻ることを要求する。任意BOOT変更を許すものではない。ISO書込みと実SE/BGM再生は別の検証ゲート。

媒体planner `new_bgm_media.py` は、認証済みwrapper/core/targetへ上記3extentを限定合成する。rootの既存wrapper2recordを保ち、既存音楽3recordのextent/sizeだけを更新する。4106変更sectorのvirtual ISOでSEQ/VAB/SE_SEQを全byte読み戻し一致、他owner領域・末尾特殊sectorを不変更と確認。[機械結果](BGM_MEDIA_LAYOUT_CHECKS.json)。まだraw track/CHDを書き出した証拠ではない。
