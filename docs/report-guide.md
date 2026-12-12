# 組員報告指南

## 紙本報告證據包

以胸部 X 光肺部陰影偵測為主題，回答三個問題：候選生成是否覆蓋小病灶、抑制與選框如何權衡誤判及召回、固定定位修正如何影響內外部指標。歷史完成版與正式重訓分開。正式權重、Validation、Test CSV 與含輸出 Notebook 已對帳。 [Phase 9 交付與權威數據](final-delivery-phase9.md)

| 紙本章節 | 可引用的數據與圖 | 可支持的結論與界線 |
| --- | --- | --- |
| 背景與目的 | [研究演變圖 A](figures/a-research-evolution.svg) · [S1](../results/S1/README.md) | 固定 E1 封存中的低信心候選支持區分生成與入場問題。改善限所測資料；候選覆蓋不能當可部署召回。 |
| 資料與評估 | [隔離圖 B](figures/b-data-isolation.svg) · [E1 Manifest](../results/E1/report-manifest.json) · [評分契約](rsna-ap.md) | Stage 2 共同 Train／Validation 21,347／5,337，E3 後者拆 2,668／2,669；Test 3,000。RSNA-style 八 IoU、YOLO 原生 mAP、外部 Public／Private 分開。Holdout 曾重用，患者自然人層級隔離未獨立驗證。 |
| 基準與消融 | [實驗總表](experiment-matrix.md) · [E1／E2 比較圖](../results/E2/plots/e0_e1_e2_metrics.png) · [E4](../results/E4/README.md) | 訓練延長與排程共同改動，較大模型未在所有指標受益。HNM 對 E4-R 的條件性收益不得延伸為全面超越 E1。 |
| 策略、失敗及停止 | [決策樹與導覽](E3-E6-research-decision-review.md#現行決策導覽) · [E6 子實驗](experiment-matrix.md#e6-子實驗與結案) | 每案依原假設／設定／資料角色／門檻／結果／決策記錄。廣域融合、背景 gate、解析度與 FE 停止證據保留。局部救援或代用 Candidate AP 不等同正式 Transfer 成功。 |
| 誤差與取捨 | [A／T1／T2 Holdout](../results/E6/tta-holdout-evidence.svg) · [背景 AP 診斷](../results/E6/background-ap-diagnostic.md) · [D3 Calibration](../results/E6/tfm01-position-evidence.svg) | 同切分拆背景、重複框、定位及尺寸；Oracle 是 GT 診斷。D3 高 IoU 命中持平、有 GT 流失，原 Research Value 保留。內外部差異不可歸因於單項機制。 |
| 最終方法 | [Pipeline 圖 E](figures/e-final-pipeline.svg) · [Final Freeze](../results/E6/final-model-freeze.json) · [匯出程式](../results/E6/export_final_pair.py) | 原圖／翻轉共用 E1，512、batch 16、FP32、conf .001、NMS .70、max_det 300。逆映射後同類 IoU ≥ .50 貪婪一對一。T2 為 0.95s＋0.05r，r＝IoU×sqrt(min(s,q)/max(s,q))；未匹配 r=0，無 flip-only 入池。A 入場 >.10，IoU >.50 衰減，保留 >.05；D3 只移動已配對保留框且越界回退。原生投影、裁切及 floor／ceil 後依 Sample Submission 排序。 |
| 成果、限制與未來 | [外部總覽](../results/external/stage2-historical-comparison.svg) · [結案](../results/E6/final-model-closure.md) · [研究洞察](research-insights.md) | 貢獻是固定對照與可追溯的錯誤分解；歷史 D3 外部 Private 最佳，缺獨立 Holdout。未來可考慮新的獨立驗證與隔離審計，屬研究建議。Official Metric Parity 維持 INCONCLUSIVE。 |

### 可引用比較表

完整表以 [Stage 2 權威 CSV](../results/external/current_scores.csv) 為準，17 列含未改善模型。下表只摘最終研究定位。共同 Holdout 為 2,669 張，外部為 3,000 張無公開 GT 的賽後探索評估。

| 方法 | Holdout RSNA-style AP | Public | Private | 定位 |
| --- | ---: | ---: | ---: | --- |
| A | 0.210057 | 0.07936 | 0.12976 | Balanced Go |
| B | 0.225822 | 0.05555 | 0.13407 | 共同 Holdout 探索最佳；原 No-Go |
| F2 | 0.184177 | 0.09126 | 0.12293 | Public Best |
| P1 | 0.223488 | 0.05555 | 0.13961 | 定點救援；Research Value |
| T1 | 0.204214 | 0.07936 | 0.13425 | 固定分數位移對照 |
| T2 | 0.196126 | 0.06423 | 0.14064 | 一致性方法與前 Private Best |
| D3 | 無獨立結果 | 0.07465 | 0.14161 | 歷史 Private Best；原 Research Value |

### 文獻與論點

沿用[競賽方法與文獻回顧](../results/E6/competition-methods.md)以及[外鏈驗收](final-link-acceptance.csv)。本輪引用既有閱讀與摘要，全文核對程度以原回顧為準。

| 來源 | 可支持的設計理由 | 本研究自己的證據或假設 |
| --- | --- | --- |
| Stage 2 Kaggle、RSNA 及競賽方法資料 | 定位與分類分工、候選集成是既有研究路線；歷史競賽配置的階段與本研究不同 | E5、P1／P2、TTA 的淨收益與代價取自各案凍結對照；官方評分器等價仍未知。 |
| IoU-Net、GFL、VarifocalNet | 定位品質訊號可作候選打分與排序的研究動機 | 本研究 Multi-IoU／LQ 只支持有條件的局部診斷；D3 中點是另行凍結的探索介入。 |
| YOLOv8 v8.3.40 原碼、Detectron2 TTA 參考 | 提供原生模型與多視角座標處理背景 | 本研究實際 T2、A、D3 順序和分數由 Freeze 與匯出實作證明，外部增益機制仍是探索性解釋。 |

## 歷史快照｜正式 Intake 前獨立預審

- **歷史身分核對 PASS**：CSV 與最後兩案 JSON 對帳；D3 submission 與 Final Freeze 欄位相同，歷史 E1 權重 SHA 對照 Manifest。13 個固定程式指紋皆符合，repo 的正式與 Snapshot Notebook 靜態設定符合固定推論門檻。本輪沒有驗證 Colab 正式執行身分。內部門檻、外部例外及資料限制依[決策導覽](E3-E6-research-decision-review.md#現行決策導覽)及原實驗保存。
- **PR #9 預審有衝突**：預審時遠端 PR head 為 `0363b0c`，main 為 `b9db62c`；共同祖先 `f1b5730`，main／實驗分支各有 8／91 個獨有提交。唯讀合併預覽有七份 Notebook add/add 衝突。External Execution、External Source Preflight、TTA External Intake 三份 Cell 來源一致，但 main 有輸出；FE Shift、FE Small、LPQ01、ROI Pilot 四份 Cell 來源有差異，main 也含輸出。合併前須逐份核對來源、引用及輸出隱私。
- **分支公開範圍**：基準差異 363 路徑。檔名檢查未見 DICOM、權重、私有 ZIP 或憑證檔，常見 Token／私鑰模式未命中；最大變更檔約 275 kB。此為變更集合篩查，main 衝突輸出需另審。匿名工具無法讀取 PR 頁面，遠端 Git ref 可讀，PR 審核狀態待登入查看。
- **交付待收件**：依 [正式 Intake 清單](final-colab-runbook.md#正式-intake-接收清單)接收實際執行且含輸出的單一 Colab、ZIP 與 SHA、新權重、內部評估及資源回執；再核對紙本、GitHub、Notebook 三方，以及教師帳號的連結權限與閱讀。歷史分數仍屬原 Freeze。

最終報告請以[研究與外部結案](../results/E6/final-model-closure.md)作歷史成果主線，並用[實驗總表](experiment-matrix.md)、[數據來源](../results/README.md#權威數據與證據入口)及[研究洞察](research-insights.md)追溯。正式重訓與正式 Notebook 已驗收，紙本報告待定稿後逐頁核對。以下早期準備、待核准及 Planned 標記依當時段落閱讀。


## 紙本各章篇幅與撰寫重點

以下為正文約 19–25 頁的分配建議，摘要、參考文獻及附錄另計。先用[最終權威數據表](final-delivery-phase9.md#最終權威數據)鎖定 Run、指標、分母及切分，再根據下表安排內容。

| 章節／篇幅 | 撰寫重點 | 圖表、數據與文獻來源 | 應避免的論述 |
| --- | --- | --- | --- |
| 背景與研究問題／1–2 頁 | 胸部 X 光陰影定位、小病灶覆蓋、抑制與召回取捨，列可檢驗假設 | [研究演變圖 A](figures/a-research-evolution.svg) · [瓶頸診斷](../results/E6/competition-methods.md) | 用候選覆蓋上限代替可部署召回，或把陰影定位延伸為臨床診斷。 |
| 文獻回顧／2–3 頁 | 說明偵測、定位品質、TTA 與集成的研究動機，對應實際方法 | [文獻與論點](#文獻與論點) · [競賽方法回顧](../results/E6/competition-methods.md) | 把文獻中的收益當成本研究已觀測的效果。 |
| 資料與評估／2–3 頁 | 切分用途、尺寸分組、逐圖分母、八門檻、原生 YOLO 與外部評分區別 | [隔離圖 B](figures/b-data-isolation.svg) · [評分契約](rsna-ap.md) | 把選模 Validation 當完全獨立 Holdout，或混用原生 mAP 和 RSNA-style AP。 |
| 基準與 E0–E6 研究演進／4–6 頁 | E0 原始與重現、E1 延長訓練、E2 容量、E3 校準、E4 HNM、E5 分類、E6 多種介入。交代對照、負結果及決策 | [實驗總表](experiment-matrix.md) · [決策圖 D](figures/d-research-decisions.svg) · [模型容量比較](../results/E2/plots/e0_e1_e2_metrics.png) | 把不同切分或觀察性比較寫成因果，或只挑最佳結果。 |
| 最終方法／2–3 頁 | 依序畫 T2、Soft-NMS A、D3、原生座標投影與輸出，再交代保留條件 | [流程圖 E](figures/e-final-pipeline.svg) · [Final Freeze](../results/E6/final-model-freeze.json) | 把 D3 說成新增檢出，或省略匹配與越界回退條件。 |
| 研究成果／3–4 頁 | 分三表呈現歷史實驗、歷史外部與正式重訓。同資料角色才比較；正式曲線從私有原件取用前核對權限 | [歷史外部圖](../results/external/stage2-historical-comparison.svg) · [D3 定位圖](../results/E6/tfm01-position-evidence.svg) · [正式結果](final-colab-formal-intake.md#正式結果) | 把歷史 Private 0.14161 歸給新權重，或將 Calibration 0.175053 與 Validation 0.18128744 相減。 |
| 可重現性／1 頁 | 執行環境、切分及權重指紋、快取、續跑和未驗證狀態 | [重現圖 F](figures/f-reproducibility-delivery.svg) · [獨立稽核](formal-research-audit-phase8b.md) | 宣稱原始 DICOM 全重驗、optimizer／RNG 已核實或位元級重現。 |
| 結論、建議與限制／2–3 頁 | 說明成功條件、失敗方法、能採用的建議及未來驗證 | [研究洞察](research-insights.md) · [交付限制](final-delivery-phase9.md#三方一致性與交付驗收) | 把未做的改善列為已證實，或把截止後分數當正式競賽排名與臨床結論。 |

## 研究結論與建議

先下範圍明確的觀察結論，再寫改善方向、限制與驗證設計。「支持」只涵蓋已觀察到的範圍。「停止」限既定策略與資料角色。「待驗」只提出未來方案。

| 議題與證據層級 | 實驗觀察、數據與證據 | 改善建議、適用條件與未來驗證 |
| --- | --- | --- |
| 1．小病灶｜支持診斷；救援待驗 | 固定 Calibration 337 個 Small GT 中，232 個已有合格定位框但信心不足，29 個定位不足，3 個無候選。 [病灶瓶頸](../results/E6/competition-methods.md) | 分開改善候選生成、定位與選框。目標是提高 Small Recall 同時控制背景 FP。232 個是候選機會；未來在預留切分對照固定門檻與受限救援，報告尺寸配對差與誤判。 |
| 2．背景誤判與信心｜停止既定 gate；新校準待驗 | E5-B 選擇性抑制在 Calibration 相對 TTA 僅 +0.000587 AP，低於 +0.005 門檻。 [E5-B Gate](../results/E6/e5-background-gate-calibration.md) | 停止既定規則。未來先定義獨立校準與背景預算，再以可靠度及固定 Recall 下的 FP 驗證，目標是降低背景觸發且保留有效框。 |
| 3．選模與訓練｜支持保留同切分基準 | 歷史 E0 重現至 E1 原生 mAP50–95 由 0.138118 到 0.155125，訓練長度與排程同時改動。 [E1](../results/E1/E1_analysis_summary.md) | 把 E1 當可追溯對照。未來固定資料、seed、排程與算力，逐因子比較 epoch 或容量對 AP、Recall、資源的影響，避免由單次差值判定最佳容量。 |
| 4．多模型融合｜支持局部互補；全面採用不支持 | P1 在 Calibration 相對 B 新增 15 個命中，其中 Small 4 個，AP −0.001560；相對等介入數對照的 CI 跨零。 [P1](../results/E6/p1-calibration.md) | 只對有明確互補訊號的子群測試定點介入。保留單模型與等介入數對照，量測淨增命中、FP、延遲及 paired CI。局部命中數不足以支持增加部署成本。 |
| 5．TTA 與定位｜支持固定流程的研究價值 | D3 在 Calibration 相對 T2 +0.0012843 AP，高 IoU 命中維持 377，74 個 TTA 新命中保留 72 個，原判定 Research Value。 [TFM-01](../results/E6/tfm01-results.md) | 保留 T2 與 D3 機制拆分。未來以獨立資料與固定匹配對照檢查高 IoU、視角不一致、TTA 命中保留和額外延遲。外部分數本身無法拆解定位收益。 |
| 6．評分與選模｜支持多指標決策 | 既有 A 在共同 Holdout 0.210057，T2 0.196126；T2 在後續賽後外部比較 Private 較高。 [TTA 結案](../results/E6/tta-external-closure.md) | 預先指定主要 AP、尺寸 Recall、背景 FP 與 CI 決策條件，分開呈現外部探索。目標是降低單一指標選模偏誤，官方等價仍 INCONCLUSIVE。 |
| 7．切分與獨立驗證｜支持角色分離；外部泛化待驗 | formal-final-v1 Train／Validation／Test 為 21,347／5,337／3,000；Validation 參與選模，D3 無獨立 Holdout。 [Phase 8B](formal-research-audit-phase8b.md) | 先凍結策略與門檻，再以獨立隊列檢查自然人級交集及異 ID 重複，維持 Test 無回饋。目標是驗證跨人與跨來源效能。 |
| 8．效率與重現性｜支持有條件的快取 | 正式 FAST_RESUME 209 批命中，末段訓練自第 28 輪接續，捨入指標重算最佳第 29 輪。 [正式 Intake](final-colab-formal-intake.md) | 保存批次雜湊、權重、切分、種子及環境，另留可核對的 optimizer／RNG 狀態。未來用小型中斷／恢復對照量測耗時及數值穩定度，既有回執依賴來源未變更。 |
| 9．醫學影像應用｜待驗 | 0.18128744 是共同 Validation 的正式內部 RSNA-style AP；歷史截止後 Private 0.14161 屬另一權重。 [最終權威數據](final-delivery-phase9.md#最終權威數據) | 在任何應用前，以已授權、多來源、具獨立標註的資料評估跨院差異、分群召回、誤判代價及閱片者介入。目標是量化適用範圍與失效情境，本研究未驗證臨床效益。 |

## 歷史報告素材

E6 最後一輪已完成正式 Intake；兩軌均未通過凍結閘門，新增模型開發停止。[Shift 驗收](../results/E6/fe-shift-results.md) · [Small 驗收](../results/E6/fe-small-results.md)

E6 最後一輪採固定 E1 平移與同初始化等更新量的 Small 取樣對照，皆為準備中。新結果須依事前閘門及停止政策審查。[最終探索協議與 Notebook](../results/E6/final-exploration-protocol.md)

LPQ-01 已完成歷史 Quality Dev 探索及 Intake 驗收，原定救援增益閘門未通過。[等介入比較及證據缺口](../results/E6/lpq01-results.md)

TFM-01 完成 Calibration 診斷並停止於 Research Value。LPQ-01 只完成工程實作及合成驗證，真實像素及 Colab 待 Smoke。[TFM-01 結果](../results/E6/tfm01-results.md) · [LPQ-01 工程交付](../results/E6/lpq01-notebook-delivery.md)

E6 主線 A 已結束固定權重解析度 Pilot。R768 在較低 IoU 的 AP 改善，高 IoU 下滑，Small Recall 持平，判定 No-Go。[正式結果與圖表](../results/E6/resolution-pilot-results.md)

E6 主線 B 已完成固定 Calibration 互補診斷。E2／E4-H 的獨立候選覆蓋保留 Research Value，現有部署訊號不足以提出正式局部整合。[結果與驗收](../results/E6/existing-rescue-complement.md)

E6 下一步採解析度與既有候選互補雙主線。兩件工作各自核准和驗收；目前可引用固定協議及已確認的互補證據。[雙主線紀錄](research-insights.md) · [解析度協議](../results/E6/resolution-pilot-protocol.md)

TTA 定位補充診斷以 D0／D1／D2 固定框數與分數，呈現同病灶互補及 confidence 選框限制。[定位診斷與圖](../results/E6/tta-localization.md)

E6 當前設計比較異質 detector 的定點救援與獨立小框救援。以既有 Oracle 說明空間，並列重疊誤報反證，兩案均待正式核准。 [設計圖與比較條件](../results/E6/heterogeneous-rescue-proposal.md)

E6 TTA v1.1 已有探索結果。報告建議並列 T0 原分數、T1 單調位移與 T2 一致性，交代 AP 點估計改善、背景 FP 超限及兩個配對區間跨 0。 [正式結果及比較圖](../results/E6/tta-v11-results.md)

E6 Train-only ROI Pilot 已執行。報告並列 Candidate AP 明顯下降、固定操作點的 Recall／AP 增益與 FP 代價，以及低信心受限預算區間跨 0 的限制。ROI 判定 Research Value。可使用正式結果圖、A／B／C 對照與裁切示意。水平翻轉一致性為待核准設計，具備幾何映射、對照及判定流程圖。 [ROI 驗收與圖表](../results/E6/roi-pilot-results.md) · [補件](../results/E6/roi-supplement.md) · [TTA 待核准協議](../results/E6/tta-consistency-protocol.md)

E6 Phase 1 報告分開呈現四方向的診斷、Oracle 理論反事實與可部署證據。單模型 A 是建議平衡結案方案。E2 的獨有命中與反事實增益可報告為局部能力，尚無可實現的選框方案。 [篩選結果與待審協議](../results/E6/README.md)

E7 互補性以固定 Calibration 描述。建議展示「共同跨越入場門檻」及「E5 在新增框群缺乏可分離程度」，Oracle 明列不可部署。正式 0.05 的 Research Value 與排名沿用現有紀錄。 [報告、圖表與方法矩陣](../results/E7/round2/e1-transfer-complement.md)

雙候選正式報告分列 Balanced 0.050 與 Score-oriented 0.100，含 Bonferroni 區間與漏檢取捨。 [正式驗收](../results/E7/round2/soft-nms-dual-holdout.md)

雙候選外部驗證準備已完成。Test 框數差異以無標籤輸出比較呈現。 [公開回執](../results/E7/round2/soft_nms_dual_export_receipt.json)

### E7 Round 2 結果

報告應區分歷史 Go／No-Go 與事後四級研究資格。量化門檻已於 2026-12-09 核准生效；Pareto 前緣用於解釋取捨。 [決策回顧與 Pareto 證據](../results/E7/decision-review.md)

最後一次 Soft-NMS 操作點修正顯示，0.050 在既定 Recall 約束下通過 Calibration Go。報告時保留原 0.100 的 AP／Recall 代價與既有跨模型融合 No-Go。 [診斷、結果與 Freeze](../results/E7/round2/soft-nms-final.md)

可用校準對照說明互補命中與 FP 代價。A 0.66 改善 E4-H 的 AP，但 Recall 損失超出門檻。並集與融合增加 Small 命中，整體 AP 未改善。凍結結果為無可行候選，保留 E7-R1。 [正式比較與轉移](../results/E7/round2/README.md)

報告時可先用 README 的目前最佳成果，再讀 [E7-R1 外部驗收](../results/E7/round1/external-acceptance.md) 及 [內外部可靠性分析](internal-evaluation-reliability.md)。原 Round 1 README 為提交前的凍結紀錄。

報告應分開呈現 A 的 Balanced AP 0.210057、B 的探索 AP 0.225822 與 Private 0.13407、E5-F2 的 Public 0.09126。說明 B 的歷史 No-Go、例外和漏檢代價。 [結案紀錄](../results/E7/round2/soft-nms-closure.md)

從 [研究總覽](#研究總覽) 建立故事線，查 [各實驗索引](#各實驗索引) 取用正式證據，再依 [圖表閱讀指引](#圖表閱讀指引) 和 [簡報建議架構](#簡報建議架構) 排版。報告新增實驗時，依 [持續更新規範](reporting-workflow.md) 更新本頁。精確數字請直接引用各組結果頁。

## 研究總覽

**背景與問題。** RSNA 2018 Pneumonia Detection Challenge 使用胸部 X 光，要求定位與可能肺炎相關的肺部陰影。這個專題的模型輸出是陰影候選框和信心分數。物件偵測能評估框是否找對位置、是否漏框，以及每張影像多畫了幾個框。這些證據用於課堂研究，未驗證臨床診斷用途。 [RSNA 競賽說明](https://www.rsna.org/artificial-intelligence/ai-image-challenge/rsna-pneumonia-detection-challenge-2018)

**資料與公平比較。** 使用 Kaggle Stage 2 的胸部 X 光及 bounding box 標註。專案將 DICOM 影像轉為 512×512 PNG，標註轉為 YOLO 格式。E0 SSD 的固定清單共有 Train 21,347 張、Validation 5,337 張，以 `patientId` 隔離，版本為 `stage2_seed42_v1`。三種影像分組用來解讀錯誤：Lung Opacity、No Lung Opacity / Not Normal、Normal。偵測模型只預測 `opacity` 框。原 Historical E0 的切分一致性仍待核對。 [Kaggle 資料說明](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/data) · [專案資料與切分](reproducibility.md)

**基準與實驗假設。** YOLOv8n 提供預訓練權重及單一模型的框預測，適合作為 Colab 上可重現的較小基準。研究順序是先建立固定切分基準，再測試訓練長度、模型容量、後處理、難負例、分類融合，最後用 ablation 檢查各策略的貢獻。報告可把 RSNA 2018 公開競賽解法當作方法啟發，採用哪個策略及其效果以本專案的實驗為準。 [YOLOv8 架構與模型](https://docs.ultralytics.com/models/yolov8/) · [RSNA 競賽獲獎公告](https://www.rsna.org/media/press/i/2059) · [實驗總表](experiment-matrix.md)

| 指標 | 報告時怎麼說 |
| --- | --- |
| Precision、Recall | Precision 描述預測框中有多少配對正確。Recall 描述標註框中有多少被找出。兩者須連同評估條件閱讀。 |
| mAP50、mAP50–95 | 分別在 IoU 0.50 和 IoU 0.50～0.95 多個門檻下彙總 AP。mAP50–95 是 E1 的主要比較指標。 |
| TP／FP／FN、FP/image | 採指定信心門檻、NMS 和一對一框配對計算。FP/image 是每張影像的平均誤判框數。沒有 GT 框的影像可有 FP，沒有正框可漏。 |
| RSNA 官方評分、Kaggle Competition Score | 本機可按公佈規則算逐影像 AP，Kaggle Score 另指伺服器對提交的記分。兩者與 YOLO Validation mAP 分欄記錄。 [E1／E2 本機分數與候選限制](rsna-ap.md) |

**可報告的結論。** E0 SSD 與 E1 的正式驗證指標已核對。E1 的 Recall 和兩項 mAP 上升，Precision 略降。在相同診斷門檻下，E1 的 FN 減少，但 FP 增加，異常無陰影組的 FP/image 也上升。這支持把 30 epochs 作為 E2 的比較基準，同時保留誤判分析。單次結果無法拆分訓練長度與排程的影響。E1 本機已核對 Run Manifest 的 47／47 項，E2 正式產物已驗證，E3 Phase 1／2 已完成，E4 正式摘要已核對，E5 內部驗證已完成，E6 維持 Planned。 [E0 正式結果](../results/E0/README.md) · [E1 正式結果與核對範圍](../results/E1/E1_analysis_summary.md)

## 各實驗索引

各組依「研究目的 → 實驗設計 → 控制變因 → 實際結果 → 圖表 → 研究解釋 → 限制 → 下一步」閱讀。Planned 組先列目的、計畫和預期比較。最佳 epoch、環境版本與耗時缺少證據時填待核對，切勿從設定草稿推定實際值。

### E0：Historical 與 Reproduced SSD

| 欄位 | 報告素材 |
| --- | --- |
| 研究目的 | 建立 YOLOv8n 物件偵測基準，供後續實驗比較。 |
| 實驗設計 | Historical 是最初的 Notebook 實驗。SSD 正式基準為 `e0_rerun_ssd_v1`，預訓練 YOLOv8n、512、10 epochs、batch 32、seed 42、workers 0，實際 optimizer 為 AdamW，初始 LR 0.002。執行環境記錄 Tesla T4、Python 3.13.16、PyTorch 2.14.1+cu130、Ultralytics 8.3.40。 [設定](../configs/E0.json) |
| 控制變因 | 後續比較使用 SSD 的 `stage2_seed42_v1` 與相同驗證條件。分組診斷使用 confidence 0.10、NMS IoU 0.70、配對 IoU 0.50。 |
| 實際結果 | Historical 的 YOLO 驗證與 Kaggle Late Submission 另列。SSD 的原生驗證四項指標及分組 TP／FP／FN 已核對。SSD 訓練日誌耗時見 E1 比較摘要。 [E0 結果](../results/E0/README.md) · [E1 比較摘要](../results/E1/E1_analysis_summary.md) |
| 圖表 | E0 SSD 訓練曲線、各組平均 FP，詳見下方核心圖。 |
| 研究解釋 | SSD 曲線的 Recall 會波動，兩個 mAP 指標在 10 個 epoch 中整體上升。陰影陽性組的平均 FP 最高，無陰影但非正常組也有明顯誤判。 |
| 限制 | Historical 的原始切分與 Kaggle 回執待查，跨版本的差異不能歸因於單一因素。 |
| 下一步 | 用 SSD 固定切分比較 E1 的訓練長度。Historical 原件與 SSD 匯出留在私有 Drive／ZIP。 [E0 實驗紀錄](../experiments/E0.md) · [私有來源與雜湊](../results/E0/README.md#正式輸出圖與來源) |

### E1：延長 YOLOv8n 訓練

| 欄位 | 報告素材 |
| --- | --- |
| 研究目的 | 觀察同模型從 10 延長到 30 epochs 是否改善 mAP50–95。 |
| 實驗設計 | `e1_yolov8n_30ep_v1`。計畫採預訓練 YOLOv8n、512、30 epochs、batch 32、seed 42、workers 0、AdamW、初始 LR 0.002、無 Mosaic。正式 Run 記錄 Tesla T4、Python 3.13.16、PyTorch 2.14.1+cu130、Ultralytics 8.3.40。已核對環境與耗時。 [設定](../configs/E1.json) |
| 控制變因 | 以 E0 SSD 的 `stage2_seed42_v1`、驗證集、模型與評估條件為基準。已用匯出檔核對設定、環境及切分雜湊。衰減週期隨 epoch 數延長。 |
| 實際結果 | 四項指標與差值已用正式匯出覆核。best epoch 為 30，訓練日誌記錄 12,220 秒。 [比較摘要](../results/E1/E1_analysis_summary.md) |
| 圖表 | 正式結果頁匯入 8 張 E1 圖。課堂優先使用指標比較、訓練總覽及分組 FP/image。 |
| 研究解釋 | 正式結果支持維持 30 epochs 作為 E2 基準。Recall 上升伴隨 Precision 小幅下降，固定門檻的 FN 下降、FP 增加。 |
| 限制 | Run 產物已核對。Dataset Cache Sidecar 與 Stage 2 來源已於原始訓練流程完成來源驗證，但尚未由目前工作區獨立核對原始檔案。E0 的 Albumentations 版本未確認。 |
| 下一步 | E2 用同切分、同評估條件與 30 epochs 比較 YOLOv8s，重點追蹤 mAP50–95 與異常無陰影組 FP/image。原件位置為私有 Drive 的 `RSNA_Project/E1/runs/e1_yolov8n_30ep_v1/`。 [E1 實驗紀錄](../experiments/E1.md) |

### E2｜模型容量

以相同切分、30 epochs、主要訓練設定和評估規則比較 YOLOv8n 與 YOLOv8s。正式產物與跨 Run 回執已驗證，研究結案。簡報先用 E0 SSD／E1／E2 四指標及收斂圖交代基準，再用同圖事件與配對區間解釋少誤判、多漏檢的取捨，最後用成本分面支持保留 E1。 [跨模型簡報圖](../results/E2/E2_analysis_summary.md#跨模型簡報圖)可以說「這次 mAP 小幅提高，但 Recall 下降，成本也上升，因此保留 E1 作為後續的低成本基準。」最佳 Epoch、實際環境、效率、完整圖說與限制見正式摘要。 [實驗設計](../experiments/E2.md) · [正式結果與圖表](../results/E2/E2_analysis_summary.md) · [E3～E6 決策](E3-E6-research-decision-review.md)

同圖配對顯示 E2 的背景誤判影像較少，但陽性完全無 TP 的影像較多，主要來自完全無門檻以上預測。簡報可用共同／獨有事件表及配對區間說明取捨，並將無預測與有預測但未配對分開解讀。 [同圖配對與方法](../results/E2/E2_analysis_summary.md#e1e2-同圖配對)

### E3｜Phase 1／2 結案

用同一個 Recall 下限比較兩模型。左圖是校準集搜尋，右圖只看凍結點與基準。兩模型都選回 0.10，代表在目前候選與 NMS 下，信心門檻調整沒有帶來額外的背景 FP 降低。保留集屬內部評估。 [圖表、結果與限制](../results/E3/README.md)

以 Phase 2 的 Recall–背景 FP/image 為主圖，指出低 NMS 的 Recall 未達標、高 NMS 背景 FP 增加。兩模型在保留集選定點皆達標。Phase 1 圖供補充；兩階段分別固定另一參數。 [主圖與圖說](../results/E3/README.md#phase-2固定-confidence-的-nms-sweep)

### E4｜正式摘要已核對

主 AP 圖顯示 E4-H 相對 E4-R 改善，但仍低於 E1。簡報以 Forest Plot 交代配對區間，再用核心差異圖說明 FP 降低與 Recall 下降。 [研究報告與圖表](../results/E4/README.md) · [Checkpoint 2](../results/E4/checkpoint-2.md)

E4 的同圖分析與六張私有病例已核對。報告時可用同圖事件表說明背景誤報消失與新增可以同時發生，再用 GT 轉移解釋 Recall 下降。病例僅供有權限的組員審閱，代表性以完整內部驗證統計為準。 [E4 逐患者分析](../results/E4/error-analysis.md#逐患者錯誤轉移與代表性病例)

### S1／S2｜已完成的補充研究

課堂 Checkpoint 2 以 E0～E4 為範圍。正式 Repository 另收錄 S1 定位診斷與 S2 縮框對照。S1 可用病灶大小分層圖說明 Small GT 的 Recall 較低，以及低信心候選存在與正式救回之間的差別。S2 可用校準曲線交代原框在預設網格中 AP 最高，保留集確認倍率 1.00 原框與選定設定一致。 [S1 正式結果與圖表](../results/S1/README.md) · [S2 正式結果與圖表](../results/S2/README.md) · [Research Roadmap v2](E3-E6-research-decision-review.md#research-roadmap-v2)

外部評估已完成正式執行，E7-R1 Private、E5-F2 Public 領先。E7-R1 的共同 Holdout AP 提升，小病灶 Recall 下降。課堂 Checkpoint 2 範圍仍為 E0～E4。 [Round 1 圖表與取捨](../results/E7/round1/README.md) · [外部評估及公開圖](../results/external/README.md)

### E5｜Completed；E6｜當時規劃

| 實驗 | 研究目的 | 實驗設計與控制變因 | 預期比較與報告素材 |
| --- | --- | --- | --- |
| E5 · ResNet18＋YOLOv8 | 抑制背景誤報、救回低信心候選及改善小病灶 Recall。 | 以 E1 原操作點與 detector-only 門檻對照，比較 Hard Gating、Soft Fusion 和 Conditional Threshold。 | E5-B 可報告 Development 的 AP 選模與早停，原 Train 全集已獨立比對。Holdout 的 F3 減少 9 個背景 FP，但失去 2 個 TP，AP 差異區間跨零。 [實驗規劃](../experiments/E5.md) · [正式分類圖表及限制](../results/E5/README.md) |
| E6 · 策略整合與 Ablation Study | 確認有證據支持的策略能否提供獨立或互補貢獻。 | 先以最小消融分辨單項及組合，長期再拆解 HNM 難度與跨輪多樣性。 | 比較 AP、Recall、錯誤轉移及成本。分類融合按 E5 結果決定，全局縮框暫不納入。 [實驗規劃](../experiments/E6.md) |

## 圖表閱讀指引

成果圖建議依[Phase 4 研究問題導覽](visualization-index.md#phase-4數據圖與研究問題)取用。歷史外部、共同 Holdout 和 D3 Calibration 請維持各自圖說；正式重訓的共同 Validation 結果、逐輪指標及圖表取用限制見 [Phase 7 正式 Intake](final-colab-formal-intake.md)。

### 核心素材

| 素材與路徑 | Run | 顯示什麼、為什麼使用 | 口頭說法與限制 |
| --- | --- | --- | --- |
| [E0 SSD 訓練曲線](../results/E0/rerun-training-curves.png) | `e0_rerun_ssd_v1` | 逐 epoch 訓練及驗證 box loss、Precision、Recall 和兩個 mAP。交代短版基準的學習歷程。 | 「驗證 box loss 整體下降，mAP 大致上升，Precision 和 Recall 有波動。」曲線是逐輪紀錄，最終獨立 Validation 和最佳權重選取另有依據。 |
| [E0 SSD 各組平均誤判框](../results/E0/rerun-fp-per-image.png) | `e0_rerun_ssd_v1` | 比較三個影像分組的 FP/image。異常無陰影組明顯高於正常組，值得追查。 | 「在同一門檻下，異常但無陰影影像平均多出較多誤判框。」縱向分組來自原始類別，條長是平均框數，不是有誤判的影像百分比。 |
| [E0／E1 指標比較圖](../results/E1/plots/e0_vs_e1_metrics.png) | `e0_rerun_ssd_v1`／`e1_yolov8n_30ep_v1` | 正式獨立 YOLO Validation 的四項指標。 | 「Recall 與 mAP 提高，Precision 略降。」差值請用百分點。本圖不提供分組錯誤或 Kaggle 分數。 |
| [E1 訓練總覽](../results/E1/plots/training_summary.png) | `e1_yolov8n_30ep_v1` | 30 輪 Train／Validation box loss 與兩項 mAP。 | 「後段 mAP 增幅變小，最高點仍在第 30 輪。」逐輪數值與 best.pt 獨立評估分開。 |
| [E0／E1 分組 FP/image](../results/E1/plots/e0_vs_e1_fp_per_image.png) | `e0_rerun_ssd_v1`／`e1_yolov8n_30ep_v1` | 比較相同診斷條件下各組平均誤判框。 | 「異常無陰影組的平均 FP 上升，是下一階段要追蹤的代價。」FP/image 不等於有誤判的影像比例。 |

### 輔助分析與私有素材

E1 的詳細 mAP 曲線、Precision–Recall 診斷、TP／FP／FN、TP 框 IoU 與 FP Confidence 分布，見 [E1 報告圖表索引](../results/E1/E1_analysis_summary.md#報告圖表索引)。該頁保留各圖的主要觀察、評估條件和限制。其餘 18 張圖及逐筆資料由 Run 持有者保存在私有 Drive `RSNA_Project/E1/runs/e1_yolov8n_30ep_v1/evaluation/`。

**完整資料留在私有 Drive。** 權重、原始影像、固定切分清單、逐筆預測和 GT、未選用的 E1 分析圖及原始 Manifest 由 Run 持有者管理。GitHub 優先放核對過、能支撐一個報告問題的少量彙總圖。 [公開檢查規範](reporting-workflow.md#公開與版本檢查)

## 簡報建議架構

| 頁面 | 建議重點及圖表 | 口頭說明 | 避免的誤讀 |
| --- | --- | --- | --- |
| 1. 研究背景 | 說明 RSNA 胸部 X 光任務。用一張自行畫的無病患資料示意圖。 [研究總覽](#研究總覽) | 「我們用偵測框標出影像上的陰影候選位置。」 | 把模型輸出稱為臨床確診。 |
| 2. 問題與目標 | 用「影像 → 模型 → 框＋信心」示意流程。 [研究總覽](#研究總覽) | 「除了有沒有偵測到，也要檢查位置和多畫的框。」 | 只用整張影像準確率解釋定位。 |
| 3. 相關研究 | 引用 RSNA 競賽與 YOLOv8，用策略對照表說明靈感。 [研究總覽](#研究總覽) | 「公開方法提供策略方向，這個專題再逐項驗證。」 | 把競賽名次或他人模型效果當自己的成果。 |
| 4. Dataset 與前處理 | 放切分及 DICOM → PNG／YOLO 標註流程示意。 [資料流程](reproducibility.md) | 「後續比較共用同一份 patientId 切分。」 | 混用 Kaggle Test、專案 Validation 和 Historical 切分。 |
| 5. Baseline 與設定 | 放 E0 SSD 設定表和核心訓練曲線。 [E0 索引](#e0historical-與-reproduced-ssd) | 「先用 10 epochs 設基準，再看可比較的變更。」 | 把逐輪最高點直接當作獨立驗證。 |
| 6. 實驗設計 | 用實驗總表呈現每組主要變因和控制條件。 [實驗總表](experiment-matrix.md) | 「先固定切分與指標，每組只回答一個主要問題。」 | 忽略 epochs 改變也會改變排程。 |
| 7. 實驗結果 | 課堂簡報呈現 E0～E4，Repository 另收錄 S1／S2，E5 的內部 Holdout 另見 Repository，E6 尚未執行。 [各實驗索引](#各實驗索引) | 「我們從訓練長度、模型容量、後處理及負樣本策略比較各種取捨。」 | 把 Planned、Smoke 或待覆核值當正式結果。 |
| 8. 指標比較 | 使用 E0／E1 正式比較圖，精確差值查正式表。 [E1 結果](../results/E1/E1_analysis_summary.md) | 「主指標 mAP50–95 的變動要跟 Recall 和 Precision 一起看。」 | 混淆百分比與百分點，或把 YOLO mAP 當 Kaggle Score。 |
| 9. 錯誤分析 | 用 E0／E1 分組 FP/image 和 E1 的 TP／FP／FN。 [圖表閱讀指引](#圖表閱讀指引) | 「先看哪些分組多畫框，再檢查漏框或定位偏差。」 | 把 FP/image 當 FP 影像率，或把無 GT 組當 FN。 |
| 10. Ablation Study | E6 完成後加一張逐項移除的對照表。 [E6 紀錄](../experiments/E6.md) | 「每次拿掉一項，觀察模型表現及成本變化。」 | 一次移除多項後把差異全歸給單一策略。 |
| 11. 研究限制 | 列出切分來源、單次訓練、環境與原始資料核對範圍。 [E1 限制](../results/E1/E1_analysis_summary.md) | 「結果限於目前的資料切分、環境與評估條件。」 | 由單次驗證結果推論外部泛化或臨床效用。 |
| 12. 結論與下一步 | 用一張「證據 → 決策 → 下一組比較」表。 [實驗總表](experiment-matrix.md) | 「E1 仍是融合對照。F3 的校準優勢未延續至保留集，因此 E6 暫以 E1 為參考。」 | 把 E5 校準優勢當成 Holdout 優勢，或提前承諾 E6 會改善。 |

- E6 P1 Calibration 已完成（Research Value），兩組均救回 15 個 GT，定點選擇沒有淨新增命中。P2 待核准。 [正式結果](../results/E6/p1-calibration.md)

- P2 Calibration ???No-Go??????P1 ?? Research Value?? 5?6 ?????? [????](../results/E6/p2-calibration.md)

E6 Discussion 可引用逐影像 AP 歸因、TTA 的高 IoU 與獨有命中，以及定位 Oracle 的適用範圍。 [Research Insights](research-insights.md)

E6 固定 E5-B 選擇性背景抑制在 Calibration 未達 AP 門檻；可用於說明降低背景分母代價仍不足以取代有效召回與定位收益。 [正式結果與圖表](../results/E6/e5-background-gate-calibration.md)

正式重訓的論點邊界、分數歸屬與最終交付風險見 [Phase 8B 獨立研究稽核](formal-research-audit-phase8b.md)。
