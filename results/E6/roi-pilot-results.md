# E6｜ROI Quality Pilot 正式結果與決策

**Train-only Pilot 已執行，判定 RESEARCH_VALUE。** B 的全量 Candidate AP 由 **0.290047 降為 0.138870**，差 **−0.151177**，名目配對 95% CI **[−0.199847, −0.106027]**。同一代理 detector 的固定操作點則由 **0.164562 升為 0.178726 RSNA-style AP**，Small Recall **4.14% → 6.21%**，同時背景 FP **67 → 74**、定位 FP **65 → 81**。維持原 Pilot 判定與現行模型定位，暫停全域 ROI 融合與 E1 Transfer。 [固定預登記](roi-pilot-runbook.md) · [公開彙總 JSON](roi-pilot-summary.json)

[原 v1 Colab 補件與凍結模型診斷](roi-supplement.md) · [TTA 一致性 Pilot 待核准協議](tta-consistency-protocol.md)

## 正式來源與完整性

| 項目 | 判定 | 證據 |
| --- | --- | --- |
| 私有結果包、Manifest 與 SHA-256 | PASS | `e6-roi-quality-pilot-v1-results-20261210T023046589657Z.zip`，273,681 bytes、493 個唯一成員，CRC 全部通過，492 個成員與 Export Manifest 逐一一致，Result Manifest 串接 Run／Feature Manifest 與三臂 LR、正式摘要。ZIP SHA-256 `a57c6c43122aae8ad0060da346d08aafe40a6bd3b16f7c44eef84c6797f557b5` |
| Run、程式、預登記 | PASS | Run ID `e6-roi-quality-pilot-v1`。實際分析程式與設定 SHA-256 均對應原工具 commit `84c531360e615b693c7584dba52f4600ee89b76c`，固定 seed 42、C=1、512 維、FP32、batch 64 與三條門檻均一致 |
| Notebook 身分 | PARTIAL | 原始 v1 工具包 SHA 與 Git 封存 Notebook 已核對。Run Manifest 的 `tool_manifest_sha256` 為 null，原 Notebook 只解出 Manifest 列出的成員，未將 Manifest 本身寫入工具目錄。執行程式雜湊與輸出成員契約相符，實際上線 Notebook 逐格位元沒有回執可驗 |
| 候選、角色與隔離 | PARTIAL | 兩組候選 Manifest 與 E7 原回執逐位元相符，指向同一 Epoch 5 代理權重。已利用本機正式 Train CSV 與經 SHA 核對的 E1 Validation 封存 ID 獨立重建 15,370／1,708／3,202／1,067 四角色，角色雜湊吻合，全 Train 與 5,337 Validation ID 互斥。逐框輸入及原 PNG 快取仍由 Colab 來源驗證支持 |
| 歷史 LR 重現 | PASS（Colab 回執） | 全量歷史 fit 重現 Dev Candidate AP **0.3365422741278279**，與 E7 正式摘要相同，相差 0。原程式在出具結果前也要求歷史 LR 係數相符。下表 A 的 **0.290047** 是公平對照所用的固定取樣 fit 結果，兩組 fit 規模不同 |
| ImageNet 與資料前處理 | PARTIAL | 核對本機官方 ImageNet ResNet18 檔案 SHA-256 `f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec`，與設定及 Colab 回執一致。原裁切為每側 25%、512 PNG、縮放保比例、224×224 補黑。正式影像與實際 ROI 影像像素未隨包 |
| Feature Cache、列順序與 Smoke | PARTIAL | 479 個批次回執逐一核對，478 批 64 列及末批 62 列，共 30,654 列 × 512 維。批次順序鍵雜湊互異，回執內 `.npy` 雜湊和 Manifest 相符。64-ROI Smoke 回執與正式首批逐位元相同，日誌證實 Smoke 快取重讀。實際索引與 `.npy` 未入包，未獨立重算列級配對、dtype、NaN 或 raw 特徵 |
| 正式 Freeze | PASS | 原 E5-C、E7-A／B 與 Learned Quality Freeze 均與研究基準一致，結果包沒有新增 Freeze |

回執支援 **T4／PyTorch 2.14.1+cu130／Torchvision 0.29.1+cu130／NumPy 2.4.6／scikit-learn 1.6.1**。CPU 預檢 **12.8 秒**，正式子程序 **205.1 秒**。其中 Smoke **1.64 秒**，嵌入階段 **105.890 秒**（新增批次牆鐘合計 **102.569 秒**，正式批次重用 0），CPU 三臂與分析 **25.862 秒**。Torch 峰值配置 **571,559,424 bytes（約 545 MiB）**，Heartbeat 的 nvidia-smi 取樣最高 **735／15,360 MiB**。兩段是不同量測。等待上傳、環境安裝、私有 ZIP 匯出及下載的完整時間未記錄。原 v1 日誌有真實 479／479、30,654／30,654 計數與 10 次資源 Heartbeat，沒有獨立 Drive 容量欄位。 [當前 v1.1 監控說明](roi-pilot-runbook.md#visualization-acceptance)

## A／B／C 完整比較

| 指標 | A 十項 | B 十項＋ROI | C ROI-only |
| --- | ---: | ---: | ---: |
| Candidate AP | 0.290047 | 0.138870 | 0.037672 |
| Candidate ROC-AUC | 0.890726 | 0.854108 | 0.685104 |
| 品質分數 >0.50 的 Precision／Recall／F1 | 62.34%／13.33%／0.219680 | 18.36%／23.61%／0.206561 | 6.11%／6.11%／0.061111 |
| 品質分數 >0.50 的選入候選／其中正例 | 77／48 | 463／85 | 360／22 |
| 嚴格 IoU >0.65 的一對一 Candidate AP | 0.181583 | 0.086893 | 0.027808 |
| 固定操作點 RSNA-style AP | 0.164562 | 0.178726 | 0.160832 |
| 固定操作點 Precision／Recall／F1 | 43.12%／29.82%／0.352584 | 42.24%／32.90%／0.369942 | 43.27%／27.25%／0.334385 |
| TP／FP／FN | 116／153／273 | 128／175／261 | 106／139／283 |
| Background／Duplicate／Localization／Other FP | 67／14／65／7 | 74／12／81／8 | 51／17／66／5 |
| Small Recall（145 GT） | 4.14% | 6.21% | 2.07% |
| Medium Recall（119 GT） | 21.85% | 29.41% | 20.17% |
| Large Recall（125 GT） | 67.20% | 67.20% | 63.20% |
| 相較 A 新增／失去 GT | 基準 | 19／7 | 1／11 |
| Small／Medium／Large 新增／失去 | 基準 | 5／2、11／2、3／3 | 0／3、1／3、0／5 |
| 相較 A 出框集合／有序序列變動影像 | 基準 | 76／92 | 69／77 |

Dev 為 **1,067 張 Train-only 代理影像、389 GT、22,599 封存候選**，一對一候選正例 360（1.59%）。候選評分、品質分數 0.50 的描述性切點及固定偵測操作點是三種不同口徑。偵測使用原 Pilot 的 0.10 品質混合、嚴格入場 >0.10、Linear Soft-NMS IoU >0.50、嚴格終值 >0.05。B 較 A 為 **+0.014164 AP、+3.085 pp Overall Recall、+2.069 pp Small Recall**，多 22 個 FP。此操作點 AP 未有配對 CI。沒有依本結果選擇新閾值。

![A／B／C 固定操作點、三尺寸、FP 與八個 IoU](roi-pilot-detection.svg)

| IoU | A 偵測分數 | B 偵測分數 | C 偵測分數 | B − A |
| ---: | ---: | ---: | ---: | ---: |
| 0.40 | 0.226884 | 0.264790 | 0.219143 | +0.037906 |
| 0.45 | 0.212614 | 0.242036 | 0.209300 | +0.029422 |
| 0.50 | 0.196632 | 0.219283 | 0.188768 | +0.022651 |
| 0.55 | 0.187500 | 0.206200 | 0.181522 | +0.018700 |
| 0.60 | 0.172660 | 0.180887 | 0.169444 | +0.008228 |
| 0.65 | 0.142637 | 0.146758 | 0.142874 | +0.004121 |
| 0.70 | 0.105993 | 0.103641 | 0.106944 | −0.002353 |
| 0.75 | 0.071575 | 0.066212 | 0.068659 | −0.005364 |

B 的固定操作點改善集中在較低 IoU，0.70／0.75 回落。另一套描述性標籤以候選最大 GT IoU 定義，不限制一對一，B 在八門檻的 Candidate AP 也全低於 A，例如 IoU 0.65 **0.102430 → 0.066178**。完整數據見 JSON。這支持輸出集合與匹配在既定操作點改變，現有證據無法歸功於更精確定位。

## 低信心、Small 與失敗歸因

| 原偵測分數 (0.05, 0.10] | A | B | C |
| --- | ---: | ---: | ---: |
| 5% 背景預算（7／140 背景框）真命中／Small 真命中 | 4／0 | 10／1 | 4／0 |
| 10% 背景預算（14／140 背景框）真命中／Small 真命中 | 10／3 | 15／4 | 8／2 |
| 保留 80% 真命中（48／60）所需背景 FP | 62 | 71 | 104 |
| 保留 90% 真命中（54／60）所需背景 FP | 91 | 107 | 128 |
| 低信心整群 Candidate AP／ROC-AUC | 0.274811／0.755501 | 0.255553／0.737849 | 0.166621／0.603900 |

![候選 PR 與固定背景預算](roi-pilot-diagnostics.svg)

低信心群共 **466 框，60 個正例含 11 個 Small，140 個背景框**，其餘負例含陽性圖的非命中框。B 在 5%／10% 的受限預算多 6／5 個命中，Small 各多 1，但固定 80%／90% 保留率需額外 **9／16 個背景 FP**。5% 預算 B−A 的配對區間 **[−10.00, +24.59] pp**，樣本仍容許負效應。Small GT 對背景的整體 AP **0.04848 → 0.02986**。Calibration 的 232／337 個 Small 瓶頸可作研究動機，方案在此代理實驗只支持一個待確認的窄操作區間，未驗 E1、Holdout 或外部遷移。

![低信心、Small、Normal、Not Normal、重複與定位候選分離](roi-pilot-subgroups.svg)

| 證據分類 | 問題與判讀 |
| --- | --- |
| **直接證據** | 歷史 LR 完全重現。公平 A/B 共用 fit 樣本，B 的十項欄位、Scaler 與 A 完全一致，B/C 的 ROI Scaler 與順序亦一致。10／522／512 欄參數皆有限，Scaler 皆正，ROI 尺度介於 0.04994～1.37872。B 的 ROI 標準化係數 L2 2.930，十項 1.809，B 使用了 ROI 訊號且改變排序。係數大小不能單獨判定影響來源 |
| **直接證據** | B 的 AP／AUC 下降橫跨低信心、背景、重複、定位及框大小。Normal 背景 Candidate AP 0.6445 → 0.4489，Not Normal 背景 0.4029 → 0.2196，Duplicate 0.8299 → 0.6792，Localization 0.5300 → 0.3856。分群盛行率不同，請在同群內比較 |
| **直接證據** | 全域 B 提高原品質分數 >0.50 的選入量，選入 463 框只含 85 個正例。A 選入 77 框含 48 正例。固定偵測集合有 76 張改變，有序序列有 92 張改變，含 16 張僅順序變更。B 在此處找到 19 個原漏檢但失去 7 個原命中。狹窄尾部有局部收益，跨全體候選排序與高 IoU 仍退步 |
| **間接線索** | Fit 只含 1,055 正例與 7,000 負例（13.10% 正例），Dev 全量為 1.59%。三臂共用抽樣與既定 fit-only 類別權重，可能影響分數偏移及各臂遷移，但共通基準已有控制，無法將 B−A 單歸咎於不平衡。512 維與 1,055 正例支持過度擬合的可能性。B/C 迭代 114／112，A 為 12，皆低於 500 的上限，迭代數不證明過擬合或訓練失敗 |
| **未驗證** | ZIP 無 fit 分數、逐框 dev 分數、索引或 embedding，無法重建 fit/dev gap、極端 z-score、分數飽和、確切候選級交集，或將全域跌幅拆成 ROI 項與原十項帶來的改變。裁切上下文、黑色 Padding、原 512→224 的紋理流失、ImageNet 領域差異，以及 LR 表達能力都沒有獨立對照 |
| **反證與適用範圍** | 「ROI 訊號完全沒有辨識資訊」不符合 C 的 ROC-AUC 0.6851 及 B 的低預算尾部增益。「只因歷史 baseline 重現失敗」「全部由容易背景驅動」「已改善高 IoU」「只是純排序變化」各有反證。證據支持停止**這個凍結特徵、取樣、LR 與全域混合的組合**；目前無法區分哪個設定造成全域失敗 |

## 雙軌 Pilot 判定

| 條件 | 結果 |
| --- | --- |
| 共同護欄 | **PASS**。Overall Recall +3.085 pp、Small Recall +2.069 pp，均未觸及退步上限 |
| 路徑 A｜全域品質 | **FAIL**。需 Candidate AP +0.020 及 CI 下界 >0。實際 −0.151177，CI 全負 |
| 路徑 B｜低信心救援 | **FAIL**。60 正例、140 背景、11 Small 皆達最低要求。5% 背景預算多 6 真命中，數學上恰為 +10 pp。原 v1 浮點相減為 `0.09999999999999999`，嚴格程式比較亦低於門檻。即使用精確分數比較，1,000 次抽樣的 CI 仍跨 0，判決不變 |
| 路徑 B｜定位品質 | **FAIL**。313 個高 IoU 正例足夠。ΔAP −0.094691，95% CI [−0.139441, −0.060602]，全域 Candidate AP 跌幅也超出可容許 0.010 |
| 回退分支 | **RESEARCH_VALUE**。已達最低樣本且 5% 背景預算的命中率上升，所以走原 `low_improved` 回退。沒有任一通過路徑。固定操作點的描述性收益保留，不改判定 |

![原預登記配對區間及各尺寸命中轉移](roi-pilot-intervals.svg)

```mermaid
flowchart TD
  S["歷史 LR 重現及三臂來源核對"] --> T["全量 Candidate AP 與高 IoU 排序下降"]
  S --> U["固定背景預算的低信心尾部多命中"]
  U --> R["配對 CI 跨 0｜保留局部研究價值"]
  T --> X["停止全域 ROI 融合"]
  R --> Z["先核對私有 Cache，再決定是否追加診斷"]
  classDef proof fill:#e2e7ec,stroke:#70859a,color:#283741;
  classDef warn fill:#eae1d9,stroke:#a88873,color:#283741;
  class S,U,R proof;
  class T,X,Z warn;
```

## 資料缺口與補件

| 優先 | 項目與位置（相對於私有 `MyDrive/RSNA_Project`） | 影響與最小取得方式 |
| --- | --- | --- |
| A｜目前無法存取 | 原 v1 Run `E6/roi-quality/e6-roi-quality-pilot-v1/features/index.json` 與 `features/batch-00000.npy`～`batch-00478.npy` | 要獨立核對候選、Embedding、標籤、實際 Scaler 列分布，需直接從 Drive 讀驗或將原件打私有 ZIP。FP32 矩陣約 60 MiB。Smoke 的原件為同 Run `smoke/batch-00000.npy` |
| A｜目前無法存取 | `E7/learned-quality/e7-quality-pilot-v1.2/quality_{fit,dev}/predictions.jsonl` | 兩份合計 9,775,415 bytes。Manifest 已有。補件可對帳原座標及標籤。利用凍結 LR 和已驗完整 Cache 做 CPU 分數重建，便可補 fit/dev 差異、分數分布、完整 ROC 曲線與逐框 gain/loss |
| B｜未獨立驗證 | `dataset_cache/stage2_yolo512_seed42_v1.{zip,json}` | 若需查裁切、裁邊與局部影像品質，先從原快取查少量有鍵可驗的樣本與來源回執。只補 ROC 或 fit/dev 分析時不需要整包 |
| B｜未保存於匯出包 | 實際執行的 Colab Notebook 副本或原工具下載收據 | 若需確認實際 Notebook 位元，請提供使用的副本或其 SHA-256。分析程式與設定身分已核對 |

ROI cache 原件可用來重算分數，無需再提取嵌入。候選層級的精確 ROC 曲線及 fit/dev 診斷圖維持 Pending。v1 的 PR 是已保存的 101 點精度包絡線，不能還原精確 ROC。可先用公開圖與資料表準備報告，樣本級因果解釋仍待補件。

## 研究與競賽雙軌決策

| 優先 | 後續方案與可重用產物 | 核准後的對照、成功與停止 |
| --- | --- | --- |
| **1 · 獨立 TTA 一致性 Pilot** | 以原 E1、同圖座標及固定原操作點作對照。先僅做水平翻轉與框座標逆映射，量化候選「穩定度」對真／假框、背景、Small 與高 IoU 的額外分離。這是對原候選增加觀測訊號，和過去 WBF／候選並集不同。過往冠軍／第 18 名的增強經驗為間接支持，穩定背景誤報是具體反證風險。估準備與 CPU 30–60 分鐘，另一次 T4 前向時間待確認 | 事前固定 Train-only 或經批准的 E1 Calibration 診斷切分、逆映射及 IoU 關聯。比較原 confidence 對加入一致性診斷，保留同框對照。具低預算真命中或高 IoU 的獨立分離，才提正式固定策略。若穩定度同時支持大量背景或沒有高 IoU 增益，停止。後續仍需既有 Go／Conditional Go、Holdout 另審及兩次自主提交額度管理 |
| **2 · 凍結 ROI 的選擇性驗證（條件式）** | 優先補齊 Cache 後做 CPU 唯讀分數重建，檢查 B 的 5% 尾部新增命中、A 原命中被取代、不同患者群的排名，以及 FP 代價。無新模型或 GPU。估 CPU 5–15 分鐘，另計私有原件傳輸。若找到來源可靠且窄區間可複驗的訊號，才審查保留原 A 輸出、限制只介入低信心候選的單臂方案 | 先固定原 A、B 與 5% 診斷預算。無穩定尾部訊號或核心 +10 pp 的配對下界仍跨 0，停下。已用的 quality-dev 保留為探索集。若後續擬合、PCA 或調參，只在合法 Train-only fit 訓練，並以未參與決策的 detector-unseen 資料確認，再另案申請 E1 評估 |

**不追加全域 ROI 擬合、LightGBM、MLP 或 ROI CNN。** 缺少 fit/dev 及逐框證據，正則化與降維只能列待測解釋。**IoU-aware Confidence 保留為獨立競賽候選**，考慮在證明有新定位訊號後，再以同候選比較多 IoU 頭與原信心。現行 YOLOv8 已有 Task-Aligned Assignment、IoU 相關分類軟標籤、CIoU／DFL，因此短期 Fine-tuning 需證明增量。本輪 ROI 高 IoU 結果反對使用這組凍結特徵直接啟動。**E2／E4-HNM** 的 35／43／58 獨有命中與 E4-H 的 89 個獨有 GT（33 Small）保留，Oracle 顯示空間而非可部署效果。A/B 差異框、E2 與 E4 的新 ROI 特徵需合法來源並重新提取，本輪尚無足夠新訊號支持。P2、小錨點及 Segmentation 屬有不同機制的較長期候選，現有 232 個已有合格框的瓶頸讓品質篩選調查更直接。 [競賽與文獻證據](competition-methods.md) · [四方向既有結果](README.md)

現行 Soft-NMS Balanced／Score-oriented、Private／Public Best 定位維持。下一個研究提案優先採單次 TTA 一致性驗證，屬待使用者核准的獨立試驗。保留兩次自主 Kaggle 額度與最後兩小時結案，E6 尚未結案。

## 可重現性

在 repo 根目錄用 `python -m results.E6.accept_roi_pilot <原結果ZIP> <原v1工具ZIP> <原E7驗收ZIP> <輸出目錄>`。入口只讀取原 ZIP、重建預登記判定、匯出去識別化彙總與四張圖。圖表只用正式摘要及原 E7 的影像／候選計數。 [驗收與產圖程式](accept_roi_pilot.py)

## Visualization Acceptance

| 項目 | 判定 | 證據與限制 |
| --- | --- | --- |
| 必要圖表 | PARTIAL | 四張正式 SVG 與一張因果證據流程已嵌入。精確 ROC、fit/dev 分數與候選分布的實際圖仍待私有資料 |
| 視覺一致性 | PASS | 繁中、莫蘭迪、跨圖 A／B／C 識別及一致分母 |
| 數值一致性 | PASS | 已呈現的數值由通過雜湊檢查的正式摘要生成 |
| 可重現性 | PASS | 同一 ZIP 與公開統計，離線確定性重繪 |
| 實際渲染 | PASS | Edge 實際渲染四張 SVG 與 Mermaid 證據流程 |
| 排版／重疊 | PASS | 840／420 px 版面及 SVG 文字邊界核對 |
| GitHub Markdown 嵌入 | PARTIAL | 嵌圖語法與路徑已驗證，未登入的遠端頁面渲染待確認 |
| 圖表連結 | PASS | 候選與正式結果圖均以 repo 相對路徑引用 |
| 里程碑與比較 | PASS | ROI 結果已同步，既有排行榜與歷史資料保留 |
| 隱私 | PASS | 僅公開彙總及來源雜湊，逐框、係數、索引、原圖及私有回執留存私有 |
| 真實進度視覺化 | PASS | T4 原日誌的批次列數、耗時與資源取樣有回執。原 v1 的 Drive 使用量未單列 |
| 未完成與不可驗項目 | PARTIAL | 待補件及獨立查驗範圍已列於上方，尚無 E1 Transfer 分數 |
