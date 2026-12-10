# E6｜固定 E5-B 選擇性背景抑制 Calibration

**正式判定：FAIL，不啟動 Holdout。** Run `e6-e5-background-gate-calibration-v1` 僅使用固定 Calibration 2,668 張與 957 GT。規則為 A 原本無框、TTA 有框且 E5-B `p < 0.25` 時輸出空白；其餘固定 TTA 輸出完全保留。未搜尋門檻、未重新訓練、未使用 GPU。

## 正式結果

固定觸發群有 213 張，E5-B 規則介入 18 張。等介入數對照在同一觸發群依最大 TTA detector confidence 由低至高抑制 18 張。

| 方法 | AP | ΔAP vs TTA | Overall Recall | Small Recall | 背景 FP 框 | 新增零分背景影像 | 高 IoU 命中 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 0.194293 | — | 49.95% | 19.88% | 414 | 256 | 330 |
| TTA | 0.173769 | — | 57.68% | 25.52% | 720 | 408 | 377 |
| E5-B 選擇性抑制 | 0.174356 | +0.000587 | 57.37% | 24.93% | 708 | 396 | 375 |
| 等介入數信心對照 | 0.174230 | +0.000462 | 57.37% | 25.52% | 708 | 396 | 376 |

E5-B 比等介入數對照高 AP 0.000125，但未達相對 TTA **+0.005** 的主要門檻。20,000 次配對 Bootstrap（seed 42）的 E5-B ΔAP 95% CI 為 **[−0.001634, +0.002543]**。Overall Recall 降 0.313 pp、Small Recall 降 0.593 pp，均在護欄內。

TTA 相對 A 的新增命中共 74 個；E5-B 保留 71 個（95.95%），流失 3 個，其中 Small Recall 少 2 個命中。高 IoU 命中 377→375。背景 FP 框 720→708，同時新增零分背景影像 408→396；兩種口徑均減少 12，但 AP 收益不足。

![固定 E5-B 選擇性背景抑制比較](e5-background-gate-calibration.svg)

## 驗收與限制

| 驗收項目 | 判定 | 證據 |
| --- | --- | --- |
| 資料來源與隔離 | PASS | E1、E5-B、E3 split 與 TTA v1.4 雜湊／回執驗證；只公開彙總 |
| 實驗設計與執行 | PASS | 固定單點、Calibration only、等介入數對照 |
| 數值與評分契約 | PASS | A／TTA 正式 AP parity，八 IoU RSNA-style AP |
| 程式與測試 | PASS | 合成規則測試、完整來源 preflight、正式 Run |
| 即時執行監控 | PARTIAL | 真實影像與 Bootstrap 計數、Resume 已驗；本次 36.56 秒，未跨 10 秒 heartbeat |
| 研究成果視覺化 | PASS | 正式 JSON 重現比較圖 |
| 圖表風格與排版 | PASS | 繁中與莫蘭迪色系 |
| 圖表數值一致性 | PASS | 圖表直接讀取正式公開 JSON |
| 圖表可重現性 | PASS | `python -m results.E6.plot_e5_background_gate` |
| GitHub 圖表嵌入 | PARTIAL | 本機相對路徑已核對；遠端渲染待驗 |
| 研究里程碑更新 | PASS | E6 入口與報告指南同步 |
| 隱私與安全 | PASS | 無逐影像 ID、預測、GT、權重或憑證提交 |
| Git 同步 | PARTIAL | 以交付 Commit／Push 回報為準 |

## Visualization Acceptance

| # | 判定 | 核對結果 |
| --- | --- | --- |
| 1 | PASS | AP、背景 FP 與新增零分影像三項必要比較完整 |
| 2 | PASS | 繁中、莫蘭迪色系 |
| 3 | PASS | 正式 JSON 直接產圖 |
| 4 | PASS | Run ID、來源與重繪指令完整 |
| 5 | PARTIAL | SVG 已產生；GitHub 實際渲染待驗 |
| 6 | PARTIAL | SVG 結構核對，尚未取得瀏覽器截圖 |
| 7 | PASS | 重要圖直接嵌入本頁 |
| 8 | PASS | 圖檔及相對引用存在 |
| 9 | PASS | 保留 A／TTA 歷史定位並更新 E6 里程碑 |
| 10 | PASS | 僅公開群組彙總 |
| 11 | PASS | 真實 2,668 張與 20,000 draws 進度、1,000 draws Resume 實測 |
| 12 | PARTIAL | 遠端渲染待驗；Holdout 因 FAIL 未執行 |

## 資料完整性與補件

必要補件：無。正式封存、E5-B 分數、切分及 TTA 批次均已驗證。私有逐影像資料與 Bootstrap checkpoint 留在 `_inbox/E6/`。Holdout、備案及 Kaggle 均未執行，不能標為通過。工具開發期間兩次在來源 preflight 停止、一次驗證 Resume writer、一次發現彙總集合鍵錯誤；最終 Run 由修正版從全新輸出重算。核心正式壁鐘 36.56 秒；先前 v4 另實測由 1,000／20,000 Resume 完成。
