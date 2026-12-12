# E7-R2｜雙候選正式 Holdout

本頁保存外部驗證前鎖定的 Holdout 與匯出結果。之後兩候選均已手動提交，B 成為 Private Best 0.13407。 [後續正式外部結案](soft-nms-closure.md)

研究者於 2026-12-09 核准四級制度與量化上限。這項修正受已觀察 Calibration 結果啟發。A 沿用 0.050 Go Freeze。B 以 0.100 歷史 No-Go 設定接受一次性探索驗證，Calibration Small Recall 下降 3.56 pp，仍超出通用 2 pp 限制。雙候選、統計和更新規則在讀取 Holdout 前提交於 `195dd82a897e9028036a67a1e006d2b478d9b954`。 [鎖定協議](soft_nms_dual_protocol.json) · [A Freeze](soft_nms_last_freeze.json) · [B Freeze](soft_nms_score_freeze.json) · [制度](../decision-review.md)

## 來源與結果

**PASS。** 直接核對 E3 正式 NMS 0.70 Holdout 封存、預測成員 SHA-256、設定與順序；E1 正式 Evaluation 核對 5,337 張全集、同圖 GT、分組與 checkpoint 雜湊。兩組固定 split 共 5,337 個唯一 ID，Holdout 2,669 張、941 GT。E1 與 R1 的 AP、八 IoU AP 及 TP／FP／FN、背景／重複 FP 精確重現。摘要的 `predictions_manifest_sha256` 是標準化 JSON 的摘要。候選檔 SHA-256 直接取原始位元組。

| 方法 | RSNA-style AP | Precision | Recall | F1 | TP／FP／FN | 框數 | 背景 FP | 重複 FP | Small／Medium／Large Recall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| E1 | 0.191981 | 32.35% | 53.88% | 0.404306 | 507／1060／434 | 1567 | 466 | 201 | 24.66%／52.13%／82.97% |
| E7-R1 | 0.204820 | 35.76% | 53.24% | 0.427839 | 501／900／440 | 1401 | 426 | 121 | 23.99%／50.91%／82.97% |
| A，0.050 | **0.210057** | 36.97% | 52.92% | 0.435315 | 498／849／443 | 1347 | 411 | 101 | 23.31%／50.61%／82.97% |
| B，0.100 | **0.225822** | 40.90% | 51.33% | 0.455231 | 483／698／458 | 1181 | 375 | 30 | 20.95%／48.78%／82.33% |

| 主要對照 | ΔAP | 配對 95% CI | Bonferroni 個別 97.5% CI |
|---|---:|---:|---:|
| A − R1 | +0.005237 | [+0.000987, +0.009648] | [+0.000338, +0.010237] |
| B − R1 | +0.021003 | [+0.015544, +0.026715] | [+0.014725, +0.027644] |

20,000 次、seed 42、dataset Patient ID 配對重抽樣，依原三組保持樣本量。兩個主要對照使用同批抽樣，採 percentile CI，Bonferroni 控制家族水準。對 E1 的描述性 AP 差 A +0.018076、B +0.033841。所有八 IoU AP、相對增幅、信心分布及耗時均保存。Holdout 已多次使用，Bootstrap 只描述本分割內不確定性，未消除事後選擇偏差。 [機器可讀結果](soft_nms_dual_summary.json)

- **A 成為 Balanced Research Best。** 較 R1 AP +2.56%，Recall −0.319 pp，背景 FP −15、重複 FP −20。新增 2、失去 5 個 GT。Small 失去 2，Medium 新增 2／失去 3，Large 無轉移。通過原 Go 和預先固定的正向 Bonferroni 下界。
- **B 為 Score-oriented 探索結果。** 較 R1 AP +10.25%，Recall −1.913 pp，背景 FP −51、重複 FP −91，整體新增 1／失去 19。Small 失去 9、Medium 新增 1／失去 8、Large 失去 2。Small Recall −3.04 pp，超過通用風險上限。高 AP 與低誤報伴隨更多漏檢。Balanced 與 Leaderboard Best 無此臂的自動更新。Public Best 仍是 E5-F2 0.09126，Private Best 仍是 R1 0.13029。

## Submission 準備

**PASS。** 本機到件 ZIP 的 189 個成員均符合清單與安全檢查。188 個浮點批次各自通過正式 Manifest 位元組與 SHA-256 核對，正式 Sample 的 3,000 個唯一 ID 及順序一致。原 E1 與 R1 歷史提交均逐位元重現。雙候選 CSV 與 Manifest 在獨立暫存目錄重跑逐位元一致。 [公開驗收回執](soft_nms_dual_export_receipt.json)

| 封存策略 | 預測框 | 有框／空預測影像 | Confidence 中位數 |
|---|---:|---:|---:|
| E1 | 1,835 | 775／2,225 | 0.173630 |
| E7-R1 | 1,593 | 775／2,225 | 0.183968 |
| A 0.050 | 1,569 | 775／2,225 | 0.167584 |
| B 0.100 | 1,332 | 775／2,225 | 0.192029 |

A 保留 237 個衰減後介於 (0.050, 0.100] 的框。以序列化座標多重集合比較，A 較 R1 增 84／減 108 框，B 增 14／減 275 框。有框影像集合相同。這些是無標籤輸出差異。首輪匯出含驗收約 9.43 秒，含來源檢查、獨立重跑與對照內部彙總約 11.55 秒。

最小來源：Drive `RSNA_Project/leaderboard/external-stage2-v1/archives/E1/` 的原 `manifest.json` 及其列出的 188 個 `batch-*.json`，以及 `RSNA_Project/leaderboard/input/stage_2_sample_submission.csv`。不需要權重或 DICOM ZIP。Colab CPU 在已解壓固定版本 repo 根目錄及掛載 Drive 後執行：

```python
import subprocess, sys
from pathlib import Path
root = Path("/content/drive/MyDrive/RSNA_Project")
subprocess.run([sys.executable, "-m", "results.E7.round2.soft_nms_dual_export",
                "--archive", str(root / "leaderboard/external-stage2-v1/archives/E1"),
                "--sample", str(root / "leaderboard/input/stage_2_sample_submission.csv"),
                "--output", str(root / "leaderboard/e7-r2-soft-nms-dual-stage2-v1")], check=True)
```

工具核對每批原始回執、Sample 順序與歷史 E1 CSV 位元組，再以各自門檻渲染、驗證並重跑字串序列化。優先建議 A 作 Balanced 外部驗證。B 在 Calibration 與 Holdout 都有 AP 增益，可獨立驗證競賽分數取捨，須保留歷史 No-Go、一次性探索例外及 Small Recall 代價，由研究者決定是否使用額度。自主額度已使用 1 次，原則上餘 4 次。本次使用 0 次。

Soft-NMS 搜尋已結束。B 路線 Train-only Logistic Regression 與 C 路線 ROI CNN 未啟動，完整 Pre-NMS 仍暫緩。最多三輪，預留最後兩小時結案。Holdout CPU 單次約 2.95 秒（包含來源驗收、評分及 bootstrap）；GPU 0。 [評估程式](soft_nms_dual.py) · [匯出程式](soft_nms_dual_export.py)
