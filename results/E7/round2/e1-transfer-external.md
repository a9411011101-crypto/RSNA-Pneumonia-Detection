# E7 Learned Quality 0.05｜Kaggle 外部驗證

研究者已手動提交唯一凍結的 0.05。Kaggle 截圖顯示完整檔名與 **Complete (after deadline)**，Public **0.05555**、Private **0.13177**。本機 CSV、匯出回執及 Freeze 雜湊已核對，伺服器上傳位元、Submission ID 及確切時間仍未核實。此成績屬賽後提交。 [外部回執](e1-transfer-kaggle-receipt.json)

| 方法 | 共同 Holdout AP | Public Score | Private Score |
|---|---:|---:|---:|
| E1 | 0.191981 | 0.07936 | 0.12297 |
| E7-R1 | 0.204820 | 0.07936 | 0.13029 |
| Soft-NMS A | 0.210057 | 0.07936 | 0.12976 |
| Soft-NMS B | 0.225822 | 0.05555 | 0.13407 |
| E5-F2 | 0.184177 | 0.09126 | 0.12293 |
| Learned Quality | 0.212865 | 0.05555 | 0.13177 |

Learned Quality 的 Private 在目前紀錄中排名第二，較 E1／R1／A／E5-F2 分別高 0.00880／0.00148／0.00201／0.00884，較 B 低 0.00230。Public 較 E1／R1／A 低 0.02381，與 B 持平，較 E5-F2 低 0.03571。Public 下降原因未知，無公開 Test GT 可判定背景誤檢的貢獻。外部測試集已重複使用，分數僅提供描述性移轉證據。E1 外部分數為歷史研究者回報。 [完整比較](../../external/current_scores.csv)

Calibration 相較 A 的 ΔAP 為 +0.000442，Holdout 為 +0.002808，95% CI [−0.001588, +0.007847]。Learned Quality 維持 Research Value。A 維持 Balanced Research Best，B 維持 Exploratory AP Best 與 Private Best，E5-F2 維持 Public Best。此次結果建立 Learned Quality 單獨使用的外部基準，未來 E5 融合參數選擇不得使用該 Kaggle 分數。 [Holdout](e1-transfer-holdout.md)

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

自主預算總額 6 次，成功提交本次候選後已使用 4 次，剩餘 2 次。依原分配仍有一個 E7 優先名額及一個 E7／E6 彈性名額。平台額度另計。
