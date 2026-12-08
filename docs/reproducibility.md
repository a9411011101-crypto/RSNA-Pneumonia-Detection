# Colab、GitHub 與 Google Drive

| 位置 | 職責 |
| --- | --- |
| GitHub | 保存程式、設定、實驗紀錄、可公開指標與圖表 |
| Google Drive | 保存資料、標註、切分清單、權重、原始執行產物與 Submission CSV |
| Colab | 取得指定 Git 版本，掛載 Drive，讀取輸入並寫回執行產物 |

## 未來重現流程

1. 在 Colab 取得記錄中的 Git commit，依其依賴清單設定環境。記錄 Python、套件及 GPU 版本。
2. 掛載有權存取的 Drive，透過執行環境設定資料與權重路徑。共用文件使用 `<DRIVE_ROOT>` 等占位符。
3. 讀取指定資料版本與固定切分清單，核對切分單位與資料版本。如果無法查證 E0 的原始切分，記錄限制並為後續比較建立固定切分。
4. 補齊設定後，依該實驗的模型、種子、訓練及評估條件執行，保存實際設定和 commit。
5. 將權重、原始輸出與含識別碼的產物保留在 Drive。GitHub 保存經檢查可公開的彙總指標及圖表，並註明來源。

## E1～E6 固定切分

使用 Drive 的 `stage2_seed42_v1/`，內含 `train_split.csv`、`val_split.csv`、`manifest.json`。狀態為「重建切分，尚未與原 E0 核對」。輸入順序來自 Stage 2 類別 CSV 的原順序，按 patientId 保留第一列，依三類分層、test_size=0.2、seed 42。Train 21,347、Validation 5,337，兩組無重複或重疊。雜湊和版本見 [E0 設定](../configs/E0.json)。原始 Stage 2 CSV 若可存取，可一併核對來源雜湊與全集。單憑 patientId 不能判斷跨 ID 的重複影像。

## E1 Colab 執行入口

E1 維持 Planned，直到使用者正式執行。先在 Colab 開啟 GPU、掛載 Drive，並將審查後含 E1 程式的 repo 取得到 `/content/RSNA-Pneumonia-Detection`。未推送前請上傳本機審查版的程式與設定，GitHub 目前的 main 不含本次未提交變更。

```python
from google.colab import drive
drive.mount("/content/drive")
%cd /content/RSNA-Pneumonia-Detection
%pip install -r requirements.txt
```

```bash
# 查驗路徑、ZIP 目錄、容量與 GPU。這一步不複製完整 ZIP。
python -u -m src.e1 preflight --project "/content/drive/MyDrive/RSNA_Project"
# 從原分組擷取 Train 12 張、Validation 6 張，跑真實 YOLOv8n 一個 epoch。
python -u -m src.e1 smoke-e2e --project "/content/drive/MyDrive/RSNA_Project"
python -u -m src.e1 verify-smoke --project "/content/drive/MyDrive/RSNA_Project"
# 確認後才啟動 30 epochs 和自動分析。
python -u -m src.e1 train --project "/content/drive/MyDrive/RSNA_Project"
# 用已保存的預測、GT、指標和 epoch CSV 在 CPU 補分析圖。
python -u -m src.e1 offline --project "/content/drive/MyDrive/RSNA_Project"
# 獨立核對完整交付。
python -u -m src.e1 verify --project "/content/drive/MyDrive/RSNA_Project"
```

在 Colab 的程式格，逐次在上述終端指令前加 `!`。準備以下私有 Drive 資料：

- `E0_rerun/splits/stage2_seed42_v1/` 的原 manifest 與兩份切分。
- `dataset_cache/stage2_yolo512_seed42_v1.zip` 與同名 JSON。兩者皆缺時可以加 `--prepared` 指向已驗證的 E0 前處理資料夾，流程會建立並備份快取一次。
- `stage_2/` 的兩份 Stage 2 CSV，或指定 `--raw`。訓練後以原始標註與固定清單保存 GT 及分組，離線重畫再也不必讀原始 CSV。
- 可選 `--e0-zip` 指向私有 E0 SSD 匯出 ZIP，供 E0 逐 epoch 曲線與耗時比較。缺少這份檔案時，圖表會標註 Not Available，也能在日後補上後只跑 offline。E0 正式指標與分組統計從既有結果頁讀取。

端對端 Smoke 在 `/content/rsna_e1/smoke` 執行。首次會串流讀取 ZIP 核對 SHA-256，SSD 只解壓 18 張影像和標註。Smoke 的資料清單和產物分別保存在 `E1/smoke/splits/e1_smoke_yolov8n_1ep_v2/` 與 `E1/smoke/runs/e1_smoke_yolov8n_1ep_v2/`。診斷與 26 張圖走正式分析流程，圖表標示 **SMOKE / NOT FOR RESEARCH**。與正式 E0 的比較標為 Not Available。流程保留診斷成果，結束後由使用者另行啟動正式訓練。

SSD 工作目錄為 `/content/rsna_e1`，Drive 產物目錄為 `E1/runs/e1_yolov8n_30ep_v1/`。同一 Run ID 請一次只開一個 Colab 階段。完整訓練在複製前檢查 ZIP 與解壓資料能同時容納於 SSD。每 epoch 只備份 best.pt、last.pt、results.csv、args.yaml 與雜湊收據。原始資料和圖片不參與每 epoch 同步。中斷後使用相同設定、程式版本、工作路徑和 Run ID，在新的 Colab 階段重跑相同命令。若本機 run 目錄仍存在，流程會保護其內容。收尾或繪圖失敗不會重訓已驗證的 30 epochs。

訓練後先跑原生 YOLO Validation，另以低信心門檻進行診斷預測，逐批寫入 Drive。這樣可以維持與 E0 相同的評估方法，又保存調整信心門檻所需的資訊。完成後產物如下：

| 位置 | 內容 |
| --- | --- |
| Run 根目錄 | results.csv、args.yaml、模型權重、run_config.json、training_complete.json、各階段與最終 manifest |
| evaluation/ | metrics.json、原生 YOLO 指標 CSV、evaluation_settings.json、predictions.jsonl、配對與 IoU、逐圖統計、threshold sweep、分組統計、比較 CSV、plot_data.json、E1_analysis_summary.md |
| evaluation/plots/ | 26 張 PNG 與獨立圖檔驗證紀錄 |
| evaluation/prediction_batches/ | 中斷恢復用私有批次預測與雜湊 |

26 張報告圖都可離線重畫。診斷曲線只代表保存的 NMS 後候選。改 NMS IoU、提高候選上限或降到保存信心門檻以下，需載入同一 best.pt 重新推論。不需要重新訓練。YOLO 原生分數與診斷固定 IoU 的曲線各自解讀。官方 RSNA Score 尚無已驗證的本地評分器。

Colab 會即時顯示有實測分母的 ZIP 位元組、解壓檔數、診斷影像數及報告圖數。Ultralytics 的 Epoch／Batch、GPU 記憶體、loss 及每輪驗證仍直接輸出到儲存格。日誌按每次呼叫分檔，正式模式寫入 `E1/run_logs/e1_yolov8n_30ep_v1/`，Smoke 寫入 `E1/smoke/run_logs/e1_smoke_yolov8n_1ep_v2/`。這些是帶 UTC 時間的階段事件與每 epoch 摘要。批次進度只顯示在儲存格，Drive 日誌不逐 batch 寫入。Colab 若被強制回收，最後一筆記錄可能是中斷階段的 START。

已有未完成的 run 應沿用建立它時的程式版本。續跑會核對原始程式摘要，包含本次進度顯示更新前後的版本差異。

本機驗證涵蓋容量不夠時不複製、子集擷取不複製完整 ZIP、Smoke 產物隔離及 26 張圖。正式 E1 的訓練與評估證據見 [E1 結果索引](../results/E1/E1_analysis_summary.md)。固定 Validation 已完成 T4 Replay v2，可用正式存檔、快取 PNG 與原始 DICOM 對照。

## Python 3.13 與評估相容性

維持已驗證 E0 的 NumPy 2.4.6 與 Ultralytics 8.3.40。NumPy 2.4 已移除 trapz，E1 沿用 E0 Notebook 的程序內別名，讓 Ultralytics 原本的 AP 程式呼叫同一個梯形積分 API。Preflight 先跑 CPU AP 探針、核對增強啟用情況，再驗證 Colab CUDA 的 torchvision NMS。Torch、torchvision 及 CUDA 由 Colab 提供，啟動時記錄實際版本，避免在安裝任務依賴時更換 CUDA 配對。

Albumentations 固定使用 2.0.8，啟動前核對 Blur、MedianBlur、ToGray、CLAHE 及 E0 日誌記錄的機率與參數。原 E0 的 Albumentations 確切版本未知。舊 ImageCompression 的 quality_lower 警告出現在 E0 日誌，該操作在相容性檢查中必須維持 p=0。這項核對可攔截可見增強設定差異，各版本或硬體的逐像素輸出仍可能不同。

更新分支與安裝依賴後重新啟動 Colab，再掛載 Drive。新版 GPU Smoke 使用 v2，保留 v1 的訓練暫存、權重或日誌。正式訓練前先讓 preflight、smoke-e2e 和 verify-smoke 通過。

## Research Audit Gate

| 稽核 | 目前證據及範圍 |
| --- | --- |
| 正式產物完整性 | E0～E4 沿用既有各 Run 的回執與證據界線。此次通過 E1 Replay 與正式 Evaluation 存檔交叉核對。 |
| 資料品質與 Data Leakage | 已盤點固定切分、標註關聯、E3 校準與 E4 train-only 回執。跨 ID 重複或近似重複、標註品質及跨階段選模偏差的獨立查核待辦。 |
| Official Metric Parity Audit | INCONCLUSIVE。E1 封存資料上兩套本機實作逐影像及八個 IoU 門檻一致。官方服務的精確實作尚未確認。 [稽核結果](leaderboard-audit.md#official-metric-parity-audit) |
| 推論與 Submission 流程 | E1 固定 Validation 三方重播及提交雜湊回執通過。Hidden Test 已盤點，原件完整性、分布與官方出分關聯待查，端到端未驗收。 [唯讀查核](leaderboard-audit.md#官方證據補強與-hidden-test-稽核) |
| 實驗可重現性 | E1 固定權重及 Validation 推論已重現。全系列重現性彙整待辦。 |
| 泛化能力與錯誤分析 | 保留既有內部錯誤分析與 E1 Kaggle 分數回報。跨實驗外部泛化未驗收。 |
| E0～E4 統一重新評分與結果確認 | 尚未執行。 |

E5／E6 維持 Planned，研究方向見 [實驗總表](experiment-matrix.md)。 [E1 Replay 重播及獨立回執驗證指令](leaderboard-audit.md#私有-colab-重播與判讀)
