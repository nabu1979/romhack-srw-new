# v014 本人試用の表示不具合と v015 修正

## 出典と状態

本人報告：`slack:D0CB4KXATJS:1792986354.615719:1793634435.491919`。確認画面上部の破損、枠だけが先に出る、HP減少数字の桁重なり、HPバーの見づらさ。画像で確認したのは確認画面上部の多色ノイズ。数字重なりは本人報告であり、その画像の観測ではない。原画像・原ゲーム素材はGitへ保存しない。

v014は未受入の不具合試用版。過去のnative/model PASSは実画面不具合を否定しない。v013の本人受入と既存配布物を保持する。2026-11-02の中断後、未保存v015 scratchが失われた。本人 `1793656884.212639`「修整作業を続けて」に基づき、保存済みv014と確定修正履歴から再構成した。修正版媒体の保存・配布完了はまだ主張しない。

## 特定した不整合と修正

1. **桁・ゲージ間隔の単位誤読**：原F FA44 (`800620FC`) とrenderer (`8005B7B8..CC`) は1/8 pixel。v014は1/16と誤読し、NEWの8bit小数へ×16としていた。v015は×32。raw `0x40` は8px（旧4px）。数字・HP片・縦bounceを同じ原命令根拠で直す。単なる待ち時間調整ではない。
2. **root基準の差**：通常Fのrootはunit sprite左上から(+7,+7)、NEWは(+8,+8)。number/gauge/MISS各rootだけを(-1,-1)px移動する。子へ重ねない。ground/airの原命令を照合。F特殊環境flag=9のground相対Y=1は識別したがNEW環境との対応未確定で、推測移植しない。外部画面揺れoffsetの非zero持越しも未検証。
3. **枠の先行公開**：player `801172F3`、counter `801174B3` の0E01はBGM前にwindow0 visibleを立てていた。これらをhideにし、各owner/generation/readyが一致する最終準備後、native DrawSync(0)の後に公開する。取消・再選択時はpendingを失効する。counter設定行は原操作を維持し、非zero行を□即開始へ拡張しない。
4. **BGM読込みと確認画面CPU rasterの重複**：native BGM scratchは`80190000`。VAB32の丸め読込span`0x40800`は`801D0800`まで。window0のCPU surface `801C0000/801D0000` と重なる。v014ではロード前action0で作ったsurfaceへロード後action3の部分更新だけを行い、未更新の上端2048Bを含め全surfaceをGPUへ転送していた。v015はplayerの正確なaction3境界に限り、原action0の全面生成を再実行→DrawSync→原action3→DrawSync→公開。選択map100B・active ID・descriptor・IPは保存復元。counterは元のFA後action0で全面生成されるので二重生成しない。21番目のformatter hookを認証付き起動契約へ追加する。

## 検証の意味と限界

原命令試験、合成RAM、source/hash、媒体の静的検査は実画面・音声・実GPUと別。停止前にはprepared 13件、surface 3件、geometry 8件を確認し、独立レビューも実施したが、復旧後の結果は改めて記録する。旧sourceと一致する場合も媒体転送成功へ拡張しない。

DrawSyncの通常成功契約を使用する。原SDKのtimeout -1はqueue/DMA/GPUリセットを伴い、単純retryで失ったuploadを復元できないため、無限待ちや恒久hiddenを追加しない。GPU timeoutの完全回復は本修正で保証していない。

実画面実行は環境のローカル通信制限で不可。Fとの見た目完全一致、実ゲームの取消・防御・回避・連戦は本人試用で未確認。既存計算・確定・曲差替・cache・Voltes短縮・UI枠を変更対象にしない。
