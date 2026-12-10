# E6｜ROI v1 私有補件及凍結模型診斷

ROI Quality Pilot 維持 **Research Value**。請補回已完成 Run 的原始陣列與候選。封裝只驗雜湊與封裝，使用 Colab **CPU Runtime** 即可。GPU 產物、LR／Scaler 與正式結果均沿用。 [原驗收與缺口](roi-pilot-results.md)

## 在 Colab 執行

1. 下載 [補件程式 package_e6_roi_supplement.py](../../scripts/package_e6_roi_supplement.py)。開啟空白 Colab，選 CPU Runtime。
2. 貼上下列程式執行，上傳剛下載的 .py。原 Drive 專案路徑維持預設即可。如掛載位置不同，只調整 project。
3. 將下載的 ZIP 與 SHA-256 檔放回本機私有 `_inbox/E6/`。ZIP 包含患者識別及逐框資料，請維持原私有收件方式。

```python
from pathlib import Path
import subprocess
import sys
from google.colab import drive, files as colab_files

drive.mount("/content/drive")
project = Path("/content/drive/MyDrive/RSNA_Project")
script = Path("/content/package_e6_roi_supplement.py")
if not script.is_file():
    uploaded = colab_files.upload()
    script.write_bytes(uploaded[script.name])
output = Path("/content/e6-roi-quality-pilot-v1-private-supplement.zip")
subprocess.run(
    [sys.executable, "-u", str(script), "--project", str(project), "--output", str(output)],
    check=True,
)
colab_files.download(str(output))
colab_files.download(str(output.with_suffix(".zip.sha256")))
```

原始來源均相對於 `MyDrive/RSNA_Project`。

| 來源 | 成員與驗收 |
| --- | --- |
| `E6/roi-quality/e6-roi-quality-pilot-v1/` | **原 v1** 的 `features/index.json`、479 個 `batch-00000.npy`～`batch-00478.npy` 及對應 JSON 回執、`features/manifest.json`、`smoke/batch-00000.{json,npy}`、`run-manifest.json`、`result-manifest.json`、`summary.json`、`lr-{A,B,C}.json`、原四個 log。各臂 JSON 同時保存 LR 係數、截距、Scaler mean／scale 與特徵順序 |
| `E7/learned-quality/e7-quality-pilot-v1.2/` | 在 `quality_fit/`、`quality_dev/` 各取 `predictions.jsonl` 與 `predictions_manifest.json`。同目錄的 `e7-quality-pilot-v1.2-results.zip` 含歷史角色、代理權重身分及原訓練回執，缺件時可從本機既有原件補上 |
| 新 ZIP | `roi/`、`proxy/` 分開保存。內附 `supplement-manifest.json` 登錄檔案大小與 SHA-256，另下載整包 SHA-256。原圖、PNG 快取整包及權重並非本次 CPU 診斷必要輸入 |

先對照已受理的 v1 Run、Result、Feature 與 Summary 雜湊，再逐一核對 479 個陣列和批次回執、兩份候選、三臂凍結模型及原執行日誌。ZIP 串流寫入，再讀回校驗 CRC 和 SHA-256。Colab 顯示真實文件與位元組計數、Elapsed、ETA、20 秒 Heartbeat、CPU／RAM 及本機和 Drive 剩餘容量。已封裝但未下載，可重跑同一格，完整 ZIP 會先複驗再重用。中斷的暫存包不作交付。缺件或雜湊不符時，以畫面回報的相對 Run 路徑補原件。下載後可在本機以 `--verify-only --output <私有ZIP>` 查驗。

30,654 × 512 × 4 bytes 為 **62,779,392 bytes（約 59.9 MiB）**，另加 Smoke 約 0.125 MiB、兩份候選約 9.32 MiB、索引與回執。估計讀取原件約 **75–95 MiB**，ZIP 約 **55–80 MiB**，以程式輸出為準。預留 **200 MiB 本機 SSD**。下載或再次同步各計一程，兩程共約 **110–160 MiB**。10 Mbps 約 **46–67 秒／程**，5 Mbps 約 **92–135 秒／程**，未計網路額外成本。Drive 要開啟近千個小檔，純 CPU 封裝及驗證先估 **2–8 分鐘**，尚無原件實測。

## 私有補件後的 CPU 診斷

```mermaid
flowchart TD
  S["v1 索引、479 批陣列<br/>原候選與 LR／Scaler"] --> V["SHA-256、形狀<br/>資料角色與候選順序"]
  V --> P["凍結 LR 重算 fit／dev<br/>PR、ROC 與分數分布"]
  P --> M["重現固定操作點<br/>追蹤 19 新增及 7 失去"]
  M --> D["檢查尾部、高 IoU 與 FP<br/>直接證據與未驗假設"]
  classDef source fill:#e3e8ec,stroke:#70859a,color:#283741;
  classDef check fill:#e1ebe2,stroke:#62826e,color:#283741;
  classDef report fill:#eee7df,stroke:#a88873,color:#283741;
  class S source;
  class V,P,M check;
  class D report;
```

| 順序 | 固定驗收與分析 |
| --- | --- |
| 1. 重建來源 | 用原 `selected_fit` 與 `quality_records` 重建 8,055 fit、22,599 dev 候選。逐框核對 role、patientId、original rank、原 xywh、confidence、GT 類別與標籤。依批次序號累加，核對 key digest、`allow_pickle=False`、FP32、512 欄、有限值與總列數。角色不合、錯列或缺批時停止 |
| 2. 僅用凍結參數打分 | 計算 `sigmoid(((x-mean)/scale) @ coef + intercept)`。A 使用十項、B 串接十項與 ROI、C 使用 ROI。輸出 Candidate AP、ROC-AUC、精確 PR／ROC 點及正負分數分位數。fit 是 in-sample，並列原比例及等盛行率敏感度，避免把比例差直接解讀成過擬合 |
| 3. 診斷特徵 | 比較零方差、極端 z-score（絕對值 >5、>10）、分位數、分數飽和與係數。用凍結 B 拆分十項與 ROI 的 logit 貢獻。標準化 ROI 項置零只做分數歸因，和重新擬合的效果分開 |
| 4. 固定配對 | 用原 0.10 blend、原入場與 Soft-NMS 重現三臂及各 IoU。核對 B 對 A 的 **19 新增／7 失去**（Small 5／2），逐 GT 比較最佳框、原信心、順位、ROI logit、中心距、鄰框及衰減。分開入場、衰減、一對一競爭和高 IoU 定位不足 |
| 5. 局部尾部 | 重現 (0.05,0.10] 的 5%／10% 背景預算及 80%／90% 真命中保留率。核對實際候選交集、是否集中在少數患者及各尺寸。維持原 CI 與門檻，新增分層只作探索 |

正式 fit/dev 落差、ROC 曲線、逐框 Gain／Loss 歸因均為 **Pending**。補件後 CPU 預估 **5–15 分鐘**。沒有裁切原圖或不同 backbone 的獨立對照時，領域轉移、過擬合與紋理流失仍屬假設。此程序不重擬合模型、不重提 embedding。
