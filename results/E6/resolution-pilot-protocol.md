# E6｜固定 E1 權重解析度 Pilot

Run `e6-e1-resolution-v1`。固定設計已備妥，GPU 及新診斷門檻待研究者核准。R512 為 E3 NMS 0.70 Calibration 原圖封存＋A；R768 為相同 E1 checkpoint 與 A，唯一變因為輸入 512→768。TTA 僅引用既有同切分成績。Calibration 2,668 張的順序、GT、分組及切分 SHA 由正式 E3 回執驗證；Holdout 成員只核對隔離。E1 權重 SHA `bceac1dafe1151c35173cbfdfbe5cd4220c866e304e9b6cb09ab2771508218c8`，FP32、單視角、NMS .70、保存下限 .001、max_det 300、Ultralytics 8.3.40。A 為入場嚴格 >.10、Linear IoU >.660、最終嚴格 >.050。

## 公平性與停止條件

本機有 E3 512 候選封存及切分，沒有已驗收的原始 DICOM ZIP 或本機權重。Drive 預期 E1 `E1/runs/e1_yolov8n_30ep_v1/weights/best.pt` 及 `dataset_cache/stage2_yolo512_seed42_v1.zip`。原始 Stage 2 Train DICOM ZIP 路徑及獨立來源 SHA 待研究者確認，目前無法確認 Drive 是否具備。只接受根目錄或 `stage_2_train_images/` 的目標成員，逐張確認 1024² 原始 uint8 單通道。Pillow 11.3.0 的 bilinear 直接生成 512 和 768，pydicom 3.0.1 讀取原始像素；經灰階 PNG 解碼成等值三通道，方形輸入不產生長寬比 padding。所有 2,668 張 native→512 必須逐像素等同正式 PNG；768 直接由 native 生成。Ultralytics 回傳來源 PNG frame 的 XYXY，僅一次轉成 1024 XYWH。任何來源、尺寸、重複成員、座標或雜湊異常即停。

Smoke 固定切分順序最前 16 張，沿用原 batch 16；512 按 ID／候選原序、數量、類別、座標與信心核對，浮點 rtol=0、atol=1e-5。768 同批驗輸出 frame、候選契約及映射。完整 R768 需要相同來源、工具、GPU、Torch 與模型設定的 Smoke 收據。若 512 parity 失敗，不使用舊基準；待排除非解析度差異後再另案核准同來源完整 R512。若記憶體不足先停止；batch 調整須另補兩種 batch 的同樣本 parity，v1 僅支援 16。每批為原子寫入並以雜湊及次序驗證，重接續時跳過已驗批次。

## 評估與判定

既有 RSNA-style 八 IoU 評分及尺寸界線。候選層僅觀察 NMS／floor／max_det 後封存。每 GT 比對無重疊、定位不足、定位合格但未過入場、已過入場的轉移，並另外判斷正式一對一命中；候選跨群不直接作因果歸因。報告各尺寸與門檻覆蓋、AP、P/R/F1、TP/FP/FN、高 IoU、GT 增失、三類 FP、背景從空到有和相反的影像轉移。共同影像分層成對 bootstrap 20,000 次 seed 42，主要比較 R768−R512。

正式政策沿用 [四級決策](../E7/decision-review.md)。完整 Go 須 AP 增益且主要 paired 95% CI 下界 >0、Overall Recall 降幅 ≤1 pp、Small 降幅 ≤2 pp，並至少改善 Small／背景 FP／重複 FP 一項。Conditional Go 共同最多下降 Overall 3 pp、Small 2 pp、Medium／Large 各 5 pp；AP 路徑 ΔAP ≥+.005 且背景或重複 FP 降 ≥5%；互補路徑 Small ≥+3 pp、ΔAP ≥−.002 且背景 FP 增幅 ≤5%。結果由研究者依原政策審核。

額外診斷草案待核准：Small 的 IoU ≥.50 且通過入場候選覆蓋率至少 +3 pp 為實質候選進展。只過這一項標 Research Value；高 IoU 命中與新增零分影像逐組揭露，若高 IoU 命中下降或新增零分影像增加超過基準有框背景的 5%，須先審核取捨。完整性或 Smoke 失敗標 BLOCKED；可信區間及實質效益不清楚標 INCONCLUSIVE；候選及正式操作點均無實質增量、或明顯跨越護欄則停止。這些新增診斷條件待批准，尚無新結果。

## 操作與成本

### v1.4 持久化與遷移

新版使用 `E6/resolution/e6-e1-resolution-v1.4` 與獨立 SSD 目錄。Cell 2 的來源設定採固定路徑，若目前已手動定位，將相同路徑填入新版。每 32 張提交一個 ZIP，共 84 批，內含兩種 PNG、來源 SHA、ID、實作身分與兩種 PNG 的雜湊。每次仍以目前 DICOM 位元組驗來源，恢復時合格批次跳過解碼與逐像素運算。PNG ZIP、E3、切分與權重仍依正式規則驗收。

- A／v1.3 完整且 SSD 仍在：停止舊版的操作應等其自行完成。新版 Cell 2 將 `legacy_work` 指向舊工作目錄。會逐筆核對來源雜湊、512 正式 PNG 位元與兩種 SSD PNG 雜湊，通過才提交新版批次。舊目錄僅讀取。
- B／v1.3 完成但 Runtime 已重置：舊日誌可保留作佐證。完整雜湊、雙解析度 PNG 與回執未持久化，須用 v1.4 重建 2,668 張。
- C／v1.3 未完成：舊版沒有安全可匯入的部分回執。新版另起 Preflight。正在執行的 v1.3 與 Drive 產物保留。

新版 Smoke 只重用完整相容的新版回執。舊版 Smoke 或 R768 不自動混入新版，若舊版已完成推論，可沿原版本評估，避免重算。新版 R768 沿用既有 16 張批次、完整性驗證與 Resume。Cell 5 每 500 次保存 bootstrap RNG 與結果，至多重做一個未提交區間。Cell 6 可獨立驗收摘要、R768 Manifest 和批次，並將 ZIP 與 SHA 回執持久化至 Drive。

Drive 新增容量約等於 2,668 對 PNG 的實際位元組數，另計 84 份 ZIP 索引、回執、bootstrap checkpoint 及最終 Intake。若每對 PNG 合計 0.3–0.8 MiB，批次資料約 0.8–2.1 GiB，實際依影像壓縮率。初次多一趟批次寫入與讀回驗證；空 SSD 恢復多一趟批次讀取，仍須讀 DICOM 驗 SHA。以當次量測吞吐估時。監控的 Drive 日誌異步同步，若無法及時同步，主控台會標出 SSD 日誌位置。v1.4 真實 Colab 顯示、Drive 效能與持久化仍待驗。

### v1.3 監控、效能與重接續

Cell 1 上傳 v1.3 工具 ZIP 並驗 SHA。停止舊 Cell 2 後可沿用同一 Runtime 與 Drive 掛載，執行新版 Cell 1、2。新版使用獨立 SSD 工作目錄。舊版已驗收的正式來源路徑可沿用，舊暫存與中斷的逐圖工作須重新建立。v1.3 完整回執才支援在同一 SSD 重用，重用前仍核對來源雜湊與 512／768 檔案雜湊。未完成暫存沒有可重用的逐圖回執。先前輸出目錄中的資料應保留，任何不相容的推論批次仍由既有身分檢查拒絕。Cell 3／4 維持各自授權與 Smoke 閘門。Cell 5 的 CPU 評估、bootstrap 與私有 Intake 封裝使用相同串流監控。

舊資料夾模式對每個 ID 重走目錄，且首次執行重讀 DICOM 做解碼。新版走訪一次目錄，並對同一份 DICOM 位元組做雜湊、解碼和 512 parity。已知大小的 ZIP 仍須完整雜湊，PNG 解碼只讀指定 Calibration 成員。Notebook 監控 Drive 掛載與單次來源搜尋，CLI 每 10 秒回報工作階段、程序 RSS、I/O 計數、CPU、可用 RAM 與磁碟。GPU 指標用於 Smoke 與推論。處理速度及 ETA 來自真實進度，等待中的單一讀取以 heartbeat 呈現。失敗即停止並記錄當前階段及原始錯誤。

時間以本機合成資料驗證功能，Colab Drive 吞吐仍待量測。掛載、來源搜尋、E3／切分／權重驗證取決於 Drive 回應，首輪無可靠 ETA。PNG ZIP 及可選原始 ZIP 的時間為檔案大小除以當次實際雜湊吞吐。2,668 張若達 2／5／10 張每秒，影像階段約需 22.2／8.9／4.4 分鐘，另計 ZIP 驗證與 SSD 重用查核。Smoke 是兩批各 16 張，待實測後可用 R768 單批耗時乘 167 批估算正式推論，另計 I/O 與啟動。CPU 評估保留原估計 10–25 分鐘，封裝時間依批次與日誌實際大小決定。

### v1.3 Visualization Acceptance

PARTIAL。已在本機驗證真實 tqdm 計數、子程序輸出即時傳遞、慢速工作 heartbeat 與錯誤退出。Colab 進度顯示與真實 Drive 效能待研究者複驗。研究結果圖表 N/A。

## 原始 DICOM 來源模式（v1.1）

Cell 2 可接受兩種等價的原始來源：原始 DICOM ZIP，或已解壓縮的
`stage_2_train_images` 資料夾。兩者都只讀取固定 Calibration 2,668 個
patient ID；不會重新壓縮或掃描整個資料集。

ZIP 模式仍要求研究者提供獨立的 ZIP SHA-256，並以檔案雜湊核對來源。
資料夾模式不要求不存在的 ZIP 雜湊；工具會依固定 ID 順序建立
`native_source` 紀錄，包含每個 DICOM 的相對名稱、大小與 SHA-256，並拒絕
缺件、重複 ID、未預期的 DICOM 檔名或多重路徑。這是本次執行的完整性紀錄，
不是獨立歷史來源證明；若沒有原始來源收據，報告必須保留該限制。

Notebook 會自動尋找常見資料夾與 ZIP；多個候選時要求研究者明確選取。
在進入 GPU Smoke 前，`preflight` 會驗證 Calibration ID、原始解析度、
native→512 像素與正式 PNG cache 的逐像素一致性，以及既有 E3 split、候選
封存與來源契約。這些新來源模式不改變 512／768 模型、座標映射、評分器或
任何研究門檻。

Cell 1 上傳 ZIP 並驗 SHA/成員，Cell 2 掛 Drive 填路徑做 CPU preflight，Cell 3 授權後 Smoke，Cell 4 授權後 archive，Cell 5 CPU 評估及私有 ZIP 下載。Work 在 Colab SSD；持久收據、批次及日誌位於 `MyDrive/RSNA_Project/E6/resolution/e6-e1-resolution-v1/`。新 Runtime 重做來源與 SSD 暫存檢查，Drive 上同身分已驗證批次可續用。保持工具 SHA、來源及輸出目錄。CPU 可解包私有 Intake，用同版 CLI `evaluate --archive ... --split ... --output ...`，毋須 CUDA；要保留首份摘要，選用尚無 `summary.json` 的私有副本。

T4 15–45 分、CPU 評估 10–25 分為估計，另計原始 ZIP 雜湊、逐圖解碼、SSD 暫存與傳輸。512／768 皆先用 batch 16，768 像素量 2.25 倍；VRAM、吞吐與封存大小待 Smoke／回執實測。以已封存 47,884 框作儲存量參考，768 未知。完整 R512 若另案需要，須多一趟 2,668 張，時間自 512 Smoke 吞吐外推。監控顯示真實批次、ETA、資源與日志。
