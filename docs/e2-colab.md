# E2 Colab 執行指南

E2 正式 Run 已驗證。以下保存當時的執行流程供重現，研究結果見 [E2 正式結果](../results/E2/E2_analysis_summary.md)。
研究設計、比較條件與限制見 [E2 實驗紀錄](../experiments/E2.md)。

## 1. 準備程式與 GPU

在 Colab 選 GPU runtime，優先使用與 E1 相同的 Tesla T4。下列 Cell 使用正式 Run 所用的 `RSNA_E2_source.zip` 重現；若使用 Git checkout，請以[程式摘要](../results/E2/report-manifest.json)核對版本。掛載後將私有資料留在 Drive。

```python
from google.colab import drive, files
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
import os

drive.mount("/content/drive")
repo = Path("/content/RSNA-Pneumonia-Detection")
if not (repo / "src/e2.py").is_file():
    uploaded = files.upload()
    with ZipFile(BytesIO(uploaded["RSNA_E2_source.zip"])) as archive:
        archive.extractall(repo)
os.chdir(repo)
os.environ["RSNA_PROJECT"] = "/content/drive/MyDrive/RSNA_Project"
```

另開一格安裝，保留 Colab 的 PyTorch／torchvision 配對。若 Colab 提示重新啟動，重啟後重跑上格即可，`/content` 仍存在時會跳過上傳。

```python
%pip install -r requirements.txt
```

## 2. 確認 Drive 路徑與 Preflight

以 `$RSNA_PROJECT` 為根目錄，需有下列來源。Drive 上的 E1 `run_config.json` 必須是正式驗收時的原檔，程式會核對其 SHA-256，再核對 Cache Manifest。

- `E0_rerun/splits/stage2_seed42_v1/{train_split.csv,val_split.csv,manifest.json}`
- `dataset_cache/stage2_yolo512_seed42_v1.{zip,json}`
- `stage_2/{stage_2_train_labels.csv,stage_2_detailed_class_info.csv}`。若位於其他資料夾，各需使用原始 CSV 的指令加上 `--raw "/其他資料夾"`。
- `E1/runs/e1_yolov8n_30ep_v1/run_config.json`。

```bash
!python -u -m src.e2 preflight --project "$RSNA_PROJECT"
```

此步核對資料與 ZIP 索引、檢查完整資料所需 SSD 容量，並實測 NumPy AP、Albumentations、CUDA NMS。不複製或解壓 ZIP，不訓練；ZIP 位元組 SHA-256 於 staging 時驗證。

## 3. 跑一次 Smoke，再獨立驗證

```bash
!python -u -m src.e2 smoke-e2e --project "$RSNA_PROJECT"
!python -u -m src.e2 verify-smoke --project "$RSNA_PROJECT"
```

Smoke 首次會串流讀完整 ZIP 驗證 SHA-256，只解壓 32 張訓練、6 張驗證和相關標註至 `/content/rsna_e2/smoke`。會下載並載入 Ultralytics 的 `yolov8s.pt`、跑 1 epoch 的一個完整訓練 batch、驗證、備份並產生 26 張流程檢查圖。產物與日誌位於 `E2/smoke/runs/e2_smoke_yolov8s_batch32_v1` 和 `E2/smoke/run_logs/`。檢查 Epoch 日誌的 CUDA peak allocated memory、`evaluation/validation_manifest.json` 的模型參數、`resume/epoch-001/saved.json` 的實際 batch 證據，以及獨立驗證輸出的 `BACKUP_COMPLETE`。

Smoke 只有一個 batch，無法保證完整資料最密集標註的 batch 或整個 30 epochs 的記憶體峰值。若 OOM，保留日誌，在 batch 32 下先討論有更多可用顯存的 GPU。換 GPU 類型或軟體版本後需用相同配置驗證對應環境的 Smoke。若舊 Smoke 未備份任何有效 epoch，先保留舊日誌及原資料夾，另為測試分配版本化 Smoke ID，切勿移除正式 Run。

## 4. 正式訓練或中斷恢復

**只有確認 Smoke 成功並檢查顯存餘量後才執行。**

```bash
!python -u -m src.e2 train --project "$RSNA_PROJECT"
```

首次正式執行會驗證並複製完整 ZIP 至本機 SSD、解壓全部影像，不重新處理 DICOM。已驗證的 SSD 副本可沿用。此指令會跑 GPU 30 epochs，逐 Epoch 備份，再接續完整 Validation、逐張診斷與繪圖。中斷後從同一份程式、同一 Run ID、同一工作路徑重跑此指令。若先前程序已停止但仍留有半成品 SSD run，先將 `/content/rsna_e2/runs/e2_yolov8s_30ep_v1` 改名保存，讓共用程式從已驗證的 Drive checkpoint 還原。Drive 成品及備份保持原位。

## 5. 獨立 Verify 與離線產圖

```bash
!python -u -m src.e2 verify --project "$RSNA_PROJECT"
!python -u -m src.e2 offline --project "$RSNA_PROJECT"
```

`verify` 驗證完整產物與 SHA-256。`offline` 從權重校驗、既存 native 指標及已保存的逐張預測接續重建表格／圖表，不用 GPU。若原始預測或 native 指標未完成，應改用 `train` 接續驗證與推論，已核對完成的訓練會跳過。

正式產物位於 `E2/runs/e2_yolov8s_30ep_v1`，日誌位於 `E2/run_logs/`。正式目錄含權重與 Checkpoints、訓練設定、30 epochs CSV、完整 Validation、逐張診斷、分組錯誤、`comparison.csv`、`capacity_comparison.csv`、`E2_analysis_summary.md`、26 張報告圖及 SHA-256 Manifests。保留在私有 Drive，正式整理時再挑選可公開的彙總結果。
