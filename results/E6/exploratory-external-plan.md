# E6｜兩案探索性外部驗證提案

2026-12-10。核准上限 8 次，已用 4 次，剩餘 4 次。第 5 次擬供 P1，第 6 次擬供 TTA，第 7 次保留背景 FP 改善，第 8 次保留 E6 最終整合。已核准執行兩案；匯出後逐次手動提交。背景 FP 方向只保留一個主要方案及最多一個條件式備選。P1 與 TTA 維持 Research Value，P2 維持 No-Go，既有 A／B 最佳定位不變。

| 方案 | 固定研究假設與對照 | 來源及運算估計 |
| --- | --- | --- |
| 第 5 次｜B＋E2 定點救援 | 完整照搬 P1 固定規則。主要比較 B，內部機制對照為等介入數 E2 信心選框。Calibration 確認救回 15 GT，新增 47 背景 FP。相較信心對照淨命中 0，ΔAP +0.000210，95% CI 跨零。外部比較評估完整策略的分數差，單一 CSV 與歷史 B 比較無法隔離相對信心對照的因果貢獻 | 本機有 E1 Test 188 批封存。既有 E2 Stage 2 結果包含 Manifest 與 CSV，逐框批次待由 Drive 私有 `external-stage2-v1/archives/E2/` 補驗。核對 E2 NMS、floor、checkpoint 與資料順序符合 P1，勿直接以 CSV 代替。資料齊全時估 CPU 5–15 分鐘。若 E2 批次缺失，固定 E2 一趟 T4 估 5–15 分鐘，另計資料 staging |
| 第 6 次｜A＋水平翻轉 TTA Consistency | 將原 T2 的 **q=0.95s+0.05r** 及固定一對一配對搬到正式 E1 原候選，套回凍結 A 的入場 >0.10、Linear 衰減 IoU >0.660、終值 >0.050。保留原框，翻圖只產生一致性分數，未配對 r=0。內部同時用原 T1 單調位移與 A 當對照，只有固定 T2 版本可成為待提交候選。代理 T2 比 T1 在同背景預算多 3 個低信心 TP，AP 差的 CI 跨零，且原護欄未過。正式模型與 A 政策轉移尚未驗證 | 既有翻轉批次只涵蓋代理模型及 1,067 張 quality-dev，正式 E1 翻轉 Calibration、Holdout、Test 皆待查是否已存在；若缺，已核准一次固定翻轉推論。T4 約 15–35 分鐘含三個 split 的翻轉、身份 Smoke 及基本 staging，CPU 比較／驗收估 10–20 分鐘。先以固定 batch 實測 ETA，磁碟、下載及 Drive 限速另計 |

P1 依原提案限制每圖最多追加一框、保留 B 的原分數與座標。TTA 僅水平整數翻轉，映射採連續座標 x′=W−x−w，同類候選依 IoU 由高到低、按兩側原順位破平手，唯一端點配對 IoU ≥0.50。r 為配對 IoU 乘上兩側信心比的平方根。TTA 的正式 A 包裝是已核准的固定轉移設定，原代理操作點與原判定完整保留。 [P1 正式結果](p1-calibration.md) · [固定 P1 規則](heterogeneous-rescue-proposal.md) · [TTA 精確 T1 與配對契約](tta-consistency-protocol.md) · [代理結果](tta-local-audit.md)

## 最短順序與停點

1. 先驗 E2 私有批次、E1 原圖封存、Sample Submission、既有 A/B Freeze、座標及 checkpoint。以已完成 P1 Calibration 作為內部起點。TTA 依原 Smoke 容差驗原視角身分，固定配對與分數後，在 Calibration 只做 A／T1／T2 一次比較。新結果不得用來選替代參數。缺檔、身分或重現失敗即停止。
2. **第一個新 Kaggle 分數出現前**，以同一份聯合回執鎖定兩案各自唯一的候選、假設、公式、對照、程式 SHA、來源雜湊、Holdout 指標、CSV 驗收、上傳順序。凍結後只在 2,669 張 Holdout 各評一次，報配對 AP、Small／Overall Recall、背景與重複 FP、各 IoU AP；區分固定 TTA 臂與 P1 的對照。保留歷史風險與原 Go 判定，探索性證據由研究者另審。若輸出與基線逐位元相同或來源不合格，保留該額度。
3. 兩份唯一 CSV 均須在首次送件前完成驗收與 SHA 綁定。使用原 Sample 3,000 ID 順序，查缺漏、重複、空列、分數排序、座標、裁切、原序列化及確定性；保留 Run ID、Freeze SHA、CSV SHA 與收據。研究者逐次批准後手動送件，即使平台需分天也不改第二案。外部只報相對各自 A／B 的 Public／Private 差及限制，既有排行榜觀察不可作為新參數或模型擬合依據。

官方頁顯示 Late Submission。既有正式規則記載歷史每日 5 次上限；目前晚交是否可用、當日剩餘與重置時間須由登入後介面確認。完成晚交不等同正式競賽排名。Official Metric Parity 維持 INCONCLUSIVE，Hidden Test 已反覆使用。 [Kaggle 競賽頁](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/overview/description) · [官方規則](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/rules)

本輪為規劃及來源可用性核對，沒有新實驗、Freeze、CSV 或送件。視覺化驗收 N/A，既有圖表繼續對應歷史證據。
