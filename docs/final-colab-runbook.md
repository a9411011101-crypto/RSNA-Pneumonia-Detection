# 最終獨立 Colab｜操作與工程驗收

使用 [最終 Notebook](../notebooks/RSNA_Final_YOLOv8n_TTA_D3.ipynb)。Notebook 內含全部專案核心程式，可在 Colab 直接閱讀與執行。歷史 0.14161 只作背景。本次正式模型、評估及 CSV 使用本 Run 的權重與回執。

## 重現與交付流程

![F：從 SHA 與 Smoke 到正式交付](figures/f-reproducibility-delivery.svg)

圖 F 的實線框表示前置證據已具備，虛線框表示正式 Run 階段仍待收件；跨 Runtime 訓練恢復尚未實測。 [Smoke 與固定 Snapshot 驗收](final-colab-smoke-acceptance.md)

## 乾淨 Runtime Smoke

1. 選 GPU Runtime，將原始資料放在 `/content/drive/MyDrive/RSNA_Project/stage_2/`。需要 `stage_2_train_labels.csv`、`stage_2_detailed_class_info.csv`、`stage_2_sample_submission.csv`，以及 `stage_2_train_images/`、`stage_2_test_images/` 或同名 ZIP。原始資料保持私有。
2. 按順序執行全部 Cell，保持預設 `MODE="smoke"`、`RUN_ID="smoke-final-v1"`、`ENABLE_FORMAL=False`。首次安裝後若 NumPy 已載入舊版，重啟 Runtime 並從第一格執行。安裝及 Drive 掛載會顯示啟動狀態。
3. 初始化來自 Ultralytics 官方 assets 的 `v8.3.0/yolov8n.pt`，由 Notebook 下載後記錄實際 SHA。此輪沒有下載或證實歷史初始化位元。Smoke 後人工核對發布身分與 SHA，正式模式填入經核對的 `EXPECTED_INIT_SHA256`。
4. 確認兩份完整切分 SHA 通過，Smoke 只轉換 32 張 Train、16 張 Validation，訓練一輪；另跑 Validation／Test 各 16 張雙視角。預期有 AP 表、訓練曲線、`smoke-preview.csv`、Intake 及 SHA，最後發布 `final-colab/smoke-final-v1/smoke-pass.json`。請停在這裡。
5. 正式執行另用 `MODE="formal"`、新 `formal-...` Run ID，經核准後開啟 `ENABLE_FORMAL`。Notebook 要求相同環境與初始化、完整切分 SHA、Smoke 回執及正式開關。正式結果完成後另存含輸出的 Notebook，再下載 Intake 與 SHA。

## 空間與續跑

既有 Smoke 若只在 Intake 遇到 `stage-log.jsonl` SHA mismatch，請在相同 Runtime 保留現有變數與 Drive 產物，單獨貼上執行[封裝與候選診斷替換格](../notebooks/final_intake_recovery_cell.py) 全文。舊版先計算日誌摘要，隨後封裝監控在開啟 ZIP 前追加 Running 日誌，兩次讀取內容因此不同。新版將所有成員讀成固定快照，日誌繼續寫在原檔，封裝與摘要使用同一批快照位元。候選診斷僅讀取已持久化的 Validation／Test 浮點批次，輸出原圖、翻轉候選數、Confidence 分位數、T2 入場、Soft-NMS 與最後序列化框數。任何必要來源或回執錯誤都會阻止寫入 Smoke 完成標記。

完整解包可預留 SSD 50–70 GiB；僅使用分片與 ZIP 讀取時，以 Smoke 實測及剩餘空間調整。原始資料之外建議預留 Drive 10–20 GiB；若保留所有 epoch 快照，以 Smoke 單輪 ZIP 大小乘 30 再加快取、匯出和備份空間估算。歷史 T4 訓練約 3 小時 24 分，本次正式 GPU 訓練規劃 3–5 小時。

前處理每 128 張持久化，續跑會重新讀原始 DICOM 位元核對雜湊，驗過的 PNG 分片不重新解碼。推論每 16 張保存雙視角回執。訓練每輪保存未 strip 的原生 checkpoint、最佳 checkpoint、曲線及 args；最壞需要重做上一個有效 checkpoint 後的工作。切換 Runtime 使用原 Run ID 與相同環境。正式續跑等價性取決於 Ultralytics 原生 checkpoint 的狀態和真實 Colab 恢復測試。

## 驗收

本機已驗收第一次 Colab Smoke 的 Intake、掛載回執與官方初始化權重。以新的正式 Run ID 執行前，請依[正式開跑驗收](final-colab-smoke-acceptance.md)輸入精確設定。封裝修補沿用原本的 `e1-t2-d3-v1` 執行契約。

| 項目 | 判定 | 證據 |
| --- | --- | --- |
| Notebook 靜態一致性 | PASS | Cell 語法、順序、無專案 import、切分與 Smoke 開關測試 |
| 核心固定策略 | PASS | 合成資料 T2／D3 CSV 逐位元對照；RSNA-style 結果對照 |
| 資料與執行 | PARTIAL | 真實原始 CSV 的移植 SHA、套件、GPU、官方初始化 SHA 待 Smoke |
| Data Discovery & I/O | PARTIAL | 固定目錄／ZIP、分片處理；未量測 Colab Drive |
| 監控與續跑 | PARTIAL | 有 Colab 原生訓練輸出、分片進度、heartbeat、RAM／SSD／CUDA allocated、階段日誌；GPU 使用率及 Drive 非阻塞顯示、真實跨 Runtime 和逐位元訓練續跑等價尚未驗收 |
| Visualization Acceptance | PARTIAL | 含曲線、尺寸 Recall、GT、雙視角與定位案例的產圖 Cell；實際數值與 Colab 渲染待 Smoke，正式圖待正式 Run |
| 持久化與 Delivery | PARTIAL | 已實作批次、epoch 與 Intake SHA；真實 Drive 恢復、完整 Colab 執行及含輸出 Notebook 下載待驗 |

## 正式 Intake 接收清單

正式結果 ZIP 已驗收，含輸出的正式 Notebook 已在私有收件驗收。 [Phase 7 正式 Intake](final-colab-formal-intake.md)。下列原件使用私有收件路徑。GitHub 只接受核對後可公開的摘要、雜湊與證據索引。

| 產物 | 接收時核對 |
| --- | --- |
| 實際執行的完整 Notebook，保留輸出 | 記錄 Run ID、Notebook SHA、執行方式與 GitHub Snapshot 差異。另保留教師繳交版，檢查輸出及敏感內容。 |
| 正式 Intake ZIP 與獨立 SHA-256 | 核對 ZIP、CRC、成員雜湊、Snapshot 及必要回執。大型私有成員另附位置與雜湊。 |
| 初始化權重、正式權重與訓練紀錄 | 各自 SHA，原始來源、共同切分、設定、版本、完整 30 epochs、實際 checkpoint 選擇、耗時、資源及續跑事件。 |
| Validation 評估、正式圖表 | 樣本角色、RSNA-style AP 八 IoU、原生指標、結果 JSON 及圖表來源，確認同一權重與 Run。 |
| Test CSV 及推論證據 | 固定兩視角、批次回執、樣本順序、CSV 格式及 SHA；外部歷史分數仍引用歷史 Freeze。 |
| 交付與比對 | 對照 [歷史最終 Freeze](../results/E6/final-model-freeze.json)、[現行 Notebook 入口](final-notebook.md)與[紙本報告導覽](report-guide.md)。若曾跨 Runtime 續跑，附跨 Runtime 回執；證據缺失維持 PARTIAL。 |

教師端交付採用同 Run 已驗收的私有執行原件。正式權重位於 Intake 的 best.pt，指紋、紙本及教師端檢查見 [Phase 9 最終交付](final-delivery-phase9.md)。
