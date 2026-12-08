# E5-B｜Train-only ResNet18 正式 Run 驗收

**E5-B Completed。** `resnet18-train-only-v1` 的 FROZEN 訓練、FP32 分數、封存完整性及資料隔離均通過驗收。E5 整體維持 Planned，融合尚未執行。 [研究設計與 E5-C 待審協定](../../experiments/E5.md#e5-c待審搜尋協定) · [公開回執](report-manifest.json)

## 檔案與驗證層級

來源為私有 Drive `E5/classifier/resnet18-train-only-v1/` 的本機 ZIP。十份預期產物均取得。以公開回執核對 E1 評估封存、E3 split 與本 Run 的實作指紋，確定實際程式是 `e543a345f9e0e97672e2057876910263239bab49`。新版唯讀工具可讀取原版產物。

| 私有檔案 | 結果 |
| --- | --- |
| `split_manifest.json` | PASS，SHA-256、來源／切分雜湊與正式 E1 記錄一致，包含 Stage 2 註解診斷與快取回執。原始資料檔位元仍需獨立核對。 |
| `classifier_split.json` | PASS，雜湊、唯一 ID、三類映射、Train／Development 互斥、兩組聯集等於原始 E1 Train，均與 E1 Validation 互斥。由凍結設定重算的兩份有序清單完全一致。 |
| `training_manifest.json`、`training_history.json` | PASS，FROZEN、設定、歷史與 LR 排程可核對，按 AP 重現最佳輪 3 及輪 6 停止。 |
| `development_metrics.json`、`development_curves.png` | PASS，雜湊、最佳輪紀錄、計數衍生指標與 PNG 可讀性。缺 Development 逐影像分數，ROC-AUC、AP、Brier 及曲線點僅可核對封存證據。 |
| `best.pt`、`resume.pt` | PASS，檔案 SHA-256 與封存一致。CPU 以 `weights_only=True` 並限縮允許 NumPy scalar／dtype 載入 Resume，確認 best 張量逐一等於 Resume 的最佳狀態，與最後一輪 model 有差異。第 3 輪的標記來自 Resume 與 AP 歷史，未重跑訓練。 |
| `prediction_manifest.json`、`classification_scores.csv` | PASS，權重、前處理、訓練與 E1／E3 回執、分數 SHA-256 一致。5,337 個唯一 ID 完整對齊 E1，分屬 Calibration 2,668／Holdout 2,669，分數有限、落在 [0,1] 且與 sigmoid(logit) 一致。 |

訓練／Development 共 17,077／4,270 張，Normal 5,629／1,452、異常無陰影 7,601／1,856、Lung Opacity 3,847／962。原件記錄 Stage 2 30,227 列、26,684 個唯一 ID、3,543 筆一致重複且衝突或缺漏為 0。訓練與選模程式只讀 `images/train`，正式 Validation 於凍結後才讀。原始 E1 Train 全集核對通過，與驗收的流程均支持這兩組取自正式 Train。Dataset ID 無法證明自然人層級隔離或排除異 ID 重複影像。

## 正式分類結果

ResNet18 ImageNet V1、224 px、batch 64、seed 42、AdamW 0.0003、weight decay 0.0001、加權 BCE、每輪 cosine、±7° rotation、上限 12 輪、patience 3。來源程式與設定回執支持 Training FP16 AMP、Development／推論 FP32。環境為 Tesla T4、Python 3.13.16、Torch 2.14.1+cu130、Torchvision 0.29.1+cu130、scikit-learn 1.6.1、CUDA 13.0。

| Epoch | Train Loss | Development Loss | ROC-AUC | Average Precision | Patience |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0.775713 | 0.687879 | 0.874715 | 0.655843 | 0 |
| 2 | 0.699523 | 0.687144 | 0.878831 | 0.677323 | 0 |
| 3 | 0.659753 | 0.676374 | 0.883089 | **0.696169** | 0 |
| 4 | 0.622352 | 0.676733 | **0.884781** | 0.689807 | 1 |
| 5 | 0.574072 | 0.784824 | 0.861351 | 0.656648 | 2 |
| 6 | 0.500778 | 0.743947 | 0.870655 | 0.665172 | 3 |

第 3 輪 sigmoid ≥0.50 時，TN／FP／FN／TP 為 **2,650／658／192／770**。由混淆矩陣獨立重算 Precision **0.539216**、Recall **0.800416**、Specificity **0.801088**、F1 **0.644351**。封存 Brier 為 **0.136840**。影像分類 Average Precision 與 RSNA-style Detection AP 衡量不同任務。

Train Loss 持續下降，第 4 輪 ROC-AUC 更高但 AP 未改善，第 5 輪 Development Loss 上升且 Specificity 降至 **0.564692**，第 6 輪觸發早停。這些是過擬合與固定門檻敏感性的警訊，尚無跨門檻重算或多次 Run 支持早停策略的優越性。Sigmoid 分數尚未校準。六輪程式計時合計 **1,431.75 秒（23 分 52 秒）**，平均 **238.62 秒／輪**，涵蓋訓練和 Development，未包含 SSD staging、checkpoint 寫入、最終產圖或正式 Validation 推論。最大 CUDA allocated memory 為 **1,064,502,272 bytes（0.991 GiB）**。

歷史 AUC 0.8852 來自 256 px DICOM 的歷史 Run，使用 ROC-AUC 選模，切分來源隔離仍未證實。這次 0.883089 來自 224 px、Train-only Development、按 AP 選定的 checkpoint。兩個數字缺乏共同比較條件，這次的研究價值是可追溯的權重與分類訊號。

## 圖表與重現

![六輪指標、學習率、混淆矩陣與最佳輪](training_summary.png)

圖一使用 [正式 Epoch 彙總](epochs.csv)，虛線標記 AP 選中的第 3 輪。可執行 `python results/E5/plot_report.py` 重畫。

![正式 Development ROC、PR、Reliability 與 Loss](development_curves.png)

圖二為原 Run 匯出的正式彙總 PNG，與原 Manifest 雜湊一致。ZIP 未附 Development 逐影像分數，因此已保留原圖，未從 AUC 或 AP 推造曲線點。

**2026-12-09 成員核對。** 私有收件的原始 `train_split.csv` SHA-256 為 `16eea941556340fc1e0c098db1b96fb3a72f30e113d5d29d0e5ef25083861040`，與 E1 正式回執一致。21,347 個唯一 ID 在分類器兩子集恰好各出現一次，缺漏、額外、重複與交集皆為 0。CSV 原 Class／Target 映射一致，依排序後 ID、二元分層、seed 42 及 80／20 重現清單。正式 Validation 使用已核對的 E1 封存 ID 比對。

**必要補件：無。** 原 Stage 2 CSV 及完整快取的本機原始位元核對仍屬證據限制。Development 逐影像分數未附，無法獨立重算 ROC-AUC、AP、Brier 或曲線點。此驗收未重新訓練或推論。
