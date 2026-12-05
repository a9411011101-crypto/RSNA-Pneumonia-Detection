# E4 Colab｜Phase 1 與後續執行準備

## Phase 3｜正式 Hard Negative Mining

在 GitHub 選 `experiment/E4-hard-negative-mining` 並 **Download ZIP**，上傳至 Colab 的 `/content/e4-phase3.zip`。選 Tesla T4 或其他相容 CUDA GPU。權重、切分、Stage 2 CSV 與快取沿用下列私有輸入清單。

```python
from pathlib import Path
from zipfile import ZipFile
import os

destination = Path("/content/RSNA-E4-phase3")
destination.mkdir(exist_ok=False)
with ZipFile("/content/e4-phase3.zip") as archive:
    archive.extractall(destination)
repo, = (path.parent for path in destination.glob("*/requirements.txt"))
os.chdir(repo)
%pip install -r requirements.txt
```

```python
from google.colab import drive
from pathlib import Path
import os

repo, = (path.parent for path in Path("/content/RSNA-E4-phase3").glob("*/requirements.txt"))
os.chdir(repo)
drive.mount("/content/drive")
os.environ["RSNA_PROJECT"] = "/content/drive/MyDrive/RSNA_Project"
os.environ["E4_MINING_ID"] = "hnm-e4-v1"
```

```python
!python -u -m src.e4 preflight --project "$RSNA_PROJECT" --run-id "$E4_MINING_ID"
```

核對原件、來源及快取索引，並確認原始訓練切分內含 4,809 張陽性、9,457 張異常無陰影及 7,081 張 Normal。三類數量與配額均核對後才繼續。此格用 CPU，只檢視 ZIP 索引；正式 Mining 的 SSD staging 另行驗證快取。

如需先獨立核對已回報的 v2 Smoke，在掛載 Drive 後執行下格。此命令只讀取並驗證原始回執；可保存 Colab 輸出作為獨立 Verify 紀錄。

```python
!python -u -m src.e4_smoke verify --project "$RSNA_PROJECT" --run-id smoke-e4-v2
```

v2 的 64 張 Mining 計時 2.8284 秒。按張數外推 16,538 張約 731 秒（12.2 分鐘），只作 Tesla T4 排程參考。正式計時另受快取 staging、批次回執 I/O、負例內容與續跑影響。Smoke 的 FP 命中數不作完整池或配額充足性的推估。

```python
!python -u -m src.e4 mine --project "$RSNA_PROJECT" --run-id "$E4_MINING_ID"
```

只對 16,538 張訓練陰性推論，輸出寫入私有 `E4/mining/hnm-e4-v1/`。每 16 張保存預測與 SHA-256 回執。中斷後可用同一 Run ID、程式及環境重跑同格，已驗證批次會重用。請勿並行寫入同一 Run。變更環境或協定時，保留舊目錄並使用另一個 Run ID。已完成但驗證失敗的正式 Run 會停止供檢查。

```python
!python -u -m src.e4 verify --project "$RSNA_PROJECT" --run-id "$E4_MINING_ID"
```

Verify 可用 CPU，會核對正式來源、影像唯一性、逐批及合併回執、重算排名和彙總。提供 `summary.json` 與 `summary_manifest.json` 供配額審核，逐圖預測、排名及日誌留在 Drive。每類 FP 影像均達 2,048 張時，配額可完全由有 FP 的影像填滿。若不足，先回報缺額並審查，維持配額與排名規則。現行 E4-H 固定使用各類排名前段，輪內不放回，同一患者可跨輪重複曝光。正式 Fine-tuning 另待核准。

## Phase 2｜有限 Smoke

Phase 2 的有限 GPU Smoke 已獲核准，尚待具私有 Drive 存取的 Colab 實測。正式 Mining 與 Fine-tuning 仍待另外核准。 [實驗紀錄](../experiments/E4.md) · [固定預算與評估設定](../configs/E4.json)

## Colab 逐格執行

選 GPU runtime。到 GitHub 切換至 `experiment/E4-hard-negative-mining`，選 **Download ZIP**，上傳至 Colab 的 `/content/e4-fixed.zip`。以下解壓到新目錄。

```python
from pathlib import Path
from zipfile import ZipFile
import os

destination = Path("/content/RSNA-E4-fixed")
destination.mkdir(exist_ok=False)
with ZipFile("/content/e4-fixed.zip") as archive:
    archive.extractall(destination)
repo, = (path.parent for path in destination.glob("*/requirements.txt"))
os.chdir(repo)
%pip install -r requirements.txt
```

若安裝提示重啟 runtime，重啟後執行設定格。

```python
from google.colab import drive
from pathlib import Path
import os
repo, = (path.parent for path in Path("/content/RSNA-E4-fixed").glob("*/requirements.txt"))
os.chdir(repo)
drive.mount("/content/drive")
os.environ["RSNA_PROJECT"] = "/content/drive/MyDrive/RSNA_Project"
os.environ["E4_SMOKE_ID"] = "smoke-e4-v2"
```

```python
!python -u -m src.e4_smoke preflight --project "$RSNA_PROJECT" --run-id "$E4_SMOKE_ID"
```

Preflight 核對兩份 E1 原件、固定切分與 Stage 2 CSV、三類正式配額、CUDA NMS、快取來源和 SSD 檔案。首次會將已驗證快取複製與解壓到本機 SSD；不啟動模型推論或訓練。

```python
!python -u -m src.e4_smoke smoke --project "$RSNA_PROJECT" --run-id "$E4_SMOKE_ID"
```

只推論 **64 張固定訓練負例**，每個陰性細類各 32 張。每臂用 batch 32，16 正例、8 異常無陰影、8 正常，執行 2 次連續更新與 1 次 checkpoint 重播。以真實 DetectionTrainer loader、YOLO loss 及 AdamW 跑有限迴圈。重播以新建模型、optimizer、scheduler、loader 載入首輪回執，恢復 Python／NumPy／Torch CPU／CUDA RNG，檢查第二次更新的 loss、模型、optimizer、scheduler 與 RNG 是否完全相同。Albumentations 個別 RNG 由 epoch 重新播種。這是同一程序內的 checkpoint 驗證，完整 Trainer 程序中斷恢復及正式訓練效能仍待後續驗收。若失敗，保留私有目錄和日誌；下次使用新的 Smoke ID。

首次 Colab Smoke 已回報 Preflight 及 Mining 成功，之後在 E4-R 初始化停止。修正版使用新 Run ID，原 v1 的 Mining 回執及日誌保留在 Drive；v2 會重新執行同一個有限 Smoke。本機回歸測試涵蓋 `DetectionModel.load()` 回傳 `None` 的情況，修正版 GPU 重播仍待 Colab。

```python
!python -u -m src.e4_smoke verify --project "$RSNA_PROJECT" --run-id "$E4_SMOKE_ID"
```

預測、計畫、checkpoint、日誌和彙總留在私有 `E4/smoke/<id>/`。Verify 可在 CPU 核對雜湊及兩臂證據。回傳彙總時提供 `summary.json`，內有 GPU、實際類別數、FP 影像／框數、計時、峰值 allocated VRAM、checkpoint 大小與重播狀態。正式時間估計宜另外用穩態 batch 計時；這次 Smoke 含初始化、備份及重播，樣本也非隨機，不能用來估計正式 mining 命中率。

## CPU 驗證

從具 GitHub 權限的環境取出 `experiment/E4-hard-negative-mining`，安裝原有 `requirements.txt`，在 Repository 根目錄執行：

```bash
python -m unittest discover -s tests -p test_e4.py -v
```

整合測試使用合成 PNG 和 YOLO 標註，透過真實 Ultralytics 8.3.40 `DetectionTrainer.get_dataloader` 讀取兩臂 batch。CPU 只處理資料，不載入權重。驗證 loader 委派原 Trainer。測試包含切換 Epoch 後回到同一 Epoch 的抽樣重現，端到端 checkpoint 恢復另待授權 Smoke。

## 私有輸入與保留位置

從 `MyDrive/RSNA_Project/` 取得：

- `E1/runs/e1_yolov8n_30ep_v1/run_config.json` 與同 Run 的 `weights/best.pt`，需符合正式 E1 雜湊。
- `E0_rerun/splits/stage2_seed42_v1/` 中的固定 split CSV 及 Manifest。
- `stage_2/` 的原始標註及影像細分類 CSV，與原切分的來源雜湊相符。
- `dataset_cache/stage2_yolo512_seed42_v1.zip` 與同名 JSON sidecar。程式對照正式 E1 的快取摘要，並以共用 staging 驗證 ZIP。

經核准後，用私有 `E4/mining/<run_id>/` 保存已驗證的預測批次、排名與 Manifest。 `src.e4.mine` 需明確傳入 `confirmed=True`，只讀取 SSD 的 `images/train` 中已確認沒有 GT 的影像。恢復時沿用相同權重、協定、執行環境、On-drive Run 路徑，已驗證批次會重用。取樣時將該 Run 的私有回執交給 `save_sampling_plan`，產物使用另一個私有目錄。GitHub 只發布可公開彙總。

## 追加訓練前的驗收

1. 用正式私有資料核對各陰性細分類及陽性數量是否足以達成配額。保留計畫及有效的 SHA-256。
2. 核准 GPU Mining 與訓練 Smoke，再驗證 Torch／CUDA、NMS、實際裝置記憶體與運行時間。先記錄固定的批數及更新數，避免用內部 Validation 反覆改動配置或挑選輪次。
3. 接上原有按 Epoch 備份的做法，E4-R 與 E4-H 使用不同私有 Run ID。固定使用第 5 輪最終 checkpoint 作正式比較，保存 optimizer、scheduler、Epoch、兩組實際 optimizer 更新數、取樣計畫摘要與程式版本。中斷後只從已驗證的完整 Epoch checkpoint 恢復同一臂，從下一 Epoch 用相同計畫；抽樣順序可重現，增強 RNG 與完整訓練狀態仍須以 Smoke 核對。

E1 的同卡日誌約每 Epoch 407 秒，峰值 CUDA allocated 約 2.29 GiB。E4 每臂的讀取次數約相當於兩輪 E1 全資料，僅按讀取量比例推算約 **13 分鐘／臂**。E4 採 FP32、每 batch 更新且另有驗證及備份，實際可能更久，VRAM 也可能更高。建議以 16 GB T4 作初始 Smoke 目標並實測；顯存不足時暫停並由使用者審查預算。Mining 另記時間與推論張數。
