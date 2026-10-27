# real component master callbacks（結合試験中・未配布）

> 現在は [全要件版](FULL_SKIP_PROGRESS.md) のsource-only residentへ結合済み。以下の「未統合」「仮単体layout」は部品単体時の説明であり、現行RAM配置は [v004結合layout](MAP_SKIP_V004_LAYOUT.json)、cold init/BOOT契約は [初期化検証](FULL_SKIP_COLD_INIT_CHECKS.json) を参照。v004のローカル媒体検証は[媒体記録](MAP_SKIP_V004_MEDIA.json)を参照。実ゲーム受入やDrive配布完了を意味しない。


`skip_presentation_master.py` は `admit/acquire/start/step/restore/integrity/fence` を実部品へ結ぶ。`skip_component_layout.py` はnormal-map guard、live snapshot、結果plan、素材preflight/MISS、VRAM＋CPU transaction、event sequencer、controller、93 gateの実addressを解決する。仮の成功callbackをresidentへ埋め込まない。初期化・BOOTへの公開・実ゲーム受入は別の未完条件。

## 順序と所有

- MAP postdecode READYが1の場合だけ両入力adapterを有効化し、bridgeもREADY失効時に古いreceiptを破棄。元MAP専用decode後・BSS初期化前にpreimage/全体CRCを照合し、FlushCache後にのみREADYを公開する。
- admitはnormal-map resource guard→live snapshot→結果plan→元decoderによる素材preflight→自作MISS追加。snapshotを取り直して一致確認し、両unit全324Bとmaprecord32Bずつ（計712B）もsealする。元HP・結果・VMへは書かない。
- controllerのGEN/SEQとmasterのGEN/SEQを結び、資源tokenにはSEQ、cookieにはGEN+1を使う。wrapで0となるgenerationは拒否。
- integrityは毎回native receiptのGEN/SEQ、live snapshot全112B、712B actor seal、normal-map資源、active lease bindingを再照合。不成立時のactive処理はfault保持で、元戦闘へ都合よくfallbackしない。
- transactionが実GPU transfer／CPU leaseを取得してから、sequencerが数字またはMISS→HP減少または静止barを出す。各taskの自然退役とfenceを経て次へ進む。
- 最後は全task退役/fence→palette-only返却→元palette合成と次frame CLUTupload/fence→元texture復元/fence→CPU binding/旧pool返却。元結果確定は呼ばず、controller完了後の元08・元帰路へ任せる。

## 証拠の境界

`test_skip_presentation_master.py` の4testsは明示component-result fixturesによるABI、seal、結果変換、失効検査。real component lifecycle一連試験とは別であり、GPU成功・実画面とはしない。

各実部品の根拠：[normal-map guard](NORMAL_MAP_PRESENTATION_GUARD_CHECKS.json)、[transaction](MAP_PRESENTATION_TRANSACTION_CHECKS.json)、[sequencer](MAP_EVENT_SEQUENCER_CHECKS.json)、[postdecode hook](MAP_POSTDECODE_HOOK_CHECKS.json)、[source-only layout](SKIP_COMPONENT_LAYOUT.json)。全体の受入は[正本](../requirements/CURRENT_SCOPE.md)に従う。
