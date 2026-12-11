# RSNA-Pneumonia-Detection

E7-R2 Soft-NMS 0.050 已在正式 Holdout 通過 Balanced Research Best 更新條件（AP 0.210057）。0.100 為一次性探索例外。 [正式驗收](results/E7/round2/soft-nms-dual-holdout.md)

兩份 Stage 2 CSV 已由研究者手動提交，截圖核對均為賽後完成。 [公開回執](results/E7/round2/soft_nms_external_receipt.json)

正式繳交包含一份 Colab Notebook `RSNA_Final.ipynb` 和本 GitHub Repository 連結。GitHub 保存研究紀錄、設定、程式版本及可公開的結果。

## 目前最佳成果（Current Best Results）

| 面向 | 目前最佳 | 相較 E1 |
| --- | --- | --- |
| Balanced Research Best · 共同 Holdout RSNA-style AP | **E7-R2 Soft-NMS 0.050 · 0.210057** | +0.018076（**+9.42%**） |
| Score-oriented Exploratory AP Best · 共同 Holdout | **Soft-NMS B · 0.225822** | +0.033841（+17.63%），歷史 No-Go |
| Kaggle Private Best | **E6 TFM-01 D3 · 0.14161** | +0.01864（**+15.16%**） |
| Kaggle Public Best | **E5-F2 · 0.09126** | E5-F2 +14.99%；E7-R1 **0.07936**，與 E1 持平 |

Plan B 已用 **8／8** 次，剩餘 0 次。最後兩次 T1／D3 已完成賽後探索性外部評估。E6 新模型開發、策略探索及外部提交已結束。 [最終模型與結案](results/E6/final-model-closure.md) · [提交台帳](docs/leaderboard-submission.md#提交治理與台帳)

最終繳交方案為 E1 YOLOv8n + TTA T2 + TFM-01 D3。D3 賽後 Private **0.14161**、Public **0.07465**，維持 Research Value。 [最終 Freeze](results/E6/final-model-freeze.json)

![共同 Holdout 與 Stage 2 完整比較](results/external/current_performance.svg)

## 研究路線與實驗里程碑

E7 路線 B 的唯一 Freeze **0.05** 完成 Holdout 及賽後外部驗證。Holdout AP 0.212865，較 A +0.002808，配對 95% CI 跨零。Kaggle Private 0.13177，Public 為 0.05555。維持 **Research Value**，Balanced Research Best 仍為 A。 [外部驗證](results/E7/round2/e1-transfer-external.md) · [Calibration](results/E7/round2/e1-transfer-results.md) · [Holdout](results/E7/round2/e1-transfer-holdout.md)

路線 B 的 Train-only v1.2 Pilot 通過既定閘門。全特徵候選 AP 0.336542，較 confidence-only +0.055136，背景 FP 從 41 增至 55。 [正式驗收](results/E7/round2/quality-pilot-results.md)

E7 與 E5 的 Calibration 互補性診斷已完成。E5 對 0.05 新增命中與新增背景 FP 的描述性 AUC 為 0.497。建議停止本輪追加融合，保留 Oracle 證據供 E6 審查。 [診斷與待審方案](results/E7/round2/e1-transfer-complement.md)

從 E1 基準、錯誤分析到 Soft-NMS 雙候選驗證。A 通過完整 Go；B 的 Private 新高伴隨 Small Recall 較 R1 下降 3.04 pp。 [六階段流程圖](docs/research-milestones.md) · [Soft-NMS 取捨圖](results/external/soft_nms_tradeoff.svg) · [Private 改善節點](results/external/private_progression.svg)

## 研究進度

| 實驗 | 狀態 | 正式結果或下一步 |
| --- | --- | --- |
| [E0 Historical／Rerun](experiments/E0.md) | Completed | 基準與 SSD 重現分開保存。E0 Rerun 原生 mAP50 0.348584、mAP50–95 0.138118。 |
| [E1](experiments/E1.md) | Completed | YOLOv8n、30 epochs。原生 mAP50 0.378120、mAP50–95 0.155125，E1 Replay v2 PASS。 |
| [E2](experiments/E2.md) | Completed | YOLOv8s、30 epochs。原生 mAP50 0.382356、mAP50–95 0.156553，內部 RSNA-style AP 與 Private 均低於 E1。 |
| [E3](experiments/E3.md) | Completed | Confidence／NMS 凍結對照選回 E1 的 0.10／0.70 操作點。 |
| [E4](experiments/E4.md) | Completed | E4-H Full Validation AP 0.172011，高於 E4-R；固定門檻下較少 FP、較多 FN。 |
| [E5](experiments/E5.md) | Completed | 影像級分類融合。F3 Holdout AP 相對 E1 −0.000108，95% CI 跨零。 |
| [E6](experiments/E6.md) | Phase 1 與 ROI Pilot 已執行，E6 未結案 | ROI 為 Research Value。全域 Candidate AP −0.151177，代理固定操作點 AP +0.014164。保留既有最佳定位。 [篩選證據](results/E6/README.md) · [正式驗收與圖表](results/E6/roi-pilot-results.md) · [預登記](results/E6/roi-pilot-runbook.md) |
| [S1](results/S1/README.md) | Completed | 902 個 FN 中，839 個有低信心且 IoU ≥0.50 的封存候選；實際可救回量須另外驗證。 |
| [S2](results/S2/README.md) | Completed | 五倍率 Calibration 選回原框 1.00。 |
| [S3](results/S3/README.md) | Completed | E1 候選品質與 Oracle 已完成；另取得 E1／E4-H 同圖互補性回執。 |
| [External Evaluation](results/external/README.md) | Completed（執行與截圖驗收） | 跨模型正式 CSV 與 Kaggle 分數已歸檔。官方上傳位元、Submission ID 仍待補證。 |
| [E7 Plan B Round 1](results/E7/round1/external-acceptance.md) | Completed | E1 重疊抑制 IoU 0.660，完成凍結 Holdout、Bootstrap 與外部分數驗收。 |
| [E7 Plan B Round 2](results/E7/round2/soft-nms-closure.md) | 已結案 | 原融合 No-Go 保留。A 通過 Balanced，B 經一次性探索驗證創 Private 新高。 |
| [E7 Plan B Round 3](docs/E3-E6-research-decision-review.md#plan-b-執行更新) | Conditional | 僅在候選品質或小病灶的證據支持，且成本符合 Plan B 時審查。 |

**Checkpoint 2 正式版本**以 E0～E4 為課堂報告範圍。本頁呈現 `experiment/e5-fusion` 的最新研究進度，包含 E5、S1～S3 與 E7，與 [Checkpoint 2 凍結版本](https://github.com/a9411011101-crypto/RSNA-Pneumonia-Detection/tree/v0.2.0-checkpoint2) 分開保存。

## 內外部實驗比較

| 方法 | YOLO 原生 mAP50／mAP50–95 | Full Validation RSNA-style AP | 共同 Holdout RSNA-style AP | Kaggle Public | Kaggle Private |
| --- | ---: | ---: | ---: | ---: | ---: |
| E0 Historical † | 0.367336／0.144456 | — | — | 0.05952 | 0.11762 |
| E0-Rerun | 0.348584／0.138118 | — | — | 0.03645 | 0.10323 |
| E1 † | 0.378120／0.155125 | 0.184400 | 0.191981 | 0.07936 | 0.12297 |
| E2 | 0.382356／0.156553 | 0.183365 | 0.186114 | 0.08293 | 0.11872 |
| E4-R | — | 0.154403 | 0.162517 | 0.05416 | 0.12520 |
| E4-H | — | 0.172011 | 0.182594 | 0.06265 | 0.12882 |
| E5-F1 | — | — | 0.191323 | 0.07936 | 0.12259 |
| E5-F2 | — | — | 0.184177 | **0.09126** | 0.12293 |
| E5-F3 | — | — | 0.191873 | 0.07936 | 0.12320 |
| E7-R1 | — | — | 0.204820 | 0.07936 | 0.13029 |
| Soft-NMS A | — | — | **0.210057** | 0.07936 | 0.12976 |
| Soft-NMS B（探索例外） | — | — | 0.225822 | 0.05555 | 0.13407 |
| Learned Quality 0.05 | — | — | 0.212865 | 0.05555 | 0.13177 |
| E6 P1 | — | — | 0.223488 | 0.05555 | 0.13961 |
| E6 TTA T2 | — | — | 0.196126 | 0.06423 | 0.14064 |
| E6 T1 | — | — | 0.204214 | 0.07936 | 0.13425 |
| E6 TFM-01 D3 | — | — | — | 0.07465 | **0.14161** |

† Kaggle 歷史回報；其餘分數有官方截圖。E3 Selected、S2 Selected、E5-D0／D1 已驗證與 E1 提交相同，合併列示。— 表示此處沒有可比值或未列原生指標。Full Validation、共同 Holdout 與 Kaggle 來自不同樣本或計分口徑，分欄判讀。 [跨模型來源及別名](results/external/README.md) · [內部評分可靠性分析](docs/internal-evaluation-reliability.md)

### E7-R1 與外部驗證

E7-R1 沿用 E1 權重，追加 IoU 0.660 重疊抑制。固定 Holdout **ΔAP +0.012839**，20,000 次配對重抽樣 95% CI **[+0.009023, +0.016959]**。背景 FP 466→426、重複 FP 201→121，整體 Recall 53.88%→53.24%，Small Recall 24.66%→23.99%。Kaggle Private 從 E1 歷史回報 0.12297 升至 0.13029，Public 持平。 [凍結內部報告](results/E7/round1/README.md) · [CSV 與 Kaggle 驗收](results/E7/round1/external-acceptance.md)

### E1／E4-H 互補性

固定 Calibration 同圖配對有 **89 個 E4-H 獨有命中**，其中 **33 個為 Small**，同時 E4-H 背景 FP 為 869（E1 為 460）。這提供測試融合的理由，融合效能仍待凍結評估。 [互補性回執與限制](results/E7/round1/external-acceptance.md) · [待審方法](results/E7/round1/round2-plan.md)

### ResNet18 分類結果與研究界線

歷史 ResNet18 AUC **0.8852** 的來源及切分隔離仍為 INCONCLUSIVE。正式 E5-B 的 Train-only Development ROC-AUC 為 **0.883089**，分類器來源與資料隔離已核對；兩組有不同資料與選模規則。 [歷史紀錄](results/resnet18/README.md) · [E5-B 正式驗收](results/E5/README.md)

E1 Replay v2 在 5,337 張 Validation 影像上精確重現。**Official Metric Parity 仍為 INCONCLUSIVE**，完整 Research Audit Gate 仍未結案。Hidden Test 已用於研究方向選擇，官方分數的上傳位元與 Submission ID 仍待獨立證據。 [Replay](docs/leaderboard-audit.md#replay-v2-驗收紀錄) · [稽核狀態](docs/reproducibility.md#research-audit-gate) · [研究路線](docs/E3-E6-research-decision-review.md#research-roadmap-v2) · [結果總覽](results/README.md)

## 組員報告入口

- [組員報告指南](docs/report-guide.md) 提供研究總覽、E0～E7 與補充研究的結果索引、圖表讀法及簡報架構。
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

E6 已完成背景與定位 CPU 診斷，後續規則待審。 [Research Insights 與 Discussion](docs/research-insights.md)

E6 固定 E5-B 選擇性背景抑制 Calibration 未達 AP 門檻，不啟動 Holdout。 [正式結果](results/E6/e5-background-gate-calibration.md)
