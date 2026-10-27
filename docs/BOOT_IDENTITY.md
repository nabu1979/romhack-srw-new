# 固有boot名 / emulator serial

本人 `1793139754.794579` が他作品と被る `NEWBOOTEXE` の変更を要求。先行EXの実装を先に照合した。

## 選択
ISO内wrapper名を **`SRWNEW.EXE`**、SYSTEM.CNFのBOOTも同名へ変更する。DuckStationの通常派生IDは **`SRWNEWEXE`**。提案段階の `SRWNEWMOD.EXE` はbasename9字のため、EXが採用するISO8.3契約外として不採用。局所成果物名`NEWBOOT.EXE`と元target`SLPS_005.50`、core内参照は変更しない。CHD外名/volume名だけの変更ではない。

## 先行根拠
- EX main `d98798237766538fbad0701947e55977abba5800` の `implementation/media/plan_media.py:14,102–114` は `SRWEXMOD.EXE` とSYSTEM.CNFを一致させる。`implementation/build_core.py:65–66,90` は元target名を保持。`docs/DUCKSTATION_IDENTITY.md:20–24` は8.3・root record・SYSTEM両endianサイズ・sector parityを契約化。
- DuckStation公式 `cde17ace5a151369be0cca44f07d46a4d6456f4e/src/core/system.cpp:765–859` はSYSTEM.CNFのBOOTからprefix/`;1`を除去、`:708–740` はdot除去/大文字化、`:4318–4343` はdatabase/custom serialがない場合に派生IDを使用する。stock IDを偽装しない。
- NEWの既知配布は旧`NEWBOOT.EXE`。EXの`SRWEXMOD.EXE`とは別。未調査の全softwareについて世界的一意性を保証する意味ではない。

## 互換上の扱い
同公式source `:1398–1403` は個別設定をserial.ini、`:5928–5934` はstate名をserial、`:6141–6153` はPerGame memorycardをserialから選ぶ。新IDでは8MB個別設定/カードの自動引継ぎを仮定しない。共有カード・タイトル別カードは別方式。**本人の旧カード/ステートを自動改名・削除しない。** 新版試用時のIDと8MB設定・カード選択を確認する。旧媒体は保持する。

## 実装と検証状態
`new_media` は旧名を既定値として再現性を保持し、新版だけ明示`boot_filename='SRWNEW.EXE'`を選択。許可名はこの2個のみ、任意の名前/9字basename/二重wrapperは拒否。ISOrootの可変長recordとSYSTEMサイズを再計算し、元target/音声/他ownerを保持する。`new_bgm_media`へ同名を伝播。
24局所媒体テストPASS（新3＋既存21）。新実媒体のBOOT参照/19hook起動/14故障条件/EDC-ECC/両track往復はまだ未実行。実emulatorのcustomserial設定によるoverrideは操作しない。
