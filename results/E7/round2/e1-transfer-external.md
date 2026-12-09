# E7 Learned Quality 0.05｜外部驗證準備

固定 Holdout 驗證的唯一 0.05 已完成 CPU 匯出，等待研究者手動提交。研究目的為建立 Learned Quality 單獨使用的外部基準，供未來比較 E5 × Learned Quality。Calibration 相較 A 的 ΔAP 為 +0.000442，Holdout 為 +0.002808，95% CI [−0.001588, +0.007847]。A 維持 Balanced Research Best，B 維持 Private Best，Learned Quality 維持 Research Value。固定方法的 Kaggle 分數只作外部評估，未來 E5 融合參數選擇不得使用該分數。 [Holdout](e1-transfer-holdout.md)

| 方法 | 框數 | 有框影像 | 空預測 | Confidence P05／中位數／P95 |
|---|---:|---:|---:|---|
| E1 | 1835 | 775 | 2225 | 0.10433／0.17363／0.40376 |
| E7-R1 | 1593 | 775 | 2225 | 0.10561／0.18397／0.41218 |
| A | 1569 | 775 | 2225 | 0.05826／0.16758／0.41245 |
| B | 1332 | 775 | 2225 | 0.10576／0.19203／0.42011 |
| Learned Quality | 1568 | 789 | 2211 | 0.05902／0.17540／0.43380 |

包內 189 個成員及 188 批均驗證通過，涵蓋 3,000 個唯一 ID 及 53,664 個浮點候選。順序由已驗收的 A CSV 與逐位元重建的歷史 E1 CSV 交叉核對。官方 Sample SHA 由既有回執與封存設定相互綁定。本次未直接讀到官方 Sample 原件或權重位元。若需直接核對 Sample 原件，可補 `MyDrive/RSNA_Project/leaderboard/input/stage_2_sample_submission.csv`。

原樣使用凍結模型、Scaler、特徵順序與融合公式。特徵及抑制使用 Holdout 相同的 1024 參考座標，輸出以原浮點 XYXY 經既有原尺寸序列化。核對 CSV 欄位、順序、唯一 ID、框排序、空預測、confidence 嚴格 >0.05、整數座標及原尺寸邊界。重新計算特徵至 CSV 後位元一致。Test 沒有公開 GT，各組數量與信心僅描述預測分布。

Run ID `e7-learned-quality-transfer005-stage2-v1`。CSV `E7-LearnedQuality-transfer005-stage2.csv`，SHA-256 `25ae215367c9ced677cb23089035904f690fa1094fec739f4c5e8aacad8dea1b`。共用 CPU 監控退出碼 0，壁鐘約 14.1 秒，短於 heartbeat 間隔。 [匯出回執](e1-transfer-export-receipt.json) · [匯出程式](e1_transfer_export.py)

自主預算由 5 次調整至 6 次。已成功提交 3 次、餘 3 次，其中兩次優先留給 E7、一次為 E7／E6 彈性驗證。此次匯出尚未扣額，官方分數及 Submission ID 留空，平台額度另計。
