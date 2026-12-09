# RSNA-Pneumonia-Detection

正式繳交包含一份 Colab Notebook `RSNA_Final.ipynb` 和本 GitHub Repository 連結。GitHub 保存研究紀錄、設定、程式版本及可公開的結果。

## 研究進度

| 實驗 | 狀態 | 成果或後續工作 |
| --- | --- | --- |
| [E0](experiments/E0.md) | Completed | Historical E0。Kaggle Late Submission Private **0.11762**、Public **0.05952**。 |
| [E0 Rerun](experiments/E0.md#e0-rerun) | SSD 獨立驗證已核對 | YOLO mAP50 **0.348584**，mAP50–95 **0.138118** |
| [E1](experiments/E1.md) | 已完成（Run Manifest 47／47 項已核對） | YOLOv8n，30 epochs。mAP50 **0.378120**，mAP50–95 **0.155125** |
| [E2](experiments/E2.md) | 正式產物與跨 Run 回執已驗證，研究結案 | YOLOv8s，30 epochs。mAP50 **0.382356**，mAP50–95 **0.156553** |
| [E3](experiments/E3.md) | Phase 1／2 完成 | 兩模型均選回 confidence 0.10／NMS 0.70，保留集 Recall 達標 |
| [E4](experiments/E4.md) | 正式摘要已核對 | E4-H 主 AP 0.172011，高於 E4-R、低於 E1 |
| [S1 正式結果](results/S1/README.md#主要結果) | Completed | 錯誤與定位分析。902 個 FN 中，839 個存在低信心且 IoU ≥ 0.50 的封存候選，實際可救回數量仍待驗證。 [S1 分析報告](results/S1/README.md) |
| [S2 正式結果](results/S2/README.md#calibration) | Completed | 框體縮放驗證。在預設網格內，全局縮框未改善校準 AP，最終保留原框倍率 1.00。Holdout 確認原框與選定設定一致。 [S2 分析報告](results/S2/README.md) |
| [E5](experiments/E5.md) | Completed | [正式 Holdout](results/E5/README.md#e5-dcompleted正式內部-holdout) 中 F3 背景 FP 減少 9，AP 相對 E1 −0.000108，95% CI 跨零 |
| [E6](experiments/E6.md) | Planned，依證據選元件 | 有效策略整合＋Ablation Study，全局縮框暫不納入 |

[ResNet18 分類器](results/resnet18/README.md)的 Validation AUC **0.8852** 為歷史回報值。分類器來源及訓練、選模資料隔離仍為 **INCONCLUSIVE**。

- **主實驗** E0～E4 已完成。
- **補充研究** S1／S2 已完成，正式結果已歸檔。
- **最終改善** E5 內部驗證與外部對照已完成。Plan B 的 E1 Oracle／S3 與 E7 Round 1 已完成內部確認，凍結操作點的 Holdout AP 為 0.204820。E7-R1 為目前 Research Best（Holdout AP 0.204820）及 Private Best（0.13029），Public Best 仍為 E5-F2。額外 Kaggle 提交剩 4 次。 [正式外部驗收](results/E7/round1/external-acceptance.md) E6 維持 Planned。 [Round 1 結果](results/E7/round1/README.md) · [外部評估](results/external/README.md)
- **Checkpoint 2 課堂報告** 範圍維持 E0～E4。

研究問題、流程圖、後續假設及條件式延伸見 [Research Roadmap v2](docs/E3-E6-research-decision-review.md#research-roadmap-v2)。正式數據、圖表與來源見 [結果總覽](results/README.md)。

E1 Validation Replay v2 **PASS**，5,337 張三方預測同序精確一致。Official Metric Parity Audit 為 **INCONCLUSIVE**，兩套本機實作一致，官方服務的精確規則仍待確認。完整 Research Audit Gate 維持未結案。 [驗收證據](docs/leaderboard-audit.md#replay-v2-驗收紀錄) · [目前稽核狀態](docs/reproducibility.md#research-audit-gate)

Hidden Test 已完成既有產物盤點與 Validation 預測分布統計。實際 Test 成員、CSV 與出分關聯待私有原件查核。 [證據及唯讀流程](docs/leaderboard-audit.md#官方證據補強與-hidden-test-稽核)

## 組員報告入口

- [組員報告指南](docs/report-guide.md) 提供研究總覽、E0～E6 的方法與結果索引、圖表讀法及簡報架構。
- [報告持續更新規範](docs/reporting-workflow.md) 說明每組成果的資料來源、同步清單與公開檢查。
- [Kaggle Stage 2 外部驗證](docs/leaderboard-submission.md) 提供 E1 提交準備、CSV 驗證、Colab 與成績追蹤流程。

## 正式 Notebook 入口

[RSNA_Final.ipynb 規劃](docs/final-notebook.md)。所有實驗完成後才會在根目錄建立正式 Notebook，並在此提供 Colab 入口。

## 專案目錄

| 目錄 | 用途 |
| --- | --- |
| [src/](src/) | 共用程式 |
| [configs/](configs/) | E0～E6 設定草稿 |
| [experiments/](experiments/) | 個別實驗紀錄 |
| [results/](results/) | 已完成實驗的可公開指標與圖表 |
| [notebooks/archive/](notebooks/archive/) | 原始 Notebook 備份與匯入規範 |
| [docs/](docs/) | [實驗總表](docs/experiment-matrix.md)、[開發日誌](docs/development-log.md)、[資料流與重現流程](docs/reproducibility.md) |
| [tests/](tests/) | 測試程式 |

模型權重、原始影像及大型資料保存在 Google Drive。
