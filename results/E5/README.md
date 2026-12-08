# E5-B｜Train-only ResNet18 正式 Run 驗收

**E5-B Completed。** `resnet18-train-only-v1` 的 FROZEN 訓練、FP32 分數、封存完整性及資料隔離均通過驗收。E5-C 已完成校準，整體 E5 仍待 E5-D。 [研究設計與 E5-C 核准協定](../../experiments/E5.md#e5-c待審搜尋協定) · [公開回執](report-manifest.json)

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

## E5-C｜Completed，Calibration only

以核准協定 `cac664f9934e41ee8bd5367b91d47fa7392ab2e8` 執行 `calibration-e5c-v1`。E1 搜尋前核對正式封存 96,036 框、E5-B 分數與 E3 互斥成員。Calibration 只有 2,668 張；Holdout 的 2,669 張只在來源查核中比對成員。D0 逐項重現 E3 的框級基準，D1 的 0.10 與 D0 完全相同，共用同一組計算。RSNA-style AP 與直接評分原框也一致。Recall 下限固定 **0.5009717868338558**。

| 方法 | 最佳可行參數 | 可行／不可行 | RSNA-style AP | Recall | Precision | F1 | TP／FP／FN | 背景 FP/image | 預測框 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| D0 | t=0.10 | 1／0 | 0.176668 | 0.510972 | 0.314672 | 0.389486 | 489／1,065／468 | 0.222545 | 1,554 |
| D1 | t=0.10 | 9／6 | 0.176668 | 0.510972 | 0.314672 | 0.389486 | 489／1,065／468 | 0.222545 | 1,554 |
| F1 | t=0.10，g=0.25 | 6／9 | 0.172814 | 0.504702 | 0.313433 | 0.386709 | 483／1,058／474 | 0.219158 | 1,541 |
| F2 | t=0.125，w=0.05 | 14／1 | 0.167752 | 0.526646 | 0.285391 | 0.370180 | 504／1,262／453 | 0.253507 | 1,766 |
| **F3** | **low=0.10，high=0.125，g=0.25** | **13／2** | **0.177289** | **0.510972** | **0.315484** | **0.390108** | **489／1,061／468** | **0.220610** | **1,550** |

**F3 為唯一主融合凍結點。** 它是 Recall 合格點中 AP 最高的融合設定，較 D0 與 D1 均增加 **0.000620614**（0.0621 個百分點）。背景 FP 由 460 降為 456，全部 FP 也正好減少 4。沒有新增框、低信心 TP、GT gain 或 loss。此設定在高分圖沿用 0.10，只在低分圖收緊門檻，改善幅度小且限 Calibration。

F1 的最佳點減少 7 個 FP，同時失去 6 個 D0 已命中的 GT，AP 下降。F2 的最佳點有 17 個原操作點以下的 TP、17 個 GT gain 及 2 個 GT loss，但 FP 多 197 個，AP 下降。其 15 組皆核對為圖內保留候選順序無變化。固定每圖 p 且 0≤w<1 時，q 對同圖 s 單調遞增。逐設定結果將候選新增／移除與同集合換回原分數順序的配對診斷分欄，保留精確配置和來源供事後重現。F2 的 t=0.15、w=0.05 有更高 AP 0.180071，但 Recall 0.471264 未達標；F3 的 low=0.10、high=0.15、g=0.75 也因 Recall 0.480669 排除。較佳的未約束 AP 沒有改變選模規則。

完整 61 組、八個 IoU AP、組別耗時和候選診斷見 [正式 CSV](calibration/calibration_sweep.csv) 與 [機器可讀結果](calibration/calibration_results.json)。下圖同時呈現 Recall 約束、各臂最佳點、背景 FP 與成本。

![E5-C Calibration trade-offs, feasible winners and compute](calibration/calibration_summary.png)

![E5-C D1 curve and F1 F2 F3 AP sensitivity heatmaps](calibration/parameter_sensitivity.png)

單次 CPU 執行約 **12.0 秒**（含 Preflight 與輸出、至 Freeze Verify 前），CPU time **9.17 秒**，Windows peak working set **89.1 MiB**。逐設定計時合計 **8.24 秒**，D0／D1 0.10 的計算計入 Preflight。每組保存帶雜湊回執，終端顯示設定、61 組進度、elapsed／ETA、指標、可行性及目前最佳點。私有回執和日誌留在 `_inbox/E5/calibration-e5c-v1/`。 [搜尋來源與參數回執](calibration/search_protocol.json) · [Freeze Manifest](calibration/freeze_manifest.json) · [圖表重現程式](plot_calibration.py)

E5-C Freeze 保留 D0、D1、三個可行融合臂及主／次比較。原檔中的 `LOCKED_NOT_EVALUATED` 記錄凍結當時的狀態。可執行 `python -m src.e5_fusion verify --output results/E5/calibration` 唯讀驗證。後續另外獲授權的結果見下節。

## E5-D｜Completed，正式內部 Holdout

以授權 Commit `4c6ae4f0ed9f57826e2d7fe5aa162d72faed4db6` 的 Freeze 為唯一設定來源。E5-B 回執、E5-C 全 61 點與逐檔雜湊、凍結程式、E1 封存及 E3 成員均通過核對。以獨立入口讀取互斥的 2,669 張 Holdout，先驗 D0 完整重現 S2，再計算融合。D0 的 RSNA-style AP **0.19198097145036505**、八 IoU AP、507／1,060／434 及三尺寸分層與正式基準完全一致。D1 的選取框、分數、順序、逐影像配對、指標與 D0 完全相同，逐抽的 F3−D0 與 F3−D1 亦完全相同。兩項預登記比較只有一份數學證據。

| 方法 | Calibration AP | Holdout AP | Precision | Recall | F1 | TP／FP／FN | 背景 FP／image | 陽性圖 FP | 重複 FP |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| D0 | 0.176668 | 0.191981 | 0.323548 | 0.538789 | 0.404306 | 507／1,060／434 | 466／0.225448 | 594 | 201 |
| D1 | 0.176668 | 0.191981 | 0.323548 | 0.538789 | 0.404306 | 507／1,060／434 | 466／0.225448 | 594 | 201 |
| F1 | 0.172814 | 0.191323 | 0.325777 | 0.534538 | 0.404829 | 503／1,041／438 | 451／0.218191 | 590 | 201 |
| F2 | 0.167752 | 0.184177 | 0.299943 | 0.563231 | 0.391433 | 530／1,237／411 | 515／0.249153 | 722 | 262 |
| F3 | 0.177289 | 0.191873 | 0.324968 | 0.536663 | 0.404810 | 505／1,049／436 | 457／0.221093 | 592 | 201 |

五臂皆符合 0.5009717868338558 的預定 Recall 下限，沒有依 Holdout 修改設定。D0／D1、F1、F2、F3 的預測框數分別為 1,567、1,544、1,767、1,554；陽性無預測影像為 162、169、160、165，背景有預測影像為 272、259、267、265。 [完整指標與校準對照 CSV](holdout/holdout_summary.csv)

### AP 差異與配對不確定性

| 方式（Holdout） | ΔAP | 95% CI | 97.5% CI 敏感性 |
| --- | ---: | --- | --- |
| **F3−D0** | **−0.000108** | [−0.002872, 0.002055] | [−0.003261, 0.002348] |
| **F3−D1** | **−0.000108** | [−0.002872, 0.002055] | [−0.003261, 0.002348] |
| D1−D0 | 0 | [0, 0] | [0, 0] |
| F1−D0（探索） | −0.000658 | [−0.004459, 0.002634] | [−0.005122, 0.003059] |
| F2−D0（探索） | −0.007804 | [−0.014572, −0.000918] | [−0.015539, 0.000228] |

在三類影像內以 Dataset Patient ID 為單位做 20,000 次配對重抽，seed 42，每次重新計算各臂有效影像分母。95% CI 採 2.5%／97.5% 線性分位點；主比較另報 1.25%／98.75% 的 Bonferroni 敏感性區間。兩主比較實際重合，敏感性區間屬保守查核。F2 的未調整區間支持 AP 下降的探索性訊號，較寬區間跨零。F3 的兩個區間均跨零，現有數據不足以證明提升 AP 或與 E1 等效。分類模型權重固定，區間未涵蓋訓練種子變異。 [Bootstrap CSV](holdout/bootstrap_summary.csv)

### 同一 GT 與候選框的錯誤轉移

| 凍結方法對 D0 | TP gain／loss／net | FP gain／removal | 背景 FP gain／removal | 重複 FP 淨變 | 定位型 FN 淨變 | 低分正式救回 |
| --- | --- | --- | --- | ---: | ---: | ---: |
| F1 | 0／4／−4 | 0／19 | 0／15 | 0 | −4 | 0 |
| F2 | 28／5／+23 | 204／27 | 72／23 | +61 | −19 | 28 |
| F3 | 0／2／−2 | 0／11 | 0／9 | 0 | −1 | 0 |

TP 轉移以同圖 GT index 計，FP 轉移以 E1 原候選索引計。重複 FP 沿用 S1 定義。定位型 FN 指仍有保留框但最佳 IoU <0.50 的未匹配 GT；刪除整張圖的框也可讓該計數下降，解讀時需合看陽性無預測及 TP 得失。F2 新增／移除候選為 232／32，圖內排序變動為 0。在原 s≤0.10 的保留框中有 28 個正式 GT 救回，但新增 FP 超過移除 FP，背景 FP 淨增 49。影像級 sigmoid 仍未校準，也無法代表個別框的正確性。

| 方法 | Small（296 GT） | Medium（328 GT） | Large（317 GT） |
| --- | ---: | ---: | ---: |
| D0／D1 | 73／296（24.66%） | 171／328（52.13%） | 263／317（82.97%） |
| F1 | 71／296（23.99%） | 169／328（51.52%） | 263／317（82.97%） |
| F2 | 81／296（27.36%） | 180／328（54.88%） | 269／317（84.86%） |
| F3 | 72／296（24.32%） | 170／328（51.83%） | 263／317（82.97%） |

### 研究決策與成本

F3 的 Calibration AP 優勢約 +0.000621，Holdout 轉為 −0.000108。兩區都有背景 FP 抑制與 Precision 小幅增加；Holdout 額外失去一個小 GT 與一個中 GT。F1 兩區均出現減 FP、減 TP 與 AP 下降。F2 兩區均提高 Recall、降低 Precision 且 AP 下降，小病灶的小幅增加伴隨 FP 代價。這些結果支持繼續研究低分候選的品質辨識，未建立凍結融合優於 E1 或等預算 detector-only 對照的證據。先前 Holdout 使用與校準家族選擇均可能造成樂觀偏差。本研究屬內部確認，沒有新的外部泛化證據。

E5-B 額外訓練與 Development 計時 **23 分 52 秒**、GPU allocated 峰值 **0.991 GiB**。額外 ResNet18 分類推論時間未量測。Holdout 五方法的本機診斷及配對共約 **0.64 秒**，其中 D1 的 **0.006 秒**是等價檢查；F3 為 **0.151 秒**。Windows 私有 Bootstrap checkpoint 寫入一度中斷；依回執重用已完成五臂及前 3,750 次抽樣，成功續至 20,000 次。成功續跑 invocation 為 **11.72 秒**（CPU **10.92 秒**，峰值工作集 **93.07 MiB**），未計首段執行。這是使用封存分類分數的分析成本，部署仍多一個分類推論模型。F3 的 AP 證據和實際幅度均未支持把此成本納入預設模型。

![Holdout comparison, calibration contrast, errors and FP](holdout/holdout_comparison.png)

![Size recall, eight IoU points, paired forest plot and cost](holdout/holdout_diagnostics.png)

可用公開 [正式 summary](holdout/summary.json) 執行 `python results/E5/plot_holdout.py` 重畫。 [正式評估 Manifest](holdout/report-manifest.json) · [E6 待審矩陣](../../experiments/E6.md)
