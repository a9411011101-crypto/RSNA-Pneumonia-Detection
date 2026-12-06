# E4 正式研究報告｜Hard Negative Mining

[Checkpoint 2 會議摘要](checkpoint-2.md) · [錯誤分析](error-analysis.md) · [完整比較 CSV](comparison.csv) · [差異 CSV](differences.csv) · [來源與圖檔雜湊](report-manifest.json)

## 摘要

正式 Run `formal-e4-v1` 比較 E4-R 每輪隨機重採樣與 E4-H 固定排名取樣。E4-H 主 RSNA 式 AP 為 **0.172011**，比 E4-R 的 **0.154403** 高 **0.017609（+11.40%）**，保存的配對 Bootstrap 95% CI 為 **[+0.012942, +0.022320]**。E4-H 少 1,180 個 FP 框，但 Recall 降 5.48 個百分點，仍通過內部 Recall 約束。E1 的 AP 為 **0.184400**，仍高於 E4-H。正式摘要、逐患者轉移與私有病例圖已核對；原始候選、影像快取與 checkpoint 檔案的本機獨立覆核仍受私有資料可用性限制。

## 研究問題與假設

E3 在預先指定的 confidence／NMS 網格未找到改善操作點。E4 檢驗在相同追加預算下，固定排名負例能否相對每輪隨機重採樣提高主 AP、減少背景 FP，並維持 Recall floor。低 FP 與保有 Recall 是兩個獨立的檢查。 [E3 正式結果](../E3/README.md)

## 資料、方法與公平性

使用 `stage2_seed42_v1` 固定切分，Train 21,347 張，內部 Validation 5,337 張（1,203 陽性、4,134 背景、1,898 GT 框）。E1 Teacher 僅對原始訓練陰性做 Mining。採 512 px、confidence > 0.10、NMS 0.70、max_det 300。排名依最高 confidence、FP 框數、平均 confidence 降序，同分按 ID。Mining 的使用者回報為 16,538 張、2,038 張有 FP、3,578 框及 335.18 秒，附件只附 Mining Manifest，未附可重算這些數字的原件。

兩臂從同一 E1 best.pt 初始化，使用相同正例、batch 類別位置、每輪 4,096／2,048／2,048 配額、batch 32、AdamW、初始 LR 0.0002、線性排程、FP32、5 輪與 1,280 次更新。E4-H 每輪使用固定排名前段且打散，零 FP 樣本可按原規則補位。E4-R 每輪重抽，兩臂因此同時改變難度與跨輪多樣性。正式評估使用第 5 輪。 [實驗協定](../../experiments/E4.md) · [設定](../../configs/E4.json)

![圖 1](plots/mining_workflow.png)

**圖 1。** 流程來自兩組訓練 Protocol、Mining 回執與 Trainer／評估程式。 [SVG](plots/mining_workflow.svg)

## 評估指標與正式結果

主指標為本機 RSNA 式逐影像 AP，confidence > 0.10、NMS 0.70、八個嚴格 IoU 門檻 0.40–0.75。雙空影像排除；有預測的背景以零分計入。輔助 AP 使用 confidence > 0.001。Native YOLO mAP 獨立列出。診斷以 IoU ≥ 0.50 信心排序一對一配對，框級 Recall floor 為 0.5009717868338558，屬研究約束。 [RSNA 式評分說明](../../docs/rsna-ap.md)

**表 1。** 四模型固定內部 Validation。來源為核對過的正式 summary JSON。

| 模型 | 主 AP | 輔助 AP | mAP50 | mAP50–95 | Precision | Recall | F1 | Recall 達標 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| E1 | 0.184400 | 0.013473 | 0.378120 | 0.155125 | 31.91% | 52.48% | 39.69% | 是 |
| E2 | 0.183365 | 0.012573 | 0.382356 | 0.156553 | 33.18% | 51.00% | 40.21% | 是 |
| E4-R | 0.154403 | 0.009642 | 0.384550 | 0.154724 | 22.71% | 67.65% | 34.01% | 是 |
| E4-H | 0.172011 | 0.009908 | 0.380971 | 0.152999 | 27.01% | 62.17% | 37.66% | 是 |

![圖 2](plots/rsna_ap.png)

**圖 2。** 主 AP。E4-H 優於 E4-R，仍低於 E1 與 E2。 [SVG](plots/rsna_ap.svg)

![圖 3](plots/native_vs_rsna.png)

**圖 3。** YOLO mAP50 與 RSNA 式 AP 分面，排序可能不同。 [SVG](plots/native_vs_rsna.svg)

**表 2。** 計時與資源。來源同表 1。E4 是更新迴圈時間；E1／E2 使用歷史 checkpoint 計時，包含不同工作。前向速度只列同一摘要中可核對的 E4 值。

| 模型 | 訓練秒數 | 峰值配置 GiB | 前向 ms／張 |
| --- | ---: | ---: | ---: |
| E1 | 12256.08 | 2.29 | 未提供 |
| E2 | 15474.54 | 4.15 | 未提供 |
| E4-R | 900.20 | 3.88 | 2.488 |
| E4-H | 900.03 | 3.88 | 2.495 |

## 配對 Bootstrap

**表 3。** 直接讀取原始保存的對比及區間，AP 差異另與表 1 全精度分數核對。

| 對比 | AP 差異 | 95% CI | 跨零 |
| --- | ---: | ---: | --- |
| E4-H − E4-R | +0.017609 | [+0.012942, +0.022320] | 否 |
| E4-R − E1 | -0.029997 | [-0.039318, -0.020815] | 否 |
| E4-H − E1 | -0.012388 | [-0.020452, -0.004256] | 否 |

20,000 次、seed 42，在影像分組內按患者配對重抽，兩模型用同一抽樣索引，各自重算有效分母。三個區間均未跨零，E4-H 相對 E4-R 的區間為正，兩臂相對 E1 的區間為負。這是對固定模型與 Validation 抽樣的統計支持，未做多重比較校正，也未重新執行患者 Bootstrap。

![圖 4](plots/bootstrap_forest.png)

**圖 4。** 零線區分差異方向。區間直接取自保存的 Bootstrap 結果。 [SVG](plots/bootstrap_forest.svg)

## Precision–Recall 取捨與錯誤

E4-H 相較 E4-R 的 Precision **+4.29 pp**、Recall **−5.48 pp**、F1 **+3.65 pp**，TP 少 104、FN 多 104、FP 少 1,180。背景 FP/image 自 0.5668 降至 0.4136；至少一個預測的背景影像少 118 張，陽性無預測多 41 張。相較 E1，E4-H 的主 AP **−0.012388（−6.72%）**、Precision **−4.90 pp**、Recall **+9.69 pp**，FP 多 1,064。 [完整差異](differences.csv) · [錯誤分解與補證](error-analysis.md)

![圖 5](plots/precision_recall_f1.png)

**圖 5。** 同操作點的 Precision、Recall 和 F1；虛線顯示 Recall 約束。 [SVG](plots/precision_recall_f1.svg)

![圖 6](plots/detection_counts.png)

**圖 6。** 框級 TP、FP、FN，與影像級錯誤數分開。 [SVG](plots/detection_counts.svg)

![圖 7](plots/background_fp.png)

**圖 7。** 分母固定為 4,134 張背景影像，柱高為每張平均 FP 框數。 [SVG](plots/background_fp.svg)

![圖 8](plots/hard_vs_random.png)

**圖 8。** 固定操作點 H−R，AP／Precision／Recall 以百分點呈現，FP 用框數。 [SVG](plots/hard_vs_random.svg)

## 限制、結論與 E5

本次證據支持固定排名取樣相對 E4-R 的主 AP 改善；E1 仍有最高的主 AP。E1／E2 與 E4 的模型容量、原始訓練或追加策略不同，不能用這些跨實驗差值分離單一因素。影像分母依模型而變，AP 改善可伴隨零分背景影像退出分母及陽性框配對改變，兩者的獨立影響未重算。單次 seed、已使用過的內部 Validation、固定難例池與標註差異限制泛化。保留單一末輪結果，無法據此判定過擬合或其機制。

E5 可用 E1 作主要 detector，測試 ResNet18 軟融合能否在相同 Recall 下限減少背景誤報，並檢查新增陽性漏檢。先確認分類器與評估分割無交集，校準只用預先規劃的資料，另報固定門檻、有效分母與延遲。E4-H 可作次要策略對照。 [研究決策](../../docs/E3-E6-research-decision-review.md)

## 重現與來源

私有結案附件 `_inbox/E4_Research_Results.zip` 共六份 JSON。Evaluation Manifest 的唯一成員為 `summary.json`，已直接核對位元大小和 SHA-256，設定亦與 Evaluation Protocol 一致。兩份訓練 Protocol 的 E1 來源、計畫摘要、預算、程式與環境相同；Mining Manifest SHA-256 與兩臂登錄一致。凍結設定及程式雜湊與本機版本一致，E1／E2 預測來源及 AP 與既有公開回執相符。

E4 末輪權重 SHA-256、1280 步與 Mining 排名來源由 Protocol／摘要支持。結案附件未提供 checkpoint、訓練逐步清單、Mining 預測／排名本體或完整 E4 Validation 候選。後續 `cases-e4-v1` 補上固定操作點診斷所需資料，原始 AP 與 Bootstrap CI 維持既有正式證據。 [公開衍生檔案 Manifest](report-manifest.json)

```bash
python results/E4/plot_report.py _inbox/E4_Research_Results.zip
```

## 逐患者與代表性病例補強

在 5,337 張同圖分析中，141 張背景影像在 E4-H 完全消除原有 FP，23 張出現新 FP。E4-H 新漏掉 114 個 E4-R 命中的 GT，同時補回 10 個 GT。六張私有三欄圖呈現改善、退步與共同失敗，屬刻意挑選的內部驗證範例。外部驗證仍待完成。 [同圖事件、病例說明與重現](error-analysis.md#逐患者錯誤轉移與代表性病例)
