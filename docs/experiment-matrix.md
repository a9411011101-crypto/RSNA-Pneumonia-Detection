# 實驗總表

最終繳交方案為 E1 YOLOv8n + TTA T2 + TFM-01 D3，Private **0.14161**。D3 維持 Research Value。E6 模型開發結束，FE-SMALL-30 取消。 [最終模型與外部評估](../results/E6/final-model-closure.md)

E7-R2 Soft-NMS 正式 Holdout 已驗收，A 0.210057 為 Balanced Research Best，B 0.225822 為探索結果。 [正式驗收](../results/E7/round2/soft-nms-dual-holdout.md)

0.050／0.100 兩份 Stage 2 CSV 已驗收，研究者手動提交後均顯示賽後完成。 [外部回執](../results/E7/round2/soft_nms_external_receipt.json)

歷史實驗狀態沿用各自原協議。E7 四級制度及條件式門檻已於 2026-12-09 經核准生效。 [歷史決策及各協議前緣](../results/E7/decision-review.md)

Private Best 為 Soft-NMS B（0.13407），Public Best 為 E5-F2（0.09126）。Learned Quality 的 Private 0.13177 為第二高，Public 為 0.05555，維持 Research Value。自主提交預算 6 次已用 4 次，剩 2 次。E5 互補性診斷完成，建議停止追加融合。 [互補性診斷](../results/E7/round2/e1-transfer-complement.md) · [Learned Quality 外部驗證](../results/E7/round2/e1-transfer-external.md) · [Soft-NMS 結案](../results/E7/round2/soft-nms-closure.md)

| 實驗 | 狀態 | 比較基準或變因 | 內部驗證指標（依列標示） | Kaggle Late Private | Kaggle Late Public | 來源或執行版本 |
| --- | --- | --- | --- | --- | --- | --- |
| [E0](../experiments/E0.md) | Completed | Historical YOLO 基準 | mAP50 0.367336，mAP50–95 0.144456 | 0.11762 | 0.05952 | 待查證 |
| [E0 Rerun](../experiments/E0.md#e0-rerun) | SSD 獨立驗證已核對 | YOLOv8n／10 epochs，固定切分 | mAP50 0.348584，mAP50–95 0.138118 | — | — | [SSD 來源](../results/E0/README.md#e0-rerun-ssd) |
| [E1](../experiments/E1.md) | 已完成，Replay PASS | YOLOv8n，30 epochs，以 E0 SSD 為基準 | mAP50 0.378120，mAP50–95 0.155125 | 0.12297（回報） | 0.07936（回報） | [執行程式摘要](../results/E1/report-manifest.json) · [Leaderboard Audit](leaderboard-audit.md) |
| [E2](../experiments/E2.md) | 正式產物與跨 Run 回執已驗證，研究結案 | YOLOv8s，30 epochs，以 E1 為基準 | mAP50 0.382356，mAP50–95 0.156553 | — | — | [來源與程式摘要](../results/E2/report-manifest.json) |
| [E3](../experiments/E3.md) | Phase 1／2 完成 | E1／E2 分別比較 Confidence 及 NMS | 選回 0.10／0.70，保留集 Recall 達標 | — | — | [公開 Manifest](../results/E3/phase2/manifest.json) |
| [E4](../experiments/E4.md) | 正式摘要已核對 | E4-R／E4-H | 主 AP 0.154403／0.172011 | — | — | [成果來源](../results/E4/report-manifest.json) |
| [S1](../results/S1/README.md) | 完成，探索性診斷 | 固定 E1 候選、GT 與配對 | 902 FN 中 839 個有合格的低信心候選，僅為診斷 | — | — | [Manifest](../results/S1/manifest.json) |
| [S2](../results/S2/README.md) | 完成，固定網格 | E3 Calibration 五倍率，凍結後 Holdout | RSNA-style AP 選回 1.00，Calibration 0.176668 | — | — | [Manifest](../results/S2/manifest.json) |
| [E5](../experiments/E5.md) | Completed | 分類融合對照原 E1 與 detector-only 門檻 | Holdout RSNA-style AP：F3 0.191873，D0／D1 0.191981；95% CI 跨零 | — | — | [E5-B 驗收](../results/E5/README.md) |
| [E6](../experiments/E6.md) | Phase 1、ROI Pilot 已執行，E6 未結案 | 四方向篩選、Train-only 局部影像品質訊號 | Soft-NMS A 維持平衡定位，Pilot A 為十項特徵 LR | — | — | [Calibration 證據](../results/E6/README.md) · [ROI 正式結果](../results/E6/roi-pilot-results.md)，Research Value，未進入 E1 Transfer |
| [S3](../results/S3/README.md) | Completed | E1 候選品質與 Oracle，E1／E4-H Calibration 互補 | E4-H 獨有 89 個命中，33 Small | — | — | [互補性回執](../results/E7/round1/external-acceptance.md) |
| [External Evaluation](../results/external/README.md) | Completed（截圖證據） | 跨模型 Stage 2 後期提交 | [同切分比較與限制](internal-evaluation-reliability.md) | 見結果索引 | 見結果索引 | [首批矩陣](../results/external/external_evaluation_summary.csv) |
| [E7-R1](../results/E7/round1/external-acceptance.md) | Completed | 固定 E1 候選，追加 IoU 0.660 抑制 | 共同 Holdout AP 0.204820 | 0.13029 | 0.07936 | [正式凍結結果](../results/E7/round1/confirmation.json) |
| [E7-R2](../results/E7/round2/README.md) | Calibration Completed（No-Go） | E4-H 抑制與雙模型融合 | 17 組均不符合既定條件 | — | — | 空 Freeze；無正式 Holdout |
| [E7-R2 Soft-NMS](../results/E7/round2/soft-nms-closure.md) | 已結案 | A Balanced／B 探索例外 | AP 0.210057／0.225822 | 0.12976／0.13407 | 0.07936／0.05555 | 雙候選截圖驗收 |
| [E7 路線 B](../results/E7/round2/quality-pilot-results.md) | Train-only Pilot 完成，Go | 代理 detector 與兩臂 Logistic Regression | Candidate AP 0.336542，vs confidence-only +0.055136 | — | — | [E1 Transfer Holdout 已完成](../results/E7/round2/e1-transfer-holdout.md)，AP 0.212865，Research Value |
| [E7-R3](E3-E6-research-decision-review.md#plan-b-執行更新) | Conditional | 依瓶頸證據與成本審查 | — | — | — | 未啟動 |

External Evaluation 已執行，七筆新官方成績由截圖支持。Plan B 的 E1 Oracle 與 S3 已執行，E4-H 同圖分析已有 Colab 回執，原逐框檔未在本機重算。E7 Round 1 內外部驗收已完成至可取得的證據層級，後續學習式方法與整合維持待證據。 [外部比較矩陣](../results/external/external_evaluation_summary.csv) · [E7 Round 1](../results/E7/round1/README.md)

[歷史 ResNet18](../results/resnet18/README.md) Validation AUC 0.8852 為回報值，來源及隔離待核。正式 [E5-B](../results/E5/README.md) Train-only Development ROC-AUC 0.883089，來源及隔離已驗收。表中的 E0 Historical／E1 Kaggle 分數仍為作者回報。 [Research Roadmap v2](E3-E6-research-decision-review.md#research-roadmap-v2)

每完成一組實驗，更新紀錄、設定、可公開的結果、本總表、開發日誌及 README。

E6 背景與定位 CPU 歸因已完成，最終整合未結案。 [診斷結果](../results/E6/background-ap-diagnostic.md)
