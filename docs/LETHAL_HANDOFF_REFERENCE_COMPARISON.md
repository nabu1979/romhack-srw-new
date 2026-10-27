# HP0→撃破：SRW3完成版との比較（調査のみ）

本人はSRW3で実現した連続感を『新』でも求めている。これは実現不能と扱わない。現在のNEW撃破hold/fade/commitは未変更。確認UIclose修正とは別件であり、次媒体はv005撃破stateの確認・調査結果整理まで保留する。

## SRW3の選択済み完成実装

参照main `6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45`。

- [native_display.py](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/ps1-ui/battle-skip/chd-native-resumption/display/native_display.py) L76–103：元metadataを設定し、pixelsはコピーしない。HP root15B1→数字133A、signal後10ticksとtask/queue退役を待ち、限定pool/metadata/palette状態を復元して普通1frame後にready。HP0瞬間のゼロ待機を保証するコードではないが、別画面を挟まずMAP上のまま元後続へ渡す。
- [commit_wrapper.py](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/ps1-ui/battle-skip/chd-native-resumption/resident/commit_wrapper.py) L30–41：表示readyでrequestを一度消費し原89/05へ一回。独自爆発やHP再適用を前倒しする構造ではない。
- [selected builder](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/ps1-ui/battle-skip/chd-native-resumption/resident/build_core_8mb.py) L47–54はinput/calculation/admission/D0/commit/root/windowをhookし、postcommit死亡script自体を差し替えない。
- [原postcommitの調査](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/linux-native/ps1-native-binding-v7/POST_COMMIT_FOLLOWUP.md) L12–16と[cleanup audit](https://github.com/nabu1979/romhack-srw3-rebuild/blob/6f8c633f5d7e9edb1cf815f1d03f5bf0807ceb45/analysis/linux-native/sfc-owned-lethal-trial/cleanup-return-audit.md) L174–182は、元HP0判定→deathscript→MAP_EFF/後段除去を示す。旧host資料は元不変経路の根拠に限定し、完成CHDの実測時間として流用しない。

本人の『SRW3では出来てた』という観察と、同一MAPを保つこの構造を参照する。完成CHDのframe-exact爆発時刻の証拠は今回未取得であり、待機があることを理由に希望を否定しない。

## NEWで確認した違い

[元MAP兵器の順序](MAP_WEAPON_LETHAL_ORDER.json)はHP表示→原3D00→scenario→実HP0判定→敗北queue→3D01除去→effect。ゲージ終端15frame/main10frameのholdもある。v005にはさらに必須task/OT退役と限定texture/CLUT返却があり、間隔を一つのwaitだけと決めない。

NEWの退避は全画面/全VRAMではなく、借用texture矩形 `(322,8,60 words,240)` の28,800Bとpalette/CPU所有範囲。これが暗転原因と確定したわけではない。SRW3のpixelsコピー無しと比較し、MAP・座標・unit visibility・CLUT/textureが元kill tailへ連続して渡るかを確認する。

[爆発task候補](V005_EXPLOSION_VISUAL_CANDIDATES.json)は専用asset groups8～D、unit画像のVRAM間コピー、unit-map可視bit操作を含む。MAP type56全体や通常敗北queueには死亡除去が入るため、単純前倒しやqueue丸ごと抑止はしない。まずSRW3同様、元commit/死亡処理を一回保って元effect tailへ渡す方法を優先する。独自爆発を足して後段も残す二重演出は避ける。

## 次の確認

本人から□直前/暗転中stateと「確認画面を除く部分が暗転」の説明を受領し、[実state照合](V005_DARK_PHASE_STATE_REVIEW.md)で元postcommit MAP再構成の途中と確認した。HP0→表示hold→退役/返却→原commit→元effectの境界を分け、どこで画面/visibility/textureが切り替わるかを特定する。装飾的holdと必須同期を混同せず、delay/fadeを根拠なしに削除しない。
