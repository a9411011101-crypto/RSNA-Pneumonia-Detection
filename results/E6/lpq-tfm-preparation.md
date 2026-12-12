# E6｜LPQ-01 與 TFM-01 準備規格

這兩個識別碼獨立於已完成的 Resolution／Existing Rescue。D 尚非研究者結案決策。原 No-Go、最佳模型及兩次自主 Kaggle 額度延用。

## LPQ-01｜Learning-based Local Pixel Quality

固定來源相對於 `MyDrive/RSNA_Project/`：原始 DICOM `stage_2/stage_2_train_images/<patientId>.dcm`、PNG 備援 `dataset_cache/stage2_yolo512_seed42_v1.{zip,json}`、候選與 Manifest `E7/learned-quality/e7-quality-pilot-v1.2/{quality_fit,quality_dev}/`、原標註 `stage_2/stage_2_train_labels.csv`。按固定 ID 讀檔或查 ZIP member，缺件即列路徑。PNG 備援可做工程對照，不能替代原生像素的主要比較。原始 DICOM 的像素契約及完整 Train 覆蓋待 Drive 端查驗。

候選／GT 用已驗代理，不重訓 detector。正式啟動前要求 4,269 張 ID、角色隔離、候選順序與 Manifest SHA 對齊，原生單通道 uint8、1024×1024、XYWH 邊界，逐張對照原 GT 與原 PNG 前處理契約。Quality Dev 1,067 張已曾參與研究，限探索。代理為短程訓練、與正式 E1 有信心、定位與框密度差異，也缺少 TTA 的跨視角競爭。獨立驗證須另備合法 detector-unseen／OOF 候選與未參與選模的開發資料。[原料與成本](local-quality-data-feasibility.md)

固定草案：候選池只用每張原始信心 >0.05 且 ≤0.10 的框；以既有代理 A 為原輸出。在 Train-only，先分配原已命中病灶，再按固定順序與 IoU >0.50 一對一配對剩餘病灶。同病灶其他框標競爭負例，背景與定位失配分別統計。輸入單通道 64²、框中心固定 1.5 倍上下文，使用三層 3×3 CNN（16／32／64）、全域平均池化、單 logit、BCE、Adam 0.001、batch 64、3 epochs、seed 42；這些是待核准的單一探索規格。每張有候選的影像最多加一框，quality 與 confidence control 都挑一框並用該影像候選池相同最大原信心作新增框排序分數；原 A 框與分數不變，不做新門檻搜尋。正式評估須重配全部框與八 IoU。探索成功需低信心真命中增益的 95% CI 下界 >0、背景新入分母不增加、Overall／Small 護欄維持，且全圖 AP 未下滑；候選不足、來源不符或任一守門條件不符即停。歷史代理 4,269 張的 CPU 前處理／評估估 30–60 分、品質 T4 約 0.5–2 小時；尚未實測此草案。

## TFM-01｜Training-free 機制審查

保留一個待審診斷：沿正式 TTA 配對，只移動原框中心至原圖與逆映射翻轉中心的等權中點。尺寸、分數、順序和框數固定；無對應或越界即保留原框。與 D0 及既有較高 confidence 選框比較全圖 AP、八 IoU、Small 與 GT 增失。Oracle 僅證明有定位互補；中點假設可能因共同偏差或錯配失敗。先重現 D0 並核對配對，若 AP 或高 IoU 缺可信增量、Small 或既有召回受損即停。CPU 粗估 10–25 分，無新增 GPU 或模型訓練。

單一可逆平移視角在既有紀錄中未見直接對照，但需新推論且填充可能造成偽影，暫緩。跨來源支持僅確認同一候選可作新訊號假設；現有重疊／confidence 支持沒有足夠證據，停止擴展。非學習品質排序若僅重用舊 IoU／confidence，也停止。保留既有 Union、WBF、P1、P2、較高 confidence 定位選框與解析度結果，不重開搜尋。[證據審查](dual-track-decision-review.md)

LPQ-01 能研究影像外觀、背景及同病灶競爭，新資訊較多，資料與外部遷移風險較大。TFM-01 只隔離位置效應，重用現有成對封存，成本低；兩者的競賽價值尚無獨立證據。探索性結果不得標為正式 Go。

## 工程交付與停止點

[Notebook](../../notebooks/RSNA_E6_LPQ_TFM_Preparation.ipynb) 為**合成資料準備原型**，包含可讀的裁切、競爭配標、模型、Loss、對照、中心候選生成及 ZIP 匯出示範。實際私有 Drive loader、完整固定 A／TTA 重建與正式評分、原生資源非阻塞監控尚未接入。原型的合成分數不得用於研究判定。

正式交付契約：來源驗收一次原子回執；裁切／配標及推論以 32 張私有分片提交（中斷最多重做一分片）；訓練每 epoch 原子保存模型、optimizer、scheduler、適用的 scaler、RNG 與資料順序（最多重做一 epoch）；評分每患者批次、bootstrap 每 500 次保存（最多重做一患者批次或一抽樣區間）；日誌每 20 秒同步，任務結束再提交。以固定設定與來源內容摘要分隔 Run，恢復驗收批次、完整清單、雜湊及完成狀態。Drive 寫入與資源採樣走獨立工作，主畫面只讀最新快照。最終 ZIP 必含來源、Preflight、Smoke、批次、模型與評估回執、日誌、設定、圖與匯出清單。匯出當下保存獨立 SHA sidecar。大型裁切／模型可獨立保存並附位置及雜湊。此段保存頻率為正式實作要求，原型只涵蓋合成檢查點與 ZIP 的局部機制。

交付前必須通過空 SSD 恢復、腐敗拒絕、斷點重跑、慢 I/O 心跳隔離、正式驗收包清單及 SHA 檢查。真實 Colab 重置與瀏覽器驗收未完成時標 PARTIAL。未完成上述閘門前，不發正式執行版或使用私有研究資料執行。
