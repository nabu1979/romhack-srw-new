# MAP表示leaseのGPU返却境界

確認日2026-10-26。原BOOT SHA256 `72062905696ec39575ed3593f3d3a93f6fc330263d7f1328afb76e737ac05a50` の関数/文字列/呼出し表と限定命令モデル。実GPU転送・画面確認ではない。production sourceは未変更。

## 原APIと通常frame順序

- `80052150` は原debug文字列 `LoadImage` (80031650)を参照、`800521B4` は `StoreImage` (8003165C)を参照。両者はa0=RECT pointer、a1=転送bufferを保存し、API table `[80061298]=80061258` の+08 enqueue経由で+20=800536B0(Load)、+1C=80053904(Store)へ渡す。単に関数returnしたことと転送完了を混同しない。
- `80051F28` は `DrawSync` (8003160C)を参照し、同table+3C=800543E8へmodeを渡す。table/pointerは原BOOT値であり、将来runtimeで置換されていないことの照合が必要。
- 通常mainloop `80031B84` はDrawSync(0)→VSync待ち→`80031BDC` mainVM→`80031BE8..31C0C` 登録callbackを昇順実行。既定登録ならgraphics runnerがrendererより先。末尾でdoublebufferを切り替えて31B84へ戻る。
- よってgraphics FFでslotを退役した次frameのmainVMは、通常のGPU drain呼出しより後に来る。ただし原mainloopはDrawSyncの戻り値を検査しない。**次frameを待つだけで無条件に旧VRAM/metadataを復元してよいとはしない。**

## DrawSync(1)の限定判定

800543E8内部ではmode1時、software queue indices 800613A4/800613A8の差をmod64で求める。空でないとdrain関数80053FB0を呼ぶため、純粋なread-only status関数として扱わない。

queue空のときにも以下を確認する：

1. `[80061380]=1F8010A8` (DMA2 CHCR)のbit24がclear。
2. `[80061374]=1F801814` (GPU status)のbit26がset。
3. どちらか未成立なら1、両成立なら0を返す。

[限定test](../tools/test_map_gpu_fence.py)は元wrapperと内部命令を、queue空×DMA busy/idle×GPU ready/not-readyの4ケースで実行。1 test PASS、load-delay hazard0、stack以外の書込みなし。MMIO値は合成固定値であり、DMA/GPU実行、非空queue、IRQ・timeoutをモデル化していない。

## 設計への制約

[task/queue lease](MAP_PRESENTATION_LIFETIME.md)のowner確認・子孫退役と、GPU使用終了は別条件。元DrawSync(0)で待った次frameでも、復元直前にsoftware queue空と元API/pointer一致を照合し、限定pollが0のときだけ元資源を返す設計が候補になる。非空/忙しい場合は協調待機し、completionや結果commitを捏造しない。実転送後の内容一致、palette/texture RECTの範囲、旧source保持またはVRAM退避の完全性は別途必要。これだけで表示lease全体の安全性は成立しない。
