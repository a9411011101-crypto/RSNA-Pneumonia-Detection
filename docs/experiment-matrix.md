# 實驗總表

最終繳交方案為 E1 YOLOv8n + TTA T2 + TFM-01 D3，Private **0.14161**。D3 維持 Research Value。E6 模型開發結束，FE-SMALL-30 取消。 [最終模型與外部評估](../results/E6/final-model-closure.md)

E7-R2 Soft-NMS 正式 Holdout 已驗收，A 0.210057 為 Balanced Research Best，B 0.225822 為探索結果。 [正式驗收](../results/E7/round2/soft-nms-dual-holdout.md)

0.050／0.100 兩份 Stage 2 CSV 已驗收，研究者手動提交後均顯示賽後完成。 [外部回執](../results/E7/round2/soft_nms_external_receipt.json)

歷史實驗狀態沿用各自原協議。E7 四級制度及條件式門檻已於 2026-12-09 經核准生效。 [歷史決策及各協議前緣](../results/E7/decision-review.md)

**現況**：提交預算 8／8，模型開發與外部評估已結案。正式 Colab 重訓及 Intake 已完成，紙本定稿與教師端驗收待人工確認。 [最終交付](final-delivery-phase9.md)E7 當時的排名及 4／6 用量見其歷史回執。 [現行數據入口](../results/README.md#權威數據與證據入口) · [歷史 E7 外部驗證](../results/E7/round2/e1-transfer-external.md)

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
| [E6](../experiments/E6.md) | 研究與外部驗證已結案 | 選擇性候選救援、品質學習、雙視角及定位修正 | 見下方各案原判定與資料角色 | 見台帳 | 見台帳 | [E6 子實驗與結案](#e6-子實驗與結案) |
| [S3](../results/S3/README.md) | Completed | E1 候選品質與 Oracle，E1／E4-H Calibration 互補 | E4-H 獨有 89 個命中，33 Small | — | — | [互補性回執](../results/E7/round1/external-acceptance.md) |
| [External Evaluation](../results/external/README.md) | Completed（截圖證據） | 跨模型 Stage 2 後期提交 | [同切分比較與限制](internal-evaluation-reliability.md) | 見結果索引 | 見結果索引 | [首批矩陣](../results/external/external_evaluation_summary.csv) |
| [E7-R1](../results/E7/round1/external-acceptance.md) | Completed | 固定 E1 候選，追加 IoU 0.660 抑制 | 共同 Holdout AP 0.204820 | 0.13029 | 0.07936 | [正式凍結結果](../results/E7/round1/confirmation.json) |
| [E7-R2](../results/E7/round2/README.md) | Calibration Completed（No-Go） | E4-H 抑制與雙模型融合 | 17 組均不符合既定條件 | — | — | 空 Freeze；無正式 Holdout |
| [E7-R2 Soft-NMS](../results/E7/round2/soft-nms-closure.md) | 已結案 | A Balanced／B 探索例外 | AP 0.210057／0.225822 | 0.12976／0.13407 | 0.07936／0.05555 | 雙候選截圖驗收 |
| [E7 路線 B](../results/E7/round2/quality-pilot-results.md) | Train-only Pilot 完成，Go | 代理 detector 與兩臂 Logistic Regression | Candidate AP 0.336542，vs confidence-only +0.055136 | — | — | [E1 Transfer Holdout 已完成](../results/E7/round2/e1-transfer-holdout.md)，AP 0.212865，Research Value |
| [E7-R3](E3-E6-research-decision-review.md#plan-b-執行更新) | 歷史 Conditional | 依瓶頸證據與成本審查 | — | — | — | 未啟動；模型開發已結案 |

首批 External Evaluation 七筆新成績為歷史截圖快照。E4-H 同圖分析有 Colab 回執，原逐框檔未在本機重算。 [首批外部矩陣](../results/external/external_evaluation_summary.csv) · [現行分數](../results/external/current_scores.csv)

[歷史 ResNet18](../results/resnet18/README.md) Validation AUC 0.8852 為回報值，來源及隔離待核。正式 [E5-B](../results/E5/README.md) Train-only Development ROC-AUC 0.883089，來源及隔離已驗收。表中的 E0 Historical／E1 Kaggle 分數仍為作者回報。 [Research Roadmap v2](E3-E6-research-decision-review.md#research-roadmap-v2)

每完成一組實驗，更新紀錄、設定、可公開的結果、本總表、開發日誌及 README。

## E6 子實驗與結案

| 實驗與證據 | 問題與資料角色 | 結果及後續決策 |
| --- | --- | --- |
| [E7-R2 封存與 Soft-NMS 修正](../results/E7/round2/soft-nms-final.md) · [NMS 封存](../results/E7/round2/nms-archive.md) | 固定 Calibration 對照召回與抑制 | A 達完整門檻，B 原 No-Go。Holdout 與外部例外見上表。 |
| [E7 Transfer 互補性](../results/E7/round2/e1-transfer-complement-acceptance.md) | 固定 Calibration，檢查 LQ 與 E5 是否互補 | 17 章驗收有局部證據，缺穩健 E5 選擇訊號，停止追加融合。 |
| [E6 初篩](../results/E6/README.md) · [既有候選互補](../results/E6/existing-rescue-complement.md) | Calibration 檢查 B、E2、E4-H 與 TTA 的候選覆蓋 | 有獨有候選，部署訊號不足。停止直接補框。 |
| [P1](../results/E6/p1-calibration.md) · [Holdout](../results/E6/p1-external-holdout.md) · [P2](../results/E6/p2-calibration.md) | 以等介入量對照檢查定點救援 | P1 Research Value，另作賽後外部探索。P2 零介入、No-Go。 |
| [ROI](../results/E6/roi-pilot-results.md) · [補件診斷](../results/E6/roi-supplement.md) · [Multi-IoU](../results/E6/multi-iou-results.md) · [LPQ-01](../results/E6/lpq01-results.md) | Train-only 代理 Fit／Dev，測局部像素及多門檻品質 | 局部線索有研究價值，原閘門不足以支持正式 Transfer。 |
| [代理 TTA](../results/E6/tta-v11-results.md) · [局部稽核](../results/E6/tta-local-audit.md) · [正式 TTA](../results/E6/tta-external-results.md) | 代理 Dev 與正式 E1 分開，以 T1 位移對照 T2 一致性 | 內部 AP 與召回取捨。T2 保留 Research Value；T1、T2 各有固定賽後提交。 |
| [背景 AP 診斷](../results/E6/background-ap-diagnostic.md) · [E5 gate](../results/E6/e5-background-gate-calibration.md) | Calibration 分析逐影像 FP；測固定背景 gate | Gate FAIL，未進 Holdout，肺區遮罩備案未啟動。 |
| [TTA 定位補充](../results/E6/tta-localization.md) · [TFM-01 D3](../results/E6/tfm01-results.md) | Calibration 拆開座標互補、Oracle 和固定中心修正 | 方向性選框 INCONCLUSIVE。D3 Research Value，後獲選為外部最佳，缺獨立 Holdout。 |
| [Resolution](../results/E6/resolution-pilot-results.md) | 固定 E1、Calibration 的 512／768 | No-Go，保留來源及 v1.3 交付限制。 |
| [FE-SHIFT](../results/E6/fe-shift-results.md) · [FE-SMALL](../results/E6/fe-small-results.md) · [取消回執](../results/E6/final-stage2-pair.md) | Calibration 平移與 Train-only Dev 短預算訓練分軌 | 兩案 Research Value 後停止。FE-SMALL-30 Cancelled。 |
| [Final Freeze 與外部結案](../results/E6/final-model-closure.md) · [Smoke](final-colab-smoke-acceptance.md) | 鎖定歷史 D3；新 Colab 另立權重身分 | 歷史外部 Completed。Smoke 已驗收；正式重訓及 Intake 已完成，成果見 [Phase 7](final-colab-formal-intake.md)。 |
