# Research Insights｜假設演變與 Discussion

## 研究位置

A 仍為 Balanced Research Best，B 為內部 Holdout AP Best（0.225822），TTA 為外部 Private Best（0.14064）。Private 歷程為 E0 Historical 0.11762（研究者歷史回報）、A 0.12976、B 0.13407、P1 0.13961、TTA 0.14064。P1 與 TTA 維持原 Research Value 判定。自主提交用量為 6／8。 [外部驗收](../results/E6/tta-external-closure.md) · [提交台帳](leaderboard-submission.md#提交治理與台帳)

## 假設如何演變

2026-12-11 補充診斷修正前次定位選框 No-Go 的證據解讀為 INCONCLUSIVE。正式 Calibration 的同病灶座標 Oracle 提升 AP +0.006525，較高 confidence 選框則為 −0.000386。互補存在，可信的可部署方向仍待證實。[補充診斷](../results/E6/tta-localization.md)

| 階段 | 觀察如何改變下一個問題 |
| --- | --- |
| E0～E2 | 延長訓練後召回改善、誤報增加。容量對照中，E2 原生 mAP 略升，固定診斷 Recall 下降，因此以 E1 為低成本參照，開始看同圖錯誤轉移。 [研究決策](E3-E6-research-decision-review.md#研究問題與證據) |
| E3～E5 | 降低背景 FP 可能伴隨漏檢。E3 選回原操作點，E4-H 優於 E4-R 但未超越 E1，E5 F3 的校準優勢未延續至 Holdout。後續改問哪些候選可被安全回收，以及分類訊號在哪些子群有價值。 [結案證據](E3-E6-research-decision-review.md#e5-結案更新) |
| E6 | P1 與 TTA 提供互補命中，但內外排名方向分歧。CPU 診斷將問題縮小到新觸發的背景影像、陽性片的匹配競爭，以及部署端可辨識的定位品質。 [正式診斷](../results/E6/background-ap-diagnostic.md) |

## 直接證據

來源為 CPU Run `e6-background-ap-diagnostic-v1`。四個凍結方法以相同八 IoU 門檻重算，Calibration 2,668 張用於形成提案，歷史 Holdout 2,669 張供描述。 [設定與回執](../results/E6/background-ap-diagnostic.md) · [彙總 JSON](../results/E6/background-ap-diagnostic.json)

1. **背景 FP 框數與逐影像 AP 代價不同。** 一張背景片已有框時，增加框數仍只貢獻同一個零分。原空的背景片新增預測才會增加一個零分分母項。陽性片已在分母，新增框可透過匹配與排序改變分子。
2. **新增零分影像主要來自異常無肺炎背景。** Holdout 中 P1 相對 B 新入分母的 26 張均為異常無肺炎。TTA 相對 A 共新增 138 張，分別移除新入分母的異常無肺炎及 Normal 背景，Oracle ΔAP 為 +0.028145 與 +0.002155。各反事實須獨立重算分母。
3. **TTA 的互補命中包含高 IoU。** Holdout 一對一匹配共命中 593 個 GT，其中 87 個只有 TTA 命中。IoU >0.65 的命中為 391 個，A 為 329 個。TTA 相對 A 新增 95 個 GT，其中 Small 34 個，無流失。
4. **定位 Oracle 量化了改善空間。** 固定框數與分數，將已匹配框移到對應 GT 並重評分，Holdout ΔAP 為 A +0.054496、B +0.063701、P1 +0.063551、TTA +0.049621。此操作使用部署時不可得的 GT，且與其他反事實可能重疊。

![新增背景影像與定位 Oracle 的逐影像 AP 比較](../results/E6/background-ap-diagnostic.svg)

## 最終報告 Discussion 草稿

**研究者觀察。** P1 對 B 的內部 Holdout AP 差為 −0.002334，外部 Private 差為 +0.00554。TTA 對 A 分別為 −0.013930 與 +0.01088。這兩組方向分歧支持在報告中並列逐影像 AP、有效召回與外部分數。Hidden Test 缺 GT 與機制對照，Official Metric Parity 維持 INCONCLUSIVE。資料分布、標註或評分差異的貢獻仍無法辨識，歷史 Holdout 與 Hidden Test 亦已反覆使用。 [內外比較及限制](../results/E6/tta-external-closure.md)

**待驗證假設。** 既有凍結 E5-B 分數可能在 A 原空、TTA 新觸發的影像中區分部分背景與真正救援。下一步為審查固定規則、來源對齊及等介入數的 detector 信心對照，並以 AP、Overall Recall、Small Recall 及高 IoU 命中評估代價。Calibration、Holdout 與條件式備案均待審。 [單點提案與停止條件](../results/E6/background-ap-diagnostic.md#待核准的單一主要方案)

## 資料完整性與補件

必要補件：無（限這次 Discussion 整理）。已核對公開診斷、彙總 JSON 和外部回執的記載。A／目前無法存取：Hidden Test GT 與服務端機制對照，影響外部機制歸因；官方來源未提供相應證據，重新訓練無法補足。B／已找到但未驗證：固定規則所需的既有對齊 E5-B 分數，位置與完整度待後續方案審查，沿用既有產物。組員可使用現有結果撰寫 Discussion，保留上述限制。 [正式診斷](../results/E6/background-ap-diagnostic.md) · [驗收](research-insights-acceptance.md)
