# E1 分析摘要

E1 `e1_yolov8n_30ep_v1` 的正式歷程含完整 30 epochs，`training_complete.json` 記載 **epoch 30** 為 best.pt 的來源。使用者回報 Colab 獨立 Verify 已回傳 `BACKUP_COMPLETE`。本機已核對最終 Run Manifest 的 **47／47** 項，檔案大小與 SHA-256 均相符，包含根目錄 `plot_manifest.json` 及兩份權重。26 張圖的紀錄也逐項符合圖表 Manifest。 [公開匯入 Manifest](report-manifest.json)

## 資料完整性與補件報告

| 項目 | 核對結果 |
| --- | --- |
| 圖表 Manifest | `plot_manifest.json` 本體符合最終 Manifest。26 張圖的 SHA-256、大小與輸入 `plot_data.json` 的雜湊相符。 |
| 最佳與最終權重 | 實際對收件區的 `best (1).pt` 和 `last.pt` 計算 SHA-256，分別符合正式 `weights/best.pt` 和 `weights/last.pt`，也符合訓練完成紀錄。兩檔雜湊不同；最佳權重的雜湊並與 Validation 和預測收據相符。權重原件留在私有儲存區。 |
| Dataset Cache Sidecar 與 Stage 2 來源 SHA-256 | 已於原始訓練流程完成來源驗證，但尚未由目前工作區獨立核對原始檔案。固定切分清單、Run 記錄的來源雜湊與 E0 SSD 對照均已核對。此範圍不影響報告使用本次已驗證的正式 Run 產物。 |

E0 比較基準為 [Reproduced SSD](../E0/README.md#e0-rerun-ssd)，其設定與結果頁雜湊均符合 E1 的來源紀錄。E1 [完整精度指標](metrics.json)與原生 YOLO CSV、驗證收據及先前回報值相符。兩組是 YOLOv8n，使用相同 Train／Validation 清單 SHA-256、5,337 張驗證影像、512×512、Ultralytics 8.3.40 和 batch 16 的獨立 YOLO Validation。E0 沿用該版本的 Validation 預設，E1 明列 confidence 0.001、NMS IoU 0.70、max_det 300。

| YOLO Validation 指標 | E0 SSD | E1 | E1 − E0（百分點） | 相對 E0 |
| --- | ---: | ---: | ---: | ---: |
| Precision | 0.407014 | 0.405313 | −0.1701 | −0.42% |
| Recall | 0.384055 | 0.427320 | +4.3265 | +11.27% |
| mAP50 | 0.348584 | 0.378120 | +2.9536 | +8.47% |
| mAP50–95 | 0.138118 | 0.155125 | +1.7007 | +12.31% |


相對變化以 E0 SSD 為分母。這一次固定切分比較支持延長訓練改善主要指標 mAP50–95 的假設。Recall 上升、Precision 略降，代表這次改善伴隨誤判取捨。E1 延長訓練時也改變線性衰減週期，且 E0 的 Albumentations 版本未知。單次比較無法量化變異、區分排程效果或證明外部泛化能力。YOLO mAP 與 Kaggle／RSNA 官方分數分開解讀。

## 訓練曲線與效率

[正式訓練歷程](results.csv)的逐 epoch mAP50–95 在 epoch 10、20、30 分別為 **0.12559、0.14740、0.15537**，最高點是 epoch 30，和完成紀錄中的最佳 checkpoint epoch 一致。這些值來自逐輪驗證，最終獨立驗證為 **0.155125**。後段增幅變小，但記錄到第 30 輪仍有改善，現有資料無法判定再多跑是否更好。

E0 SSD 的日誌耗時為 **4,314.89 秒**，E1 單一程序的末列為 **12,220.00 秒**，總耗時約 **2.83 倍**。逐輪平均約 **431.49／407.33 秒**。這是兩次日誌的描述性比較，並非 GPU throughput 基準。E1 另記錄 checkpoint 累計 **12,256.08 秒**及 PyTorch 峰值配置 VRAM **2.29 GiB**，兩種計時口徑分開閱讀。原 E1 比較圖產製時未提供 E0 歷程，圖中的 E0 秒數標為 Not Available，因此本頁以兩份已核對的逐輪 CSV 補上比較。

## 固定門檻的分組錯誤

Confidence > 0.10、NMS IoU 0.70、配對 IoU 0.50，依信心由高到低做一對一框配對。兩組使用相同條件。正框配對與候選保留方式的有限差異仍可能影響門檻附近數字。E1 [分組統計](group_errors.csv)已用逐圖證據重加總。無 GT 框的兩組沒有可計為 FN 的正框。

| 影像組別 | 影像數 | E0 → E1 TP | E0 → E1 FP | E0 → E1 FN | E0 → E1 FP/image |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lung Opacity | 1,203 | 910 → 996 | 1,087 → 1,199 | 988 → 902 | 0.903574 → 0.996675 |
| No Lung Opacity / Not Normal | 2,364 | 0 → 0 | 804 → 921 | 0 → 0 | 0.340102 → 0.389594 |
| Normal | 1,770 | 0 → 0 | 4 → 5 | 0 → 0 | 0.002260 → 0.002825 |

在同一診斷門檻下，E1 多配對 **86** 個陽性框、少漏 **86** 個，但共增加 **230** 個誤判框。異常無陰影組新增 **117** 個 FP，是 E2 比較與後續難負例研究值得追蹤的問題。 [信心門檻掃描](threshold_sweep.csv)

## 報告圖表索引

本節所有 E1 圖的 Run 為 `e1_yolov8n_30ep_v1`。含 E0 的圖亦對應 `e0_rerun_ssd_v1`。圖檔來源、SHA-256、時間與公開檔名見 [匯入 Manifest](report-manifest.json)。

| 圖表 | 來源與主要觀察 | 報告意義及限制 |
| --- | --- | --- |
| [訓練總覽](plots/training_summary.png) | `results.csv` 的 Train／Validation box loss 整體下降，兩項 mAP 整體向上。 | 說明 30 輪的學習歷程。Box loss 只描述定位損失的一部分，不能單憑曲線斷言泛化。 |
| [mAP50–95 by Epoch](plots/map5095_by_epoch.png) | `results.csv` 的主要指標中段有回落，後段較平，第 30 輪最高。 | 說明延長訓練仍帶來後段增益。逐輪分數與重新載入 best.pt 的獨立驗證分開閱讀。 |
| [E0／E1 指標比較](plots/e0_vs_e1_metrics.png) | E0 SSD 彙總及 E1 原生 YOLO Validation。Recall 和兩項 mAP 上升，Precision 略降。 | 適合作為主要結果投影片。只比較固定驗證集，不能用於解讀 Kaggle Score。 |
| [Precision–Recall 診斷曲線](plots/precision_recall_curve.png) | [門檻掃描](threshold_sweep.csv)，固定 NMS 0.70、配對 IoU 0.50，保存信心下限 0.001。圖呈現提高 Recall 時 Precision 整體降低。 | 說明門檻取捨，供日後 E3 決定比較範圍。曲線基於保存的 NMS 後候選，與原生 YOLO AP 的算法分開。 |
| [分組 TP／FP／FN](plots/tp_fp_fn_summary.png) | [分組統計](group_errors.csv)，固定診斷門檻。漏框集中在有陰影組，異常無陰影組也有 921 個 FP。 | 顯示整體指標背後的錯誤來源。柱高是框數，分組影像數不同，無 GT 的組別不計 FN。 |
| [E0／E1 分組 FP/image](plots/e0_vs_e1_fp_per_image.png) | E0 SSD 與 E1 的分組彙總。異常無陰影組由 0.340102 升到 0.389594，陰影陽性組也增加。 | 顯示 Recall 增益伴隨額外誤判。平均每圖框數不等於含誤判影像比例。 |
| [TP 框 IoU 分布](plots/iou_distribution.png) | 私有 `plot_data.json` 的已配對 TP，採固定診斷門檻。996 個 TP 中，有 678 個 IoU 介於 0.60 與 0.85。 | 說明配對成功後的定位重疊程度。樣本已通過 IoU 0.50，分布不包含未匹配框或低於門檻的候選。 |
| [FP 信心分布](plots/false_positive_confidence.png) | 私有 `plot_data.json` 的固定門檻誤判。2,125 個 FP 中，有 1,446 個信心落在大於 0.10 至 0.20。 | 說明為什麼低信心區值得掃描。移除該區也可能移除 TP，不能只憑此圖選門檻。 |

其餘 18 張圖留在私有匯出包。個別 loss 或 mAP 圖部分與總覽重疊，E0／E1 歷程及效率圖缺少 E0 值。權重、完整預測、匹配逐筆資料、影像與原始匯出檔維持私有。E2 沿用固定切分與 30 epochs，優先檢查模型容量能否改善定位而不增加異常無陰影組的 FP/image。
