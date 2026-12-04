# E2 模型容量比較

正式 Run `e2_yolov8s_30ep_v1` 的本機 Verify 已通過。**正式研究結案。** E1 正式 Evaluation 回執與配對輸入已完整覆核。E1 同口徑成本與原始資料獨立覆核保留為研究限制。原件位於私有 Drive `RSNA_Project/E2/runs/e2_yolov8s_30ep_v1/`。 [實驗設計](../../experiments/E2.md) · [來源與公開檔雜湊](report-manifest.json)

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

E2 背景少 85 個 FP 框，主要來自異常無陰影組（921 → 838）。1,203 張陽性影像中，394 張無門檻以上的預測，521 張無 TP；後者另涵蓋 127 張有預測但無匹配框的影像。這提供定位或配對失敗的候選，影像審閱前無法確定原因。E2 在 conf 0.05／0.10／0.20 的診斷 Precision 為 0.207／0.332／0.528，Recall 為 0.673／0.510／0.304。逐圖共同與獨有事件見下節。 [分組原始表](group_errors.csv) · [門檻掃描](threshold_sweep.csv) · [比較表](comparison.csv)

### 追加核對與人工審閱

補件的六份檔案與正式 E2 Evaluation ZIP 及最終 Manifest 逐一符合 SHA-256。Native Validation 與預測回執均指向 E2 的最佳權重，預測的固定切分 SHA-256 與 E1 一致。重算 E2 逐圖結果後，逐列與 `per_image.csv` 相符。這六份是同一份 E2 產物的副本。同一切分雜湊可支持彙總比較，後續 E1 補件已完成一對一配對，見下節。

固定門檻下，可優先審閱異常無陰影且有多個 FP 的 215 張、正常組有 FP 的 3 張、陽性無預測的 394 張、有預測卻完全未匹配的 127 張，以及已匹配部分 GT 同時仍有 FN 的 185 張。這些是 E2 篩選出的候選，待人工核對標註、框位置與重複預測。候選 ID 和影像保持私有。

## E1／E2 同圖配對

E1 私有 Evaluation ZIP 的 Validation 回執符合已公開 SHA-256；預測回執與 Validation 回執都指向 E1 正式 best.pt 雜湊。E1 的 334 批逐一符合各批回執，串接結果等於正式預測檔；重算的逐圖與分組表逐列一致，分組表也符合正式公開雜湊。補入的 E1 上層 Evaluation Manifest 與 E1 公開記錄的 SHA-256 一致，所列 13 份 ZIP 成員均以大小與 SHA-256 核對。回執的訓練紀錄摘要、分析版本、Native CSV 和預測 SHA-256 與正式來源相符。因此前次配對使用的預測與逐圖檔已通過上層回執驗證。E1 best.pt digest 由原驗收及兩份評估回執交叉支持，本次工作區沒有 E1 權重可獨立重算。E2 由最終 Manifest 驗證。兩組評估設定、切分 SHA-256、5,337 個唯一 patientId、分組及依序排列的 1,898 個 GT 框均一致。

| 固定門檻事件 | 兩組皆有 | 僅 E1 | 僅 E2 |
| --- | ---: | ---: | ---: |
| 背景影像至少 1 個 FP（4,134 張） | 414 | 114 | 70 |
| 異常無陰影影像至少 1 個 FP（2,364 張） | 411 | 113 | 70 |
| 正常影像至少 1 個 FP（1,770 張） | 3 | 1 | 0 |
| 陽性影像至少 1 個 FN（1,203 張） | 655 | 39 | 51 |
| 陽性影像完全無 TP | 456 | 42 | 65 |
| 陽性影像完全無門檻以上預測 | 326 | 29 | 68 |
| 陽性影像有預測但完全未配對 | 90 | 53 | 37 |
| 同一個 GT 框未被匹配（1,898 框） | 836 | 66 | 94 |

背景 FP 框數在 219 張下降、143 張上升、3,772 張持平。陽性 FN 框數在 60 張下降、88 張上升、1,055 張持平。E2 淨增的 23 張完全無 TP 影像，來自完全無預測淨增 39 張、有預測但未配對淨減 16 張。未配對原因待人工審閱。共同背景 FP 按同圖事件計數，未核對兩組誤判框是否出現在同一位置。

| 診斷差異（E2−E1） | 觀察值 | 配對 bootstrap 95% CI |
| --- | ---: | ---: |
| 背景 FP/image（框／張） | −0.0206 | [−0.0314, −0.0097] |
| 背景有 FP 影像率（百分點） | −1.06 | [−1.72, −0.44] |
| 框級 Recall（百分點） | −1.48 | [−2.77, −0.21] |
| 陽性無 TP 影像率（百分點） | +1.91 | [+0.25, +3.57] |
| 陽性至少 1 個 FN 影像率（百分點） | +1.00 | [−0.58, +2.49] |
| 陽性有預測但未配對影像率（百分點） | −1.33 | [−2.91, +0.25] |

以 patientId 排序，在陽性、異常無陰影與正常三組內各自有放回抽取原組人數。每次抽中的患者及其全部框由兩模型共同使用。20,000 次重抽樣，NumPy PCG64 seed 42，取 2.5／97.5 百分位。框級 Recall 每次用抽樣後 GT 框數作分母。探索區間未做多重比較修正，限此切分、固定模型及診斷設定，未涵蓋重訓、標註或外部資料變異，亦不適用於原生 YOLO mAP。已選出 24 張同圖案例候選，患者 ID 留在私有本機，影像原因待人工覆核。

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

本次固定切分與 seed 下，增大容量只帶來小幅 mAP 增益，同時降低 Recall，背景 FP 則減少。現有證據適合讓 E1 擔任低成本基準，E2 保留為對照。單一 seed 無法推論訓練穩定性或顯著性。配對 bootstrap 已估計固定模型與切分的抽樣變異；多 seed 才能補充訓練變異。標註框、資料分布及缺少外部驗證限制解讀。 [E3～E6 決策](../../docs/E3-E6-research-decision-review.md)

## 跨模型簡報圖

| 圖 | 目的、來源與建議講法 | 限制 |
| --- | --- | --- |
| [A｜E0 SSD／E1／E2 四指標](plots/e0_e1_e2_metrics.png) | 以 E0 SSD 正式結果頁、E1/E2 的 native metrics.json 對照。在同一固定 Validation 上，E2 相對 E1 的 mAP 略升、Recall 回落。 | Historical E0 僅在 E0 結果頁另列。圖中無 Kaggle 分數；E0 至 E1 同時改了訓練時長與相應排程。 |
| [B｜E1／E2 訓練收斂](plots/e1_vs_e2_training_curves.png) | 沿用兩組正式 results.csv 的原始四分面圖，mAP 和 box loss 各自使用 Y 軸。報告時標出 E1 最佳 Epoch 30、E2 最佳 Epoch 25，兩組後段趨勢接近。 | 單次逐輪趨勢不足以證明穩定收斂速度或過擬合。 |
| [C｜同圖誤判與漏檢](plots/e1_e2_paired_errors.png) | 讀取配對彙總 JSON，依 4,134 張背景與 1,203 張陽性分組比較共同和獨有事件。E2 較少背景誤判影像，同時較多完全無 TP 的陽性影像。 | 柱高是影像數。共同事件只表示同一影像發生錯誤。 |
| [D｜配對 Bootstrap 95% CI](plots/e2_minus_e1_bootstrap.png) | 從重算的配對彙總繪圖，三面板各用自身單位與零基準線。這次固定模型下，背景每張 FP 降、框級 Recall 降、陽性完全無 TP 率升。 | 區間限固定切分及門檻，未包含不同訓練 seed 的變異，也未做多重比較修正。 |
| [E｜模型成本](plots/e1_e2_model_cost.png) | 從正式 capacity_comparison.csv 分面比較。E2 權重更大、配置峰值更高、累計訓練更久，mAP 增益相對有限。 | E1 無同口徑參數量；GFLOPs 和推論時間欠缺配對測量。訓練時間包含驗證與備份，同型號 GPU 無法消除 session 差異。 |

公開重畫由 Repository 根目錄執行 `python results/E2/plot_comparisons.py`。圖 C／D 讀取 [配對彙總 JSON](paired_comparison.json)。具備兩組私有 Evaluation ZIP 與上層回執時，加 `--regenerate-paired` 可核對整份回執並重算彙總。圖表來源及雜湊見 [來源 Manifest](report-manifest.json)。E3 優先在事先指定的最低 Recall 約束下檢查背景 FP，將無預測與有預測但無配對分開追蹤。

## 原始 Run 報告圖表索引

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
