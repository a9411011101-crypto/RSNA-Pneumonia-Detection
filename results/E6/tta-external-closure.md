# E6 TTA｜賽後外部驗收與背景誤判研究提案

本頁保存第 6 次提交當時的結果與規劃。最新 Private Best 與預算見 [最終結案](final-model-closure.md)。

**External Private Best 0.14064，Public 0.06423。** 官方畫面顯示完整檔名 E6-A-TTA-consistency-stage2.csv、Complete (after deadline) 及兩分數。私有 CSV、Freeze、正式匯出回執及獨立重現的 SHA-256 均核對一致。截圖支持分數與狀態；伺服器端上傳位元、Submission ID 及完整時間未經獨立核實。P1 截圖亦支持 Private 0.13961、Public 0.05555，名稱截斷，與本機 CSV 的驗收證據分開記錄。 [TTA 回執](tta-external-score.json) · [P1 回執](p1-external-score.json)

TTA 較 P1 Private 增加 **0.00103**，較 E0 Historical 0.11762 增加 **19.57%**，較 E1 0.12297 增加 **14.37%**。E0 Historical 與 E1 仍為研究者歷史回報。兩組賽後分數不構成正式競賽名次。自主預算已使用 6／8，#7 保留背景誤判改善，#8 保留 E6 最終整合。

| 方法 | 固定內部比較 | 內部 Holdout ΔAP | 外部 Private 差 |
| --- | --- | ---: | ---: |
| P1 對 B | 0.223488 對 0.225822 | −0.002334 | +0.00554 |
| TTA 對 A | 0.196126 對 0.210057 | −0.013930 | +0.01088 |

兩組均觀察到內部 AP 下降而外部 Private Score 上升。外部 Test 缺 GT，也缺同次提交的機制對照，無法從分數推論背景 FP、召回或分布差異對增益的因果貢獻。Holdout 與 Hidden Test 已反覆使用，Official Metric Parity 維持 INCONCLUSIVE。內部 Research Value、A 的 Balanced Research Best、B 的 Score-oriented Exploratory AP Best 及 E5-F2 的 Public Best 保留。TTA 探索正式結束。 [正式內部比較](tta-external-results.md) · [現行外部全圖](../external/stage2-historical-comparison.svg) · [當時 Private 改善節點](../external/private_progression.svg)

## 背景 FP 改善待審

優先申請 **A＋肺部區域限制** 的固定分析與單點試驗。A 的 Holdout 有 411 個背景 FP；TTA 有 696 個，但也接回更多病灶。優先在 Calibration 檢查 A 的背景框、正常／異常背景、近肺緣真命中與分尺寸 GT 覆蓋。若可取得來源合格的凍結肺區遮罩，預先固定一個保守抑制條件，與 A 共用候選、排序、座標及評分。已有遮罩時估 CPU 15–30 分鐘；需額外分割推論時先確認來源並另估 GPU。肺緣病灶與遮罩失效是主要風險，遮罩不足或無可部署區分訊號即停止。

唯一條件式備選是 **A＋既有凍結 E5-B 的單點、影像條件式背景抑制**。只在肺區來源不足且既有 E5 證據指向可分離子群時申請。使用既有對齊分數、固定設定與等介入數信心對照。歷史全域分類融合效果有限，須具體證明介入子群的額外價值，再核准任何試驗。預估 CPU 10–20 分鐘。兩案均以既有四級制度、Recall／Small Recall 護欄、背景 FP、AP 和配對 CI 驗收；資料與條件在新結果前鎖定，Holdout 只作凍結後確認。此次未執行背景 FP 診斷或試驗。

## Visualization Acceptance

| 檢查 | 判定 | 證據 |
| --- | --- | --- |
| 最新比較、歷史進程與數值 | PASS | 使用來源回執和固定 Holdout JSON 生成，保留歷史快照 |
| SVG 重現與本機排版 | PASS | 檔案重現與 Edge 渲染驗收 |
| GitHub 實際渲染 | PARTIAL | Markdown 相對連結核對，遠端版面尚未實測 |
| 隱私與新執行監控 | PASS／N/A | 截圖與 CSV 私有，沒有新實驗 |
