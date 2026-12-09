# E7 Learned Quality｜唯一 Freeze Holdout

Run ID `e7-learned-quality-e1-transfer-holdout-v1`。固定 Holdout 2,669 張，941 個 GT。唯一權重 0.05。來源包括固定 E3 切分及候選封存、E1正式 Evaluation、Pilot v1.2 品質模型與 Scaler。程式核對來源雜湊、影像順序與互斥性，驗證特徵順序與融合定義，並精確重現 Soft-NMS A。E1 checkpoint 身分來自正式封存回執。Pilot 原始逐框與逐批資料仍缺，無法獨立重播 Pilot。 [協定](e1-transfer-holdout-protocol.json) · [Freeze](e1-transfer-freeze.json) · [機器可讀摘要](e1-transfer-holdout-summary.json)

| Holdout 指標 | Soft-NMS A | Transfer 0.05 |
|---|---:|---:|
| RSNA-style AP | 0.210057 | 0.212865 |
| Precision | 36.97% | 36.94% |
| Recall | 52.92% | 53.67% |
| F1 | 0.435315 | 0.437608 |
| TP／FP／FN | 498／849／443 | 505／862／436 |
| Background／Duplicate／Localization FP | 411／101／276 | 425／96／276 |
| Small Recall | 69/296，23.31% | 67/296，22.64% |
| Medium Recall | 166/328，50.61% | 173/328，52.74% |
| Large Recall | 263/317，82.97% | 265/317，83.60% |

八個 IoU 門檻 0.40／0.45／0.50／0.55／0.60／0.65／0.70／0.75 的 A AP 分別為 0.292925／0.273951／0.258257／0.237071／0.210069／0.178490／0.138616／0.091076。Transfer 分別為 0.297834／0.277213／0.261714／0.241638／0.212900／0.181525／0.138945／0.091149。歷史描述性 AP 為 B 0.225822、R1 0.204820、E1 0.191981。 [雙候選比較](soft-nms-dual-holdout.md)

48,152 個 NMS 後候選框，影像平均 18.04 框，中位數 15，P95 47。Soft-NMS 前排序改變 1,433 張影像，39 框跨入門檻、27 框退出，最後保留 1,347 → 1,367 框。正式配對新增／失去 9／2 個 GT，分別為 Small 0／2、Medium 7／0、Large 2／0。公開摘要只保存彙總統計。

Calibration 的 AP 增益 +0.000442、Recall +0.522 pp、背景 FP +22、重複 FP −6 在 Holdout 方向一致。Holdout 分別為 +0.002808（相對 +1.34%）、+0.744 pp、+14、−5。Calibration 的 Small Recall 持平，淨增 TP 來自 Large。Holdout 的 Small Recall 下降 0.676 pp，淨增命中主要來自 Medium。 [增益與 CI](e1-transfer-holdout-ci.svg) · [Recall／FP](e1-transfer-holdout-tradeoff.svg) · [分尺寸 Recall](e1-transfer-holdout-size.svg)

唯一主要比較以 Patient ID 為單位，依原三組分層，有放回共用索引抽樣 20,000 次，seed 42。ΔAP 95% 百分位 CI 為 [−0.001588, +0.007847]。**操作性閘門 Go，最終 Research Value。** 區間跨零、背景 FP 增 14、小病灶少命中 2 個。目前保留 A 為 Balanced Research Best，B 保有探索 AP 與 Private Best。本次 Learned Quality 驗證結案，維持兩次自主 Kaggle 預算與結案預留兩小時，平台額度另計。Holdout 已反覆使用，區間未調整歷史選擇偏差，Official Metric Parity 維持 INCONCLUSIVE。

正式 CPU worker 7.497 秒。共用監控記錄七階段、實際工作量和資源快照。執行短於 heartbeat 間隔。完整日誌保留私有。公開圖表可由 repository 根目錄執行 `python -m results.E7.round2.plot_e1_transfer_holdout` 重新產生。
