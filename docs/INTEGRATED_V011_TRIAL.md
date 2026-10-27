# v011 TEST：曲準備中の決定入力buffer

本人了承 `1793096510.292299` に基づく操作性改善候補。本人 `1793125030.278639`「正しく動作した」により今回試用範囲で受入。v011を統合基準とし、媒体は変更しない。[原文と範囲](V011_USER_VALIDATION_20261027.json)。

## 差分
攻撃側の元最終確認画面に属する曲準備中の○/□を記憶し、曲準備完了後の元決定経路で一度消費する。新しい取消・選択/文脈変更・root/restoreでは古い要求を持ち越さない。反撃の従来入力、音楽処理順、SEは変更しない。戦闘skip/HP表示・確認UI/撃破tail・HP素材cache・ボルテスV合体②cut・音楽raw cache・確定2曲は保持する。BOM cacheは含めない。

## 今回の確認点
曲準備中の○/□短押しが完了後に一回だけ実行されること、取消、次の戦闘への持越しがないこと。押しっぱなしや方向との混在は新しい単押しと区別する。受理開始は所有する最終確認画面の曲準備窓であり、任意の前画面の先行入力を記憶するものではない。

## 固定証拠と限界
core `dc37a9ffc75381fa0743a2b22abef5de46667e599e7520cb735e56ede45a3491`（81,920B）、wrapper `013996aa3d87cd2a76494a8ab3cc18985bbe004690571f8af58382dc37f34382`。旧v010 executable 74,400B・2曲nativeデータを保持。最終CHD実抽出bytesで全CRC原命令、init1回、flush2回、19hook公開を確認し、14故障条件は全てhook0。BIOSのI/O・FlushCacheはモデル境界であり実端末起動の代用ではない。

独立レビューでも23局所methods、strict15条件、dispatch/root/restoreの6 ABIケース、最終adapter4ケース、□の二重dispatchでrequest sequence [1,1]を確認した。件数は重複する限定検査であり全ゲーム受入数ではない。実BIOS pad IRQの更新周期・各採取点の間の短押し・実CD/SPU時系列は未測定で、取りこぼしゼロを保証しない。[設計と境界](EARLY_CONFIRMATION_BUFFER_PLAN.md)、[source検査](EARLY_CONFIRMATION_CANDIDATE_CHECKS.json)、[実抽出起動検査](V011_ACTUAL_EMBEDDED_STRICT_STARTUP.json)。

保存場所：`My Drive/Projects/romhack-srw-new/agent-work/SRW_NEW_INTEGRATED_v011_TEST_20261027T1058`。`SRW_NEW_INTEGRATED_v011_TEST.zip.001`〜`.004`と`manifest.json`。全partとmanifestを再取得し、ZIP CRC・実展開CHD SHA一致を確認した。[配布記録](INTEGRATED_V011_DELIVERY.json)。原本/旧媒体は保全、Colabは再開していない。
