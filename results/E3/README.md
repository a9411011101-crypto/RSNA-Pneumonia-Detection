# E3 Phase 1｜Confidence Threshold Sweep

**Phase 1 完成。** 兩模型均選回原操作點 `confidence > 0.10`，在核准網格與固定 NMS 下，沒有找到更低背景 FP/image 且仍達 Recall 下限的門檻。E1 為主基準，E2 為容量對照。NMS Phase 2 尚未執行。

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

**Phase 2 值得做有限度的 NMS 比較**，因 Phase 1 未改善原點。固定目前 Recall 下限和切分，只在校準集選擇 NMS，最後評估預先凍結的操作點。本次已查看保留集的基準結果，如需對 Phase 2 作更強的獨立確認，應保留另一批未參與決策的資料。

Phase 2 已接好正式推論與獨立 Verify，GPU Smoke 和各 NMS 結果待 Colab。Phase 1 圖與 Manifest 原樣保留。Phase 2 圖會在私有 Run 產生，待驗證才加到報告。 [執行指南](../../docs/e3-colab.md#phase-2nms-重新推論)
