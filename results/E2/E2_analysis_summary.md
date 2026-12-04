# E2 模型容量比較

正式 Run `e2_yolov8s_30ep_v1` 的本機 Verify 已通過。**產物驗證完成，研究結案部分完成。** 同圖錯誤交集、E1 同口徑模型成本、原始資料來源的獨立覆核仍待補證。原件位於私有 Drive `RSNA_Project/E2/runs/e2_yolov8s_30ep_v1/`。 [實驗設計](../../experiments/E2.md) · [來源與公開檔雜湊](report-manifest.json)

## 正式評估與收斂

| Native YOLO 指標 | E1 YOLOv8n | E2 YOLOv8s | E2 − E1（百分點） | 相對變化 |
| --- | ---: | ---: | ---: | ---: |
| Precision | 0.405313 | 0.415235 | +0.9922 | +2.45% |
| Recall | 0.427320 | 0.410432 | −1.6888 | −3.95% |
| mAP50 | 0.378120 | 0.382356 | +0.4236 | +1.12% |
| mAP50–95 | 0.155125 | 0.156553 | +0.1429 | +0.92% |

資料來源為各組獨立 best.pt Validation。共同使用 5,337 張、512 px、batch 16、conf 0.001、NMS IoU 0.70、max_det 300。mAP50–95 為 IoU 0.50 至 0.95 的平均 AP。此處沒有 RSNA 官方分數。

兩組各有 30 個 Epoch。E2 best epoch 為 25，與逐輪 mAP50、mAP50–95 及 Ultralytics fitness（0.1 × mAP50 + 0.9 × mAP50–95）的最高點一致，E1 三者均在 30。E2 train box loss 由 2.31092 降至 1.78422，validation box loss 由 2.54639 降至 1.88346。兩組後段曲線接近，E2 在第 25 輪達峰後未再超越該峰。單次曲線不足以證明穩定收斂較快或發生過擬合。 [E2 原生指標](metrics.json) · [逐輪紀錄](results.csv) · [E1 正式摘要](../E1/E1_analysis_summary.md)

## 診斷錯誤

兩組使用相同的 post-NMS 預測設定、confidence > 0.10、IoU ≥ 0.50，按信心排序一對一配對。5,337 張 E2 預測含 1,898 個 GT 框。本機從原始預測重算配對、逐圖統計、分組與門檻掃描，結果與匯出一致。

| 診斷量 | E1 | E2 |
| --- | ---: | ---: |
| Box TP | 996 | 968 |
| Box FP | 2,125 | 1,949 |
| Box FN | 902 | 930 |
| 無陰影背景 FP（4,134 張） | 926 | 841 |
| 背景 FP/image | 0.2240 | 0.2034 |
| 背景有至少一個 FP 的影像 | 528 | 484 |

E2 背景少 85 個 FP 框，主要來自異常無陰影組（921 → 838）。1,203 張陽性影像中，394 張無門檻以上的預測，521 張無 TP；後者另涵蓋 127 張有預測但無匹配框的影像。這提供定位或配對失敗的候選，影像審閱前無法確定原因。E2 在 conf 0.05／0.10／0.20 的診斷 Precision 為 0.207／0.332／0.528，Recall 為 0.673／0.510／0.304。逐圖共同／獨有錯誤需以同一 patientId 對齊 E1 私有預測。 [分組原始表](group_errors.csv) · [門檻掃描](threshold_sweep.csv) · [比較表](comparison.csv)

### 追加核對與人工審閱

補件的六份檔案與正式 E2 Evaluation ZIP 及最終 Manifest 逐一符合 SHA-256。Native Validation 與預測回執均指向 E2 的最佳權重，預測的固定切分 SHA-256 與 E1 一致。重算 E2 逐圖結果後，逐列與 `per_image.csv` 相符。這六份是同一份 E2 產物的副本。同一切分雜湊可支持彙總比較，逐圖一對一配對仍需 E1 的逐圖原件。

固定門檻下，可優先審閱異常無陰影且有多個 FP 的 215 張、正常組有 FP 的 3 張、陽性無預測的 394 張、有預測卻完全未匹配的 127 張，以及已匹配部分 GT 同時仍有 FN 的 185 張。這些是 E2 篩選出的候選，待人工核對標註、框位置與重複預測。候選 ID 和影像保持私有。

取得 E1 逐框證據後，先核對兩邊患者 ID 唯一、集合相同、分組及 GT 相符，再計算背景 FP 與陽性漏檢的共同和獨有事件。配對 bootstrap 擬以患者為重抽樣單位，在三組內有放回地成對抽樣，重算 E2−E1 的背景 FP/image 與框級 Recall，再取 95% 百分位區間。此方法估計固定切分與已訓練模型的抽樣變異；原生 YOLO mAP 區間還需要可重建同一評估器的候選與設定。本次缺 E1 逐框證據，尚未估計配對區間。

## 成本與研究決策

| 測量 | E1 | E2 |
| --- | ---: | ---: |
| Unfused one-class 參數量 | 待同口徑量測 | 11,135,987 |
| GFLOPs（THOP、512、batch 1、2 FLOPs/MAC） | 待同口徑量測 | 18.3309 |
| best.pt 大小 | 6,228,202 B（來源回執） | 22,497,258 B（本機核對） |
| CUDA peak allocated | 2.292 GiB | 4.152 GiB |
| Checkpointed training elapsed | 12,256.08 s | 15,474.54 s |
| 每 Epoch 平均 | 408.54 s | 515.82 s |
| Native Validation forward | 待同口徑量測 | 6.044 ms/image |

兩組記錄 Tesla T4、相同軟體版本、同尺寸與 batch。E2 權重約 3.61 倍、GPU 配置峰值約 1.81 倍、累計耗時高 26.3%。累計耗時包含訓練內驗證和備份；E2 曾恢復執行，I/O 與 session 條件可影響耗時。Forward 時間排除前後處理。 [容量原始表與測法](capacity_comparison.csv)

本次固定切分與 seed 下，增大容量只帶來小幅 mAP 增益，同時降低 Recall，背景 FP 則減少。現有證據適合讓 E1 擔任低成本基準，E2 保留為對照。單一 seed 無法推論訓練穩定性或顯著性。若取得配對預測，可在同一驗證集按 patientId 配對 bootstrap 並重算同一指標，估計抽樣變異；多 seed 才能補充訓練變異。標註框、資料分布及缺少外部驗證限制解讀。 [E3～E6 決策](../../docs/E3-E6-research-decision-review.md)

## 報告圖表索引

以下皆為正式 E2 Run 的原圖，E1 比較來源為已核對的公開彙總。雜湊、大小及原始相對路徑見 [來源 Manifest](report-manifest.json)。

| 圖表 | 可報告的觀察與限制 |
| --- | --- |
| [四指標](plots/e1_vs_e2_metrics.png) | mAP 增幅小且 Recall 下滑。條圖沒有不確定性區間。 |
| [mAP 與 box loss](plots/e1_vs_e2_training_curves.png) | 兩組 loss 下降而後段曲線接近。逐輪資料與獨立 best.pt 驗證分開。 |
| [分組 FP/image](plots/e1_vs_e2_fp_per_image.png) | 最大背景差異出現在異常無陰影組。FP/image 是框數除以影像數。 |
| [TP／FP／FN](plots/tp_fp_fn_summary.png) | E2 無 GT 組只有 FP，陽性有 930 個 FN 框。框數無法直接換算成有漏檢的影像數。 |
| [Precision–Recall](plots/precision_recall_curve.png) | 診斷曲線接近且有交錯；這是固定 NMS 下的門檻掃描。 |
| [F1–Confidence](plots/f1_confidence_curve.png) | 兩條曲線峰頂接近；圖上候選閾值需要獨立確認。 |
| [匹配 IoU](plots/iou_distribution.png) | 約 0.7–0.8 有較多 TP 框；只顯示通過固定門檻且成功配對的框。 |
