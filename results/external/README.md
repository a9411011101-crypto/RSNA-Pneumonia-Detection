# Comprehensive Kaggle external evaluation

**準備階段。** E0 Historical、E1 的 Kaggle 分數沿用研究者回報。E1 原 CSV 已在本機通過 SHA-256、3,000 個 ID、原始尺寸與格式驗證。官方出分與 Submission ID 的獨立證據仍待登入後取得。未產出其他正式 Hidden Test 分數。 [外部評分追蹤模板](score_template.csv) · [Colab 與資料來源](../../docs/leaderboard-submission.md#多模型外部評估)

| 正式實驗 | 提交／重用方式 |
| --- | --- |
| E0 Historical | 沿用 Public 0.05952／Private 0.11762 歷史回報。原始 CSV 與權重尚未建立可驗證配對。 |
| E0-Rerun | 原 SSD ZIP 已核對正式輸出與 best.pt；原 ZIP 內另有 CSV，外部操作點、來源及提交回執尚未綁定。用同一權重產生本矩陣的新候選。 |
| E1 | 沿用 Public 0.07936／Private 0.12297 回報。新低信心封存只用來重建 CSV、確認等價及支援 E5。舊 CSV SHA-256 為 `3219ed74abf611d05dc69267ce5d18dfef58c2982920b9675ad066bea7173e57`。 |
| E2、E4-R、E4-H | 各自以正式權重產生獨立候選 CSV。 |
| E3 Selected、S2 Selected、E5-D0、E5-D1 | 各自重建 PredictionString，核對與本次 E1 的整檔 SHA-256 才列 alias。只有本次 E1 SHA-256 也等於舊 CSV，才可把歷史回報連至這批 alias。若不同，保留兩次版本的區別。 |
| E5-F1、E5-F2、E5-F3 | 從 E1 後 NMS 封存與同一份 E5-B Test sigmoid 分數離線生成，依 E5-C Freeze 驗證精確規格。 |

S1 是錯誤分析，無獨立預測。E3 Selected 採 E1 已選操作點；E2 使用自己的正式權重，另列獨立候選。完整執行共五次 YOLO 推論與一次 ResNet18 推論。最多產生八個獨立 CSV；E1 歷史紀錄已存在，其餘最多七個候選供研究者依帳號配額親自上傳。

## 可比性與證據

模板中 Internal Validation 和 Common Holdout 採原有 RSNA-style AP，並標明分割。E1 的共同 Holdout 來自 S2，E5 來自 E5-D。E2 另以本機正式 E1/E2 Evaluation ZIP 逐項核對 ID、GT 與分組，套用已有 E3 Holdout，得到 **0.18611361162284373**，2,669 張、853 張有效評分、提交 1,476 框，confidence >0.10。E0-Rerun 沒有可核對的逐框 Validation 候選，E4 兩臂完整原始 Validation 預測未在本機找到，因此共同 Holdout 保留空白。全 Validation 的 E1/E2/E4 比較仍可閱讀。 [S2 共同 Holdout](../S2/summary.json) · [E4 全 Validation](../E4/comparison.csv) · [E5 正式 Holdout](../E5/holdout/holdout_summary.csv)

在同一範圍比較 E0-Rerun/E1、E1/E2、E4-R/E4-H、E1/E4-H、E1/E5 各融合。將官方結果與 CSV SHA-256、日期、Submission ID 及登入頁的官方證據綁定，再比較排序、方向及 Public／Private 差異。模板保留 researcher-reported 與 independently verified score evidence 欄位。以樣本和原生座標定義一致的預測分布作輔助，Hidden Test 無 GT，因此不推算真實 FP、Recall 或 AP。內外資料分數差異不作為評分器錯誤證據，Official Metric Parity 仍為 INCONCLUSIVE。

本機驗證的 E1 歷史 CSV 共 1,835 框、2,225 張空預測。相同操作點與序列化下，Validation／Hidden Test 的有框比例為 25.78%／25.83%，平均框數為 0.5848／0.6117。這些是無標籤描述，不能用來判斷病灶盛行率或泛化因果。 [E1 彙總與來源雜湊](e1_distribution.json)

若外部結果影響模型取捨，將在研究日誌記錄 Hidden Test 已參與決策。Oracle Analysis、S3、E7 應各自另行審查，保留既有隔離與 Go／No-Go 條件。這批分數不參與 Confidence、NMS 或融合參數回搜。
