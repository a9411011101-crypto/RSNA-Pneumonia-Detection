# 實驗結果

## 權威數據與證據入口

以[實驗總表](../docs/experiment-matrix.md)找實驗 ID、研究問題與判定。數值以各原始回執為準；本索引連到來源，避免新增一份平行分數表。正式重訓的權重、共同 Validation、Test CSV 及私有 Notebook 已核對。三類數值與分數歸屬見[最終權威數據](../docs/final-delivery-phase9.md#最終權威數據)。

| 評估角色／樣本 | 指標及單位 | 權威來源與追溯方式 |
| --- | --- | --- |
| E0 Rerun、E1、E2 訓練與原生 Validation | mAP50／mAP50–95、逐 epoch Loss／LR、耗時及資源 | [E0 結果](E0/README.md)、[E1 Manifest](E1/report-manifest.json)、[E2 Manifest](E2/report-manifest.json)。以 Run ID、設定及回執摘要定位對應程式。 |
| E1 Full Validation，5,337 張 | RSNA-style AP、八 IoU、TP／FP／FN | [Replay v2](../docs/leaderboard-audit.md#replay-v2-驗收紀錄)、[評分契約](../docs/rsna-ap.md)。同源重播；Official Metric Parity 為 INCONCLUSIVE。 |
| E3 Calibration／共同 Holdout，2,668／2,669 張 | RSNA-style AP；Precision／Recall／F1；尺寸 Recall、FP 類型、差集及配對 CI | [E3 封存設定](E3/phase2/manifest.json)、[A／B](E7/round2/soft-nms-dual-holdout.md)、[LQ](E7/round2/e1-transfer-holdout.md)、[P1](E6/p1-external-holdout.json)、[T1／T2](E6/tta-external-results.md)、[D3 Calibration JSON](E6/tfm01-calibration.json)。比較使用各案固定門檻；D3 無獨立 Holdout。 |
| Train-only Fit／Dev | Candidate AP、ROC-AUC、局部救援、影像層級 RSNA-style AP | [Quality Pilot](E7/round2/quality-pilot-results.md)、[E5-B](E5/README.md)、[E6 子實驗](../docs/experiment-matrix.md#e6-子實驗與結案)。樣本數與選模用途以各回執為準，重複使用的代理 Dev 不充當獨立驗證。 |
| 固定 Calibration 的誤判與 Oracle | 入分母背景影像、FP/image、病灶增失、定位上限 | [背景 AP JSON](E6/background-ap-diagnostic.json)、[定位 JSON](E6/tta-localization.json)、[S1](S1/README.md)。Oracle 使用 GT，與可部署成績分開。 |
| Stage 2 Test，3,000 張 | Kaggle Public／Private | [現行分數 CSV](external/current_scores.csv)、[最後兩案回執](E6/final-stage2-external-score.json)、[台帳](../docs/leaderboard-submission.md)。賽後探索分數，服務端檔案位元與 Submission ID 尚未獨立核實。 |

關鍵版本：`873886f` 鎖定 A／B Holdout，`48f53ff` 保存 TTA 定位補充，`5120ad1` 收件最後兩軌，`22d4218` 凍結歷史 D3 並核對外部分數，`3a5a2b1` 保存獨立 Notebook Smoke 驗收。個別實驗的 Run ID、模型權重、評分設定及指標分母沿用來源回執。

## 歷史結果與收件

- [E6 Phase 1｜有效元件、四方向篩選與待審整合協議](E6/README.md)
- [E6 ROI Quality Pilot｜正式驗收與圖表](E6/roi-pilot-results.md) · [預登記與 Colab](E6/roi-pilot-runbook.md) · [競賽和品質研究](E6/competition-methods.md)

E7-R2 雙候選正式 Holdout、Freeze、統計及 Test CSV 準備。 [正式驗收](E7/round2/soft-nms-dual-holdout.md)

雙候選 Stage 2 CSV 已驗收，公開回執含雜湊、框數與確定性重跑。 [公開回執](E7/round2/soft_nms_dual_export_receipt.json)

- [E7 Round 2 正式 Calibration 與 No-Go 證據](E7/round2/README.md) · [Learned Candidate Quality 可行性](E7/round2/learned-quality-readiness.md)
- [E7 E3 NMS 封存重用與 Soft-NMS Calibration](E7/round2/nms-archive.md)
- [E7 最後一次 Soft-NMS 操作點修正與獨立 Freeze](E7/round2/soft-nms-final.md)
- [E0～E7 歷史決策回顧、各協議 Pareto 與新版研究資格](E7/decision-review.md)
- [E7-R2 結案、Private 新高、風險與資源](E7/round2/soft-nms-closure.md) · [最新比較及圖表索引](../docs/visualization-index.md)
- [E7 路線 B｜Train-only 設計與 Colab CPU 準備](E7/round2/learned-quality-preparation.md)
- [E7 路線 B｜正式隔離 Pilot 工具與 Colab 手冊](E7/round2/learned-quality-pilot-runbook.md)
- [E7 路線 B｜v1.2 Train-only Pilot 驗收、圖表與轉移決策](E7/round2/quality-pilot-results.md)
- [E7 路線 B｜E1 Transfer Calibration、三權重與唯一 Freeze](E7/round2/e1-transfer-results.md)
- [E7 路線 B｜唯一 Freeze Holdout 與配對 Bootstrap](E7/round2/e1-transfer-holdout.md)
- [E7 路線 B｜Learned Quality 0.05 Kaggle 外部驗證](E7/round2/e1-transfer-external.md)
- [E7 Learned Quality × E5｜Calibration 互補性、Oracle 與停止判定](E7/round2/e1-transfer-complement.md)
- [E7 Learned Quality × E5｜17 章需求驗收與跨實驗互補性矩陣](E7/round2/e1-transfer-complement-acceptance.md)

- [S3 候選品質與 Oracle](S3/README.md)
- [E7 Plan B Round 1 凍結結果與配對分析](E7/round1/README.md) · [正式外部驗收](E7/round1/external-acceptance.md)

正式 Hidden Test 執行完成。七組官方截圖及八份本機 CSV 已核對，Submission ID 與官方上傳位元仍待補證。 [外部評估](external/README.md) · [最終研究範圍](../docs/E3-E6-research-decision-review.md#final-research-scope)

- [E0 YOLO 與 Kaggle](E0/README.md)
- [E1 YOLOv8n 訓練長度比較](E1/E1_analysis_summary.md)
- [E2 YOLOv8s 模型容量比較](E2/E2_analysis_summary.md)
- [E3 Phase 1／2｜Recall 約束下的後處理](E3/README.md)
- [E1／E2 本機 RSNA 競賽式 AP](../docs/rsna-ap.md)
- [E4 固定排名與隨機負例比較](E4/README.md)
- [S1｜E1 定位誤差補充分析](S1/README.md)
- [S2｜E1 固定倍率縮框對照](S2/README.md)
- [ResNet18 分類](resnet18/README.md)

每個實驗目錄保存可公開的彙總指標、圖表與來源說明。含識別碼的逐筆預測、原始影像與權重保存在 Drive。

課程階段報告主線為 E0～E4，S1／S2 為已完成的 Repository 補充證據。S1 指向低信心漏檢與小病灶。S2 固定網格選回原框。E5 已完成內部驗證，E6 維持 Planned。 [E5 分類器、校準與正式 Holdout](E5/README.md) · [研究問題與後續規劃](../docs/E3-E6-research-decision-review.md#research-roadmap-v2)

- [E6 背景與定位 CPU 診斷](E6/background-ap-diagnostic.md)
