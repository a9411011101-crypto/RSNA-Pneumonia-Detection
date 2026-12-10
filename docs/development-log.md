# 開發日誌

- E6 將優先方向轉至兩個有界的異質 detector 選擇性救援方案。接受 Multi-IoU 結果與模型保存限制。第 5 次自主提交留給新機制，第 6 次留給 E6 整合。 [兩案與停止條件](../results/E6/heterogeneous-rescue-proposal.md)

- E6 TTA v1.1 原視角 Smoke 通過，正式代理 dev 結果的 Research、Competition、Guardrails 均未通過。低信心局部救援保留研究價值。 [正式彙總與回執缺口](../results/E6/tta-v11-results.md)

## 2026-12-10｜E6 ROI 私有補件與 TTA 一致性待核准設計

- 原 v1 逐框資料補件採唯讀、SHA-256 錨定的 CPU ZIP。翻轉設計固定三臂、原框一對一及雙軌護欄，quality-dev 僅作探索。無新模型、GPU 結果或 Freeze。 [補件與診斷](../results/E6/roi-supplement.md) · [TTA 協議](../results/E6/tta-consistency-protocol.md)

## 2026-12-10｜E6 ROI Quality Pilot 正式回執驗收

- 收到並核對原 v1 Run。493 個成員、479 個批次回執及歷史 baseline 對帳一致。B 的 Candidate AP −0.151177，代理固定操作點 AP +0.014164，低信心 5% 背景預算多 6 個命中但 CI 跨 0，重建判定 RESEARCH_VALUE。保留原 Freeze，未追加訓練或推論。 [正式驗收與資料缺口](../results/E6/roi-pilot-results.md)

## 2026-12-10｜永久視覺化驗收與 E6 ROI 工具 v1.1

- 將視覺化盤點、獨立驗收表與實驗交付格式寫入根目錄協作規範與報告流程。補充 ROI 設計圖、Drive 監控、批次回執顯示與結果匯出三份圖表。v1 保留，正式 ROI 結果與 Colab 渲染待驗。 [交付驗收規範](reporting-workflow.md#交付驗收規範) · [ROI 圖表與操作](../results/E6/roi-pilot-runbook.md#visualization-acceptance)

## 2026-12-10｜E6 ROI Quality Pilot 交付準備

- 完成競賽解法、YOLOv8 定位品質與雙軌 Pilot 預登記。Colab 工具含原 baseline 對帳、凍結 ROI、私有批次續跑、Train-only LR 與結果封裝。正式執行待私有逐框原件及 T4。 [執行手冊](../results/E6/roi-pilot-runbook.md) · [競賽與文獻](../results/E6/competition-methods.md)

## 2026-12-10｜E6 Phase 1 潛力篩選

- 驗證 E2 Calibration 封存，完成一次固定 B＋品質診斷、A-only 選框及 E2 Oracle。E2 有獨有命中，既有信號不足以部署；建議保留 A 並停止新融合。本輪沒有新 Freeze。 [篩選報告](../results/E6/README.md)

## 2026-12-10｜E7 Learned Quality × E5 互補性診斷

- 固定 Calibration 完成逐框歸因、E5 分離與 Oracle 評分。0.05 新增命中 7、背景 FP 25，E5 AUC 0.497。建議停止追加融合並將證據交接 E6 審查。自主預算仍餘 2 次。 [診斷報告](../results/E7/round2/e1-transfer-complement.md)

## 2026-12-10｜E7 Learned Quality Kaggle 結果

- 賽後手動提交完成。截圖支持 Public 0.05555、Private 0.13177。Private 目前第二高，維持 Research Value。自主預算 6 次已用 4 次。 [外部驗證](../results/E7/round2/e1-transfer-external.md)

## 2026-12-10｜E7 Learned Quality 外部驗證準備

- 固定 0.05 已完成 CPU 匯出與確定性驗證。待研究者手動提交。自主預算調整為 6 次，已用 3 次。 [匯出紀錄](../results/E7/round2/e1-transfer-external.md)

## 2026-12-10｜E7 E1 Transfer Holdout

- 唯一 0.05 完成 CPU Holdout。A 精確重現，ΔAP +0.002808，主要比較 95% CI [−0.001588, +0.007847]。操作性 Go，最終 Research Value。保留 A 與兩次自主提交預算。 [正式結果](../results/E7/round2/e1-transfer-holdout.md)

## 2026-12-10｜E7 E1 Transfer Calibration

- 只執行三個固定權重。0.05 為唯一 Go，較 A 的 AP +0.000442，整體 Recall 增、Small 維持、背景 FP 增、重複 FP 減。已凍結，尚未開啟 Holdout 或外部提交。 [結果](../results/E7/round2/e1-transfer-results.md)

## 2026-12-09｜E7 Quality Pilot v1.2 驗收

- Colab 同一隔離 Run 完成五個 epochs 及兩臂 LR。ZIP 內摘要、版本、模型係數與候選 Manifest 相符；逐框候選、批次、checkpoint 未附。全特徵通過 Train-only 開發閘門，背景 FP 代價保留，E1 轉移未啟動。 [驗收與決策](../results/E7/round2/quality-pilot-results.md)

## 2026-12-09｜E7 Quality Pilot v1.2 AP 相容修正

- v1.1 的 T4 Smoke 在首輪四個訓練 batch 後進入驗證，Ultralytics 8.3.40 `compute_ap` 呼叫 NumPy 已移除的 `trapz` 而失敗。保留失敗回執，不承認未完成 epoch。v1.2 使用程序內積分別名、新 Run 與新回執，優先重用同 Runtime 已驗收 SSD Train 快取；GPU Smoke 仍待重跑。 [失敗證據層級與安全接續](../results/E7/round2/learned-quality-pilot-runbook.md#v12相容性修正與同一-runtime-接續)

## 2026-12-09｜E7 路線 B 正式 Pilot 工具

- 接上單支代理 detector、隔離 Smoke／Resume、逐批候選回執及兩臂 Train-only CPU 驗收。官方 COCO 初始化雜湊已固定。Colab 待執行。 [Pilot 手冊](../results/E7/round2/learned-quality-pilot-runbook.md)

## 2026-12-09｜E7 路線 B CPU 準備

- 沿用候選來源稽核，固定單支代理 detector 的四組 Train-only 角色與 Logistic Regression 比較。保存 CPU 準備 Notebook、合成測試、轉移風險及分段回執規格。正式訓練與評估待授權。 [準備協議](../results/E7/round2/learned-quality-preparation.md)

## 2026-12-09｜E7-R2 Soft-NMS 正式結案

- 由原 Soft-NMS No-Go 追查 AP／Recall 取捨，只做一次有限修正，並回顧 280 筆決策建立四級制度。A 凍結後通過完整 Go，B 由研究者一次性授權探索驗證，Small Recall 上限維持。
- 核對雙候選手動提交截圖。A 仍為 Balanced Best，B 成為 Private Best 0.13407 並保留歷史 No-Go。維持 E5-F2 的 Public Best。自主預算已使用 3／5。 [結案](../results/E7/round2/soft-nms-closure.md) · [圖表同步](visualization-index.md)

2026-12-09｜雙候選鎖定後完成同一 Holdout。A 通過更新規則，B 保留探索結果。 [正式驗收](../results/E7/round2/soft-nms-dual-holdout.md)

2026-12-09｜E7 雙候選 CSV 已取原 188 批完成，E1／R1 位元組重現，雙候選獨立重跑一致。 [公開回執](../results/E7/round2/soft_nms_dual_export_receipt.json)

## 2026-12-09｜E7 四級研究資格與歷史回顧

- 依已保存彙總分隔協議分析 Pareto 前緣。原 Soft-NMS No-Go 另加事後 Conditional Go 研究標籤，保留原判定及最終 0.050 Freeze。新量化提案待確認，未執行新試驗。 [決策與限制](../results/E7/decision-review.md)

## 2026-12-09｜E7-R2 Soft-NMS 最後一次操作點修正

- 24 個失去命中均伴隨衰減後剪除。固定入場與衰減設定，只比較最終門檻。唯一 Go 為 0.050，已凍結並等待正式驗證授權。 [結果](../results/E7/round2/soft-nms-final.md)

## 2026-12-09｜E7 重用 E3 NMS 封存

- 核對兩臂固定 Calibration 封存並執行有限 Soft-NMS。四組 AP 均較 R1 高，但 Recall 降幅超過預定限制，判定 No-Go。保留 R1 與 Train-only 候選品質方向。 [驗證與結果](../results/E7/round2/nms-archive.md)

## 2026-12-09｜Plan B Kaggle 提交治理釐清

- 剩餘 4 次屬自主研究預算，已使用 1 次。研究者回報平台可用額度較高。具獨立研究價值的例外須逐次事前核准，並分開記錄核准與使用次數。本次只更新規劃與文件。 [提交治理與台帳](leaderboard-submission.md#提交治理與台帳)

## 2026-12-09｜E7 Round 2 CPU Calibration

- E4-H 原逐框封存、Manifest 與 E1 同圖校驗通過。17 組策略均未通過 Go，空 Freeze 保留，未開啟正式 Holdout、Bootstrap 或外部匯出。 [結果](../results/E7/round2/README.md)

## 2026-12-09｜E7-R1 稽核缺口修復

- 重整首頁進度與比較表，量化描述性內外部關聯，保持正式結果與評分器。Notebook 以 Run 及嘗試識別回執，舊工具 v1.1 可沿用。Round 2 僅核對來源。 [可靠性](internal-evaluation-reliability.md) · [Round 2](../results/E7/round1/round2-plan.md)

## 2026-12-09｜E7-R1 外部驗收與工具封裝

- 核對正式內外回執、3,000 筆提交與 Kaggle 截圖。E7-R1 Private 0.13029，額外額度剩 4 次。Cell 3 的 Calibration 互補結果支持待審 Round 2，尚未啟動。v1.1 工具補 E1 來源回執，保留原版。 [驗收](../results/E7/round1/external-acceptance.md)

## 2026-12-09｜Plan B 第一輪凍結確認

- 核對 E1／E5-B 私有來源，S3 使用 Calibration 做八門檻候選覆蓋、最大匹配及特徵描述。15 組初始規則後細化 9 組，只將 0.660 送入 Holdout。AP 0.204820，ΔAP +0.012839，配對 95% CI [+0.009023, +0.016959]，整體 Recall 下降 0.64 個百分點。 [E7 Round 1](../results/E7/round1/README.md)
- 保存 CPU 匯出與互補查核 Notebook。尚未取得新 CSV 或官方分數。學習式模型待可核對的 Train-only 候選；GPU Pilot 與多策略整合未啟動。

## 2026-12-09｜外部評估驗收與 Cell 6 修復

- 私有 Run `external-stage2-v1` 的八份 CSV 及四個 alias 通過核對，七筆 after-deadline 成績由官方畫面支持。E4-H Private 最高，E5-F2 Public 最高。E4 兩臂共同 Holdout 由已核對切分的 Colab 彙總提供，E1 仍為目前內部共同 Holdout 基準。官方結果已參與方向選擇。 [驗收](../results/external/external_evaluation_findings.md)
- 修復 Cell 6 的雙欄 CSV 解包及 ID 核對，保存 v1.1 工具並驗證 103 項 CPU 測試。現行 NMS、融合、評分與正式輸出保留。 [操作與來源](leaderboard-submission.md#多模型外部評估)

## 2026-12-09｜最終研究範圍與外部評估工具

- 鎖定四項核心問題、雙軌研究、兩天預算及停止條件。保留既有研究證據，凍結外部對照沿用原 Notebook 與工具 ZIP。新推論、七組 CSV 與官方分數待研究者執行，Oracle、S3、E7 與 E6 待授權。 [最終研究範圍](E3-E6-research-decision-review.md#final-research-scope) · [外部評估](../results/external/README.md)

## 2026-12-09｜E5-D 正式 Holdout 與 E5 結案

- D0 精確重現正式 Holdout，D1 同一操作點。五臂凍結評估及 20,000 次重抽樣完成。F3 背景 FP −9、TP −2，AP 差 −0.000108，兩種 CI 均跨零。E5 標記 Completed，E6 待審。 [正式結果](../results/E5/README.md#e5-dcompleted正式內部-holdout)

## 2026-12-09｜E5-C 正式 Calibration 與凍結

- E1 D0 精確重現 E3 校準基準，D1 0.10 相同。61 組完成並驗證凍結，F3 以 low=0.10、high=0.125、g=0.25 成為主融合；E5-D 維持鎖定。 [校準成果](../results/E5/README.md#e5-ccompletedcalibration-only)

## 2026-12-09｜E5-B 完整驗收與 E5-C 協定送審

- 核對補入的 E1 Train CSV 雜湊與 21,347 個唯一 ID，確認分類器兩子集沒有缺漏或重疊並可重現有序清單。E5-B 標記 Completed，E5 維持 Planned。 [驗收證據](../results/E5/README.md)
- 補齊 E5-C 61 組設定、公平對照、選模、凍結及 E5-D 統計協定。尚未執行搜尋、Holdout 或 Bootstrap。 [待審協定](../experiments/E5.md#e5-c待審搜尋協定)

## 2026-12-09｜E5-B 正式封存部分驗收

- 核對原版固定 Commit 的十份產物、Epoch 3 最佳權重及 5,337 筆 E1／E3 對齊分數，保存公開彙總與圖表。E1 正式 Train 全集成員仍待原 CSV 核對。
- 登記 E5-C 校準與凍結候選協定供審，尚未搜尋或評估 Holdout。沿用既有即時進度共用規範。 [E5-B 驗收](../results/E5/README.md) · [E5-C 待審協定](../experiments/E5.md#e5-c待審搜尋協定)

## 2026-12-08｜Research Roadmap v2

- 以 `bcd940940caa29b9014882a77abcab876d6a8891` 的正式成果為基礎，同步研究問題、報告入口與 E0～E4、S1／S2 的狀態。課堂 Checkpoint 2 以 E0～E4 為範圍。
- S1 的低信心定位候選及小病灶 Recall 缺口促成 E5 新假設。S2 未在預設網格找到優於原框的設定，因此 E6 暫不納入全局縮框。E5 分類器來源仍待確認，E6 的策略納入依實驗證據決定。
- 本次僅更新文件。保留 E1 Replay PASS、Official Metric Parity INCONCLUSIVE、Hidden Test 私有原件待核對與完整 Audit Gate 未結案。 [Research Roadmap v2](E3-E6-research-decision-review.md#research-roadmap-v2)

## 2026-12-02

- 建立研究目錄、E0～E6 紀錄與設定草稿。
- 登錄專案作者提供的 E0 Kaggle 分數和 ResNet18 Validation AUC。原始實驗日期與執行版本待查證。


## E0 Rerun 增量整合

- 核對固定切分和兩個 Rerun 身分。已匯出的 Drive run 缺完成證據，SSD run 的指標來自封存 Notebook。
- 共用程式集中在資料與執行模組。原始 Notebook 隔離於 Git 忽略規則；現有歷史結果及 E1～E6 規劃保留。

## E1 執行與報告流程

- 接續 E0 SSD 基準，新增固定切分的一次訓練與可離線分析入口。E1 維持 Planned，真實 Colab 驗證待完成。

- 增加真實模型的一個 epoch Smoke 入口與獨立 Drive 路徑，並在正式 ZIP 複製前檢查完整解壓空間。Smoke 不是研究結果。

## E1 正式產物匯入

- 依 `e1_yolov8n_30ep_v1` 的最終 Manifest 核對 44／47 項。正式指標、逐輪歷程、分組統計及 26 張圖的收據相符。兩份權重與 plot_manifest.json 維持未核對。
- 公開結果頁保留 8 張彙總圖與來源 SHA-256。逐筆預測、醫學影像與其餘原始資料保存在私有收件與 Drive。

### E1 補件核對

- 補入私有收件的圖表 Manifest 及兩份權重已核對，正式 Run Manifest 由 44／47 提升為 47／47。
- Dataset Cache Sidecar 與 Stage 2 來源已於原始訓練流程完成來源驗證，但尚未由目前工作區獨立核對原始檔案。

## 2026-12-05｜E2 正式成果匯入

- 核對 E2 正式 Run 48 項產物、兩份 checkpoint、26 張圖與 334 批預測。以匹配的原始程式摘要執行本機 Verify，並重算診斷統計。
- 匯入已驗證的公開比較與七張彙總圖。研究部分結案，待補原始資料來源與 E1 同圖及同口徑成本證據。 [E2 摘要](../results/E2/E2_analysis_summary.md) · [後續研究決策](E3-E6-research-decision-review.md)

## 2026-12-05｜E3 Phase 1

- 以核對過的 E1／E2 預測完成 CPU 信心門檻掃描。兩模型皆選回 0.10 且在內部保留集達標；NMS 未執行。 [E3 正式結果](../results/E3/README.md)

## 2026-12-05｜E3 Phase 2 結案

- 從正式封存 ZIP 獨立 Verify 並重算 NMS 校準及保留點。兩模型均選回 0.70 且通過 Recall 下限。 [正式結果與主圖](../results/E3/README.md)

## 2026-12-06｜E4 正式摘要匯入

核對私有結案附件的摘要及來源回執，產製公開彙總、圖表及報告。用 Colab 匯出重算逐患者配對，驗證診斷統計及六張私有病例圖。完整候選、快取及 checkpoint 原件仍留在私有儲存。 [E4 報告](../results/E4/README.md)

## 2026-12-08｜E1 Validation Replay v2 驗收

v1 曾約 50 分鐘沒有階段輸出，實際等待點未能追溯。v2 增加 CUDA 預檢、階段耗時、心跳與兩路吞吐量。Tesla T4 重播 `SUCCESS`，三組比較各 5,337 張同序一致。已核對 Replay Summary 與回執，Colab 及本機獨立 `--verify-run` 退出碼均為 0。71 項 CPU 測試通過，涵蓋回執竄改、輸出保護、比較分類與進度錯誤傳遞。 [正式驗收證據](leaderboard-audit.md#replay-v2-驗收紀錄)

## 2026-12-08｜Official Metric Parity Audit

獨立 CPU 評分與現行版本在 E1 的 5,337 張封存影像及兩種座標上完全一致，另逐項量測分數序列化、匹配、端點及分母。官方服務證據尚不足，判定 INCONCLUSIVE。正式評分器、E0～E4 產物與 E4 Bootstrap 保留原版。 [稽核細節](leaderboard-audit.md#official-metric-parity-audit)

## 2026-12-08｜官方證據補強與 Hidden Test 產物盤點

查到主辦團隊對 Test 三讀、裁決與 GT 面積差異的記錄，仍缺雙空分母、決勝及解析的一手執行證據。用封存框完成 Validation 的無標註分布統計，Hidden Test 原件待私有 Colab 查核。建立唯讀檢查工具，未重訓、重推論、重評或送件。 [盤點及操作](leaderboard-audit.md#官方證據補強與-hidden-test-稽核)

## 2026-12-08｜Sprint 最低資料 Gate 與 S1

保留固定切分與 E4 train-only 的既有證據，E5 分類器來源仍待查。S1 以封存框完成尺寸、中心、候選分解及 GT 大小分析。保留四張報告圖與去識別彙總，S2 尚未執行。 [最低資料檢查](reproducibility.md#research-sprint最低資料完整性檢查) · [S1 報告](../results/S1/README.md)

## 2026-12-08｜Sprint S2 固定倍率縮框

在 E3 的 Calibration 比較五組固定倍率，主 AP 選回 1.00，凍結後才讀取 Holdout 評分。三張公開圖、彙總與回執已保存。全局縮框暫不納入 E6，E5 維持 Planned。 [S2 報告](../results/S2/README.md)

- E6 P1 Calibration 已完成（Research Value），兩組均救回 15 個 GT，定點選擇沒有淨新增命中。P2 待核准。 [正式結果](../results/E6/p1-calibration.md)

- P2 Calibration ???No-Go??????P1 ?? Research Value?? 5?6 ?????? [????](../results/E6/p2-calibration.md)

- 2026-12-10 登記 E6 P1／TTA 探索性外部驗證待審策略。自主預算已由 6 提高至 8，已用仍為 4。 [固定驗證提案](../results/E6/exploratory-external-plan.md)

- E6 TTA 賽後外部驗收完成，Private Best 0.14064，保留 Research Value。TTA 探索結束，背景 FP 方案待審。 [驗收與圖表](../results/E6/tta-external-closure.md)

2026-12-10 接續 E6 CPU 診斷歸檔，彙整假設演變與 Discussion。 [Research Insights](research-insights.md)
## 2026-12-10｜E6 固定 E5-B 選擇性背景抑制

- 完成 CPU Calibration Run `e6-e5-background-gate-calibration-v1`。固定 p=0.25，未搜尋門檻；ΔAP +0.000587，判定 FAIL，不啟動 Holdout。
- 正式 Run 2,668 張、20,000 次配對 Bootstrap，壁鐘 36.56 秒。工具另實測從 1,000／20,000 checkpoint Resume。
- 公開成果只含群組彙總、圖表與程式；逐影像封存、checkpoint 及串流日誌留在 `_inbox/E6/`。
