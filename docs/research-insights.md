# Research Insights｜假設演變與 Discussion

## 研究位置

A 仍為 Balanced Research Best，B 為內部 Holdout AP Best（0.225822），TTA 為外部 Private Best（0.14064）。Private 歷程為 E0 Historical 0.11762（研究者歷史回報）、A 0.12976、B 0.13407、P1 0.13961、TTA 0.14064。P1 與 TTA 維持原 Research Value 判定。自主提交用量為 6／8。 [外部驗收](../results/E6/tta-external-closure.md) · [提交台帳](leaderboard-submission.md#提交治理與台帳)

## 假設如何演變

### E6 剩餘方向評估（2026-12-11，待核准）

唯一優先提案為固定 E1 權重的單視角 512／768 解析度 Pilot，檢查較高輸入解析度能否改善 Small 候選覆蓋及正式操作點命中。次選是核對 P1 在 TTA 底下剩餘的獨立救援及可辨識性。若兩者欠缺進展條件，保留分用途最佳結果並結案。先前 P2、背景 gate 與定位診斷的判定照原紀錄。

| 方向 | 證據、缺口與下一步 |
| --- | --- |
| 解析度 PRIORITY | 337 個 Small GT 中，232 個有合格定位框但信心不足，29 個定位不足、3 個無候選。解析度可改變特徵與候選生成，結果未知。採相同權重雙臂控制，先不訓練。[瓶頸分解](../results/E6/competition-methods.md) · [解析度提案沿革](../results/E6/p2-calibration.md) |
| P1 × TTA CONDITIONAL | Calibration 四法比較僅 P1 獨有 2 個 Small；此數字不能替代 P1 對 TTA 的完整增量，也缺等介入數證據與固定的無 GT 訊號。只在有清楚獨立候選群及不同於廣域 Union 的介入前提時再審。B × TTA 另缺共同底座上的直接證據。[互補診斷](../results/E6/background-ap-diagnostic.md) · [P1 對照](../results/E6/p1-calibration.md) |
| E2／E4-H RESEARCH VALUE | E2 對 B 有 58 個獨有命中；E4-H 對 E1 有 89 個，含 33 個 Small。現有重疊條件對背景亦常成立，P2 零介入發生在完整 E1 排斥階段。換底座、重開 WBF 或放寬原 P2 均缺可靠依據。[來源診斷](../results/E6/heterogeneous-rescue-proposal.md) |
| 背景辨識 INCONCLUSIVE；肺遮罩 BLOCKED | Calibration TTA 新入分母背景 152 張，GT Oracle +0.030820；E5-B 真實規則僅 +0.000587。B 的抑制能力尚缺可轉用到 TTA 新觸發影像的訊號。遮罩需要合法來源與肺緣覆蓋證據。[背景診斷](../results/E6/background-ap-diagnostic.md) · [Gate](../results/E6/e5-background-gate-calibration.md) |
| 定位選框 INCONCLUSIVE | 同病灶 Oracle +0.006525，較高 confidence −0.000386；幾何關聯尚不足以選框。只在取得新的局部訊號及獨立驗證資料時再審。既有全域縮框、ROI＋LR、Multi-IoU 重排不重開。[定位](../results/E6/tta-localization.md) · [品質模型](../results/E6/multi-iou-results.md) |
| 重新訓練 CONDITIONAL | 小病灶取樣、定位監督或針對非肺炎異常的 HNM 須先有固定單因素假設及 Train-only 對照。解析度 Pilot 可指出生成、信心或定位哪一環仍卡住。E4-H 相對 E4-R 的改善支持保留 HNM 問題，現有證據不足以支持再增加模型容量。[模型證據](../results/external/current_scores.csv) |
| 分用途結案 PRIORITY 的退出選項 | A 平衡、B 內部 AP、F2 Public、TTA Private；P1 與 LQ 保留各自研究定位。若固定 Pilot 失敗且沒有獨立救援訊號即可提案結案。 |

**最小驗證草案。** 只比較原 512 與固定 768，E1 權重、原圖視角、前處理契約、NMS、max_det、候選保存下限及 A 後處理相同。512 先核對已驗收封存，真實 GPU smoke 驗證映射及批次契約後才可採集 768。固定 Calibration 2,668 張，禁止用 GT 選框。等影像、等模型、等後處理，不強制等框數，另報候選及介入數。TTA 只作既有同切分參考。配對分層 bootstrap 20,000 次、seed 42；報八 IoU、尺寸、GT 轉移、高 IoU、FP 分類及新增零分影像。以 A 為唯一主要比較。沿用完整 Go 與 Conditional Go 政策；若以 Small 互補申請，沿用 Small ≥+3 pp、ΔAP ≥−0.002、背景 FP 至多 +5% 及各尺寸護欄。若以 AP 路徑申請 Conditional Go，沿用 ΔAP ≥+0.005 且背景或重複 FP 至少降 5%。完整 Go 保留 Overall Recall 最多 −1 pp，並須有既定錯誤改善。若新增零分影像、高 IoU 或 TTA 的既有召回優勢無法保持，先列風險，不能由 Pilot 自動升級為最終模型。來源或 parity 失敗即停；若無跨門檻或操作點實質改善則停止解析度路線，區間過寬標 INCONCLUSIVE。[既有政策](../results/E7/decision-review.md)

規劃估算為 CPU 驗收與評分 10–25 分鐘、T4 smoke 與單視角推論 15–45 分鐘，另計快取與傳輸；768 像素量為 512 的 2.25 倍，VRAM 和吞吐需實測。若後續有足夠依據提出單因素訓練，另審配對 runs、資料切分及 GPU 預算。#7 建議留待通過驗收的新機制，#8 保留最後一份已凍結候選的外部驗證；本輪提交規劃仍為 6/8 已用。僅增量整理既有證據，Visualization Acceptance N/A，歷史圖表狀態沿用。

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
