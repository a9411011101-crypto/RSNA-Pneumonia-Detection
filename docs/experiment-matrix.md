# 實驗總表

E7-R1 為目前 Research Best（Holdout AP 0.204820）及 Private Best（0.13029），Public Best 仍為 E5-F2。額外 Kaggle 提交剩 4 次。 [正式外部驗收](../results/E7/round1/external-acceptance.md)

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
| [E6](../experiments/E6.md) | Planned | 依有效結果選元件併入整合及消融 | — | — | — | — |

External Evaluation 已執行，七筆新官方成績由截圖支持。Plan B 的 E1 Oracle 與 S3 已執行，E4-H 同圖分析已有 Colab 回執，原逐框檔未在本機重算。E7 Round 1 內外部驗收已完成至可取得的證據層級，後續學習式方法與整合維持待證據。 [外部比較矩陣](../results/external/external_evaluation_summary.csv) · [E7 Round 1](../results/E7/round1/README.md)

[ResNet18 分類實驗](../results/resnet18/README.md)的 Validation AUC 0.8852 與表中的 E0／E1 Kaggle 分數均為作者回報。E1 提交 CSV 雜湊已核對，與官方出分的連結仍待補證。詳細控制變因及後續假設見 [Research Roadmap v2](E3-E6-research-decision-review.md#research-roadmap-v2)。

每完成一組實驗，更新紀錄、設定、可公開的結果、本總表、開發日誌及 README。
