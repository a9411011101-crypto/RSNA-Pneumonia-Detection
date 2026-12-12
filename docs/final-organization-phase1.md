# 最終全面整理｜Phase 1 盤點與治理提案

盤點基準為 `5404fc07f4e835a9347c57cc823ca4288c2cd870` 的 `experiment/e5-fusion`。歷史最終方案是 E1 YOLOv8n + TTA T2 + Linear Soft-NMS A + D3，截止後 Private **0.14161**，自主額度 **8／8**。D3 的內部判定仍為 Research Value。正式重訓依研究者回報執行中，權重、分數與 CSV 待收件。

## 盤點交付及邊界

- [逐檔盤點](phase1-file-inventory.csv) 涵蓋 495 個基準分支追蹤檔，含 143 個 Python、106 個 Markdown、95 個 JSON、54 個 SVG、48 個 PNG、23 個 CSV、17 個 Notebook、8 個無副檔名檔案及 1 個文字檔。實驗欄採路徑初判，須配合下方證據索引。引用掃描是下限，Python import、Notebook 動態路徑與部署設定須在搬移前專項核對。
- [稽核矩陣](phase1-audit-matrix.csv) 包含現況、證據、優先序及驗證方式。PASS 僅套用於該列實際證據；PARTIAL 保留未驗範圍。
- [相對連結候選](phase1-link-findings.csv) 由 Markdown 目的地與 110 個本機章節錨點的啟發式初掃產生，本輪未找到候選缺口。47 個外部 URL 的實際到達性、Notebook 動態連結與瀏覽器呈現另待驗。私有收件不作公開盤點，也不以找不到私有檔推翻既有回執。
- Git 歷史涵蓋所有可見 refs 的 127 筆提交索引；歷史主線包括 scaffold、E1–E4 實驗分支、評分協議與 leaderboard 分支。唯一已見 tag 為 `v0.2.0-checkpoint2`。Freeze 與舊版依賴保留現有位置。此階段的檔案全量包含結構盤點，語義核查以權威來源及相互矛盾的入口優先。

## 研究與權威證據

| 實驗與實際狀態 | 問題、控制及結果應取用的來源 | 治理提醒 |
| --- | --- | --- |
| E0 Historical／E0 Rerun，Completed | [E0](../experiments/E0.md) · [結果](../results/E0/README.md) · [設定](../configs/E0.json) | 歷史分數由研究者回報；Rerun 切分證據與歷史 E0 原訓練分開。 |
| E1、Replay／Verify v2、E2，Completed | [E1 Manifest](../results/E1/report-manifest.json) · [Replay](leaderboard-audit.md#replay-v2-驗收紀錄) · [E2](../results/E2/E2_analysis_summary.md) | E1 30 epochs、E2 容量比較；Replay 是同源重播，非官方評分 parity。 |
| E3 Confidence／NMS、S1／S2／S3，Completed | [E3](../results/E3/README.md) · [S1](../results/S1/README.md) · [S2](../results/S2/README.md) · [S3](../results/S3/README.md) | 操作點、bbox scaling、錯誤與尺寸診斷須按來源協議分開。 |
| E4R／E4H、HNM、Checkpoint 2，Completed | [E4](../results/E4/README.md) · [錯誤分析](../results/E4/error-analysis.md) · [Checkpoint 2](../results/E4/checkpoint-2.md) | E4-H 與重跑對照的局部效益、外部表現及部署成本各自描述。 |
| E5-A／B、F1–F3、分類輔助，Completed | [E5](../experiments/E5.md) · [結果](../results/E5/README.md) · [ResNet18 歷史](../results/resnet18/README.md) | 區分正式 Train-only 分類器與歷史 ResNet18。F2 保留 Public Best 0.09126。 |
| E7 R1、R2 CPU Fusion／NMS 封存及 Soft-NMS，Completed／部分方向 Stopped | [R1](../results/E7/round1/README.md) · [R2](../results/E7/round2/README.md) · [決策回顧](../results/E7/decision-review.md) · [A/B 結案](../results/E7/round2/soft-nms-closure.md) | A 是 Balanced Research Best，B 是 Exploratory Holdout AP Best；B 的歷史 No-Go 與一次性例外完整保留。未執行的後續條件式路線另標。 |
| Learned Quality、E1 Transfer、E5 互補性，Completed／Stopped | [隔離 Pilot](../results/E7/round2/quality-pilot-results.md) · [Transfer](../results/E7/round2/e1-transfer-holdout.md) · [外部](../results/E7/round2/e1-transfer-external.md) · [17 章驗收](../results/E7/round2/e1-transfer-complement-acceptance.md) | 代理 Candidate AP、正式 RSNA-style AP 與外部成績三層呈現。原應用為 Research Value。 |
| E6 第一階段、P1／P2、既有救援互補，Completed／Stopped | [E6](../results/E6/README.md) · [P1 Calibration](../results/E6/p1-calibration.md) · [P1 Holdout](../results/E6/p1-external-holdout.md) · [P2](../results/E6/p2-calibration.md) · [既有候選互補](../results/E6/existing-rescue-complement.md) | P1 Research Value 與探索性外部 0.13961 並存，P2 No-Go／零介入，候選覆蓋 Oracle 不能作部署改善。 |
| ROI、Multi-IoU、LPQ-01，Completed／Stopped | [ROI](../results/E6/roi-pilot-results.md) · [Multi-IoU](../results/E6/multi-iou-results.md) · [LPQ-01](../results/E6/lpq01-results.md) | 以對應 Fit／Dev 及門檻報告局部訊號，維持代理與正式資料隔離。 |
| TTA Pilot／局部診斷、T1／T2、背景 AP／E5 gate，Completed／Stopped | [代理 TTA](../results/E6/tta-v11-results.md) · [局部稽核](../results/E6/tta-local-audit.md) · [正式 TTA](../results/E6/tta-external-results.md) · [背景 AP](../results/E6/background-ap-diagnostic.md) · [E5 gate](../results/E6/e5-background-gate-calibration.md) | T1 固定位移對照。E5 gate FAIL，肺區備案未啟動。T2 的 0.14064 為前 Private Best。 |
| TTA 定位、Resolution、TFM-01／D3，Completed | [定位診斷](../results/E6/tta-localization.md) · [解析度](../results/E6/resolution-pilot-results.md) · [TFM-01](../results/E6/tfm01-results.md) · [D3 結案](../results/E6/final-model-closure.md) | 定位可部署選框 INCONCLUSIVE；解析度 No-Go；D3 Calibration Research Value、外部第一並存。D3 無獨立 Holdout。 |
| FE-SHIFT／FE-SMALL，Completed／Stopped；FE-SMALL-30，Cancelled | [事前協議](../results/E6/final-exploration-protocol.md) · [Shift](../results/E6/fe-shift-results.md) · [Small](../results/E6/fe-small-results.md) · [取消紀錄](../results/E6/final-stage2-pair.md) | 兩軌均 Research Value；短預算、單 seed 的效應與完整訓練分開。 |
| Final Freeze／Smoke，Completed；正式重訓，Running（回報） | [Freeze](../results/E6/final-model-freeze.json) · [Smoke 收件](final-colab-smoke-acceptance.md) · [正式獨立 Notebook](../notebooks/RSNA_Final_YOLOv8n_TTA_D3.ipynb) · [使用者修改版](../notebooks/RSNA_Final_YOLOv8n_TTA_D3_Smoke.ipynb) | Snapshot 版正式執行身分須隨 Intake 核對；最新 Smoke 的完整候選數與跨 Runtime 續跑仍待證據。 |

### 量化與隔離權威

| 資料或指標 | 權威及適用範圍 |
| --- | --- |
| 共同 Train／Validation | E1 Manifest 的 21,347／5,337 與固定 SHA。重訓用 Validation 選模，報告同一 Validation 作內部驗證。 |
| E3 策略 Calibration／Holdout | 2,668／2,669，各實驗固定回執。Calibration 選擇、Holdout 凍結後評估。使用過多次，驗收保留此限制。 [E3](../results/E3/README.md) |
| 代理 Fit／Dev、Train-only | LQ、ROI、Multi-IoU、LPQ 走各自固定代理資料；曾反覆使用的 Quality Dev 作探索。FE-SMALL 是另一個 Train-only 短預算對照。 |
| RSNA-style AP、八門檻及統計 | [評分契約](rsna-ap.md) 配對同一影像、IoU 0.40–0.75，paired CI 以每案協議及結果 JSON 為準。維持 Official Metric Parity INCONCLUSIVE。 |
| YOLO mAP、學習曲線、資源 | [E1 Manifest](../results/E1/report-manifest.json) 及各實驗 `results.csv`、summary／run receipts。E1 歷史 checkpointed training 12,256 秒；新 Run 待收件。 |
| Precision／Recall／F1、TP／FP／FN、尺寸、FP/image 與 Gain/Loss | E3／S1–S3 及 E6 各報告的對應匿名 JSON。FP 類型、運作門檻和分母沿用該案；[逐影像背景診斷](../results/E6/background-ap-diagnostic.md) 另標 Oracle 及背景分組。 |
| Hidden Test Public／Private | [現行 CSV](../results/external/current_scores.csv) · [最終成績回執](../results/E6/final-stage2-external-score.json) · [提交台帳](leaderboard-submission.md)。Test 3,000 張、截止後探索性外部評估。歷史截圖支持顯示分數；伺服器檔案位元及名次未獨立確認。 |

## 內容治理及閱讀架構

1. **主要入口**：README 依研究問題 → 最終歷史成果及限制 → 研究演變 → 代表性比較 → 最終 pipeline → 重現／完整研究導覽。展示 0.14161、不同最佳模型定位和正式重訓狀態，不複製完整矩陣。
2. **完整研究**：實驗矩陣作狀態索引，結果索引連到各正式報告。Decision Review 保留原決策，Insights 以問題及可證偽證據組織。組員報告指南對照紙本章節與圖。
3. **歷史證據**：現有 JSON、CSV、Freeze、接收回執、Notebook、程式、舊圖及負向結果原地保存。正文以連結引用，歷史快照加時間與後續決策指向。

| 建議 | 原路徑與原因 | 權威版本、證據及風險 |
| --- | --- | --- |
| KEEP | Freeze、回執、各實驗結果、Checkpoint、歷史 Notebook、獨立及使用者版 Notebook | 同路徑保留。程式、相對連結及雜湊依賴禁止任意搬動。 |
| UPDATE | README、實驗矩陣、里程碑、結果索引、Research Insights | 現行分數取最終 CSV／JSON。Insights 同頁仍有 `6／8` 與待核准文字，以及 T2 → D3 箭頭替換字元；將舊段落加歷史時間並連到結案。 |
| UPDATE | 舊最終 Notebook 指引及研究報告指南 | 教師版指向獨立 Notebook 的固定 commit；使用者 Snapshot 版作執行來源保留，待正式 Intake 核對。 |
| MERGE（入口文字） | README、外部 README、提交台帳及結案頁重複維護摘要 | 分數由現行 CSV／成績回執統一；台帳獨有治理及例外、結案獨有診斷須保留。合併的是摘要與導覽，各來源及入鏈不動。 |
| MERGE（導覽） | 實驗矩陣、開發日誌、Decision Review、Insights 中重複的階段摘要 | 矩陣追狀態、原決策頁追門檻、Insights 追假設。保留日期、CI、歷史理由及所有來源路徑。 |
| ARCHIVE（標示） | `notebooks/archive/`、外部原比較 PNG／舊 current SVG、早期提案與過時 runbook | 標為當期快照，保留輸入來源、失敗紀錄及歷史分數。現行入口改連權威表。若檔名內含 current，先加圖說，改名另核准。 |
| REMOVE CANDIDATE | 無。唯一位元相同組為 `results/S1/.gitattributes` 與 `results/S2/.gitattributes` | 規則依目錄生效，兩份均 KEEP。其他文件精簡限整合入口及標註快照。 |

## 六類核心流程圖

| 圖 | 現有素材與缺口 | 權威版本與放置 |
| --- | --- | --- |
| A 研究演變 | [研究里程碑](research-milestones.md) 及 [生成程式](../results/external/update_milestones.py)，須刷新 D3、FE 停止與現行交付 | 更新現有主圖，標示決策先後及歷史分支。README 嵌入，對照 Git 里程碑。 |
| B 資料隔離 | [重現性](reproducibility.md) 及 E1、E3、各 Pilot 協議分散 | 新整合圖放重現性；共同 split、策略切分、代理 Fit／Dev、Test 各路用色與線型，明示禁止回流。 |
| C 訓練技術 | [E1](../experiments/E1.md) 與 [獨立 Notebook](../notebooks/RSNA_Final_YOLOv8n_TTA_D3.ipynb) 的文字／Cell；[E4 mining 圖](../results/E4/plots/mining_workflow.svg) 只適用歷史分支 | 新單圖放重現性與 Notebook；畫 DICOM、標籤／影像、E1、best.pt、評估，詳細後處理另由 E 說明。 |
| D 研究決策 | [E7 Decision Review](../results/E7/decision-review.md) 和 [E6 研究決策](E3-E6-research-decision-review.md) 各有局部流程 | 整合單一四級決策樹，分開原門檻、研究價值、B 的例外及 D3 外部選擇。 |
| E 最終 pipeline | [翻轉映射](../results/E6/tta-flip-mapping.svg) 及 [TTA 事前流程](../results/E6/tta-consistency-protocol.md) 只覆蓋局部，[Final Freeze](../results/E6/final-model-freeze.json) 與 [CPU 匯出](../results/E6/export_final_pair.py) 為完整來源 | 新單圖放最終方法段。逆映射 → 貪婪配對 → T2 → A → D3 → 序列化；D3 無第二次抑制。 |
| F 重現與交付 | [Runbook](final-colab-runbook.md) 與 [Smoke 驗收](final-colab-smoke-acceptance.md) | 新單圖放 Runbook，畫 SHA → Smoke → 正式訓練 → checkpoint／Snapshot → 三方核對，候訓練節點標 Running／待驗。 |

六圖共用莫蘭迪配色、繁中圖例與階段身分；桌面和窄版以 GitHub／Colab 真實頁面檢查字型、邊界、線路、圖例與連結。Phase 1 僅做圖源與嵌入盤點。

### 數據圖治理與 Visualization Acceptance

- 主結果沿用[最後三案](../results/E6/final-stage2-scores.svg)與外部全表。歷史比較圖保留當時樣本，後續可從現行 CSV 生成一張含全方法的 Public／Private 圖及 Private 最佳節點圖。
- [視覺化索引](visualization-index.md) 保留八 IoU、Recall／FP、paired CI、病例、TTA／D3、ROI、Shift／Small 的獨立圖。不同切分不畫成同一排名。D3 配對區間及較高外部分數分圖表達。
- 訓練圖以保存的 `results.csv` 生成 Loss、LR、metrics。PR／F1／P／R-Confidence、尺寸、耗時與資源優先使用現有回執或匿名結果。未保存的逐框／資源來源標 Pending／未保存，正式重訓圖等 Intake。

| 驗收項目 | 狀態與證據 |
| --- | --- |
| 1 來源、2 數值、3 資料角色／單位、4 標題／圖說 | PARTIAL。已核權威來源與代表性圖，舊圖與目前成果尚需逐圖比對。 |
| 5 中文字體、6 配色、7 無遮擋或裁切 | PARTIAL。已有樣式規範與歷史圖，跨圖及窄版未實測。 |
| 8 節點連線、9 SVG／Mermaid 渲染 | PARTIAL。已列六類素材與預期連線；本階段尚未重繪。 |
| 10 Markdown 嵌入、11 路徑 | PARTIAL。逐檔引用與相對路徑初掃；實際錨點與外部網址待驗。 |
| 12 真實瀏覽器 | PARTIAL。未執行本輪瀏覽器全量驗收。 |

## 修正順序與核准點

| 優先序 | 可立即做或需等待 | 建議推理等級與驗收 |
| --- | --- | --- |
| P0 證據口徑 | 核准後立即做。標定 D3、T2、A、B、F2 的不同最佳身分；修訂目前入口的過時 6／8、Planned、疑似轉碼，舊報告補後續決策連結。 | 高。對照成績 CSV／JSON、Final Freeze、事前協議及正式判定。 |
| P1 三層導覽及決策 | 核准後立即做。收斂 README、結果索引與紙本對照。補 Decision ID／日期／基準／門檻／實測／CI／後續／固定 commit，先做 D3、P1／TTA 例外、FE 停止、TTA 定位更正。 | 高。歷史判定照存，缺日期／CI 用缺口標籤。 |
| P1 六圖與數據圖 | 核准後用舊資料更新現行圖，補來源與嵌入。實際數據不足的圖候 Intake。 | 高於核心 pipeline 及資料隔離，其餘中。核對 SVG、相對連結、瀏覽器及統一樣式。 |
| P2 最終三方交付 | 等正式 Intake、訓練版本、權重、評估、CSV、含輸出的 Notebook。對照使用者 Snapshot 修正及實際執行，建立新 Run 來源連結。 | 高。獨立核對 SHA、30 epochs、Test 輸出、Colab 版面、研究報告與 GitHub 來源。 |
| 需另案核准 | 任何批次搬移、刪除、歷史重寫、入口檔改名或增加資料公開範圍。 | 高。先出完整引用與根據、私有備份、可還原方案及核准紀錄。 |
