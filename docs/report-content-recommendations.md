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

課程 Checkpoint 2 的公開歷史範圍為 E0–E4。交稿前取得 Checkpoint 1、2 原件確認實際接續處、版面及編號；目前標為待確認。建議以下十部分各約一頁，相關內容可合併。放期中到期末的決策理由，詳細程式、超參數、推導及稽核過程留給 Word 或附錄。 [Checkpoint 2 證據](../results/E4/checkpoint-2.md)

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

## 4．期末 Word｜學術研究正文

約 30–45 頁，依課程格式調整。每個 E0–E6 小節使用同一模板：研究問題及假設 → 對照及控制變因 → 方法與實作 → 結果 → 討論 → 決策。交代負向結果如何排除或限縮假設。正式報告與兩份簡報共用同一組圖號對照。

| 章節 | 內容、圖表與來源 |
| --- | --- |
| 封面、摘要、目錄 | 摘要分別陳述問題、方法、歷史外部結果、正式內部結果及主要限制。用[共用數據表](#2共用權威數據與口徑)檢查成績歸屬。 |
| 第一章 緒論 | 說明肺部陰影定位與小病灶瓶頸、研究問題及貢獻。採[圖 A](figures/a-research-evolution.svg)與[診斷證據](../results/E6/competition-methods.md)。 |
| 第二章 文獻探討 | 依[文獻對照](report-guide.md#文獻與論點)連到偵測、IoU 定位品質與 TTA。說明文獻只支援設計動機的範圍。 |
| 第三章 資料集與研究方法 | 說明 DICOM、512 前處理、YOLO 標籤、共同切分與角色、配對及八門檻。採[圖 B](figures/b-data-isolation.svg)及[評分契約](rsna-ap.md)。 |
| 第四章 實驗設計與研究歷程 | E0／E1 基準與訓練、E2 容量、E3 置信與抑制、E4 HNM、E5 融合、E6 整合。相關補充分支依[實驗矩陣](experiment-matrix.md)標記。採[圖 D](figures/d-research-decisions.svg)保留停止與例外。 |
| 第五章 最終模型架構 | YOLOv8n 前處理、訓練與 best.pt、雙視角、翻轉還原、IoU 貪婪配對、T2、Soft-NMS A、D3、原生座標與 CSV。附核心公式、重要函式位置與驗證。 [圖 E](figures/e-final-pipeline.svg) · [Freeze](../results/E6/final-model-freeze.json) |
| 第六章 實驗結果與討論 | 分列同切分對照、歷史外部、正式重訓。補尺寸 Recall、錯誤分型與 D3 消融。 [Phase 7](final-colab-formal-intake.md) · [TFM-01](../results/E6/tfm01-results.md) |
| 第七章 研究可靠性與限制 | 列分母、配對不確定性、隔離、版本與續跑界線。 [圖 F](figures/f-reproducibility-delivery.svg) · [Phase 8B](formal-research-audit-phase8b.md) |
| 第八章 結論與建議 | 將[既有九項分級建議](report-guide.md#研究結論與建議)各寫為「發現／數據與實驗／改善方向／條件／未來驗證」，保留停止規則及尚未驗證標記。 |
| 參考文獻與附錄 | 原始文獻與既有引用表對照；附超參數、完整表、案例取用條件、核心函式及產物指紋。 [文獻證據](../results/E6/competition-methods.md) · [交付指紋](final-colab-formal-intake.md) |

## 5．教授版期末簡報｜成果導向

| 頁 | 時間（秒） | 講述與配置 |
| --- | ---: | --- |
| P1 封面 | 10 | 題名、組員，口頭一句研究問題。 |
| P2 研究動機與目標 | 35 | 陰影定位及小病灶瓶頸，用[問題分解](../results/E6/competition-methods.md)一句帶出三個研究方向。 |
| P3 Baseline 與研究問題 | 35 | 歷史 E0／E1、同切分 mAP 與對照假設。 [基準比較](../results/E1/E1_analysis_summary.md) |
| P4 完整研究演進 | 45 | 用[圖 A](figures/a-research-evolution.svg)標出轉折與探索停止點。 |
| P5 關鍵實驗與研究發現 | 65 | 三個證據卡，訓練／分類輔助／融合取捨，兼報負結果。 [實驗矩陣](experiment-matrix.md) |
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
