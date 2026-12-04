# E3 Colab 與計算準備

Phase 1 已使用正式輸入完成。正式試驗條件及輸出見 [E3 實驗設計](../experiments/E3.md)。

## 只讀驗證

CPU 可執行。使用有 GitHub 讀取權限的環境取得 `experiment/E3-postprocessing` 分支。Colab 掛載 Drive，並從已 checkout 的 Repository 根目錄執行。建議先在私有 Drive 準備 `RSNA_Project/E3/intake/E1/`、`E2/`，每組放原始 `evaluation-*.zip` 與上層 `evaluation_manifest.json`。本機預設路徑為已存在的 `_inbox/`。ZIP 中需有正式預測、逐圖表、Validation 和 Predictions 回執等完整成員。

```python
from google.colab import drive
drive.mount("/content/drive")
```

```bash
!python -m src.e3 preflight --inbox "/content/drive/MyDrive/RSNA_Project/E3/intake"
!python -m unittest discover -s tests -p test_e3.py -v
```

Preflight 讀取和核對正式回執、資料分組及 GT，確認權重是否在 intake 且雜湊吻合。CPU 掃描使用既有候選，無須權重、圖片或 CUDA。以上指令只做準備檢查。下列命令用 CPU 重現正式 Phase 1，直接備份到私有 Drive 的新目錄。既有路徑會被拒絕。

```bash
!python -m src.e3 phase1 --inbox "/content/drive/MyDrive/RSNA_Project/E3/intake" --output "/content/drive/MyDrive/RSNA_Project/E3/runs/phase1_repeat_v1"
```

公開產物限 calibration_sweep.csv、selection.json、results.json、recall_vs_background_fp.png 及 manifest.json。private_split.json、private_receipt.json 與日誌留在私有輸出目錄。

## Phase 2｜NMS 重新推論

本機已核對 E2 的權重及 Run Config 雜湊。正式 GPU Preflight、Smoke 及推論需在掛載私有 Drive 的 Colab 執行。缺少原始 E1 權重、Run Config 或已驗證的快取時，從原 Run 的私有備份補齊。

Drive 專案根目錄以下需有：

- `E1/runs/e1_yolov8n_30ep_v1/` 和 `E2/runs/e2_yolov8s_30ep_v1/` 的正式 `run_config.json` 與 `weights/best.pt`。
- `dataset_cache/stage2_yolo512_seed42_v1.zip` 及同名 `.json` sidecar。
- `E0_rerun/splits/stage2_seed42_v1/` 的固定 split CSV 及 Manifest。
- `stage_2/` 的 `stage_2_train_labels.csv`、`stage_2_detailed_class_info.csv`。
- Phase 1 實際產生的 `private_split.json`。從本機 `_inbox/E3/e3_confidence_phase1_v1/` 原樣複製到私有 Drive 的 `E3/runs/e3_confidence_phase1_v1/`。保留原始位元，避免換行轉換。

### Colab 逐格執行

先選 CUDA GPU。下列 clone 使用 GitHub 已授權的環境，私有 repo 請使用既有的 GitHub 認證。

```bash
!git clone --branch experiment/E3-postprocessing --single-branch https://github.com/a9411011101-crypto/RSNA-Pneumonia-Detection.git /content/RSNA-E3
%cd /content/RSNA-E3
%pip install -r requirements.txt
```

安裝後如 Colab 提示重啟，重啟再執行以下設定格。

```python
%cd /content/RSNA-E3
from google.colab import drive
import os
drive.mount("/content/drive")
os.environ["RSNA_PROJECT"] = "/content/drive/MyDrive/RSNA_Project"
os.environ["E3_PHASE1_SPLIT"] = os.environ["RSNA_PROJECT"] + "/E3/runs/e3_confidence_phase1_v1/private_split.json"
os.environ["E3_NMS_RUN"] = "e3_nms_phase2_v1"
```

```bash
!python -u -m src.e3_nms preflight --project "$RSNA_PROJECT" --phase1-split "$E3_PHASE1_SPLIT" --run-id "$E3_NMS_RUN"
```

Preflight 核對權重、正式 Run Config、Stage 2、切分、sidecar、ZIP 索引、SSD 容量及 CUDA NMS。此格只查證，不複製完整 ZIP。實際 staging 會檢查 ZIP 位元組 SHA-256。

```bash
!python -u -m src.e3_nms smoke --project "$RSNA_PROJECT" --phase1-split "$E3_PHASE1_SPLIT" --run-id "$E3_NMS_RUN"
```

首次 Smoke 會將完整快取 staging 到本機 SSD。Smoke 使用同一組 128 張校準影像，對兩模型各測四個 NMS 設定，共 1,024 張次，核對 GT、推論輸出及回執。確認顯示 `GPU Smoke verified` 再執行下一格。

```bash
!python -u -m src.e3_nms run --project "$RSNA_PROJECT" --phase1-split "$E3_PHASE1_SPLIT" --run-id "$E3_NMS_RUN"
```

正式執行對四組 NMS 重算校準推論，包含 0.70，統一使用同一環境與前處理。凍結選擇後，保留集僅跑基準及各模型選定點。信心分數以原協定 0.001 保存候選，評分統一採嚴格大於 0.10。每 16 張存一份私有回執。中斷後，同一套件、GPU 型號及 Run ID 重跑該格，可跳過有效批次。如環境或設定變更，使用新 Run ID 並先跑 Smoke。避免兩個 Colab 工作階段同時寫入同一 Run。

```bash
!python -u -m src.e3_nms verify --project "$RSNA_PROJECT" --phase1-split "$E3_PHASE1_SPLIT" --run-id "$E3_NMS_RUN"
```

驗證可以用 CPU。完整產物存於私有 `E3/runs/e3_nms_phase2_v1/`，含逐批與合併預測、設定、回執、日誌，以及可公開的四份彙總產物與公開 Manifest。回傳成果時只選 `calibration_nms.csv`、`selection.json`、`results.json`、`recall_vs_background_fp.png`、`manifest.json`。公開發布仍需先核對雜湊與內容。

正式校準推論共 21,344 張次，保留評估含兩模型基準及最多兩個不同選擇，總數約 26,682～32,020 張次，另加 Smoke 1,024 張次。以 E2 既有 T4 純 forward 約 6.04 ms/image 作共同尺度估算，正式約 2.7～3.2 分鐘純 forward。解碼、NMS、SSD staging、Drive I/O、校驗另計。實測時以 Smoke 和 Run 日誌的逐組耗時為準。續跑的計時欄位只代表該次 invocation，可包含重用批次。
