# E7 路線 B｜Train-only 候選框品質學習準備

**Prepared for CPU preflight；正式訓練待授權。** 來源盤點沿用既有紀錄。目前沒有新取得且已驗收的 OOF／detector-unseen 封存。S1 的低信心漏檢、S2 全局縮框未改善 AP、S3 的候選覆蓋、R2 的跨模型互補與 FP 代價，以及 Soft-NMS B 的 Private 優勢與 Small Recall 損失，共同支持候選層級的研究假設：固定候選幾何與 NMS，使用推論可得特徵重新評分，是否能相較 **A** 保住或增加小病灶命中，並控制背景和重複 FP。 [既有資料稽核](learned-quality-readiness.md) · [Soft-NMS 結案](soft-nms-closure.md)

## 最小合法資料方案

本機以已確認雜湊的 Train CSV 唯讀試算得到 detector-fit **15,370**、detector-dev **1,708**、quality-fit **3,202**、quality-dev **1,067**。本機試算未讀取 Validation GT 或保存私有角色清單。Colab 的雙切分來源及快取驗收仍依下方閘門。

以正式 Train 的 21,347 個 dataset Patient ID，按原三類影像分組，用固定 seed 42 的 SHA-256 排序切分。約 80% 為 detector 可見資料，其中 10% 僅作 detector checkpoint 選擇，餘下作 detector fit。約 20%（約 4,270 張）完整排除於 detector 擬合、checkpoint 選擇、挖負例及任何暖啟動之外，再切品質 fit 75%、品質 dev 25%。實際角色人數及類別數由私有回執產生。四組互斥、並集等於 Train、均排除正式 Validation／Test。以 dataset Patient ID 隔離，跨 ID 自然人重複尚不可判定。

單支 YOLOv8n 短程 Pilot，上限 5 epochs、512、batch 16、seed 42。初始化須鎖定官方 Ultralytics COCO `yolov8n.pt` 的發行來源、版本與 SHA-256，確認無本專案資料後才准用。E1／E4 checkpoint 曾見原 Train，因此禁止拿來初始化代理 detector。按 fit 內 detector-dev 的 mAP50–95 選定 checkpoint，平手採最早 epoch。封存只在未見池推論，原 NMS 0.70、floor 0.001、max_det 300，保留原順序、完整分數及轉回原影像 XYWH 的幾何。以固定 Train 原標註按 ID 對應，驗證陽性及空影像、尺寸與邊界。影像前處理沿用已驗收 512 PNG 快取。

代理 detector 與正式 E1 的訓練量、難度、分數及定位能力可能不同。在凍結後，以無標籤分布核對每圖候選量、原 Confidence、尺寸分布、NMS 上限及三類覆蓋，同時報告 Train-only dev 上的候選 AP 與分層錯誤。Calibration 使用正式 E1 封存評估轉移，品質模型及標準化器維持原權重。分布不合格或 Calibration 失敗即停止，不用正式 Validation GT 回頭擬合。

| 選項 | 可得到的證據 | 時間與決策 |
|---|---|---|
| 單一隔離代理 detector | 成本低，能驗證候選未被訓練見過及特徵是否有區辨力；代理轉移偏差仍在 | 推估單支 T4 45～90 分鐘，CPU 15～40 分鐘。第一輪優先，先測 staging、顯存與每 epoch 時間。 |
| 完整三至五折 OOF | 可覆蓋更多 Train 陽性及負例，仍須逐折證明 detector 選模也排除被評分 fold | 三折短程 T4 約 2.25～4.5 小時，CPU 30～90 分鐘，現階段暫緩。 |

以上均為估計，未執行實測。按歷史 E1 約 18 框／圖粗估，未見池約 7.7 萬候選，需另留快取與 checkpoint 空間。最後兩小時保留作結案。首個 epoch 預估若會侵占此預留，停止在已驗證的 checkpoint。

## 第一版品質模型與決策

- **特徵**：原 Confidence、正規化面積、對數長寬比、正規化中心、同模型最大 IoU、IoU ≥0.10 鄰近數及優先鄰近數、Linear Soft-NMS 的衰減分數與損失。特徵衰減以封存候選全體、IoU >0.50、同分原索引計算，保留衰減至零的記錄。GT、最大 GT IoU、病灶尺寸標籤及配對結果均不提供給預測函式。首版無跨模型、分類器或 ROI 特徵。
- **配標**：原 Confidence 由高至低、同分原順序，一對一 IoU ≥0.50 的 TP 為正，未配對框為負。多個框可高重疊同一 GT，但只有一框為 TP。最大 GT IoU 只當定位診斷，背景無 GT 使用空值；Duplicate 由正式配對後重疊已命中 GT 判定。重評分後以最終順序重做配對，不能沿用原 TP 標籤當成新成績。
- **擬合與前置門檻**：最多兩個 CPU 擬合臂，Confidence-only 與全特徵，都用 quality fit、StandardScaler 與 Logistic Regression（C=1，無超參數搜尋）。在 quality dev 報告逐候選 AP、三類 FP／TP 與按原尺寸分層錯誤；全特徵必須提高候選 AP，且權重 0.10 的固定重評分在 dev 相較代理 A 的整體 Recall 降幅不超過 1 pp、Small Recall 降幅不超過 2 pp，方可提出轉移驗證。quality dev 不加入最終擬合。品質分數是模型輸出，校準性尚未驗證。
- **部署候選**：凍結全特徵模型，使用 \(q=(1-w)s+w p\) 取代原入場分數，保持幾何及原候選索引。以 q 嚴格 >0.10 入場，再用 A 的 Linear 衰減、最終嚴格 >0.050。這可讓原低於 0.10 的候選競爭，也可能放大背景 FP。只比較 **三組** w=0.05／0.10／0.15。凍結 A 是唯一主要基準，B 僅為 Score-oriented 描述性對照。禁止改門檻、改 NMS、增加特徵網格或事後切換主要基準。
- **Calibration／凍結**：完整 Go 維持 AP 優於 A、整體 Recall 降幅 ≤1 pp、Small Recall 或背景／重複 FP 至少改善一項，加上來源通過。正式申請也以 Small Recall 降幅 ≤2 pp 控制風險。若無完整 Go，採原四級 Conditional：Overall／Small／Medium／Large 最大降幅 3／2／5／5 pp；AP 路徑 ΔAP ≥0.005 且背景或重複 FP 減少 ≥5%；互補路徑 Small Recall +3 pp、ΔAP ≥−0.002 且背景 FP 增幅 ≤5%。優先完整 Go，依 AP、Small Recall、較少背景 FP、預登記順序選一組。Conditional 先 AP 路徑，再互補路徑；後者優先 Small Recall，然後 AP、較少背景 FP、順序。最多一個 Freeze 供另案申請。只有局部觀察標 Research Value，無條件達標或隔離失敗則 No-Go。禁止擴大搜尋。
- **正式 Holdout**：須另授權，僅比較唯一凍結設定與 A。沿用同一正式評分器、20,000 次、seed 42 三類分層患者配對 95% 百分位區間，保存八 IoU AP、每組 Recall、背景／重複 FP、FP／FN 及 GT 救援與損失。歷史 Holdout 和 Kaggle 已被多次使用。若來源、移轉或結果失敗，保留 A/B 基準並停止；本次不安排 Kaggle 提交。

## Colab 分段及私有回執

1. **可執行，CPU**。下載固定 GitHub commit ZIP、上傳並運行準備 Notebook 第 1～3 格。第 1 格檢查 ZIP 路徑與 CRC 並列印 SHA-256，以下載來源的 SHA-256 核對。第 2 格只用人造框做 Logistic Regression Smoke。第 3 格核對正式分割與原始標註雜湊（僅讀位元組），保存 `private_roles.json`、`plan_receipt.json` 到 `E7/learned-quality/prep-v1/`。相同來源、實作和設定的完整計畫可安全重用；不完整或不符時保留原件並另開 Run。
2. **待授權，GPU staging 與 detector**。重用 `inspect_cache`／`stage_cache`，先核對正式 ZIP／sidecar、SSD 容量、初始化 digest。從 SSD 用 detector-fit／dev 名單建立 YOLO data.yaml，驗證 Trainer 解析後的實際成員與允許名單一致。用 Ultralytics 固定版本及 batch／epoch 進度；首 epoch 分離 staging 時間，回報 ETA 與峰值顯存。保存每輪及 last/best Checkpoint、optimizer、scheduler、epoch、環境及 manifest。中斷以同設定與完整 `last.pt` 恢復並核對 epoch，一旦來源改變另開 Run。跨 Runtime 數值一致性待真正 Smoke。
3. **待授權，未見池封存**。對 `quality_fit`、`quality_dev` 只生成一次候選。每批使用原子寫入，記錄 ID 順序、checkpoint、roles、設定與 SHA-256，透過現有進度元件顯示 batch、影像數與 ETA。Resume 只略過回執完整且設定一致的批次，最後驗證聯集、唯一性及未見證據。
4. **待授權，品質與評估**。私有品質權重回執保存 scaler／係數、特徵順序、標籤版本、fit/dev 與候選雜湊。各臂原子保存結果與執行時間，先校驗所有已保存回執再跳過。後續正式 Calibration／Holdout 的 Freeze、選擇及評估均另案。本 Notebook 尚未接入實際 GPU Trainer 或正式批次回復入口。

最小 Drive 原件皆相對於 `/content/drive/MyDrive/RSNA_Project/`：`E0_rerun/splits/stage2_seed42_v1/{train_split.csv,val_split.csv,manifest.json}`、`stage_2/{stage_2_train_labels.csv,stage_2_detailed_class_info.csv}`、`dataset_cache/stage2_yolo512_seed42_v1.{zip,json}`。初始化只補官方權重原件、發行識別與 SHA-256，勿以歷史 checkpoint 代替。未取得 Colab 私有原件，未執行該端 preflight。兩次自主 Kaggle 額度未動用。 [Colab 準備 Notebook](../../../notebooks/RSNA_E7_Learned_Quality_Preparation.ipynb) · [配置](../../../configs/E7-learned-quality.json)
