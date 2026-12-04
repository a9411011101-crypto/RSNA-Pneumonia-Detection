# E3 正式結案｜Recall 約束下的後處理

## Phase 1｜Confidence Threshold Sweep

**Phase 1 完成。** 兩模型均選回原操作點 `confidence > 0.10`，在核准網格與固定 NMS 下，沒有找到更低背景 FP/image 且仍達 Recall 下限的門檻。E1 為主基準，E2 為容量對照。Phase 2 結果見下節。

E1 校準原操作點 Recall 為 **489／957 = 51.0972%**。減去 **1 個百分點**後，凍結共同下限為 **50.0972%**。兩組各有 51 個校準候選，11 個達標；從 0.10 提至 0.11 時，E1／E2 校準 Recall 降至 48.17%／48.07%。兩模型選定操作點與原點完全重合，以下每列同時代表基準與選定點。

| 子集 | 模型 | Confidence > | Recall | Precision | F1 | 背景 FP/image | TP／FP／FN | Recall 達標 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 校準 | E1 | 0.10 | 51.10% | 31.47% | 38.95% | 0.2225 | 489／1,065／468 | 是 |
| 校準 | E2 | 0.10 | 50.47% | 33.52% | 40.28% | 0.1964 | 483／958／474 | 是 |
| 保留 | E1 | 0.10 | 53.88% | 32.35% | 40.43% | 0.2254 | 507／1,060／434 | 是 |
| 保留 | E2 | 0.10 | 51.54% | 32.86% | 40.13% | 0.2104 | 485／991／456 | 是 |

| 子集 | 模型 | 陽性影像 | 無預測 | 有預測但無 TP | 配對部分 GT 且仍有 FN |
| --- | --- | ---: | ---: | ---: | ---: |
| 校準 | E1 | 601 | 193 | 61 | 99 |
| 校準 | E2 | 601 | 209 | 52 | 91 |
| 保留 | E1 | 602 | 162 | 82 | 97 |
| 保留 | E2 | 602 | 185 | 75 | 94 |

每個子集均有 2,067 張背景影像。背景 FP/image 使用背景上的 FP 框數除以背景影像數。TP／FP／FN 表涵蓋全部影像。這是固定操作點診斷結果，不等同 native YOLO 評估的 Precision、Recall 或 mAP。保留集未參與本次門檻選擇，但來自先前已用過的 Stage 2 Validation，屬內部評估。結論限指定候選網格、保存的 post-NMS 預測、NMS IoU 0.70 及匹配 IoU ≥ 0.50。

![Recall vs Background FP/image](recall_vs_background_fp.png)

左圖是校準候選，右圖只顯示基準與凍結點。基準圓圈與選定菱形在本次重合。垂直虛線為共同 Recall 下限。兩組在保留集都通過。E2 的背景 FP/image 較少，也有較多陽性無預測及 FN。

## 來源與重現

- [完整校準網格](calibration_sweep.csv) · [凍結選擇](selection.json) · [機器可讀結果](results.json) · [公開 Manifest 與 SHA-256](manifest.json)
- 來源是 E1／E2 正式 Evaluation ZIP、上層 Manifest 與預測回執。個別切分名單、來源原件及日誌留在私有執行目錄。公開 Manifest 保存輸入、程式與產物雜湊，以及私有切分的摘要。
- 在 repo 根目錄配置相依套件後執行 `python -m src.e3 phase1 --inbox _inbox --output _inbox/E3/<new_run>`，以同一份正式輸入重現。Colab 可將輸出直接寫到私有 Drive。 [操作指南](../../docs/e3-colab.md)

## Phase 2｜固定 Confidence 的 NMS Sweep

正式 Run `e3_nms_phase2_v1` 在 Tesla T4 以同一環境重新推論全部需要的 NMS 設定，包含 0.70。Confidence 採嚴格 > 0.10，匹配 IoU ≥ 0.50，封存候選地板 0.001、max_det 300。兩階段共用同一份凍結切分與完整精度 Recall 下限 **0.5009717868338558**。

| NMS IoU | E1 校準 Recall | E1 背景 FP/image | E2 校準 Recall | E2 背景 FP/image | 兩模型達標 |
| --- | ---: | ---: | ---: | ---: | --- |
| 0.50 | 48.07% | 0.1829 | 47.75% | 0.1655 | 否 |
| 0.60 | 49.63% | 0.1950 | 49.32% | 0.1761 | 否 |
| 0.70 | 51.10% | 0.2225 | 50.47% | 0.1964 | 是 |
| 0.80 | 52.25% | 0.2869 | 51.41% | 0.2477 | 是 |

0.50、0.60 減少了背景 FP，但 Recall 低於下限；0.80 達標，但背景 FP 多於 0.70。僅用校準表重新套用選擇規則，兩模型皆選 **0.70**。保留集只評估 0.70，因凍結點與基準重合。保留集 E1／E2 Recall 分別為 **53.88%／51.54%**，皆達標。所有選定點指標及三類陽性漏檢數與上方 Phase 1 的對應列一致。

![Phase 2 Recall vs Background FP/image](phase2/recall_vs_background_fp.png)

**簡報主圖。** 左面板讀取完整 [校準 NMS 表](phase2/calibration_nms.csv)，虛線左側的候選未達 Recall 下限；右面板來自 [保留評估](phase2/results.json)，只展示凍結的基準點。先說明 0.50／0.60 雖能減少誤判卻會犧牲 Recall，再比較 0.70 與 0.80。圖用同一尺度，保留集未展示未選候選的結果。上方 Phase 1 圖保留作 Confidence 掃描的補充證據。

### 來源、完整性與限制

- 本機從正式 Drive ZIP 匯出副本執行獨立 Verify，核對公開 4 項、私有 30 項、Smoke 24 項，以及 18 組共 1,734 份批次回執。重新串接批次與合併預測一致。校準 2,668 張與保留 2,669 張的 ID、分組及 GT 皆與 Phase 1 相符；128 張 Smoke 全屬校準集。以封存預測重算全部正式統計。
- 兩組模型的權重與 Run Config 摘要符合已登錄正式來源，E2 權重亦有本機位元組核對。E1 權重、原始 Stage 2 檔及快取 ZIP 在本機結案時採用正式回執佐證。Run 日誌記錄 GPU Smoke 與正式驗證成功；本機另對 ZIP 成員通過 Verify。私有回執及完整預測保留在原始成果包。
- [凍結選擇](phase2/selection.json) · [校準表](phase2/calibration_nms.csv) · [結果 JSON](phase2/results.json) · [公開 Manifest 與 SHA-256](phase2/manifest.json) · [原始產圖程式](../../src/e3_nms.py)
- 正式計時合計約 456 秒，涵蓋 26,682 張次的推論與 I/O。計時不含另行 staging 的完整工作流程，亦不代表純 GPU forward。
- 在固定權重、單一內部切分與兩階段分別調一個參數的網格內，兩階段均未找到較佳操作點。這份結果沒有測試完整 Confidence × NMS 聯合網格，也未涵蓋其他後處理、訓練 seed 或外部資料。
- E4 的動機更明確：在 E1 主基準、固定操作點與共同 Recall 約束下，檢查從訓練分割挖掘的異常無陰影負例，能否減少背景 FP；同時監看完全無預測與 FN。E4 仍待執行。 [E4～E6 決策](../../docs/E3-E6-research-decision-review.md)
