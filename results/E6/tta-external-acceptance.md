# E6 TTA｜正式翻轉來源與私有 CPU 收件

三份正式 v1.4 Manifest 驗收通過。Calibration／Holdout／Test 分別聲明 167／167／188 批，影像順序 SHA 與正式 E3 切分及 E1 Test 封存一致。Checkpoint、工具 SHA、512 FP32、batch 16、floor 0.001、NMS 0.70、max_det 300、flip schema 及 Test/Sample SHA 核對通過。Validation 兩份 Manifest 聲明同一 PNG 快取；完整逐批內容仍在私有 Drive。 [來源回執](tta-external-source-receipt.json)

在 Colab 執行 [單格 CPU 收件](../../notebooks/RSNA_E6_TTA_External_Intake.ipynb)，下載 ZIP／SHA-256 至本機 _inbox/E6/tta。無需逐批下載或重新推論。CPU 程式先驗收對應 Manifest 與內容，固定 A/T1/T2 再評分，使用共用監控。輸出路徑須為新私有目錄。 [CPU 入口](run_tta_external_cpu.py)

P1 提前手動提交，早於聯合協議要求的兩份 CSV 同時完成驗收。Public 0.05555、Private 0.13961 為研究者回報。P1 已使用第 5 次，總數 5/8。尚缺本機 P1 匯出回執、CSV 或官方截圖，未核實上傳位元與 Submission ID。包裝 Cell 若找到 P1 CSV／回執會一併收件。TTA 參數維持原預定，不使用 P1 Kaggle 分數進行選擇。 [P1 外部台帳](p1-external-score.json)

## Visualization Acceptance

| 驗收 | 結果 |
| --- | --- |
| 正式結果圖、數值及渲染 | N/A，待批次收件及正式評分 |
| 進度與私有收件 | PASS，提供分批 CPU 收件進度與 SHA 驗證；Colab 尚待執行 |
| 資料公開界線 | PASS，Git 只收錄 Manifest 彙總、研究者回報分數、工具及文件 |
