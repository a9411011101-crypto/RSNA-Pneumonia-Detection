# E7-R1 正式外部驗收

Run `e7-round1-e1-refinement-v1`。原 [凍結 Holdout](confirmation.json) 保留。新證據的雜湊及彙總見 [驗收回執](external-acceptance.json)。

| 檢查 | 判定 | 證據 |
| --- | --- | --- |
| 內外 ZIP、成員及回執 | PASS | 5／7 個唯一成員，CRC 通過。共用回執逐位元一致，SHA-256 及大小核對。 |
| 提交 CSV | PASS | 3,000 個唯一 ID 與官方 Sample 順序相同。按 DICOM 原尺寸核對格式、數值、邊界與排序。1,593 框、2,225 空列，少 242 框。保留框是歷史 E1 每張 PredictionString 的有序子序列。 |
| E1 重建及凍結策略 | PASS（回執） | 本機歷史 E1 CSV 雜湊與匯出回執一致。Freeze 為 0.660、無 rescue；E1 權重、封存及 Sample 雜湊一致。 |
| 原浮點候選獨立重建 | INCONCLUSIVE | 本機缺 Hidden Test 原候選批次。整數 CSV 不能重建原浮點 IoU。 |
| Calibration／Holdout 隔離 | PASS | 驗證固定切分 2,668／2,669 互斥，驗收原 Freeze 與 Holdout／Bootstrap，未重算。 |
| E4-H 互補性 | PASS（Colab 回執） | 來源及切分 SHA-256 與既有證據相符，核對分層計數。逐框資料未匯出至本機。3.46 秒為研究者回報。 |
| Kaggle 分數／狀態 | PASS（截圖） | 相同檔名、Complete (after deadline)、Public 0.07936、Private 0.13029。 |
| Kaggle 上傳位元／ID／絕對日期 | INCONCLUSIVE | 尚缺官方原上傳檔與可核對的識別證據。 |
| 公開資料隔離 | PASS | 公開檔僅含彙總與雜湊，逐圖資料、原始 CSV 及截圖維持私有。 |

| GT 尺寸 | 共同命中 | E1 獨有 | E4-H 獨有 | 共同漏檢 |
| --- | ---: | ---: | ---: | ---: |
| Small | 68 | 5 | 33 | 231 |
| Medium | 158 | 4 | 32 | 110 |
| Large | 254 | 0 | 24 | 38 |

Calibration 同圖診斷在原 NMS 0.70 封存上使用嚴格 confidence >0.10、IoU ≥0.50、依信心排序的一對一配對。E4-H 獨有 89 個 GT（Small 33 個），背景 FP 869 對 E1 的 460。融合後的 Recall 及 Holdout 表現仍待評估。

**Research Best 與 Private Best 均為 E7-R1。** Holdout AP 0.204820，ΔAP +0.012839（95% CI [+0.009023, +0.016959]）。Private 較 E1 歷史回報 +0.00732（+5.95%），較 E4-H +0.00147（+1.14%）。Public 最高仍為 E5-F2（0.09126）。額外提交已用 1 次，剩 4 次。Official Metric Parity 維持 INCONCLUSIVE，Hidden Test 已參與選擇研究方向。 [Round 2 待審計畫](round2-plan.md)
