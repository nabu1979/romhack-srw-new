# v009統合不足：起動時のCD読込み単位

## 本人報告と訂正

本人 `1793093605.606239` の音楽試用への好評を、全機能統合の受入と広げた記録を撤回する。`1793094026.479499`「9にはそれらは入ってなかったよ」、`1793094115.035949`「いやいやいや、ふくまれてないんだって」に従い、確認済みv007の戦闘skip・デモ短縮と音楽変更を合わせた一つのCHDを修正する。コード格納hashだけでは機能有効化を証明しない。改名・再梱包だけで解決しない。

## 発見した具体的欠陥

v007の追加coreは65,536BでBIOS読込みは32,768Bを2回。v009は音楽拡張8,864Bを追加して74,400Bとなったが、最後の8,864BをそのままBIOS B0/34へ要求した。これはCDの2,048B単位に適合しない。元loaderは要求長と返却長が等しくないと全hook公開前にfallbackし、元ゲームへ渡す。原BOOT内の2曲差替データはこのresidentが有効化しなくても使用され得るため、曲の再生だけではskip/cut/cacheの起動を確認できない。

一次実装：[PCSX-Redux OpenBIOS `dev_cd_read`](https://github.com/pcsx-redux/nugget/blob/main/openbios/cdrom/filesystem.c#L243-L261) は `size & 0x7ff` またはoffset非整列をEINVAL/-1で拒否する。[PSX-SPX BIOS file functions](https://psx-spx.consoledev.net/dev/ps1/kernelbios/file-functions/)もCD読込み単位を0x800Bと記載する。本人端末のBIOS traceを取得したという意味ではない。

従来のloaderテストは任意byte数を返すfile stubを使い、この制約を隠した。CRC原命令実行と任意byte readではv009が通過することは、この欠陥を否定しない。厳密なread境界を加えたv007/v009/修正版の比較を別証跡に記録する。

## 最小修正

- 音楽拡張の命令8,864Bは変更せず、zero paddingを含む格納長10,240Bへ。core全長75,776B。元v009の先頭74,400Bは全byte保持、v007の先頭65,536Bも保持。
- source内の使用長と格納長を分離。追加1,376Bを予約上限内と確認し、copy/CRC/ISO file sizeすべて同じ格納長を使う。
- music scatter契約で2,048B非整列をbuild時拒否。返却長やCRCチェックを緩めない。
- 新統合候補は `integrated-v010` とし旧v007/v009を上書きしない。音楽pair/BOOT tables/skip/cut命令は変更しない。

現在はsource・起動契約の検証段階。修正版媒体・実ゲームで全機能有効化を確認したとはまだ扱わない。BOM候補は含めない。

## 修正後の検証結果

[厳密BIOS境界の比較](MUSIC_STRICT_BIOS_STARTUP_REGRESSION.json)：v007は13hook、v009は末尾8864B要求が-1となりinit0回・hook0個、v010は15hook公開。v010の14故障条件はすべてhook0個でfail closed。FD/IRQ/alias probeを保持。

[v010のCRC全原命令実行](V010_STRICT_BIOS_NATIVE_CRC_STARTUP.json)も成功。BIOS読込み2048/944128/32768/32768/10240B、actual init1回、flush2、15hook公開。CRCstubなし、BIOS機能境界はモデルであり実端末起動の代替ではない。48選択テストは5.965秒で成功（全campaign試験ではない）。
