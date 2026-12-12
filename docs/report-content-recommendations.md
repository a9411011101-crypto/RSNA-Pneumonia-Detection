# 報告內容建議｜RSNA 肺炎偵測研究

以已合併的研究基準 ef3c43cf269dfd779778421e18bb0929373da5e8 規劃。四份報告共用同一套證據與圖表。本文安排內容、頁面與驗收；研究數據、論點與文獻詳見[組員報告指南](report-guide.md)，正式原件見[交付清單](final-colab-runbook.md#正式-intake-接收清單)。

## 1．四份報告的定位

| 交付 | 對象 | 建議篇幅 | 主線與深度 |
| --- | --- | --- | --- |
| Checkpoint 3 | 課堂進度審閱者 | 接續新增 8–12 頁 | 後期實驗、方向調整、正負結果與最終選擇。參數只列會影響比較的項目。 |
| 期末 Word | 教授及助教 | 約 30–45 頁，依課程格式 | 完整研究故事、對照、數據、方法公式、限制及附錄；作為兩份簡報的文字母稿。 |
| 教授版 | 教授 | 12 張核心＋備用附錄，10 分鐘 | 成果與研究價值，將技術細節濃縮成架構與研究亮點。 |
| 助教版 | 助教 | 10 張核心＋技術附錄，10 分鐘 | 從單張 X 光到最終框，逐步交代 YOLOv8n、T2、Soft-NMS A 與 D3，連到實作與驗證。 |

## 2．共用權威數據與口徑

| 結果 | 數據 | 適用角色及來源 |
| --- | --- | --- |
| 歷史外部基準 | E0 Historical Private **0.11762**、E1 Private **0.12297** | 歷史回報值。對照臺帳的來源標籤。 [Stage 2 權威 CSV](../results/external/current_scores.csv) |
| 歷史 D3 外部 | Public **0.07465**、Private **0.14161** | 歷史 E1 權重及 #8 提交。截止後探索性評估，無正式排名。 [最終結案](../results/E6/final-model-closure.md) |
| 歷史定位消融 | T2 **0.173769**、D3 **0.175053** RSNA-style AP | 同一 Calibration 2,668 張；D3 缺獨立 Holdout，原判定 Research Value。 [TFM-01](../results/E6/tfm01-results.md) |
| 正式 Run 與資料 | **formal-final-v1**；Train／Validation／Test **21,347／5,337／3,000** | 與歷史最佳權重分開。Validation 用於選模；Test 僅產生預測 CSV。 [Phase 7](final-colab-formal-intake.md) |
| 正式訓練 | **30 epochs**；捨入指標重算最佳第 **29** 輪；原生 YOLO mAP50 **0.37503**、mAP50–95 **0.15517**、Precision **0.40152**、Recall **0.41939** | 第 29 輪共同 Validation 的原生 YOLO 指標。 [逐輪結果口徑](final-colab-formal-intake.md#正式結果) |
| 正式最終評估 | RSNA-style AP **0.18128744**；Small／Medium／Large Recall **31.12%／63.13%／88.47%** | 共同 Validation 5,337 張；AP 用八 IoU，尺寸 Recall 用 IoU ≥ 0.50 的診斷配對。 [評分口徑](formal-research-audit-phase8b.md) |
| 正式錯誤分型 | Background **1,452**、Localization **828**、Duplicate **348**，另 Other **192** | 同次 Validation 診斷；分型與正式八門檻 AP 的 TP 定義不同。 [Phase 8B](formal-research-audit-phase8b.md) |
| 正式 Test 匯出 | **2,310 框、1,982 張空白** | 3,000 張無公開標註 Test，正式新權重的 CSV 未提交 Kaggle。 [最終權威數據](final-delivery-phase9.md#最終權威數據) |

同一張比較表須有一致的資料角色與指標。歷史 Calibration AP、正式全 Validation AP 和 Kaggle 分數各自呈現。保留 Official Metric Parity INCONCLUSIVE、D3 缺獨立 Holdout、Validation 參與選模、自然人級隔離及異 ID 重複未驗、FAST_RESUME 來源假設、optimizer／RNG 未獨立查核、無位元級重現及全量逐影像 AP 重算證據。若日後收到新外部回執，另列日期、來源、Run、權重和 CSV 身分。

## 3．Checkpoint 3｜後期進度

保留 Checkpoint 1、2 原有內容，接續新增**至少 5 頁**後期研究進度，建議新增 8–12 頁。依既有 Checkpoint 2 紀錄，當時涵蓋 E0–E4，E5／E6 是後續規劃。新增頁以 E5、E6 實際成果、方向調整、最終選擇與正式重訓為主。Checkpoint 1、2 原件比對及實際接續處、版面與頁碼仍待人工確認。下表保留原有十個內容主題，實際頁次依後面的配置合併。 [Checkpoint 2 證據](../results/E4/checkpoint-2.md)

| 順序 | 內容與呈現 | 建議證據 |
| --- | --- | --- |
| 1．後續進度 | 用圖 A 標出 E5 至最終交付，補充已完成與待人工驗收。 | [里程碑](research-milestones.md) |
| 2．原計畫與實際差異 | 列原假設、調整原因、進退決策及停止範圍。 | [決策導覽](E3-E6-research-decision-review.md) |
| 3．E5 分類與融合 | 先說想降低背景誤判，再述分類輸出與偵測成果的差異。 | [E5 結果](../results/E5/README.md) |
| 4．E6 整合最佳化 | 簡列各代表對照、正負證據及保留原因。 | [實驗矩陣](experiment-matrix.md) |
| 5．TTA、T1、T2、D3 | 分別說固定分數位移、跨視角一致性與定位修正。 | [TTA 結果](../results/E6/tta-external-closure.md) · [D3 結果](../results/E6/tfm01-results.md) |
| 6．最終選擇 | 用流程圖 E 說明選擇，保留 D3 的原研究判定。 | [Freeze](../results/E6/final-model-closure.md) |
| 7．歷史外部成績 | 用同口徑 Public／Private 圖比較，註明賽後狀態。 | [歷史外部圖](../results/external/stage2-historical-comparison.svg) |
| 8．正式重訓 | 列 Run、各分割數量、輪次、原生指標及最終 AP，另述 Test 輸出。 | [正式 Intake](final-colab-formal-intake.md) |
| 9．錯誤分析 | 以尺寸 Recall、三種 FP 與 Other 說明實際權衡。 | [Phase 8B](formal-research-audit-phase8b.md) |
| 10．結論與建議 | 摘錄三點已觀察結論、限制與待驗方向。 | [分級建議](report-guide.md#研究結論與建議) |

### 課程要求與新增頁次對照

| 老師指定項目 | 既有內容及本次補強 |
| --- | --- |
| 延續 Checkpoint 1、2，新增至少 5 頁 | 原規劃已保留銜接；補上最低頁數及新增 P1–P12 的配置。 |
| 實作方法 | 原第 5、6 項涵蓋後處理與最終方法；P3 補前處理、架構、Loss Function、Optimizer、Scheduler 與訓練策略，P6／P7 接模型資料流與關鍵實作。 |
| 與 Checkpoint 2 的差異 | 原第 1、2 項保留，P1 並列 E0–E4 既有範圍及 E5／E6 從規劃到完成的差異。 |
| 實驗結果比較及設定 | 原第 3、4、8、9 項保留，P4／P5／P8／P10 列資料角色、對照、操作點與指標。 |
| Leaderboard 名次或分數及實際截圖 | 原第 7 項保留，P9 補歷史成績表、私有截圖位置與使用限制。 |
| 未來一週簡單測試與時程表 | P11 補七日交付驗證，只用現有產物。 |
| Checkpoint 3 前的小組細項分工 | P12 補四人規劃及驗收責任，保留實際工作與比例待確認。 |

### 建議新增頁次與素材配置

以下 P1–P12 只計新增頁。若合併相關頁，仍須達至少 5 頁並保留各項要求的對應位置。

| 頁次 | 主要內容 | 建議圖表 | GitHub 權威來源 |
| --- | --- | --- | --- |
| P1 與 Checkpoint 2 的差異 | 原第 2 項。摘要前期 E0–E4 的基準，重點寫 E5／E6 從規劃到實作與決策的差異。 | 當時規劃／實際執行／決策對照表 | [Checkpoint 2 紀錄](../results/E4/checkpoint-2.md) · [決策導覽](E3-E6-research-decision-review.md) |
| P2 研究進度與演變 | 原第 1 項。後期路線圖另標正式 E7（R1 重疊抑制、R2 Soft-NMS／Learned Quality），再接 E6 的整合與延伸探索。前期細節沿用原報告。 | [研究演變圖](figures/a-research-evolution.svg) | [研究里程碑](research-milestones.md) · [正式實驗編號與決策](experiment-matrix.md) |
| P3 實作方法與訓練策略 | DICOM 灰階、512×512、YOLO 標註及 YOLOv8n。交代 Box／Classification／DFL Loss、AdamW、初始 LR 0.002、線性排程、warmup、batch 32、seed 42、30 epochs 與 checkpoint 選擇。 | [訓練架構](figures/c-training-architecture.svg)＋設定表 | [Final Freeze](../results/E6/final-model-freeze.json) · [正式 Intake](final-colab-formal-intake.md) |
| P4 E5 分類器與融合實驗 | 原第 3 項。說明分類輔助偵測的目的、對照設定和限制。 | E5 融合比較表，標註資料角色 | [E5 結果與圖表](../results/E5/README.md) |
| P5 E6 整合與延伸實驗 | 原第 4 項。挑代表性對照，說明局部收益、負結果與停止理由。候選品質（ROI／Multi-IoU／LPQ-01）、背景 Gate 與解析度、FE-SHIFT／FE-SMALL 各可濃縮成一列，沿用原判定。 | 代表性方法／對照／判定表 | [實驗矩陣](experiment-matrix.md) · [背景 Gate 結果](../results/E6/e5-background-gate-calibration.md) |
| P6 最終模型架構 | 原第 6 項。呈現 YOLOv8n → T2 → Soft-NMS A → D3 → CSV，交代選擇理由。 | [流程圖 E](figures/e-final-pipeline.svg) | [最終模型結案](../results/E6/final-model-closure.md) |
| P7 最終方法的重要實作 | 原第 5 項。用短流程或程式片段，解釋 T1 對照、T2 配對計分、Soft-NMS A 衰減與 D3 適用條件。 | 配對 → 計分 → 衰減 → 定位的標註圖或短程式 | [方法稽核](formal-research-audit-phase8b.md) · [D3 消融](../results/E6/tfm01-results.md) |
| P8 實驗結果整體比較 | 原第 3、4、9 項。各組列基準、設定、指標與限制，Calibration、Holdout 與正式 Validation 分開。 | 分切分比較表及[歷史定位比較圖](../results/E6/tfm01-position-evidence.svg) | [歷史與正式權威數據](final-delivery-phase9.md#最終權威數據) · [TTA 結果](../results/E6/tta-external-results.md) |
| P9 Kaggle Leaderboard 成果 | 原第 7 項。呈現歷史分數與賽後狀態；放經授權的實際成績截圖。 | 下方歷史比較表、私有原始截圖及[歷史外部成果圖](../results/external/stage2-historical-comparison.svg) | [成績 CSV](../results/external/current_scores.csv) · [截圖回執](../results/E6/final-stage2-external-score.json) |
| P10 正式重訓與研究發現 | 原第 8–10 項。列正式 AP、尺寸／錯誤發現與限制。 | [訓練曲線及 IoU 圖](../results/E6/formal-final-v1/performance.png) · [尺寸 Recall](../results/E6/formal-final-v1/size-recall.png) | [正式結果與錯誤分型](final-colab-formal-intake.md#正式結果) |
| P11 未來一週時程規劃 | 以已完成的研究為起點，按天安排報告與既有成果驗證。 | 下方 Day 1–7 時程表 | [正式交付驗收](final-delivery-phase9.md#三方一致性與交付驗收) |
| P12 小組細項分工 | 按下表規劃，定稿前填入組員確認的 Checkpoint 3 前實際貢獻。 | 下方分工表與成果證據欄 | [實驗矩陣](experiment-matrix.md) · [紙本證據包](report-guide.md)。實際個人產出由組員補來源。 |

### P9｜Leaderboard 成績與截圖

| 歷史提交 | Public | Private | 證據身分 |
| --- | ---: | ---: | --- |
| E0 Historical | 0.05952 | 0.11762 | 歷史回報 |
| E1 | 0.07936 | 0.12297 | 歷史回報 |
| T2 | 0.06423 | 0.14064 | 歷史賽後提交 |
| D3 | 0.07465 | 0.14161 | 歷史賽後提交 |

P9 取用 T1／D3 實際合併截圖，原件位於私有收件 **_inbox/E6/final-stage2-pair-v1/kaggle-final-pair-original.png**。取用前確認展示權限，檢查檔名、分數、賽後狀態與隱私。歷史成果圖可輔助比較，實際畫面用於課程截圖要求。D3 Private **0.14161** 屬歷史提交，無正式競賽排名。正式重訓共同 Validation RSNA-style AP **0.18128744** 列於 P10，該 Run 的 Test CSV 未提交 Kaggle。 [權威成績 CSV](../results/external/current_scores.csv) · [截圖位置與 SHA 回執](../results/E6/final-stage2-external-score.json) · [正式權威數據](final-delivery-phase9.md)

### P11｜未來一週時程

| 時程 | 工作項目 | 預期成果 |
| --- | --- | --- |
| Day 1 | 研究資料與實驗成果整理 | 完整實驗比較表、共用圖表素材 |
| Day 2 | Checkpoint 3 內容整合 | 完成新增研究進度與組員分工 |
| Day 3 | 期末 Word 報告撰寫 | 完成研究方法與實驗結果章節 |
| Day 4 | 研究分析與文獻整理 | 完成研究反思、限制及改善建議 |
| Day 5 | 教授版與助教版簡報製作 | 完成兩版成果及技術簡報 |
| Day 6 | 成果驗證與技術問答準備 | 確認 Colab、模型輸出、數據及程式說明 |
| Day 7 | 小組報告演練與內容修正 | 完成計時演練及報告一致性確認 |

研究實驗與正式重訓已完成。簡單測試限既有成果展示、Colab 開啟權限、Notebook 輸出、CSV 欄位／PredictionString／空白列格式及報告數值一致性。本週無新 GPU 訓練或 Kaggle 提交安排。

### P12｜Checkpoint 3 前小組細項分工

下表為四人均分建議，各 **25%**。所有細項與預期產出均為待確認的分工框架。須由組員逐項回填 Checkpoint 3 之前實際完成的工作、產物及貢獻比例。

| 組員／建議比例 | 八項工作細項 | 研究產出 | 四份報告負責內容 | 驗收責任 |
| --- | --- | --- | --- | --- |
| A／25% | ① DICOM 解碼 ② 灰階縮放 ③ YOLO 標註轉換 ④ 資料切分 ⑤ E0 基準整理 ⑥ E1 訓練配置 ⑦ E2 容量對照 ⑧ Loss／Optimizer／Scheduler 說明 | 前處理示意、E0–E2 比較與訓練設定表 | Checkpoint 3 P3；Word 資料與基準；教授版 P3；助教版 P4 | 核對尺寸、標註、切分、訓練參數及原生 YOLO 指標。 |
| B／25% | ① E3 Confidence ② NMS ③ E4-R 對照 ④ E4-H 的 HNM ⑤ E5 分類器 ⑥ 分類輸出角色 ⑦ E5 模型融合 ⑧ FP／召回差異 | E3–E5 門檻與對照摘要、融合比較 | Checkpoint 3 P4、P8 的 E3–E5；Word 歷程與融合；教授版 P5；助教版 E3–E5 附錄 | 核對操作點、切分、誤判與負結果。 |
| C／25% | ① E6 代表性對照 ② TTA 雙視角 ③ 翻轉逆映射 ④ IoU 配對 ⑤ T1／T2 分數 ⑥ Soft-NMS A ⑦ D3 中點及回退 ⑧ 最終流程與核心程式 | 最終流程、消融及核心實作說明 | Checkpoint 3 P5–P7；Word 最終模型；教授版 P6–P7；助教版 P3、P5–P9 | 核對公式、流程、門檻、原生座標及 Freeze。 |
| D／25% | ① RSNA 評估機制 ② 尺寸 Recall ③ 錯誤分型 ④ Leaderboard 截圖及歷史分數 ⑤ 正式重訓結果 ⑥ CSV 格式及輸出數 ⑦ 權重／Run／SHA ⑧ Colab 續跑與展示限制 | 正式與歷史分數表、錯誤摘要、截圖與重現證據索引 | Checkpoint 3 P9–P10；Word 結果與可靠性；教授版 P8–P11；助教版 P9 驗證及 P10 | 核對分數歸屬、截圖權限、CSV 及私有產物身分。 |

### Checkpoint 3 專屬驗收清單

- [ ] 比對 Checkpoint 1、2 原件，確認原內容保留、銜接及新增至少 5 頁。
- [ ] 交代與 Checkpoint 2 的差異、E5／E6 實際成果及最終選擇理由。
- [ ] 核對前處理、模型架構、Loss、Optimizer、Scheduler、訓練策略及重要實作。
- [ ] 保留適用的對照、實驗設定、資料角色、比較圖表與限制。
- [ ] 附歷史成績比較表與已獲展示許可的實際 Kaggle 截圖，核對歷史分數和正式 Validation AP 歸屬。
- [ ] 確認一週簡單驗證與交付時程，逐項回填組員在 Checkpoint 3 前的實際工作、產物、驗收責任及比例。

## 4．期末 Word｜學術研究正文

### Week 17 正式繳交規定

- **截止時間：2026-12-28 23:59。**
- 每組繳交 **一份 .docx**，上傳至 **E-Learning**。
- 整合截至 Checkpoint 3 的所有專案實作與實驗成果。口頭報告後仍可補充內容，請將補充統整至最終繳交版。
- GitHub 連結為選填。建議在 Word 保留本組的研究成果入口，方便追溯實驗證據。 [研究成果入口](../README.md)

約 30–45 頁，依課程格式調整。每個 E0–E6 小節使用同一模板：研究問題及假設 → 對照及控制變因 → 方法與實作 → 結果 → 討論 → 決策。交代負向結果如何排除或限縮假設。正式報告與兩份簡報共用同一組圖號對照。

| 章節 | 內容、圖表與來源 |
| --- | --- |
| 封面、摘要、目錄 | 摘要分別陳述問題、方法、歷史外部結果、正式內部結果及主要限制。用[共用數據表](#2共用權威數據與口徑)檢查成績歸屬。 |
| 第一章 緒論 | 說明肺部陰影定位與小病灶瓶頸、研究問題及貢獻。採[圖 A](figures/a-research-evolution.svg)與[診斷證據](../results/E6/competition-methods.md)。 |
| 第二章 文獻探討 | 依[文獻對照](report-guide.md#文獻與論點)連到偵測、IoU 定位品質與 TTA。說明文獻只支援設計動機的範圍。 |
| 第三章 資料集與研究方法 | 說明 DICOM、512 前處理、YOLO 標籤、共同切分與角色、配對及八門檻。採[圖 B](figures/b-data-isolation.svg)及[評分契約](rsna-ap.md)。 |
| 第四章 實驗設計與研究歷程 | E0／E1 基準與訓練、E2 容量、E3 置信與抑制、E4 HNM、E5 融合、E6 整合。於本章依[實驗矩陣](experiment-matrix.md)標記 E7-R1、E7-R2（含 Soft-NMS A／B、Learned Quality 與 E1 Transfer），並註明 E7-R3 未啟動。採[圖 D](figures/d-research-decisions.svg)保留停止與例外。 |
| 第五章 最終模型架構 | YOLOv8n 前處理、訓練與 best.pt、雙視角、翻轉還原、IoU 貪婪配對、T2、Soft-NMS A、D3、原生座標與 CSV。附核心公式、重要函式位置與驗證。 [圖 E](figures/e-final-pipeline.svg) · [Freeze](../results/E6/final-model-freeze.json) |
| 第六章 實驗結果與討論 | 分列同切分對照、歷史外部、正式重訓。補尺寸 Recall、錯誤分型與 D3 消融；以既有討論段落解釋 E7 的抑制／召回取捨及品質模型轉移限制，並連到 E6 後期品質、解析度與最後雙軌的去留。僅採用的元件列入最終模型。 [E7 決策](../results/E7/decision-review.md) · [實驗矩陣](experiment-matrix.md) · [Phase 7](final-colab-formal-intake.md) · [TFM-01](../results/E6/tfm01-results.md) |
| 第七章 研究反思、可靠性與限制 | 以實際遇到的問題、原因分析、處置、證據及剩餘限制串起研究反思。 [圖 F](figures/f-reproducibility-delivery.svg) · [Phase 8B](formal-research-audit-phase8b.md) |
| 第八章 結論與建議 | 將[既有九項分級建議](report-guide.md#研究結論與建議)各寫為「發現／數據與實驗／改善方向／條件／未來驗證」，保留停止規則及尚未驗證標記。 |
| 第九章 組員分工與個別貢獻 | 分開記載實際完成的研究工作、個別貢獻及報告分工，逐項由組員確認。 |
| 參考文獻與附錄 | 原始文獻與既有引用表對照；附超參數、完整表、案例取用條件、核心函式及產物指紋。 [文獻證據](../results/E6/competition-methods.md) · [交付指紋](final-colab-formal-intake.md) |

### 老師要求與 Word 章節對照

| 老師指定內容 | 對應章節與交付重點 |
| --- | --- |
| 任務介紹 | 第一章。說明胸部 X 光肺部陰影偵測的任務、資料與研究問題。 |
| 資料範例、資料前處理 | 第三章。以可追溯範例說明原始資料、標註及轉換。 |
| 模型架構、訓練方式 | 第三、四、五章。交代切分、對照與訓練，說明最終流程與 checkpoint。 |
| 參考資源連結 | 第二章與參考文獻。將文獻、資料及評分規則的連結放在對應論點旁；GitHub 為選填的成果入口。 |
| 實驗成果、圖表比較、主要發現 | 第四、六、八章。保留正負結果、比較口徑與可支持的結論。 |
| 研究反思、方法限制 | 第七章。說明問題、原因與採取的處置，分列已驗證與尚未解決的部分。 |
| 未來改善方向 | 第八章。從既有九項建議整理改善方向、適用條件與驗證設計。 |
| 個別貢獻 | 第九章。經組員確認後列實際工作、研究貢獻、章節責任與比例。 |

### 第三章｜資料範例

| 範例 | 呈現重點 |
| --- | --- |
| 原始 DICOM 與正負樣本 | 說明來源、影像角色與原始尺寸。以經授權、去識別的正負樣本說明有標註框及無標註框；負例說明其標註類別。 |
| Ground Truth 與前處理結果 | 並排展示原始影像與 512×512 結果，標明 GT 座標系、縮放方式及資料切分。 |
| YOLO 標註 | 示範類別、正規化中心點、寬高；無框影像對應空標註。 |
| 模型輸出與 PredictionString | 並排展示分數與框，以及投影回原始座標後的 `score x y width height`；說明多框串接與空白預測。 |

優先以同一個可追溯的 Validation 範例串起 GT、前處理及模型輸出。示範 PredictionString 時註明是格式示範或正式 Test 匯出，兩者的資料角色分開。真實影像、標註與模型輸出須先確認展示權限並去識別。無授權原件時可用明標「合成示意」的流程與格式範例。 [資料隔離](reproducibility.md) · [最終架構](figures/e-final-pipeline.svg) · [正式產物驗收](final-colab-formal-intake.md)

### 第七章｜研究反思、可靠性與限制

每段按「實際問題 → 原因或待驗假設 → 已採取的處置 → 實驗證據 → 尚未解決的限制」寫作。已完成的處置與未來建議分開。

| 實際問題 | 原因、處置、證據與剩餘限制 |
| --- | --- |
| 內外部評估差異 | 歷史 TTA 的內部 Holdout AP 下降而外部 Private 上升。分開報告資料角色，保留既有研究判定；外部 Test 缺 GT 與機制對照，成績差異原因未確定。 [TTA 外部結案](../results/E6/tta-external-closure.md) |
| 小病灶與背景誤判 | Calibration 的 337 個 Small GT 有 232 個已具合格定位框但入場信心不足。背景影響另按逐圖分母診斷，候選覆蓋與實際召回、FP 數與 AP 影響分列。 [小病灶診斷](../results/E6/competition-methods.md) · [背景 AP 診斷](../results/E6/background-ap-diagnostic.md) |
| 分類器融合 | E5 分類器提供影像層級訊號，與框層判斷分開驗證。固定 E5-B 背景抑制相對 TTA 僅 +0.000587 AP，未達原門檻。 [E5 結果](../results/E5/README.md) · [固定 Gate](../results/E6/e5-background-gate-calibration.md) |
| ROI 泛化與解析度 | Train-only ROI 代理實驗中全量 Candidate AP 下降，固定操作點 RSNA-style AP 則上升，保留 Research Value 及未驗證的遷移限制。固定 E1 解析度對照維持 No-Go，僅適用該設定。 [ROI](../results/E6/roi-pilot-results.md) · [解析度對照](../results/E6/resolution-pilot-results.md) |
| 評估器與資料隔離 | 分列原生 mAP 與八門檻 RSNA-style AP、雙空影像分母及配對限制。Official Metric Parity 維持 INCONCLUSIVE。共同 Validation 參與選模，D3 無獨立 Holdout，自然人層級及異 ID 重複影像未獨立確認。 [Phase 8B](formal-research-audit-phase8b.md) |
| Colab 中斷、斷點續訓與封裝 | 日誌支持第 28 至 30 輪續訓；FAST_RESUME 命中 209 批，依賴原始來源未變更，optimizer／RNG 未獨立核對。Smoke 的日誌競態以固定快照封裝處理，正式 ZIP 已核對 Manifest、CRC 與 SHA。 [Smoke 驗收](final-colab-smoke-acceptance.md) · [正式 Intake](final-colab-formal-intake.md) |

### 第九章｜組員分工與個別貢獻

四人均分時可暫用每人 **25%** 作為規劃。以下各欄由組員按實際成果填寫，附可追溯的實驗、提交紀錄或產物，並共同確認比例合計 100%。

| 組員 | 主要研究方向 | 實際完成工作 | 個別研究貢獻與證據 | 報告負責章節 | 貢獻比例 |
| --- | --- | --- | --- | --- | --- | --- |
| 組員 1（姓名待填） | 待確認 | 待確認 | 待確認 | 待確認 | 暫列 25% |
| 組員 2（姓名待填） | 待確認 | 待確認 | 待確認 | 待確認 | 暫列 25% |
| 組員 3（姓名待填） | 待確認 | 待確認 | 待確認 | 待確認 | 暫列 25% |
| 組員 4（姓名待填） | 待確認 | 待確認 | 待確認 | 待確認 | 暫列 25% |

## 5．教授版期末簡報｜成果導向

| 頁 | 時間（秒） | 講述與配置 |
| --- | ---: | --- |
| P1 封面 | 10 | 題名、組員，口頭一句研究問題。 |
| P2 研究動機與目標 | 35 | 陰影定位及小病灶瓶頸，用[問題分解](../results/E6/competition-methods.md)一句帶出三個研究方向。 |
| P3 Baseline 與研究問題 | 35 | 歷史 E0／E1、同切分 mAP 與對照假設。 [基準比較](../results/E1/E1_analysis_summary.md) |
| P4 完整研究演進 | 45 | 用[圖 A](figures/a-research-evolution.svg)標出轉折與探索停止點。 |
| P5 關鍵實驗與研究發現 | 65 | 三個證據卡，訓練／分類輔助／融合取捨，兼報負結果。可用 E7 Soft-NMS A／B 的抑制與召回取捨作代表，取代其中一個例子。 [實驗矩陣](experiment-matrix.md) · [Soft-NMS 共同 Holdout](../results/E7/round2/soft-nms-dual-holdout.md) |
| P6 最終模型架構 | 50 | 放[圖 E](figures/e-final-pipeline.svg)，口頭說明雙視角、分數、篩框與位置。 |
| P7 研究亮點：TTA 與 D3 | 60 | 並排呈現 TTA 角色與 D3 同切分定位消融。 [D3 定位圖](../results/E6/tfm01-position-evidence.svg) |
| P8 歷史外部成績比較 | 70 | 用[Stage 2 成果圖](../results/external/stage2-historical-comparison.svg)突出 D3，腳註舊權重、截止後。 |
| P9 正式重訓成果 | 50 | 以 Run、YOLO、RSNA-style AP 三欄說明，列計分資料角色。 [Phase 7](final-colab-formal-intake.md) |
| P10 偵測案例與錯誤分析 | 55 | 尺寸 Recall 與 FP 並排。案例限已授權且去識別，否則使用明標的合成示意。 [Phase 8B](formal-research-audit-phase8b.md) |
| P11 研究貢獻與限制 | 35 | 固定對照、錯誤分解、流程可追溯；交代選模 Validation 與外部限制。 [限制](final-delivery-phase9.md#三方一致性與交付驗收) |
| P12 結論與改善建議 | 20 | 一句已觀察結論與一項待驗提案。 [分級建議](report-guide.md#研究結論與建議) |

正式講述 **530 秒（8 分 50 秒）**，保留 **70 秒**。核心頁採成果視覺與簡短結論。備用附錄依序放完整外部成績、文獻比較、決策、TTA／D3 消融、正式訓練參數、錯誤分析、限制與建議。問答先準備外部與正式 Run 分數為何分列，再準備 D3 原判定及模型取捨。 [問答證據](final-delivery-phase9.md)

## 6．助教版期末簡報｜最終模型方法導向

| 頁 | 時間（秒） | 講述與配置 |
| --- | ---: | --- |
| P1 封面 | 10 | 題名與單張影像到最終框的主線。 |
| P2 任務定義與最終模型選擇 | 40 | 定義輸入、輸出與固定選擇理由。 [最終結案](../results/E6/final-model-closure.md) |
| P3 最終模型完整架構 | 45 | 用[圖 E](figures/e-final-pipeline.svg)標出每一步操作的變數。 |
| P4 YOLOv8n 訓練與資料前處理 | 65 | 說明 DICOM → 灰階 → 512、標籤轉換、batch、切分及 checkpoint。 [架構圖 C](figures/c-training-architecture.svg) · [Phase 7](final-colab-formal-intake.md) |
| P5 TTA 雙視角、座標還原及 IoU 配對 | 65 | 同權重推論；原生工作座標用 x′ = 1024 − x − w，IoU ≥ 0.50 貪婪一對一。 [Freeze](../results/E6/final-model-freeze.json) |
| P6 T2 一致性分數、公式及範例 | 70 | T2 = 0.95s + 0.05r，r = IoU×√(min(s,q)/max(s,q))。合成例 s=q=0.60、IoU=0.80，r=0.80，T2=0.61。未匹配 r=0，位置維持。 [Phase 8B](formal-research-audit-phase8b.md) |
| P7 Soft-NMS A、衰減、門檻及範例 | 60 | 入場 >0.10、重疊 IoU >0.50 時乘 1−IoU，保留 >0.05。合成例 0.40 遇 IoU=0.60 衰減為 0.16。框座標維持，分數與保留集合可能改變。 [Freeze](../results/E6/final-model-freeze.json) |
| P8 D3 定位修正、公式與邊界 | 70 | 中心取 c′=(c原＋c翻回)/2，左上為 c′−(w/2,h/2)。兩中心 (200,200)、(220,210) 得 (210,205)。已配對且保留才移，越界回退。保留框尺寸、分數、數量及順序。 [TFM-01](../results/E6/tfm01-results.md) |
| P9 最終模型重要實作與驗證 | 60 | 左側 2–3 個短片段，右側資料流與驗收。詳見下節。 |
| P10 最終結果與方法總結 | 45 | 回扣分數、保留集合與座標，列正式 AP 與歷史外部身分。 [權威數據](final-delivery-phase9.md#最終權威數據) |

正式講述 **530 秒（8 分 50 秒）**，保留 **70 秒**。P5–P8 頁腳附實作位置及研究證據，例題明標合成。完整 E0–E6 技術、ResNet18、HNM、ROI、融合與 Loss 推導放附錄。以保存輸出說明流程，現場以講解為主。

### P9｜最終模型重要實作與驗證

| 左側：公式對應的短程式 | 右側：資料流及驗證 |
| --- | --- |
| 從私有正式 Notebook 的雙視角演算法 Cell 擷取 2–3 段，例如 T2 的分數計算、Linear Soft-NMS 的衰減與去除、D3 midpoint 與原生邊界檢查。標記 s、q、r、IoU、原框中心及寬高。 | 原圖／翻轉候選 → 逆映射及配對 → 分數與保留集合 → D3 框 → 原生投影 → PredictionString。對應分數範圍、D3 框數及順序、座標邊界、CSV 欄位和 Validation AP。 [Phase 7](final-colab-formal-intake.md) · [Phase 8B](formal-research-audit-phase8b.md) |

公開或課堂展示前，先核對擷取版本、函式位置及授權；短片段不得帶出病患資訊或私有路徑。若製作者尚未取得正式原件，版面標「正式程式片段待擷取」。完整程式、Cell 位置與解說放附錄或問答資料。

### 助教版技術附錄與問答

依序保留 E0–E2 與 YOLOv8n 選擇、完整 YOLOv8 架構、Box／Classification／DFL Loss、完整參數與增強、資料隔離、RSNA-style AP 例題、E3–E4 NMS／HNM、E5 分類與融合、E6 其他消融、T1／T2、D3 消融限制、核心程式位置、正式重訓／權重／續訓、完整歷史外部成績。來源取自[實驗矩陣](experiment-matrix.md)、[評分契約](rsna-ap.md)、[正式 Colab 指引](final-colab-runbook.md)與[外部 CSV](../results/external/current_scores.csv)。

問答先準備整條流程、TTA、T2、Soft-NMS、D3 與 P9 程式對應，再準備 YOLO／Loss／訓練、評估分母與隔離，其餘 E0–E6 及選擇理由放延伸問答。

延伸問答備查 E7-R1／R2、Learned Quality／E1 Transfer，以及 E6 的 ROI、Multi-IoU、LPQ-01、解析度、FE-SHIFT／FE-SMALL。遇到方法選擇題，說明各方案的原判定與最終取捨，核心頁維持定版流程。 [實驗矩陣](experiment-matrix.md) · [最終模型結案](../results/E6/final-model-closure.md)

## 7．共用圖表配置

| 共用素材 | Checkpoint 3 | Word | 教授版 | 助教版 |
| --- | --- | --- | --- | --- |
| [研究演變 A](figures/a-research-evolution.svg)、[決策 D](figures/d-research-decisions.svg) | 後期進度與調整 | 緒論、歷程 | P4／P5 | 附錄 |
| [隔離 B](figures/b-data-isolation.svg)、[訓練 C](figures/c-training-architecture.svg) | 視需補充 | 資料與方法 | 附錄 | P4／附錄 |
| [Pipeline E](figures/e-final-pipeline.svg)、[D3 定位圖](../results/E6/tfm01-position-evidence.svg) | 最終選擇、TTA | 最終方法、討論 | P6／P7 | P3、P5–P8 |
| [歷史外部圖](../results/external/stage2-historical-comparison.svg) | 歷史成果 | 結果與討論 | P8 | 附錄 |
| [正式重訓曲線（Loss／YOLO，左中欄）](../results/E6/formal-final-v1/performance.png) · [學習率](../results/E6/formal-final-v1/learning-rate.png) | 正式成果 | 正式結果、重現性 | P9 | P10／附錄 |
| [八個 IoU 門檻的 RSNA-style AP（右欄）](../results/E6/formal-final-v1/performance.png) | 正式成果 | 正式結果 | P9 | P10／附錄 |
| [病灶尺寸 Recall](../results/E6/formal-final-v1/size-recall.png) · [錯誤分型數據](final-colab-formal-intake.md#正式結果) | 錯誤分析 | 正式結果 | P10 | 附錄 |
| [重現圖 F](figures/f-reproducibility-delivery.svg)、[Phase 8B](formal-research-audit-phase8b.md) | 進度附註 | 可靠性 | P11／附錄 | P9／附錄 |

上表三個正式統計圖原檔取自 formal-final-v1 的 final-intake.zip，與 Phase 7 驗收副本及 Manifest SHA-256 一致。訓練曲線與 IoU AP 為同一張原圖的不同欄位。正式錯誤分型僅有驗收表中的彙總，收件未附獨立原始圖檔。沿用莫蘭迪低飽和配色與繁體標籤，同模型維持同色。每圖附切分、指標與來源。 [圖表索引](visualization-index.md)

## 8．製作順序與一致性清單

- [ ] 取得課程格式及 Checkpoint 1、2 原件，確認頁碼、銜接位置與篇幅。
- [ ] 鎖定共用數值、引用和圖號，依研究角色標出歷史／正式 Run。
- [ ] 撰寫 Checkpoint 3 的後期進度、差異及研究決策。
- [ ] 完成 Word 全章與九項建議，保留負結果和待驗事項。
- [ ] 從 Word 擷取教授版成果頁與助教版方法頁，私有驗證 P9 片段。
- [ ] 各排練一次，逐頁核時，保留 70 秒並準備各自附錄。
- [ ] 四份文件逐一核對模型名稱、評分口徑、切分、權重、Run、頁面與引用。
- [ ] 確認病例及程式截圖授權、合成示意標記、圖表可讀、教師端權限。
- [ ] 定稿回對 [紙本證據包](report-guide.md)及[正式交付清單](final-delivery-phase9.md)。保留教師端人工驗收紀錄。
- [ ] 依 Week 17 對照表逐項確認任務介紹、資料範例、模型架構、前處理、訓練方式、參考資源連結、實驗成果、圖表比較、主要發現、研究反思、限制、未來方向及個別貢獻。
- [ ] 核對第三章七類資料範例、來源切分及展示權限，並標記合成示意。由組員確認第九章的工作、證據、章節及比例。
- [ ] 納入截至 Checkpoint 3 的實作與實驗成果，口頭報告後的新增內容併入定稿。點開參考資源連結及選填的 GitHub 成果入口。
- [ ] 每組只繳一份可正常開啟的 DOCX（.docx），於 **2026-12-28 23:59** 截止前上傳至 **E-Learning**，由組員確認上傳檔案與繳交狀態。
