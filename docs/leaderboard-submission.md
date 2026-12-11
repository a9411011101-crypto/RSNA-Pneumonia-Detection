# Kaggle Stage 2 外部驗證

A／B 兩份凍結 CSV 已由研究者手動提交，截圖核對均已完成（after deadline）。B 為 Private Best，A 為 Balanced Research Best。 [結案紀錄](../results/E7/round2/soft-nms-closure.md)

E7-R1 正式提交已驗收。新版 Notebook 仍使用 v1.1 ZIP。第 2 格建立獨立 Run，第 3 格每次執行另建嘗試，略過亦有回執。第 6 格只打包目前 PASS 的互補結果。新版尚待真實 Colab 驗證。 [E7-R1 驗收](../results/E7/round1/external-acceptance.md)

## 提交治理與台帳

| 項目 | 目前紀錄 |
|---|---|
| Kaggle 帳號當前可用額度 | 研究者回報高於自主剩餘預算。確切數量以登入後介面為準，尚未獨立核對。 |
| Plan B 自主研究預算 | 已核准 8 次，已用 6 次，剩餘 2 次。第 5 次 P1 提前提交，第 6 次 TTA 賽後完成。第 7 次 E1+A／T1 與第 8 次 TTA／TFM-01 D3 均已凍結、待研究者依序手動提交。成功提交後才扣除用量。 [聯合驗收](../results/E6/final-stage2-pair.md) |
| 超出自主預算的例外 | 目前 0 次核准、0 次使用。與原預算分開計數。 |

提交前在研究決策紀錄保存以下欄位，待研究者審閱後才提交：

- 提交目的、研究假設、預期改善的問題及獨立研究價值。
- Calibration 與凍結後 Holdout 證據，包含適用的指標、比較條件及限制。
- 與當時 Research Best、Private Best 的差異，並記錄先前 Leaderboard 結果是否及如何影響決策。
- Freeze 識別與 SHA-256、Run ID、待上傳 CSV SHA-256、預算類別及核准紀錄。

Internal AP 未居首的候選，可憑充分的互補性、泛化或錯誤分析證據提出例外外部驗證申請，說明外部結果會如何回答既有證據無法回答的研究問題。所有超出自主預算的提交均須逐次事前核准，且須符合平台限制。禁止以密集提交搜尋 Confidence、NMS 或融合參數。

提交後更新 GitHub 的研究歷程與公開提交紀錄，保存決策理由、證據層級與使用次數。核准、實際提交及官方回執分開登錄，僅實際提交列入使用次數。Submission ID、成績及檔案綁定依實際證據填寫，原始 CSV 與私有回執留在私有儲存位置。

## Plan B 凍結候選

從 GitHub 開啟 [E7 Notebook](../notebooks/RSNA_E7_Plan_B.ipynb)，上傳 `rsna-e7-plan-b-v1.1.zip`。CPU 匯出依序執行第 1、2、4、5、6 格。第 3 格需私有 E1 ZIP／上層回執位於 `E3/intake/E1/`（可指定原件位置），以及 E3 切分和 E4-H 評估原件。Preflight 列出缺件，不替換來源。若選用分析不需執行，可略過或設定 `SKIP_COMPLEMENT` 保存跳過回執。CLI 輸出分別顯示 stdout 與 stderr，第 6 格打包研究回執。 [正式外部驗收](../results/E7/round1/external-acceptance.md)

v1.1 SHA-256 為 `d576f50250f000867290cfe122ee0b01334ad32360030a1e76e60fba7e661691`。保留 v1，v1.1 補入原始 `results/E1/report-manifest.json`，SHA-256 為 `2b6f5574d6fad249a9cf4b86e5016dc7b4c9b91c78b1040403fdf35225424f27`，供 `load_reference()` 使用。工具主程式、Freeze 與正式結果不變。舊版 Colab 在手動補入原件後已成功。v1.1 已在本機乾淨目錄驗證來源，真實 Colab 待驗。

## 多模型外部評估

### v1.1 既有結果的 CPU 分析

使用新版 Notebook 與 `rsna-external-evaluation-tool-v1.1.zip`。Colab 重啟後選 CPU，執行第 1、2、6 格，保留原 Run 位置、Sample CSV 及 E1／E5-B／E3 私有驗證資料。Cell 6 對照官方 sample 的雜湊、3,000 個唯一 ID 及原順序，只寫 `distribution_comparison_v1.1.json`。已有正式 v1 產物時跳過第 3～5 格。

原版將 `leaderboard.table()` 的雙欄 list 當成 dict。正式修復直接解包既有 reader，保留欄位及重複 ID 檢查。CSV 模組維持在模組作用域，避開第一次臨時補丁造成的區域變數遮蔽。E4 私有 Validation 封存存在時核對來源並補算，缺件時標記 unavailable。既有推論、序列化、評分及正式 CSV 維持原版。

使用 [統一 Colab Notebook](../notebooks/RSNA_External_Evaluation.ipynb) 和同批工具 ZIP。原單模型 CLI、E1 Replay 及已歸檔正式結果維持原樣。批次流程沿用既有 DICOM 讀取、SSD staging、正式權重驗證、座標裁切／向外取整及 CSV Validator。GPU 每模型保存後 NMS 低信心封存，CPU 再批次產生 CSV。每個框的候選 rank 以陣列原索引保存，座標是 512 XYXY，逐張另存原始尺寸。F2 以 q 排序，其餘保留原分數順序。 [矩陣與分數模板](../results/external/README.md)

1. 在 Colab 選 T4，執行第 1 格上傳工具 ZIP 及安裝固定依賴。第 2 格掛載 Drive，集中配置路徑與獨立 Run ID。
2. Drive 的 `RSNA_Project/leaderboard/input/` 放 `stage_2_test_images.zip`、`stage_2_sample_submission.csv`，以及可選的 `e0_rerun_ssd_v1-20261203T155157Z-1-001.zip`。正式固定 Train／Validation 仍需要 `E0_rerun/splits/stage2_seed42_v1/`。E1、E2 權重沿用下表。E4-R／H 都要放在 `E4/training/formal-e4-v1/`，包含各臂 `epoch-5.pt`、`epoch-5.json`、`protocol.json` 及上層 `evaluation/protocol.json`。E5-B 需要 `E5/classifier/resnet18-train-only-v1/` 原 `training_manifest.json` 與其全部成員（含凍結 `best.pt`）。
3. 第 3 格 Preflight 核對權重、ID、ZIP 雜湊及 SSD 容量。ZIP 與解壓預留空間不足即停止。歷史 E1 原 CSV 可放 `leaderboard/e1-stage2-v1/submission.csv` 以直接比對字串。即使沒有該 Drive 副本，工具仍會核對已知歷史 SHA-256。
4. 第 4 格依序推論，通常共五個 YOLO 加一個 ResNet18。DICOM 只在待處理模型共用的同一 SSD staging 讀取。每批原子保存封存與雜湊，顯示處理量、速率和 ETA，模型結束記錄峰值 CUDA allocated。中斷後同版本及同環境重跑第 4 格，已驗證批次與模型跳過；新的 Runtime 可能需重新暫存 ZIP。單次 T4 粗估 **15～45 分鐘**含 I/O，未實測。
5. 第 5 格在 CPU 重建並驗收每份 CSV，查看 `submission_index.json`。Alias 共用 E1 的提交檔。若 E1 重建 hash 與歷史不同，狀態為 `REVIEW_E1_REPLAY_DIFFERENCE`，新 CSV 不與歷史分數綁定。第 6 格可選做 E1／E5 的無標籤分布比較，另需私有 E1 Evaluation 與原 E5-B Validation 分數和 E3 split。
6. 在 Drive 的 `leaderboard/external-stage2-v1/` 取 `submissions/` 中驗收通過的 CSV，登入 Kaggle 手動提交，將日期、Submission ID、兩種分數及證據登錄至私有 `external_evaluation_summary.csv`。分數模板只在首次生成，重新 render 會保留人工填寫內容。逐圖封存和分類分數留在私有 Drive。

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

- P1 提前於聯合 CSV 驗收前提交，Public 0.05555、Private 0.13961 為研究者回報。 [證據與順序差異](../results/E6/tta-external-acceptance.md)

- 正式 E1 TTA 已完成 CPU 評分與 CSV 驗收，維持 Research Value，第 6 次建議保留。 [報告與圖表](../results/E6/tta-external-results.md)

- 第 6 次 TTA 賽後提交，Public 0.06423、Private 0.14064；維持內部 Research Value。P1 分數亦已核對截圖，截圖未綁定上傳位元。 [外部驗收](../results/E6/tta-external-closure.md)
