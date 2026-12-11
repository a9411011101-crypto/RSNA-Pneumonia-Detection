# LPQ-01 Notebook 操作與工程驗收

[Notebook](../../notebooks/RSNA_E6_LPQ01.ipynb) 將來源查驗、裁切、配標、CNN、Loss、Optimizer、訓練、等介入對照、正式評分與 Intake 封裝放在各 Cell。預設合成模式。本輪無正式品質模型擬合。[既有研究規格](lpq-tfm-preparation.md)

| Cell | 用途與時間估計 | 持久化及最大重做量 |
|---|---|---|
| 1 | 固定配置、掛載、監控。依 Drive 回應，數秒至數分鐘 | 同一配置重接原 Run；固定 `PROJECT`，共用評分器 ZIP 放至 `E6/tools/rsna-e6-resolution-pilot-v1.4.zip`。GPU runtime 需相容 Torch、Pillow 11.3.0 及 pydicom 3.0.1。該 ZIP 只供共享版本化函式。 |
| 2 | 驗來源、原生 1024 uint8、GT、候選，逐圖解碼、局部裁切與競爭配標。全量 CPU 粗估 30–60 分含後續評估，實際 Drive 吞吐待測 | 32 張一個原子分片。恢復重驗同一批當前來源 SHA，跳過合格裁切。缺損批次重做，來源或配置不相容停止。 |
| 3 | 隔離 Smoke forward/backward 及 loss。秒至數分鐘 | Smoke 回執原子提交；最多重做一 Smoke 批。 |
| 4 | 3 epochs 品質 fit。T4 粗估 0.5–2 小時 | 每 epoch 提交模型、optimizer、scheduler 與 Torch CPU/CUDA RNG。固定 FP32，無 AMP scaler。最多重做一 epoch。 |
| 5 | 歷史 Quality Dev 等介入比較、全圖 AP、bootstrap、圖表 | 每 dev 分片保存預測，bootstrap 每 500 次保存。未提交部分最多一分片或 499 次抽樣；評分與 bootstrap 輸入可重算。 |
| 6 | 驗回執與推論、封裝並下載。時間依產物大小 | Intake ZIP 與獨立 `.sha256` 落 Drive。匯出中斷可重做封裝，先前完整實驗產物保留。 |

**首次真實 Colab 驗收**：只把 `REAL` 設 True，保留 `SMOKE_ONLY=True`。按固定路徑提供評分器 ZIP、候選、GT 與 DICOM。確認明確核准前不輸入口令。獲核准後只跑 Cell 1–3，最多 32 張／角色的像素分片和一個隔離 Smoke。筆記本重開或 Runtime 重置後重跑 1–3，確認批次摘要、完整性及 Smoke 皆可重用，並核對畫面心跳、資源及最近保存時間。Smoke-only 模式鎖住 Cell 4。真實測試需看 Drive 的實際 I/O 行為，不能由本機假定。

| 驗收 | 判定與證據 |
|---|---|
| Research／Data Integrity | **PARTIAL**。核准資料未執行；本機合成配標、等介入數、座標界線與合成摘要可用。原生 Drive 像素、正式計分及代理分布遷移待驗。 |
| Data Discovery & I/O | **PARTIAL**。固定路徑，無全域搜尋。相同查驗批次可跳過裁切，真實原圖讀取率仍待量測。 |
| Execution／Persistent Resume | **PARTIAL**。本機合成測試中斷於 epoch 1，清空 notebook 名稱空間後用持久檔恢復；測過毀損重建、不相容拒絕、阻塞日誌時的心跳與輸出。本機模擬涵蓋 kernel 狀態遺失，非真實 Colab Runtime 或 Drive 鎖定行為。 |
| Notebook／Visualization／Delivery | **PARTIAL**。六格本機合成順序、重跑、ZIP CRC、成員 SHA 與獨立 sidecar 通過；真實 Colab 圖表、Drive 恢復及各正式證據待 Smoke 核對。 |
