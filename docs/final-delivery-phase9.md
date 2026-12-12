# Phase 9｜最終交付一致性與研究收尾

正式 Run formal-final-v1 已完成並取得私有原件。未發現研究或產物的重大交付阻礙。紙本定稿及教師端存取待人工確認；PR #9 尚有歷史 Notebook 衝突。

## 最終權威數據

| 類別 | 資料與模型身分 | 可引用結果 | 來源及限制 |
| --- | --- | --- | --- |
| A｜歷史研究 | E0 Reproduced SSD、歷史 E1，共同 Validation 5,337 張 | 原生 YOLO mAP50–95 0.138118 → 0.155125 | [E1 分析](../results/E1/E1_analysis_summary.md)。同切分，訓練長度與排程共同改動。完整方向見[實驗總表](experiment-matrix.md)。 |
| A｜歷史策略 | 歷史 E1 權重，E3 Calibration 2,668 張 | T2 0.173769 → D3 0.175053 RSNA-style AP | [TFM-01](../results/E6/tfm01-results.md)。D3 缺獨立 Holdout；與正式全 Validation AP 分列。 |
| B｜歷史外部 | 歷史 E1 權重 e1_yolov8n_30ep_v1，T2＋Soft-NMS A＋D3，Stage 2 #8 | Public **0.07465**、Private **0.14161** | [Final Freeze](../results/E6/final-model-freeze.json) · [外部成績表](../results/external/current_scores.csv)。截止後探索性評估，無正式競賽排名。 |
| C｜正式重訓 | formal-final-v1 新 best.pt；Train 21,347／Validation 5,337／Test 3,000 | **30 epochs**；捨入指標重算最佳第 **29** 輪。該輪 YOLO mAP50 **0.37503**、mAP50–95 **0.15517** | [Phase 7](final-colab-formal-intake.md) · [Phase 8B](formal-research-audit-phase8b.md)。原生逐輪驗證。 |
| C｜正式最終評分及預測 | 同 Run 新權重、固定 T2＋Soft-NMS A＋D3 | 共同 Validation RSNA-style AP **0.18128744**；Test CSV **2,310 框、1,982 張空白** | [正式結果、各 IoU 與 SHA](final-colab-formal-intake.md#正式結果)。Validation 參與選模，新權重及其 CSV 未提交 Kaggle。 |

## 三方一致性與交付驗收

| 項目 | 狀態 | 依據或剩餘操作 |
| --- | --- | --- |
| GitHub 公開成果 | PASS | 本表連回已核對的正式回執、Freeze 與歷史結果，沿用既有圖表與三層入口。 |
| 私有正式 Notebook 與 Intake | PASS | 正式原件、保存輸出、ZIP、SHA、前處理回執及權重身分已核對。 [私有交付清單](final-colab-runbook.md#正式-intake-接收清單) |
| 紙本定稿 | PARTIAL | 尚未取得定稿原件。依[章節與證據包](report-guide.md#紙本各章篇幅與撰寫重點)逐頁核對數字、圖說、資料角色與引用。 |
| 教師端存取與閱讀 | PARTIAL | 使用教師端或同等權限帳號實測下載、開啟及圖表可讀性。私有 Notebook 含醫學影像及私有路徑，限交付所需人員。 |
| 已知研究限制 | 保留 | Official Metric Parity INCONCLUSIVE。共同 Validation 參與選模，D3 缺獨立 Holdout。自然人級隔離與異 ID 重複影像未獨立確認。FAST_RESUME 依賴來源未變更；optimizer／RNG 恢復未獨立驗證，缺位元級重現證據。缺逐影像預測，無法獨立重算全量 AP。正式新權重未提交 Kaggle。 |
| 重大阻礙 | 未發現研究證據阻礙 | 紙本與教師端尚需人工驗收。PR 合併另有下節限制。 |

私有交付原件為 RSNA_Final_YOLOv8n_TTA_D3_Formal.ipynb（保留訓練、評估與圖表輸出）、final-intake.zip、final-intake.zip.sha256 及 preprocessing-complete.json。權重保存在 ZIP 的 best.pt，SHA-256 為 8c166c4555fb3ee7b3198a508b22ac8fe334d27125a0b320fec338c02a7cbad6。其他指紋見 [Phase 7](final-colab-formal-intake.md)。交付使用該 Run 的私有原件。

## PR #9 合併前交接

Phase 9 開始時，遠端 main 為 b9db62c，PR #9 head 與 experiment/e5-fusion 均為 56a3c1a。共同祖先 f1b5730；main／實驗分支各有 8／95 筆獨有提交，實驗分支三點差異為 365 路徑。遠端未提供 PR merge ref，頁面未能透過本輪工具開啟，審核與保護狀態待登入確認。 [PR #9](https://github.com/a9411011101-crypto/RSNA-Pneumonia-Detection/pull/9)

沿用 review/pr9-notebook-premerge 隔離記錄。原基準 fa628bc 後的變更都是文件，未改 Notebook。合併前須在隔離環境重核兩側 blob；一致時可重用 External Execution、External Source Preflight、TTA External Intake 三個既有解法。以下四案仍待核准。

| Notebook | 必要處置建議 |
| --- | --- |
| FE-SHIFT | 保留實驗分支靜態有效版本。已回報的 Calibration 路徑修正作設定說明，實際上傳修正差異仍欠證據。 [結果](../results/E6/fe-shift-results.md) |
| FE-SMALL | 保留靜態有效版本與安全開關。兩側均未能確認實際 weights 修復，epoch 5 以既有正式證據為準。 [結果](../results/E6/fe-small-results.md) |
| LPQ-01 | 保留可解析且維持授權開關的實驗版。main 的安裝 magic 與 Python 呼叫黏接版本不採用，工具補件以可追溯證據為準。 [結果](../results/E6/lpq01-results.md) |
| ROI Pilot | 保留 v1.1 重現入口，歷史 v1 由版本化報告與原 Git blob 追溯，程式與輸出依版本對應。 [結果](../results/E6/roi-pilot-results.md) |

最終合併條件未齊。確認 PR 狀態、核准四份取捨，再於隔離環境確認索引已解、語法、輸出隱私、Freeze 及正式結果完整。保留歷史輸出歸屬。本輪停在合併前。

**Visualization Acceptance N/A（本輪未改圖）。** 沿用[視覺化索引](visualization-index.md)及 Phase 7 的正式圖檢視證據。**Data Discovery & I/O Acceptance PASS。** 使用固定 Inbox、既有報告及唯讀 Git refs。
