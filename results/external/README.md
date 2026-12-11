# Comprehensive Kaggle external evaluation

Private Best 為 E6 TFM-01 D3 **0.14161**，Public Best 為 E5-F2 **0.09126**。自主提交 8／8 已使用完畢。 [權威全表](current_scores.csv) · [最終結案](../E6/final-model-closure.md)

![Stage 2 歷史 Public／Private 與 D3 分差](stage2-historical-comparison.svg)

共 17 列獨立配置或歷史基準。E0 Historical、E1 為研究者回報，其餘有賽後截圖佐證。E3、S2、E5-D0／D1 的等價輸出併入 E1。舊全方法圖、Private 階梯圖及最後三案圖保留為歷史快照。 [圖表治理](../../docs/visualization-index.md#phase-4數據圖與研究問題)

**正式執行已完成，證據驗收有界線。** 七張 Kaggle 截圖確認分數、檔名與 Complete (after deadline)。本機核對八份提交 CSV，並確認四個 E1 alias。官方 Submission ID、絕對時間及官方保存檔案的逐位元身分仍待補證。E0 Historical 與 E1 仍是研究者回報。 [正式比較表](external_evaluation_summary.csv) · [驗收與研究發現](external_evaluation_findings.md) · [來源雜湊](external_evaluation_manifest.json) · [圖表回執](report-manifest.json)

| 正式實驗 | 提交／重用方式 |
| --- | --- |
| E0 Historical | 沿用 Public 0.05952／Private 0.11762 歷史回報。原始 CSV 與權重尚未建立可驗證配對。 |
| E0-Rerun | 原 SSD 正式權重用於本次提交，沿用本次驗收的 CSV 與 Kaggle 截圖。原 SSD ZIP 內另有舊 CSV，尚未建立歷史提交鏈。 |
| E1 | 沿用 Public 0.07936／Private 0.12297 回報。新低信心封存只用來重建 CSV、確認等價及支援 E5。舊 CSV SHA-256 為 `3219ed74abf611d05dc69267ce5d18dfef58c2982920b9675ad066bea7173e57`。 |
| E2、E4-R、E4-H | 各自以正式權重產生獨立候選 CSV。 |
| E3 Selected、S2 Selected、E5-D0、E5-D1 | 各自重建 PredictionString，核對與本次 E1 的整檔 SHA-256 才列 alias。只有本次 E1 SHA-256 也等於舊 CSV，才可把歷史回報連至這批 alias。若不同，保留兩次版本的區別。 |
| E5-F1、E5-F2、E5-F3 | 從 E1 後 NMS 封存與同一份 E5-B Test sigmoid 分數離線生成，依 E5-C Freeze 驗證精確規格。 |

S1 是錯誤分析，無獨立預測。E3 Selected 採 E1 已選操作點；E2 使用自己的正式權重，另列獨立候選。完整執行共五次 YOLO 推論與一次 ResNet18 推論。最多產生八個獨立 CSV；E1 歷史紀錄已存在，其餘最多七個候選供研究者依帳號配額親自上傳。

## 可比性與證據

正式比較表的 Internal Validation、Calibration 和 Common Holdout 均採既有 RSNA-style AP，空欄代表無可引用的同口徑數值。E1／E5 共同 Holdout 採 E5-D 正式結果。E2 的 0.18611361162284373 來自既有封存補算。E4 兩臂的共同 Holdout 來自 Colab Cell 6 且切分雜湊與本機一致。兩臂原始 Validation 預測留在私有儲存，本機未重算。E0-Rerun 的共同 Holdout 與 Full Validation RSNA-style AP 缺可核對的逐框候選，原生 YOLO mAP 另見正式報告。 [E0 正式結果](../E0/README.md) · [E4 全 Validation](../E4/comparison.csv) · [E5 正式 Holdout](../E5/holdout/holdout_summary.csv)

在同一範圍比較 E0-Rerun/E1、E1/E2、E4-R/E4-H、E1/E4-H、E1/E5 各融合。將官方結果與 CSV SHA-256、日期、Submission ID 及登入頁的官方證據綁定，再比較排序、方向及 Public／Private 差異。模板保留 researcher-reported 與 independently verified score evidence 欄位。以樣本和原生座標定義一致的預測分布作輔助，Hidden Test 無 GT，因此不推算真實 FP、Recall 或 AP。內外資料分數差異不作為評分器錯誤證據，Official Metric Parity 仍為 INCONCLUSIVE。

本機驗證的 E1 歷史 CSV 共 1,835 框、2,225 張空預測。相同操作點與序列化下，Validation／Hidden Test 的有框比例為 25.78%／25.83%，平均框數為 0.5848／0.6117。這些是無標籤描述，不能用來判斷病灶盛行率或泛化因果。 [E1 彙總與來源雜湊](e1_distribution.json)

本批結果已參與後續研究方向選擇。Oracle、S3、E7 與 E6 尚待授權。這批分數不參與 Confidence、NMS 或融合參數回搜。 [改善計畫](../../docs/E3-E6-research-decision-review.md#外部評估後的改善執行計畫)

### 圖表

- [Public／Private 與相對 E1 的絕對差異](leaderboard_comparison.png)
- [共同 Holdout 與 Private 對照、融合 Precision／Recall](internal_external_comparison.png)
- [Validation／Hidden Test 預測分布，含 E4 兩臂](prediction_distribution_comparison.png)

重繪使用 `python results/external/plot_external.py`，讀取 [正式比較表](external_evaluation_summary.csv) 與 [預測分布彙總](prediction_distributions.json)。原始提交、逐圖封存及截圖留在私有儲存。

- E6 TTA 賽後外部驗收完成，Private Best 0.14064，保留 Research Value。TTA 探索結束，背景 FP 方案待審。 [驗收與圖表](../E6/tta-external-closure.md)
