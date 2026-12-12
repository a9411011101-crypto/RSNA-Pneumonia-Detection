# 視覺化索引與維護

## Phase 5＋6｜線上呈現與人工驗收

沿用 Phase 3／4 已驗收的本機 Edge 淺色、深色與 390 px 窄欄；本輪十張 SVG 位元維持定版，在隔離副本重建一致。**GitHub 線上呈現為 PARTIAL。** 專案固定版 README 匿名請求回 404，既有遠端 Git 同步證據仍有效。匿名結果不足以判斷登入後可見性；Colab GET 200 只確認入口到達，Notebook 讀取須由有權限的帳號檢查。

### 外部連結回執

[逐網址 HTTP 回執](final-link-acceptance.csv)記錄此輪 50 個網址，包括盤點時現有 Markdown 連結、固定版 README、Colab 入口。43 個回 200（含重新導向），5 個專案 GitHub 匿名請求回 404，2 個出版端點回 403。Kaggle 的 HEAD 404 以 GET 複核後回 200，但 Evaluation 頁只確認頁面身分，工具未讀出規則全文。未觀察到登入重新導向或連線逾時。出版端 403 無法區分權限或網站過濾。未確認任何網址永久失效。

內容抽查核對 IoU-Net、GFL、VarifocalNet 的 arXiv 論文身分及 Ultralytics v8.3.40 loss 原碼；HTTP 200 僅作其他連結的到達性證據。Official Metric Parity 仍為 INCONCLUSIVE。

### 登入後人工檢查

從 [README](../README.md) 依序進入 [里程碑](research-milestones.md)、[實驗總表](experiment-matrix.md)、[決策導覽](E3-E6-research-decision-review.md#現行決策導覽)、[Research Insights](research-insights.md)、[最終結案](../results/E6/final-model-closure.md)及[重現性](reproducibility.md)／[Colab Runbook](final-colab-runbook.md)，並回到本索引。使用同一 commit，桌面及窄版各查看圖片和表格；確認歷史 Mermaid 能展開、公式／符號可讀、相對圖檔與章節可開啟。從 [Notebook 入口](final-notebook.md) 確認正式、歷史及使用者 Snapshot 三者可辨識。本地靜態連結與 Edge 影像不足以結案線上查驗。

本輪未變動研究執行工具。Data Discovery & I/O、正式 Notebook 執行及 Persistent Resume 均沿用既有證據；正式 Run 與含輸出 Notebook 的驗收請見 [Intake 清單](final-colab-runbook.md#正式-intake-接收清單)。

## Phase 3｜六張權威流程圖

| 圖 | 權威檔案 | 嵌入位置與用途 |
| --- | --- | --- |
| A | [研究演變](figures/a-research-evolution.svg) | [README](../README.md#研究路線與實驗里程碑)、[里程碑](research-milestones.md)。現行概要共用一張圖，舊 Mermaid 折疊保留。 |
| B | [資料切分與隔離](figures/b-data-isolation.svg) | [重現性](reproducibility.md#資料切分與隔離)。區分已知切分與外部驗證限制。 |
| C | [模型訓練與技術架構](figures/c-training-architecture.svg) | [重現性](reproducibility.md#模型訓練與技術架構)。訓練與推論的獨立路徑及權重身分。 |
| D | [研究決策樹](figures/d-research-decisions.svg) | [決策導覽](E3-E6-research-decision-review.md#現行決策導覽)。四級決策與外部例外，其餘局部圖保留在原研究頁。 |
| E | [最終模型 Pipeline](figures/e-final-pipeline.svg) | [README](../README.md#最終模型流程)、[結案](../results/E6/final-model-closure.md#最終模型-pipeline)。同檔呈現正式順序及技術圖說。 |
| F | [可重現性與交付驗收](figures/f-reproducibility-delivery.svg) | [正式 Colab Runbook](final-colab-runbook.md#重現與交付流程)。保留 Smoke、Snapshot 工程修復與待收件狀態。 |

Phase 3 的文字與節點保留在 [JSON 來源](core-workflows.json)，執行 `python scripts/plot_core_workflows.py` 重建 SVG。莫蘭迪色彩與元件集中在[生成程式](../scripts/plot_core_workflows.py)：綠表示資料、藍灰表示基礎與權重、灰紫表示處理方法、琥珀表示決策、灰紅表示限制或停止，虛線明示待驗。各卡亦有文字身分。研究依據、數量與適用限制見[Phase 2 規格](final-organization-phase2.md#六類流程圖節點與來源)及圖旁說明。

## Phase 4｜數據圖與研究問題

**第一層｜主要成果。** README 與外部結果頁共用[外部全圖](../results/external/stage2-historical-comparison.svg)。由 [現行 CSV](../results/external/current_scores.csv) 取 17 列，合併舊跨模型外部比較、最後三案與 Private 改善節點在主要閱讀入口的功能。原 SVG 及歷史連結均保留。

**第二層｜實驗證據。** 下表按研究問題導覽。新產物由 `python scripts/plot_research_outcomes.py` 讀取現有 CSV／JSON 重建，沒有新增人工分數表。圖中 A、T1、T2、D3 診斷的標記沿用同一集中色票；外部成績兩色長條代表評分角色。

| 研究問題 | 權威證據與使用邊界 |
| --- | --- |
| A 延長訓練、模型容量 | [E2 圖表 A–C](../results/E2/E2_analysis_summary.md)及既有原生曲線，採同 Validation。E0 Rerun 至 E1 同時改了時長與排程。 |
| B Confidence、NMS、Soft-NMS | [E3](../results/E3/README.md) 的 Recall／背景 FP 與 [A／B](../results/E7/round2/soft-nms-dual-holdout.md) 配對報告。按 Calibration 或 Holdout 分別判讀。 |
| C 小病灶與低信心覆蓋 | [S1 尺寸及定位診斷](../results/S1/README.md)、[LQ 瓶頸圖](../results/E7/round2/lq-e5-bottlenecks.svg)。覆蓋是診斷，無法推論可部署救援。 |
| D 背景／重複框／定位誤判 | [背景 AP 診斷](../results/E6/background-ap-diagnostic.md) 保留陰性類目、FP/image、新入分母的零分影像及 Oracle；[A／T1／T2](../results/E6/tta-holdout-evidence.svg) 補同切分 FP 各類。 |
| E HNM | [E4 分開呈現原生 mAP 與 RSNA-style](../results/E4/README.md)，保留 E4-H 對 E4-R 的 CI、框數、FP/image 和 Recall 取捨。 |
| F 異質互補與直接融合 | [既有候選互補](../results/E6/existing-rescue-complement.md) 保留 TTA 底下的獨立覆蓋；[P1](../results/E6/p1-external-holdout.md) 與 [P2](../results/E6/p2-calibration.md) 檢查固定救援實作及零介入。 |
| G 分類輔助與候選品質 | [E5](../results/E5/README.md)、[ROI](../results/E6/roi-pilot-results.md)、[Multi-IoU](../results/E6/multi-iou-results.md)、[LQ](../results/E7/round2/e1-transfer-holdout.md)。各自保留資料角色、任務與停止理由。 |
| H TTA 互補與誤判代價 | [新 Holdout 圖](../results/E6/tta-holdout-evidence.svg)由[正式 JSON](../results/E6/tta-external-results.json)與[同切分轉移](../results/E6/background-ap-diagnostic.json)重建，含尺寸分母、三臂 AP／Recall／FP、IoU 高門檻增失及三個配對區間。原[雙切分圖](../results/E6/tta-external-tradeoff.svg)保留不同切分用途。 |
| I T1、T2、D3 | [歷史外部全圖](../results/external/stage2-historical-comparison.svg)與 [D3 Calibration 圖](../results/E6/tfm01-position-evidence.svg)分開。後者讀取 [TFM-01](../results/E6/tfm01-calibration.json)、[同一 split 的位置診斷](../results/E6/tta-localization.json)，含合成中點示意、中心互補及 CI。沒有公開病例與逐框來源可供此輪製作真實案例。 |
| J 其他探索及停止理由 | [Resolution](../results/E6/resolution-pilot-results.md)、[LPQ-01](../results/E6/lpq01-results.md)、[TFM-01 八 IoU](../results/E6/tfm01-ap.svg)、[FE-SHIFT](../results/E6/fe-shift-results.md)、[FE-SMALL](../results/E6/fe-small-results.md)。保留各原固定切分和門檻。 |
| K 內外部指標差異 | [新同切分散點](../results/external/holdout-external-pairs.svg)僅取同 Holdout 的 14 列，D3 缺獨立 Holdout。原 [Learned Quality 版](../results/external/current_internal_external.svg)及相關性統計為歷史快照。 |
| L 成本與效益 | [E2 成本](../results/E2/plots/e1_e2_model_cost.png)、[E5-B 主管線耗時](../results/E5/README.md)、[D3 定位成本](../results/E6/tfm01-results.md)。時間、峰值 allocated、部署額外推論各自判讀；跨 Run 量測口徑不同。 |

**第三層｜歷史與診斷。** 原 [跨模型比較](../results/external/current_performance.svg)、[Private 歷史節點](../results/external/private_progression.svg)及 [T1／T2／D3 舊圖](../results/E6/final-stage2-scores.svg)移出主要入口，保留歷史用途。E4 同圖 PNG／SVG 採原報告嵌入與向量連結，無須再做同用途圖。訓練原生圖保留，各輪 Loss／LR／mAP 可用 E1/E2 的 results.csv。未附完整逐分數的 PR、F1／Precision／Recall-Confidence 或 Confusion Matrix 不以彙總值補畫；未量測的 RAM、VRAM 或推論時間保留缺口。正式重訓原始 Loss、LR、IoU 與尺寸 Recall 圖已開啟檢視；PR 與完整資源曲線未附。 [Phase 7 圖表驗收](final-colab-formal-intake.md#獨立驗收)

### Phase 4 Visualization Acceptance

| 驗收 | 判定 | 證據 |
| --- | --- | --- |
| 1 來源、2 數值、3 資料角色及單位 | PASS | 17 組外部與 14 組共同 Holdout 各自選入。D3 外部回執與 CSV 一致，Calibration 的點估、配對區間與 Oracle 有各自來源。 |
| 4 圖說、5 繁中、6 配色、7 遮擋與裁切 | PASS（本機） | Edge 淺色、深色與 390 px 窄欄實際渲染。每種量測四圖共 203 個文字框，無超出 viewBox 或頁面水平溢出，並以截圖目視檢查。 |
| 8 流程節點及連線 | N/A | Phase 3 六張圖本次沿用原檔。 |
| 9 重現與渲染、10 嵌入、11 路徑 | PASS（本機） | 四圖由原始 JSON／CSV 重建且位元一致，並核對嵌入位置與相對連結。本機截圖為 `_inbox/E6/phase4-render/{light,dark,narrow}.png`。 |
| 12 GitHub 實際頁面 | PARTIAL | 本機使用模擬文件容器；線上 Markdown 排版待驗。 |

本輪 Data Discovery & I/O Acceptance、Notebook Acceptance 與 Persistent Resume Acceptance 均為 **N/A**。待收件的正式圖表及尚缺原始資料的診斷維持未驗。

### Phase 3 Visualization Acceptance

| 驗收 | 判定 | 證據 |
| --- | --- | --- |
| 1 來源、2 數值、3 角色與單位 | PASS | 核對共同切分、子研究角色、Freeze 參數及 D3 歷史外部回執；新 Run 維持待收件。 |
| 4 標題／圖說、5 繁中字型、6 配色 | PASS（本機） | 六圖以相同圖面、色票、狀態文字及虛線呈現。Edge 桌面與窄欄截圖檢視中文。 |
| 7 無裁切或遮擋、8 節點與連線 | PASS（本機） | 初次渲染發現文字越框後修正。最終桌面淺色、深色及 390 px 窄欄各量測 129 個卡片文字 bbox，均未超界，也無頁面水平溢出。 |
| 9 實際渲染 | PASS（本機） | Edge headless 已實際渲染六張圖；本機截圖位於 `_inbox/E6/phase3-render/` 的 `light.png`、`dark.png`、`narrow.png`。 |
| 10 Markdown 嵌入、11 路徑 | PASS（原始碼） | 核對六張圖在各章節的相對嵌入路徑、圖說與相關來源。 |
| 12 GitHub 實際頁面呈現 | PARTIAL | 本機渲染使用 SVG 原件與模擬文件容器；GitHub Markdown 線上實際版面與樣式尚無獨立驗收。 |

Data Discovery & I/O Acceptance、Notebook Acceptance 與 Persistent Resume Acceptance 在本輪製圖工作為 **N/A**。正式重訓與持久化的歷史驗收狀態維持原回執。

歷史 T1／T2／D3 賽後快照保留其來源期間。 [歷史比較圖](../results/E6/final-stage2-scores.svg) · [結案驗收](../results/E6/final-model-closure.md#visualization-acceptance)

- [FE-SHIFT 八 IoU AP](../results/E6/fe-shift-results.md)｜固定 Calibration 的三臂比較。
- [FE-SMALL 八 IoU AP](../results/E6/fe-small-results.md)｜固定 Train-only Dev 的兩臂比較及逐輪訓練指標。

- [LPQ-01 等介入結果](../results/E6/lpq01-results.md)｜歷史 Quality Dev 的 Candidate AP、整圖 AP 及 donor TP，比較來源為同頁匿名 JSON。

- [TFM-01 固定中心修正](../results/E6/tfm01-results.md)｜Calibration 上 D0／D1／D3 八門檻 AP，來源為同頁匿名報告 JSON。

- [E6 解析度 Pilot](../results/E6/resolution-pilot-results.md)｜固定 Calibration 的 R512／R768 八個 IoU 門檻 AP，來源為 v1.3 收件摘要。

- [E6 既有候選互補](../results/E6/existing-rescue-complement.md)｜Calibration 中 E2／E4-H 在原圖與翻轉封存之外的 GT 覆蓋，來源為同頁公開 JSON。

- [E6 異質 detector 選擇性救援](../results/E6/heterogeneous-rescue-proposal.md)｜B＋E2 定點與 A＋E4-H／E2 獨立小框，待核准設計圖。

- [E6 Multi-IoU 四臂正式比較](../results/E6/multi-iou-results.md)｜固定代理 dev、AP、背景 FP、低信心及八個 IoU，含獨立視覺化驗收。

- [E6 Multi-IoU 四臂設計圖](../results/E6/multi-iou-protocol.md)｜Train-only 候選盤點與待核准協議，正式效果待驗。

- [E6 局部救援配對區間與增量驗收](../results/E6/tta-local-audit.md)｜T2 對 T1，已核對私有逐框回執，原三臂結果圖維持。

- [E6 TTA v1.1 三臂正式比較](../results/E6/tta-v11-results.md)｜Train-only 代理 quality-dev、固定原框操作點；顯示 AP、Small Recall、背景 FP 與低信心救援。

## 永久維護規範

每次完成實驗、診斷、模型比較、研究階段或重要決策，從下表檢查需要新增或更新的圖。如果資料或研究問題不適用，記下理由。具研究價值的視覺比較須有對應圖與證據。

| 類別 | 視當次內容檢查 |
| --- | --- |
| 研究設計與決策 | 研究流程、模型架構、實驗對照、里程碑與研究進度、決策及後續方向 |
| 表現與錯誤 | 結果與 AP／Precision／Recall／F1、Small／Medium／Large Recall、Background／Duplicate／Localization FP、Gain／Loss 與病灶救援 |
| 分數與統計 | Confidence 與候選品質分布、PR／ROC、多 IoU、統計不確定性與信賴區間 |
| 外部評估 | Kaggle Public／Private 歷史成績、可比較的內外部表現與目標達成 |

優先採 SVG、PNG 或 Mermaid。以繁體中文為主、保留技術術語，使用低飽和莫蘭迪配色、一致字體、圖例、格式與跨圖方法識別。標明實驗、切分、樣本數、單位及基準，區分正式、探索、Oracle 與研究假設。檢查座標尺度、文字可讀性、裁切、重疊及圖例遮擋。正式數據圖記錄來源 JSON／CSV、Run ID、評估條件、版本與生成指令。重要圖直接嵌入相應 GitHub Markdown。

優先更新現行比較圖及 README、里程碑、實驗報告、本索引、目標總覽、外部成績與決策紀錄。歷史快照保留原檔、來源及定位。依[交付驗收規範](reporting-workflow.md#交付驗收規範)個別回報渲染、數值及重現證據。

## E6 ROI Quality Pilot

| 圖表 | 來源與狀態 |
| --- | --- |
| [架構、A／B／C 與雙軌流程](../results/E6/roi-pilot-runbook.md#pilot-流程與-roi-示意) | 預登記與正式配置，已嵌入；實驗設計示意 |
| [裁切、擴張與 Padding](../results/E6/roi-pilot-crop.svg) | 預登記座標及尺寸；純幾何示意 |
| [候選 PR、ROC-AUC 與低信心固定背景 FP 預算](../results/E6/roi-pilot-diagnostics.svg) | 原 v1 公開彙總。逐框分數／ROC 曲線 Pending，ROC-AUC 已保存 |
| [偵測指標、各尺寸 Recall、FP 與八個 IoU](../results/E6/roi-pilot-detection.svg) | 同一正式摘要，Train-only 代理 dev 的固定操作點 |
| [配對區間及 Gain／Loss](../results/E6/roi-pilot-intervals.svg) | 1,000 次原配對抽樣的區間與固定操作點命中轉移 |
| [低信心、Small、背景、重複及定位子群](../results/E6/roi-pilot-subgroups.svg) | 正式 Candidate AP／AUC 及分母，子群只做描述性解讀 |
| fit/dev 落差及分數分布 | **Pending**，正式包未保存 fit 分數及矩陣，需原私有 Cache，可用凍結 LR 在 CPU 重建 |

生成指令、正式圖表與來源限制見 [Pilot 正式驗收](../results/E6/roi-pilot-results.md)。

## E6 補件與 TTA 待核准設計

- [ROI 凍結模型 fit／dev 比較](../results/E6/roi-frozen-fit-dev.svg) 由已驗收的 v1 補件計算。TTA 為工具備妥，正式實測待執行。 [工具與驗收](../results/E6/roi-tta-delivery.md)

- [ROI 補件與凍結模型診斷流程](../results/E6/roi-supplement.md#私有補件後的-cpu-診斷) 由既有 v1 Run／Feature Manifest 與私有資料交付契約建立。
- [TTA 機制、配對、對照與決策](../results/E6/tta-consistency-protocol.md) 為水平翻轉設計圖。[座標逆映射 SVG](../results/E6/tta-flip-mapping.svg) 只使用幾何座標範例。新方法數據、ROC、fit/dev 比較及實驗結果圖仍 Pending。

## 既有成果

E7 × E5 診斷新增 [候選歸因](../results/E7/round2/lq-e5-attribution.svg)、[分類分布與分離](../results/E7/round2/lq-e5-separation.svg)、[小病灶與特徵瓶頸](../results/E7/round2/lq-e5-bottlenecks.svg) 與 [Oracle 比較](../results/E7/round2/lq-e5-oracle.svg)。互補矩陣及待審架構見 [診斷報告](../results/E7/round2/e1-transfer-complement.md)。

E7 0.05 Holdout 新增 [Calibration／Holdout 增益與 CI](../results/E7/round2/e1-transfer-holdout-ci.svg)、[Recall／FP 取捨](../results/E7/round2/e1-transfer-holdout-tradeoff.svg) 與 [各尺寸 Recall](../results/E7/round2/e1-transfer-holdout-size.svg)，使用唯一 Freeze 的正式彙總。

E7 v1.2 Pilot 新增 [五輪學習曲線](../results/E7/round2/pilot-map-learning.svg)、[候選排序與 Recall／FP 取捨](../results/E7/round2/pilot-quality-tradeoff.svg) 及 [分尺寸覆蓋](../results/E7/round2/pilot-coverage.svg)。僅從本次已驗收彙總生成；外部圖、Soft-NMS 與其 Freeze 保留。

盤點包含追蹤中的 56 張既有 PNG／SVG，以及 Notebook、圖表生成程式和兩處 Mermaid。原 E0～E7 單次實驗圖與首批 External Evaluation 的三張 PNG 皆是歷史快照。首批三張圖的比較用途有最新對應版，保留原圖以維持歷史引用。原 Roadmap v2 與 E4 流程圖範圍較窄，本次新增六階段專案里程碑。 [逐檔盤點](../results/external/visual_inventory.csv)

| 最新視覺化 | 資料來源與適用範圍 |
|---|---|
| [六階段里程碑](research-milestones.md) | 正式結果、開發日誌、Checkpoint 2 tag 與雙候選結案；繁體中文 Mermaid 原始碼 |
| [共同 Holdout、Public、Private 及相較 E1](../results/external/current_performance.svg) | 歷史快照；首批外部 CSV、R1 與雙候選回執。現行入口為 Phase 4 外部全圖。 |
| [Internal vs External](../results/external/current_internal_external.svg) | 納入 Learned Quality 時的歷史散點，適用於相同 2,669 張 Holdout 的當時方法。 |
| [Test 預測分布](../results/external/current_test_predictions.svg) | Learned Quality 匯出回執含 E1／R1／A／B／Learned Quality 的同 Test 比較 |
| [Private 改善里程碑](../results/external/private_progression.svg) | 舊資料版本的改善節點；Phase 4 全圖保留 D3 相對代表基準的分差 |
| [Soft-NMS Calibration](../results/external/soft_nms_calibration.svg) | 最後一次有限修正摘要 |
| [E7 凍結方法取捨](../results/external/soft_nms_tradeoff.svg) | 雙候選與 Learned Quality Holdout，及各方法的外部回執 |
| [Holdout 配對區間](../results/external/soft_nms_intervals.svg) | 正式雙候選摘要的 95% 及 Bonferroni 97.5%，沿用原重抽樣 |
| [目標達成](../results/external/research_targets.svg) | Plan B 原目標、最新最佳及 A／B 分層錯誤 |

在 repo 根目錄執行 `python -m results.external.update_milestones`。共用輸入為正式 JSON／CSV，輸出最新 CSV、描述統計 JSON 及八張 SVG。程式只重算彙總與圖，不載入候選原件或執行模型。里程碑的可編輯來源為 Markdown Mermaid；只有新增正式證據時更新節點與連結。Notebook 先沿用正式報告引用，不重跑已保存的訓練與驗證輸出。

正式實驗完成、最佳方法更新、Kaggle 外部驗證、研究決策變更、Freeze、研究結案或 Checkpoint 完成時，均核對首頁、實驗矩陣、開發日誌、結果索引、決策、里程碑、最新圖及歷史快照、報告指引、Notebook 引用、最佳分數、研究目標、進度、資源與提交預算，以及重現與來源回執。只有受影響的現行圖重新生成。驗收至少檢查確定性、各協議數值、缺值、圖表渲染與可讀性、相對連結及私有資料掃描。

- E6 P1 Calibration 已完成（Research Value），兩組均救回 15 個 GT，定點選擇沒有淨新增命中。P2 待核准。 [正式結果](../results/E6/p1-calibration.md)

- P2 Calibration ???No-Go??????P1 ?? Research Value?? 5?6 ?????? [????](../results/E6/p2-calibration.md)

- 正式 E1 TTA 已完成 CPU 評分與 CSV 驗收，維持 Research Value，第 6 次建議保留。 [報告與圖表](../results/E6/tta-external-results.md)

- E6 TTA 賽後外部驗收完成，Private Best 0.14064，保留 Research Value。TTA 探索結束，背景 FP 方案待審。 [驗收與圖表](../results/E6/tta-external-closure.md)

- E6 背景 FP 逐影像 AP 歸因完成，新增影像介入方案待審。 [正式診斷與比較圖](../results/E6/background-ap-diagnostic.md)

- [E6 背景與定位 Oracle 圖](../results/E6/background-ap-diagnostic.svg) 取自 CPU Run `e6-background-ap-diagnostic-v1`。 [視覺化驗收](research-insights-acceptance.md)

- [E6 固定 E5-B 選擇性背景抑制圖](../results/E6/e5-background-gate-calibration.svg) 取自 CPU Run `e6-e5-background-gate-calibration-v1`，正式判定 FAIL。 [結果與 Visualization Acceptance](../results/E6/e5-background-gate-calibration.md)
E6 定位診斷的配對 AP 區間圖使用正式 Calibration 彙總，可由對應程式重繪。[圖與驗收](../results/E6/tta-localization.md#visualization-acceptance)
