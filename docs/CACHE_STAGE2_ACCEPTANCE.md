# BOM raw cache 第2段の受入境界

基準は本人受入済みv007。新候補は未配布・未実画面、既存媒体を置換しない。対象は固定MAP撃破素材 `BOM0_0.DAT` の2B07発行だけで、BGM・Voltes・frame素材変更は混ぜない。

| 条件 | 現在の根拠／残り |
|---|---|
| 旧skip/cache1/Voltes code保持 | 旧64KiB SHA全一致。新BOOT/loader接続は別回帰対象 |
| 初回 | 元同期readを1回実行、成功pointer/18sector CRC後だけcache公開。native caller＋readerモデルで確認 |
| 同じMAP・世代で再要求 | 元read/readsync0回、原64KiBcopy結果同一。物理CD/実ゲームhitは未確認 |
| 別MAP・root・restore | MAPepoch/root/GEN key mismatchはmiss、root/restore VALID消去。元bridgeとABI/GEN動作を比較 |
| メディア変化 | 元shell-open epoch違いでmiss。物理disc交換/全SDK状態の実試験は未確認 |
| 失敗・中断 | unknown caller/dir/backend/busy/CRC mismatchは元read、fill公開前の文脈変化はVALIDなし。割込禁止中のnative I/O待機なし |
| 元転送外範囲 | hitは18sectorだけ更新、残28KiBstagingは原状態のまま。元callerの64KiBcopyは残す |
| code/data配置 | scatterfile73728B、新code/dataと旧pool/backup/pristineは非重複。実coldinitでcode保持を確認 |
| 媒体 | 新core未媒体化。ISO追加領域/sector/CHD/roundtripは今後媒体生成時に別検証 |
| 通常進行・音・結果 | 不変更が設計前提、選択した既存モデル回帰34 testsと、追加領域常駐下の2戦共存試験はPASS。新拡張を含む本人実画面は未確認 |

## 効果の測り方

モデルでは元要求45,463命令＋CD転送、warm候補291,240命令・CD要求0（同じnative caller、CRC/copy込み）。cold候補513,531命令＋元CD転送で、初回はCPU費用が増える。これらは実PS1 cycle/実秒ではない。通常requestの物理CD待ちが減る量と、追加CPU費用との損益はまだ未確定。

比較は同じ通常撃破の最初と同MAP内の後続を分ける。v007で省略済みの戦闘scene/MAP再構成時間やHP表示の固定holdを本cacheの効果に算入しない。必要なら同一イベントの入力前／後stateでVALID/keyと原要求経路を照合するが、state内VALIDだけで全hitや実時間短縮を断定しない。測定で効果が小さい/逆効果ならこの限定対象を採用しない選択を残す。

## 証跡

[統合・選択回帰](BOM_EXTENSION_INTEGRATION_CHECKS.json)、[CD idle/SDK原命令監査](BOM_CD_IDLE_CONTRACT_AUDIT.json)。重複するテスト群を合算して対応範囲の数とはしない。独立限定レビューでも新たな具体的コードblockerは見つからなかったが、実CD/GPU/音声の成功保証ではない。
