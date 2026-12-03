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

## 從 Colab 呼叫共用模組

先掛載 Drive、取得工作區程式版本並安裝依賴。在 repo 根目錄執行下列呼叫。路徑按自己的 Drive 設定；本機 SSD 目錄每次可用相同路徑，Drive 的每個實驗使用獨立 ID。

```python
import json
from pathlib import Path
from src.dataset import read_split, stage_cache
from src.run import train_ssd, validate, diagnose

project = Path("/content/drive/MyDrive/RSNA_Project")
split_dir = project / "E0_rerun/splits/stage2_seed42_v1"
raw_data = project / "stage_2"
cache = project / "dataset_cache/stage2_yolo512_seed42_v1.zip"
groups, manifest = read_split(split_dir, raw_data if raw_data.is_dir() else None)
local_yaml = stage_cache(cache, cache.with_suffix(".json"), split_dir, "/content/rsna_stage2_yolo512")

e0 = json.loads(Path("configs/E0.json").read_text())["rerun"]
drive_run = project / "runs/e1_ssd_v1"
e1 = json.loads(Path("configs/E1.json").read_text())
params = {**e0["training"], **e1["training_overrides"]}
# 確認路徑、研究條件與程式版本後，才執行這段訓練呼叫。
# best = train_ssd(local_yaml, groups, manifest, drive_run,
#                  "/content/rsna_runs", params, revision="填入實際 Git commit",
#                  model=e0["model"])
# metrics = validate(drive_run, params["epochs"], local_yaml, groups)
# errors = diagnose(drive_run, params["epochs"], local_yaml, split_dir, raw_data)
```

E1 明確沿用 E0 實際生效的 AdamW、初始學習率及無 Mosaic 行為。線性 scheduler 類型與終點比例相同，衰減週期隨 30 epochs 延長。Albumentations 的原執行版本待查證。

現有 ZIP 與 sidecar 綁定切分與 ZIP 雜湊。若 Drive 缺少 ZIP，可在 SSD 用 `prepare_dataset(raw_data, "/content/prepared_stage2", split_dir)` 重新轉檔，並用 `build_cache(prepared, split_dir, cache, cache.with_suffix(".json"), "/content")` 發布一次。指定不同前處理或尺寸時，用同一份切分與不同資料目錄。舊 Notebook 已完成的 SSD run 保持原有格式，新共用程式的 checkpoint 使用含設定與各檔雜湊的新格式。續跑時使用同一設定及執行路徑，並保留現有本機 run 目錄；需要還原時使用沒有殘留 run 目錄的新 Colab 階段。
