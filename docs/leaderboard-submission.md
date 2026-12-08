# Kaggle Stage 2 外部驗證

[E1 Late Submission Audit](leaderboard-audit.md) 記錄正式回報成績、座標取整實測與私有推論重播流程。

第一個候選是 **E1 YOLOv8n**，Run `e1_yolov8n_30ep_v1`。預先採用內部實驗的 confidence **嚴格 > 0.10**、NMS IoU **0.70** 和 max_det **300**。Ultralytics 以 0.001 為候選地板做 NMS，之後再嚴格篩選 >0.10，沿用正式 Validation 儲存候選與診斷的順序。E1 的 Native YOLO mAP 使用另一套統計，相關定義見 [本機 RSNA 式 AP](rsna-ap.md)。

## 官方資料與權限

歷史正式競賽規則記載每日最多 5 次提交、可選 1 次供正式評審。現行 Late Submission 額度仍須登入確認。 [官方規則](https://www.kaggle.com/c/rsna-pneumonia-detection-challenge/rules)

- 登入同一個預計提交的 Kaggle 帳號，在競賽頁閱讀 Rules 並確認能存取 Stage 2 資料。從 Data 下載 `stage_2_test_images.zip` 及 `stage_2_sample_submission.csv`。保留原檔名，上傳至私有 Drive。工具可接受同名解壓目錄 `stage_2_test_images/`，建議使用 ZIP 以降低 Drive 小檔 I/O。 [Kaggle Data](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/data) · [Stage 2 公告](https://www.kaggle.com/c/rsna-pneumonia-detection-challenge/discussion/69675)
- 公開競賽頁顯示 **Late Submission**，原始 Stage 2 截止日期是 2018-10-31。帳號是否可提交、剩餘額度及可見分數需在登入後的介面確認。公開規則包含歷史 Stage 2 資格、模型提供、資料使用與禁止人工標記測試影像的條款。遵守當前介面及官方條款，保留資料來源歸屬。 [競賽說明](https://www.kaggle.com/c/rsna-pneumonia-detection-challenge/overview/description) · [官方規則](https://www.kaggle.com/c/rsna-pneumonia-detection-challenge/rules)
- CSV 欄位為 `patientId,PredictionString`。每框為 `confidence x y width height`，XY 為原始像素左上角，寬高以像素計；多框以空白串接，無框時第二欄留空。依官方 sample 的 ID 與列序輸出。工具使用實際 DICOM 尺寸還原、裁切並向外取整，保留原 confidence 精度。官方評分對 IoU 0.40 到 0.75，每 0.05 一個門檻取平均，雙空影像排除。 [競賽評分與格式](https://www.kaggle.com/c/rsna-pneumonia-detection-challenge/overview/description) · [本機重建與限制](rsna-ap.md)

## 正式權重來源

以下都是相對於私有 `RSNA_Project/` 的位置。E1、E2 可用 `--checkpoint` 指定同一權重的檔案位置，仍須通過正式 SHA-256。E4-H 需要正式訓練目錄與其回執。

| 候選 | 正式權重位置 | 核對來源 |
| --- | --- | --- |
| E1 | `E1/runs/e1_yolov8n_30ep_v1/weights/best.pt` | [E1 公開結果 Manifest](../results/E1/report-manifest.json) |
| E2 | `E2/runs/e2_yolov8s_30ep_v1/weights/best.pt` | [E2 公開結果 Manifest](../results/E2/report-manifest.json) |
| E4-H | `E4/training/formal-e4-v1/E4-H/epoch-5.pt` | 同一 Run 的正式 `evaluation/protocol.json` 與 `E4-H/epoch-5.json`。以 E1 模型結構載入已核對的 1,280-update E4-H 狀態。 |

工具拒絕與固定 Stage 2 Train／Validation 患者重疊的 sample，且要求 Test DICOM 成員與 sample 一對一相符。使用者須從官方 Data 取得原件，這些檢查本身無法認證外部提供的測試檔。

## Colab 逐格操作

**1. 解壓並安裝。** 選擇 GPU Runtime，將本機 `_inbox/leaderboard-colab-dev.zip` 上傳到 `/content`。這份程式包由 E4 基底的必要公開檔案與本次工具組成。未來若使用已提交工具版的 GitHub ZIP，改為切換到該壓縮包解開的專案根目錄，並將下方 `base_sha` 替換為該版 SHA。

```python
!unzip -n -q /content/leaderboard-colab-dev.zip -d /content/leaderboard-colab-dev
%cd /content/leaderboard-colab-dev
%pip install -q -r requirements.txt
```

**2. 掛載 Drive 並準備參數。** 把官方 ZIP 與 Sample CSV 放進 Drive 的 `RSNA_Project/leaderboard/input/`。若安裝後 Colab 要求重啟，重啟後重新切換至專案目錄，再從此格開始。

```python
from google.colab import drive
from pathlib import Path
import subprocess
import sys

drive.mount("/content/drive")
project = Path("/content/drive/MyDrive/RSNA_Project")
test = project / "leaderboard/input/stage_2_test_images.zip"
sample = project / "leaderboard/input/stage_2_sample_submission.csv"
output = project / "leaderboard/e1-stage2-v1"
base_sha = "c2596a4e48a71afe42cacb6f0695dca6e87e2dfa"
base = [sys.executable, "-u", "-m", "src.leaderboard"]
inputs = ["--project", str(project), "--test", str(test), "--sample", str(sample), "--work", "/content"]
policy = ["--model", "E1", "--confidence", "0.10", "--nms", "0.70", "--batch", "16"]
```

**3. Preflight。** 驗證 sample、固定切分、權重和 ZIP 目錄。這格不跑 GPU 或複製整份資料。

```python
subprocess.run(base + ["preflight"] + inputs + policy, check=True)
!nvidia-smi
```

**4. 產生與驗證 CSV。** 驗證 GPU 和版本後，先檢查 SSD 容量，再複製 ZIP 至 SSD，僅將符合 sample 的 DICOM 解壓至本機暫存。推論、CSV 全列驗證與 SHA-256 核對完成後，寫入私有 Drive 的新 Run 資料夾。權重與正式研究產物維持唯讀。中斷後若已寫出不完整目錄，保留該目錄並改用新名稱。

```python
subprocess.run(base + ["generate"] + inputs + policy
               + ["--output", str(output), "--commit", base_sha], check=True)
```

**5. 檢閱摘要。** 生成工具已執行 CSV 驗證。若需獨立核對 CSV，可跑下列指令；它會再暫存 Test 檔並讀取尺寸，無 GPU 推論。請先檢閱列數、空預測列數、框數及 SHA-256，再決定下載、提交。

```python
subprocess.run(base + ["validate"] + inputs + [
    "--csv", str(output / "submission.csv"), "--confidence", "0.10"], check=True)
```

```python
from google.colab import files
files.download(str(output / "submission.csv"))
```

## 提交與成績紀錄

到競賽頁登入確認可開啟提交介面並查看規則與額度。只在 CSV 驗證摘要審閱、同意後，手動上傳 CSV。工具從不連線 Kaggle，也不自動送件。若 Kaggle 顯示提交 ID 或分數，用 `record` 追加事件。以下欄位請填入 Kaggle 實際顯示的值；Public 或 Private 成績不可見時省略該參數。

```python
submission_id = input("Kaggle Submission ID: ").strip()
submission_date = input("實際提交日期 YYYY-MM-DD: ").strip()
subprocess.run(base + ["record", "--project", str(project), "--output", str(output),
                       "--submission-id", submission_id, "--date", submission_date,
                       "--status", "submitted"], check=True)
```

有實際成績才用 `--status scored` 加上 `--public-score` 或 `--private-score`；官方退件用 `--status rejected`。私有 `tracking/` 保留每次記錄、可選備註及驗證回執雜湊。stdout 只印可審查的摘要，不含私有路徑、備註、影像或患者清單。請在審查後才發布摘要。

**狀態分界。** 工具準備完成、CSV 通過本機驗證、Kaggle 接受提交、Leaderboard 分數可見，分別記錄。內部 RSNA-style AP 只作模型選擇背景。Kaggle Public／Private Score 各自保留欄位；未觀察值保留空白。固定 Test 的結果用於外部比較，避免用隱藏測試回饋反覆選門檻。

**重現資訊。** 私有 `manifest.json` 記錄 CSV、sample、Test 輸入、權重、固定切分、程式檔 SHA-256 及推論環境。未提交版本的 Git SHA 指向 E4 基底，新增工具的實際內容以其檔案雜湊辨識。舊 CSV 或正式原件不會被覆蓋。後續 E2 或 E4-H 先改 `--model` 和輸出名稱；E5／E6 待有正式權重、推論方法及來源回執後，再接入同一套資料、序列化、驗證和追蹤流程。

**常見問題。** 出現成員不符時，回到 Kaggle 確認下載的兩份檔案都屬 Stage 2；權重不符時核對 Run 與正式 SHA-256；SSD 不足時清理可安全重建的暫存或更換 Runtime。GPU OOM 時記錄並使用較小 Batch 重跑同一候選，維持尺寸、confidence、NMS 與 max_det。Kaggle 未向帳號開放提交時，保留 `CSV_VALIDATED` 狀態等待權限確認。
