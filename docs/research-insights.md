# Research Insights｜假設演變與 Discussion

## 研究位置

最終外部 Private Best 為 TFM-01 D3 **0.14161**，自主提交 8／8 已使用完畢。固定中心移動的外部改善與 Calibration 高 IoU 命中持平並存。D3 保留 Research Value。 [最終結案](../results/E6/final-model-closure.md)

[T2 當時的 Private 0.14064](../results/E6/tta-external-closure.md) → [D3 歷史最終 Private 0.14161](../results/E6/final-model-closure.md)。比較限同一賽後外部評估口徑，D3 無獨立 Holdout，新重訓成果另列於 [Phase 7](final-colab-formal-intake.md)，無本次新權重的 Kaggle 提交。

| 問題 | 證據、解釋與決策 |
| --- | --- |
| Small 漏檢來自哪裡？ | S1 的固定 E1 封存中，902 個 FN 有 839 個存在定位合格的低信心候選。擴大候選池可能提高覆蓋，但 [Resolution](../results/E6/resolution-pilot-results.md) 的 Small Recall 持平，不能將覆蓋解讀為可部署救援。 [S1](../results/S1/README.md) |
| 哪些誤判傷害 AP？ | [背景 AP 診斷](../results/E6/background-ap-diagnostic.md) 依影像分母與框級錯誤分解。背景框所在影像和配對變化比總框數更能解釋內部計分；Test 缺 GT，外部成績變化的因果未確認。 |
| 抑制與模型互補有何代價？ | [A／B](../results/E7/round2/soft-nms-dual-holdout.md) 並列共同 Holdout AP 與 Small Recall 護欄。HNM 對 E4-R 的效益依切分及取樣而異；獨有命中不保證 Union 或 WBF 改善。 [HNM](../results/E4/error-analysis.md) · [互補篩選](../results/E6/existing-rescue-complement.md) |
| 分類或品質訊號可否轉成偵測增益？ | E5 影像 AUC、代理 Candidate AP、RSNA-style AP 各有不同目標。LQ、ROI、LPQ、Multi-IoU 的局部收益未一致轉成正式推進資格。 [完整結果索引](experiment-matrix.md#e6-子實驗與結案) |
| TTA 與 D3 各改了什麼？ | T1 位移是固定對照；T2 用雙視角訊號改排名與操作點輸出，D3 固定候選／分數只改空間位置。Calibration 高 IoU 命中持平且有流失；賽後 Private 上升保留為外部觀察。 [T1／T2](../results/E6/tta-external-results.md) · [D3](../results/E6/tfm01-results.md) |

## 假設如何演變｜歷史快照

本節保留先前的待核准、預算及下一步措辭，按各來源當時的狀態閱讀。第 6 次提交後的 **6／8** 與「#7／#8 待核准」已由後續聯合 Freeze 及結案取代；2026-12-12 整理時台帳為 **8／8**。本節討論過的解析度、LPQ、TFM-01 及雙主線均已有結果，現況見[實驗總表](experiment-matrix.md#e6-子實驗與結案)。 [送件前 Freeze](../results/E6/final-stage2-pair.md) · [送件後結案](../results/E6/final-model-closure.md)

E6 新模型開發正式結束，FE-SMALL-30 延伸已取消。最後兩次自主提交共同鎖定 E1+A／T1 與 TTA／TFM-01 D3，分別觀察固定分數位移對照與固定中心中點修正的外部表現。兩案均屬探索性外部評估，保留既有判定，先共同驗收再依序手動提交。 [聯合決策與驗收](../results/E6/final-stage2-pair.md)

E6 最後兩軌已正式收件，均保留 Research Value，事前閘門未通過。Shift 的封存涵蓋空間未轉成足夠的無 GT 救援。Small 五輪控制下 AP 提高，但 Small 增益低於預定幅度、背景 FP 超限。依先前同意的停止政策結束新增模型開發，保留現有最佳模型及兩次提交額度，候選選擇待另行核准。[FE-SHIFT](../results/E6/fe-shift-results.md) · [FE-SMALL](../results/E6/fe-small-results.md)

研究者將 FE-SHIFT 與 FE-SMALL 定為 E6 最後一輪。Shift 固定 E1 與單一右移 8 px；Small 僅改 Train-only 小病灶曝光，保留等更新量的同初始化對照。兩案準備與正式 GPU 授權分開。兩軌皆未通過事前閘門時，依決策停止模型開發。[最後一輪待核准協議](../results/E6/final-exploration-protocol.md)

### E6 方向 A｜資料可行性

LPQ-01 完成歷史 Quality Dev 探索。兩臂各介入 222 框，CNN 少救援 3 個低信心 TP，ΔAP −0.000417 且配對 CI 跨零。重複 FP 減少與 Small 多一命中的局部訊號留作 Research Value，原探索門檻未通過，不推進獨立驗證。[結果與驗收](../results/E6/lpq01-results.md)

TFM-01 已完成固定中心 CPU 診斷，ΔAP +0.001284、95% CI 高於零，但高 IoU 命中持平且失去 2 個既有 TTA 新命中，判為 Research Value 並依事前規則停止。LPQ-01 已有研究 Notebook 與本機合成驗收，真實 Drive Smoke 仍待核准。[TFM-01](../results/E6/tfm01-results.md) · [LPQ-01 交付](../results/E6/lpq01-notebook-delivery.md)

兩項準備工作分別使用 LPQ-01（局部像素品質）及 TFM-01（Training-free 機制審查），以區別已完成的主線。D 仍未核准。[準備規格](../results/E6/lpq-tfm-preparation.md)

Training-free 與 Learning-based 並行評估可行性。TTA 的 Private Best 來自固定權重；現有成對封存可支持單一中心修正的後續假設，局部像素方案則須先驗像素與獨立開發來源。兩案均待另行核准。[Training-free 補充審查](../results/E6/dual-track-decision-review.md)

研究者接受雙主線的證據分析，尚未核准以 D 結案。代理 detector-unseen 候選及 GT 已核對本機補件；對應 Train-only 像素與全新獨立開發集仍需驗收。本輪只完成資料及成本審查。[資料可行性](../results/E6/local-quality-data-feasibility.md) · [雙主線決策](../results/E6/dual-track-decision-review.md)

### E6 雙主線（執行準備）

**主線 A 已完成。** 同權重 R768 相較 R512 的 Calibration AP 差 −0.001280，95% CI 跨零。Small Recall 持平，重複 FP 減少 29、高 IoU 命中減少 22。依固定門檻判定 No-Go。結果顯示僅切換推論解析度未解決既有 Small 瓶頸。[結果與收件證據](../results/E6/resolution-pilot-results.md)

解析度與既有候選互補採兩條獨立主線。A 檢驗固定 E1 在 768 是否改變 Small 候選生成、信心與定位。B 檢驗現成救援框是否提供 TTA 尚缺、且可能以無 GT 訊號辨識的資訊。兩者共用固定 E3 歷史來源，使用獨立 Run ID 與產物。等批准後可讓 Colab GPU 執行 A、本機 CPU 執行 B；Drive 與本機 SSD 分離，工作樹只在驗收後順序提交。成果各自審核。[解析度協議](../results/E6/resolution-pilot-protocol.md)

**B 已有直接證據。** Calibration 的 TTA 對 P1 新增 82 個 GT、流失 2 個 Small；由 TTA 的 552 命中可得共同 470。高 IoU 新增／失去 50／3。P1 對 B 新增 15、失去 0；TTA 對 A 新增 74、失去 0。這三個差分分別涉及不同底座或介入。E2 對 B 有 58 個獨有命中，E4-H 對 E1 有 89 個、含 33 個 Small；尚不能由這兩組數字推得對 TTA 的可救援量。TTA 對 A 增加 152 張入分母背景片，P1 對 B 增加 35 張；兩者不能相加作整合風險。P1 等介入數增量有限，P2 零介入發生在 E1 排斥階段。WBF／廣域 Union 已有誤報反證。[共同證據](../results/E6/background-ap-diagnostic.json) · [P1](../results/E6/p1-calibration.md) · [P2](../results/E6/p2-calibration.md)

**B 最小待審診斷。** Run `e6-existing-rescue-complement-v1`。只讀 2,668 張 Calibration，重用 E3 E1／E2、E4-H、TTA v1.4、A／B Freeze、P1 receipt 與既有匹配程式。保留已發布的 P1／TTA 差集，補 B／TTA 共同及雙向差集、尚缺的各尺寸及八個 IoU 差集、背景負片的同圖重疊與兩向空轉有、正片 FP 類型及已命中重疊。將 P1 中繼資料拆為 B 原框與 E2 donor，以區別底座差異，再盤點 E2／E4-H 對 TTA 未覆蓋的候選，按 GT 去重。先只做一次共同診斷，若沒有足以影響正式指標的獨立病灶或候選主要重複即停止。初估 CPU 10–25 分、RAM 1–3 GiB，另計私有 ZIP 驗證。

若仍有實質缺口，可另案比較唯一有先驗可用訊號的 donor 群。在 TTA 保留所有原框，以每影像最多一框、相同觸發群的較高 confidence 作等介入數對照。GT Oracle 可定界固定可選集合的空間，既有證據足夠時省略。只有可用訊號對等介入對照有實質增量、且符合既有 Go 或 Conditional Go 風險與成功規則，才提正式局部候選；來源缺口或樣本過少為 INCONCLUSIVE。沒有可信訊號或增量時保留 Research Value，停止該規則。P1×TTA、B×TTA 及 E2／E4-H 都尚無核准的融合規則。背景辨識須有新分離訊號，TTA 定位須有新方向訊號，肺遮罩維持 BLOCKED，小病灶訓練維持 CONDITIONAL。#7／#8 用途仍待核准，台帳 6／8 已用。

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

主線 B 的獨立 Calibration 診斷確認 B 與 TTA 在 IoU >.50 共同命中 457，TTA 獨有 95，B 獨有 0。P1 的兩個獨有 Small 由 E2 donor 命中。E2／E4-H 在原圖與翻轉完整封存之外各覆蓋 8／12 個 GT，仍缺乏可信選框訊號，保留 Research Value 並停止局部整合提案。[主線 B 正式報告](../results/E6/existing-rescue-complement.md)

來源為 CPU Run `e6-background-ap-diagnostic-v1`。四個凍結方法以相同八 IoU 門檻重算，Calibration 2,668 張用於形成提案，歷史 Holdout 2,669 張供描述。 [設定與回執](../results/E6/background-ap-diagnostic.md) · [彙總 JSON](../results/E6/background-ap-diagnostic.json)

1. **背景 FP 框數與逐影像 AP 代價不同。** 一張背景片已有框時，增加框數仍只貢獻同一個零分。原空的背景片新增預測才會增加一個零分分母項。陽性片已在分母，新增框可透過匹配與排序改變分子。
2. **新增零分影像主要來自異常無肺炎背景。** Holdout 中 P1 相對 B 新入分母的 26 張均為異常無肺炎。TTA 相對 A 共新增 138 張，分別移除新入分母的異常無肺炎及 Normal 背景，Oracle ΔAP 為 +0.028145 與 +0.002155。各反事實須獨立重算分母。
3. **TTA 的互補命中包含高 IoU。** Holdout 一對一匹配共命中 593 個 GT，其中 87 個只有 TTA 命中。IoU >0.65 的命中為 391 個，A 為 329 個。TTA 相對 A 新增 95 個 GT，其中 Small 34 個，無流失。
4. **定位 Oracle 量化了改善空間。** 固定框數與分數，將已匹配框移到對應 GT 並重評分，Holdout ΔAP 為 A +0.054496、B +0.063701、P1 +0.063551、TTA +0.049621。此操作使用部署時不可得的 GT，且與其他反事實可能重疊。

![新增背景影像與定位 Oracle 的逐影像 AP 比較](../results/E6/background-ap-diagnostic.svg)

## 最終報告 Discussion 草稿｜歷史假設

下方 E5-B gate 為原有待驗假設。後續固定 Calibration 已執行且判為 FAIL，Holdout 與肺區備案未啟動。 [後續正式結果](../results/E6/e5-background-gate-calibration.md)

**研究者觀察。** P1 對 B 的內部 Holdout AP 差為 −0.002334，外部 Private 差為 +0.00554。TTA 對 A 分別為 −0.013930 與 +0.01088。這兩組方向分歧支持在報告中並列逐影像 AP、有效召回與外部分數。Hidden Test 缺 GT 與機制對照，Official Metric Parity 維持 INCONCLUSIVE。資料分布、標註或評分差異的貢獻仍無法辨識，歷史 Holdout 與 Hidden Test 亦已反覆使用。 [內外比較及限制](../results/E6/tta-external-closure.md)

**待驗證假設。** 既有凍結 E5-B 分數可能在 A 原空、TTA 新觸發的影像中區分部分背景與真正救援。下一步為審查固定規則、來源對齊及等介入數的 detector 信心對照，並以 AP、Overall Recall、Small Recall 及高 IoU 命中評估代價。Calibration、Holdout 與條件式備案均待審。 [單點提案與停止條件](../results/E6/background-ap-diagnostic.md#待核准的單一主要方案)

## 資料完整性與補件

必要補件：無（限這次 Discussion 整理）。已核對公開診斷、彙總 JSON 和外部回執的記載。A／目前無法存取：Hidden Test GT 與服務端機制對照，影響外部機制歸因；官方來源未提供相應證據，重新訓練無法補足。B／已找到但未驗證：固定規則所需的既有對齊 E5-B 分數，位置與完整度待後續方案審查，沿用既有產物。組員可使用現有結果撰寫 Discussion，保留上述限制。 [正式診斷](../results/E6/background-ap-diagnostic.md) · [驗收](research-insights-acceptance.md)
