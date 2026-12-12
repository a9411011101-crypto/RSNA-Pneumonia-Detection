# Research Insights 交付驗收

[Discussion](research-insights.md) · [CPU 診斷](../results/E6/background-ap-diagnostic.md) · [資料缺口與補件](research-insights.md#資料完整性與補件)

| 驗收項目 | 判定 | 證據 |
| --- | --- | --- |
| 資料來源與隔離 | PASS | 引用固定四臂的公開彙總與既有回執 |
| 實驗設計與執行 | N/A | 本次整理既有 Run |
| 數值與評分契約 | PASS | 核對正式診斷及外部結案，區分 AP 與 Private |
| 程式與測試 | PARTIAL | 既有兩支 Python 檔通過語法檢查，產圖重現，診斷執行沿用原 Run |
| 即時執行監控 | N/A | 本次無長時間工作，原監控證據見診斷 |
| 研究成果視覺化 | PASS | 嵌入既有 Oracle 圖 |
| 圖表風格與排版 | PARTIAL | 繁中、莫蘭迪色系，原診斷記載本機查看 |
| 圖表數值一致性 | PASS | 由正式 JSON 輸出相同 SVG 內容 |
| 圖表可重現性 | PASS | 以既有產圖模組重現 |
| GitHub 圖表嵌入 | PARTIAL | 本機相對路徑核對，GitHub 畫面待確認 |
| 研究里程碑更新 | PASS | 同步診斷完成狀態與 Discussion 入口 |
| 隱私與安全 | PASS | 公開交付為彙總、圖表、文件與程式 |
| Git 同步 | PARTIAL | Commit 與 Push 結果以本次交付回報為準 |

## Visualization Acceptance

本次沿用 [背景與定位 Oracle 圖](../results/E6/background-ap-diagnostic.svg)。來源為 [診斷 JSON](../results/E6/background-ap-diagnostic.json)，Run ID 為 `e6-background-ap-diagnostic-v1`。

| # | 判定 | 核對結果 |
| --- | --- | --- |
| 1 | PASS | 既有圖涵蓋兩切分的背景與定位反事實 |
| 2 | PASS | 繁中標籤與莫蘭迪配色 |
| 3 | PASS | 比較值由 JSON 欄位產出，分別重算 Oracle ΔAP |
| 4 | PASS | `python -m results.E6.plot_background_ap` 的同一 render 函式重現相同內容 |
| 5 | PARTIAL | 原診斷記載 Edge 實際查看，本次驗證 SVG 重現，GitHub 畫面待驗 |
| 6 | PARTIAL | 原診斷有 Edge 查看紀錄，缺逐項版面截圖 |
| 7 | PARTIAL | Discussion 已嵌入相對連結，GitHub 顯示待驗 |
| 8 | PASS | 新增引用與圖檔路徑存在 |
| 9 | PASS | 更新里程碑說明並引用既有外部比較，保留歷史圖 |
| 10 | PASS | 圖中只呈現切分大小與群組效應 |
| 11 | N/A | 本次沿用已完成 Run |
| 12 | PARTIAL | 遠端畫面未驗。後續介入效果圖 Pending，需獨立核准的正式比較。 |
