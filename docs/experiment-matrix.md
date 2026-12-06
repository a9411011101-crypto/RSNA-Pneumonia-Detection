# 實驗總表

| 實驗 | 狀態 | 比較基準或變因 | YOLO 驗證 | Kaggle Late Private | Kaggle Late Public | 執行 commit |
| --- | --- | --- | --- | --- | --- | --- |
| [E0](../experiments/E0.md) | Completed | Historical YOLO 基準 | mAP50 0.367336，mAP50–95 0.144456 | 0.11762 | 0.05952 | 待查證 |
| [E0 Rerun](../experiments/E0.md#e0-rerun) | Notebook 有完成證據，原件待匯出 | YOLOv8n／10 epochs，固定切分 | mAP50 0.348584，mAP50–95 0.138118 | — | — | 待查證 |
| [E1](../experiments/E1.md) | 已完成（Run Manifest 47／47 項已核對） | YOLOv8n，30 epochs，以 E0 SSD 為基準 | mAP50 0.378120，mAP50–95 0.155125 | — | — | [執行程式摘要](../results/E1/report-manifest.json) |
| [E2](../experiments/E2.md) | 正式產物與跨 Run 回執已驗證，研究結案 | YOLOv8s，30 epochs，以 E1 為基準 | mAP50 0.382356，mAP50–95 0.156553 | — | — | [來源與程式摘要](../results/E2/report-manifest.json) |
| [E3](../experiments/E3.md) | Phase 1／2 完成 | E1／E2 分別比較 Confidence 及 NMS | 選回 0.10／0.70，保留集 Recall 達標 | — | — | [公開 Manifest](../results/E3/phase2/manifest.json) |
| [E4](../experiments/E4.md) | 正式摘要已核對 | E4-R／E4-H | 主 AP 0.154403／0.172011 | — | — | [成果來源](../results/E4/report-manifest.json) |
| [E5](../experiments/E5.md) | Planned | ResNet18＋YOLOv8 分類融合 | — | — | — | — |
| [E6](../experiments/E6.md) | Planned | 有效策略整合＋Ablation Study | — | — | — | — |

[ResNet18 分類實驗](../results/resnet18/README.md)的 Validation AUC 為 0.8852。此 AUC 與 E0 Kaggle 分數均來自專案作者提供的摘要。

每完成一組實驗，更新紀錄、設定、可公開的結果、本總表、開發日誌及 README。
