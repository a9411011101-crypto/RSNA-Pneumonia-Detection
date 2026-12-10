# E7 Learned Quality × E5｜原始需求完成度驗收

逐章依原始 17 章 Prompt 審查工作區，沿用 `e7-lq-e5-calibration-diagnostics-v1` 的報告、彙總和私有 CPU 回執。原分析及其歷史分割未重跑。此頁補足證據索引、方法矩陣及決策邊界。PASS 表示該章已具所需證據。PARTIAL 表示有實質結果但仍有缺口。MISSING 表示未見所需產物。BLOCKED 表示工作有明確的外部依賴。

## 17 章驗收表

下表的「報告」指原 [互補性診斷](e1-transfer-complement.md)，「摘要」指其 [JSON](e1-transfer-complement-summary.json)。Status 評估本輪資料可支持的完成度，與各正式模型的 Go／No-Go 相互獨立。

| 章 | 原始要求 | 實際完成與證據 | 判定 | 缺項、原因與補做決定 |
|---:|---|---|---|---|
| 1 | 以歷史 Pilot、Calibration、Holdout 與外部成績界定 CPU 診斷及研究決策 | 報告首段與「資料隔離與重現」。正式 Holdout 的 +0.002808 與跨零 CI、Private 0.13177 與 Research Value 另有固定回執 | PASS | 無需補做。歷史外部分數用於背景 |
| 2 | 新診斷僅用 Calibration／Train-only，保護所有 Freeze | 程式 `run` 驗證固定切分互斥。`classifier` 只取核准 Calibration 成員的分數。摘要 `partition` 與來源雜湊 | PASS | 讀取 ZIP 全檔與切分 ID 用於身分和隔離驗證，個別 Holdout GT、預測與分數沒有用於分析 |
| 3 | 核對 E1 封存、A/B、三權重、Pilot、E5、E4／S1／S3、GT 定義及評分來源 | `pinned_freeze`、`load_inputs`、`classifier`、摘要 `transfer_sources`、`classifier`、來源連結。核對 E5-B Train-only 發布回執、checkpoint、分數雜湊及固定資料對齊 | PASS | 最小來源齊備。代理逐框和實際權重位元的證據限制見第 7 章 |
| 4 | 三權重的逐框、逐 GT、逐影像增損與階段機制 | 報告「候選、GT 與影像增減」、摘要 `association.{0.05,0.1,0.15}.{totals,size_transitions,groups}`、歸因圖。與歷史背景／重複／定位 FP 及 GT 增損對帳 | PARTIAL | 逐事件群組與共留框相對名次已追蹤。未保存每位競爭框施加衰減的完整反事實，無法對每案拆成單一因果。不需為決策補跑 |
| 5 | Small GT 候選、定位、門檻、衰減、配對與救援瓶頸 | `association.*.small`、`size_transitions` 及 Oracle D。0.05 和 A 首要瓶頸分布 67／232／29／6／0／3。尺寸與配對沿用正式定義 | PASS | 入場後原因合報為 Soft-NMS／最終門檻。Small 的確切可部署救援數未知，無需補跑 |
| 6 | E5 對全部指定群組的分布、框／影像分離、類別／尺寸差異及誤傷風險 | `groups` 涵蓋新增／失去 GT、A 的 TP／背景 FP、Duplicate 和 Localization 增減、原無框新出框。`separation.box/image` 有 AUC、Average Precision 及保留／去除曲線 | PASS | 充分群組公開分位數。少於五影像的群組僅公開計數，空群無可估分布。0.05 的框級／影像級均為 7 對 25，樣本依賴限制亦已記錄 |
| 7 | 代理到 E1 特徵差異、極端分數、孤立／競爭與局部排序 | 報告「Small 瓶頸與 Distribution Shift」、摘要 `distribution.features`、`near_zero/near_one`、`groups.*.flags`。在 0.05 新增背景框中，0/25 極端、25/25 有重疊鄰居 | PARTIAL | 缺代理逐框，無法直接比較全分布。現有旗標未形成全候選孤立／競爭的分層效益，也無正式局部排序的部署試驗。既有資料已能指出增益來自救援，暫不加做 |
| 8 | 既有方法的十面向矩陣、四類證據，含非 E5 選項 | 原報告矩陣列齊所有方法，但 A/B 合列、面向與證據標記不完整。本頁拆開 A/B，補齊十面向，引用 E2 同 GT 配對及 R2 跨模型證據 | PASS（文件補缺後） | B×Learned Quality、A-only 可部署選擇及 E2／E4 的選擇性整合均未驗證。原要求為盤點與判斷，此輪不新增正式融合 |
| 9 | A/B/C/D GT 輔助反事實，按正式規則重算八門檻 AP 及偵測指標 | 摘要 `oracle` 有 6 個版本，含 D＋A、D 只排序。每項有 `iou_ap`、TP／FP／FN、P/R/F1、FP 分型與三尺寸 Recall。程式 `oracle_output`／`metrics`；合成測試確認重新配對及去重 | PASS | Oracle 是已定義的理想化反事實，無需另追全域上界 |
| 10 | 至少三種可實作方案，列訊號、公式／順序、優劣、資源、消融 | 報告「待審融合設計與停止規則」已有 A 選擇性門控、B 動態介入、C 局部排序。下文補足選擇性候選的比較條件與非 E5 邊界 | PASS（文件補缺後） | 方案為待審設計。部署效益沒有實驗支持，無需驗算新設定 |
| 11 | 依證據排序，提出備選、最多五設定、成功與停止規則 | 原報告列四個條件式設定及 B 描述性對照，Go／Conditional／Research Value／No-Go、至多一 Freeze、後續 Bootstrap 另案。見本頁決策 | PASS | 原門檻完全保留。主備選現階段均不啟動 |
| 12 | 預算 6／4／2、外部分數不可選模、新 CSV 不生成 | 報告預算段與 [外部驗證](e1-transfer-external.md)、[台帳](../../../docs/leaderboard-submission.md)。本輪保留 2 次及最後兩小時 | PASS | 無需追加預算／提交 |
| 13 | 監控要有階段、影像／候選、Oracle 工作量、ETA、資源、日誌與退出 | `src.execution_monitor` 包裝實測，私有 `_inbox/E7/lq-e5-diagnostics-monitor/` 最終回執完成 6/6 階段、3 組各 2,668 影像／47,884 框、6 個 Oracle 各 2,668 張。worker 9.72 秒，監控壁鐘 21.4 秒，退出碼 0 | PASS | 異質階段不外推全程 ETA。worker 短於 heartbeat 週期，保留資源快照和真實工作量，已完成結果無需 Resume |
| 14 | 不重訓／推論／調參／Holdout／Kaggle／E6 或修改正式產物 | 新工作區內容限公開程式、測試、報告與 SVG；原程式只有舊權重診斷與 GT 輔助 Oracle | PASS | 未見越界輸出，不執行新實驗 |
| 15 | 報告、摘要、十類圖表資訊及研究文件同步 | 4 張 SVG 的多面板、Markdown 矩陣及 Mermaid；下表逐項對應。README、里程碑、矩陣、日誌、圖表索引、決策和報告指南已更新 | PARTIAL | 孤立／競爭全體分層與代理逐框分布缺口同第 7 章。三權重增損有資料表，SVG 的歸因面板僅畫 0.05。暫不補圖 |
| 16 | 測試、隔離、隱私、Freeze、圖再生與 Git 同步 | 原回執 36 項 CPU 測試及相對連結檢查。此次以現存成品重驗，再生 SVG，檢查公開檔名、隱私與 Git diff。驗收前 GitHub 分支 SHA 已直接查得為 `1470397f07da3ee56d98fb79b0e9181c141a15d8` | PARTIAL（原交付） | 原交付未同步，原因為 Git 沙箱權限。本次更新之 Commit、Push 與同步以執行回報的 Git 實查為準 |
| 17 | 逐答 15 個問題並給出清楚決策 | 原報告各節提供多數答案，下文補成 15 題索引，分開 0.05 × E5 與其他整合的證據 | PASS（文件補缺後） | 未驗證的方向保持未驗證，不推導無效或保證有效 |

## 第 8 章｜原矩陣與逐面向補充

原矩陣保留於 [既有實驗互補性矩陣](e1-transfer-complement.md#既有實驗互補性矩陣)。以下使用 **D** 直接實驗、**I** 間接線索、**R** 具反證的特定用法、**U** 未驗證互補假設。空缺寫 U，表示未找到足以判定的證據。括號 Cal／HO／Full 各指固定 Calibration／共同 Holdout／完整 Validation 的封存彙總。

| 方法 | 背景抑制 | 重複抑制 | 病灶找回 | Small | 定位品質 | 候選排序 | 整體 RSNA AP | Recall／Precision 取捨 | 可重用產物 | 整合成本與風險 |
|---|---|---|---|---|---|---|---|---|---|---|
| E1 YOLOv8n | D Cal 460 FP 基準 | D Cal 236 基準 | D Cal 原始候選可覆蓋低信心漏檢；U 可部署救援 | D Cal 73/337 | D S1/S3 有 IoU 錯誤與失配分析 | D 原信心基準 | D Cal 0.176668，HO 0.191981 | D Cal R 51.10%，HO R/P 53.88%／32.35% | NMS 後完整候選、評估 Manifest | CPU 低；原 NMS 移除候選不可復原 |
| E2 YOLOv8s | D Full 背景 FP 926→841 | U 同框去重淨效益 | D Full 66 個 E1 獨漏、94 個 E2 獨漏 | U 獨有命中的尺寸與可部署選擇 | D Full 同 GT 配對；I 誤差機制 | U 跨模型排序 | D HO 0.186114；R 單靠容量全面改善 | D Full TP 996→968，FP 2,125→1,949 | 同圖配對 JSON、正式報告與封存回執 | CPU 可重用報告；逐框整合須另驗 E2 Calibration 封存、來源與尺度 |
| E4-HNM | D Cal E4-H 869，E1 460 | D Cal 252，E1 236 | D Cal 相對 E1 獨有 89 GT | D 獨有 Small 33，Cal Small TP 101 | D IoU 0.50 同 GT 配對，U 座標融合穩定增益 | R 既有全域並集／WBF／加權不足 | D Cal 0.161458，HO 0.182594 | D Cal R 59.46%，背景代價大 | E1／E4-H 對齊封存及 R2 結果 | 雙模型 CPU 重放低成本；部署額外推論，需獨立篩選保護 FP |
| E5 ResNet18 | I S3 有群組差異；R 在 0.05 增量群 AUC 0.497 | R 同圖共享分數，無獨立框排序訊號 | I 歷史 F2 可救援；U 此子群保護能力 | U 單獨影像分數能否救援 | U 無框座標輸出 | R 同圖 p 相同 | 不適用偵測 AP；D Development 分類 ROC-AUC 0.883089 | D 實測 F1/F2/F3 見下 | Train-only 模型及核准分數 | 封存 CPU 低；部署添分類器，低分陽性風險 |
| E5-F1 | D Cal 總 FP 少 7，背景有改善 | U 框級去重效益 | R Cal 失 6 GT | U Small 保護 | D 幾何不動；U 定位改善 | D 硬門控，共留圖內排序不動 | D Cal 0.172814 | D Cal R/P 50.47%／31.34% | 固定 F1 與分類分數 | CPU 低；整圖切除可傷及陽性 |
| E5-F2 | R Cal 總 FP 多 197 | U 去重 | D Cal +17／−2 GT | D 既有 HO Small 改善，部署保護未證 | D 固定座標 | D 同圖變換單調 | D Cal 0.167752、HO 0.184177；R 整體 AP 提升 | D Cal R/P 52.66%／28.54% | 固定 F2 與分數 | CPU 低；延續誤報代價 |
| E5-F3 | D Cal 背景 FP 少 4 | U 去重 | D Cal GT 無增減 | U Small 改善證據 | D 固定座標 | D 改門檻，共留框原順序 | D Cal 0.177289；R 將微增當穩定 HO 增益 | D Cal R/P 51.10%／31.55% | 固定 F3 與分數 | CPU 低；有價值作控制，須另驗受益範圍 |
| E7-R1 | D Cal 431，E1 460 | D Cal 153，E1 236 | D HO TP 501，E1 507 | D HO 23.99%，E1 24.66% | D 座標沿用封存，U 改進定位 | D 依重疊去除；U 疊加收益 | D Cal 0.191814，HO 0.204820 | D HO R/P 53.24%／35.76% | 固定 IoU 0.66 及驗收回執 | CPU 低；同時抑制相鄰有效框風險 |
| Soft-NMS A | D Cal 414，R1 431 | D Cal 136，R1 153 | D HO 對 R1 +2／−5 GT | D HO 23.31% | D 保留幾何，重驗 GT 匹配 | D 固定線性衰減 | D Cal 0.194293，HO 0.210057，Balanced | D HO R/P 52.92%／36.97% | A Freeze 與輸出回執 | CPU 低；現有平衡基準 |
| Soft-NMS B | D Cal 371，A 414 | D Cal 36，A 136 | D Cal 淨 TP 較 A 少 21 | D Cal 56/337，A 67/337；R 原 Go 的 Small 限制 | D 同 A 幾何；U 差異框真陽性辨識 | D 同 A 衰減，高最終門檻；U 品質模型增益 | D Cal 0.216492、HO 0.225822，探索最佳 | D HO R/P 51.33%／40.90% | B Freeze、正式回執 | CPU 低；漏檢與 Small 代價，不沿用例外 |
| Learned Quality 0.05 | R Cal 淨增 22 背景 FP | D Cal 淨減 6 Duplicate FP | D Cal +7／−2 GT | D Cal 67/337 持平；HO 較 A −0.68 pp | D 無幾何修改，Cal 定位 FP 淨增 6 | D 分數與共留順序改變；U 局部重排收益 | D Cal 0.194734、HO 0.212865；CI 跨零 | D HO R/P 53.67%／36.94% | 唯一 0.05 Freeze、Pilot Scaler/係數 | CPU 低；跨 detector 特徵分布及入場誤報風險 |

來源索引：[E2 同圖配對](../../E2/E2_analysis_summary.md) · [E4 HNM 評估](../../E4/README.md) · [E4-H／E1 獨有命中](../round1/external-acceptance.md) · [E7-R2 並集與 WBF](README.md) · [S1](../../S1/README.md) · [S3](../../S3/README.md) · [E5-C／D](../../E5/README.md) · [A／B 凍結驗證](soft-nms-dual-holdout.md) · [Learned Quality Holdout](e1-transfer-holdout.md)

### 第 8 章決策關鍵

- **B × Learned Quality 是 U。** 三個品質權重均使用 A 的最終門檻，B 僅單獨作描述性對照。現有 A＋Learned Quality、B 的負面 Small 結果與 E5 分離不足可預警風險，無法直接反駁 B＋Learned Quality。既有直接證據不足以啟動。
- **A/B 差異框有部署可得的身分規則，沒有已驗證的選擇訊號。** 由兩份 Freeze 和共用 `linear_trace` 可推出，同一原始輸入下兩者只差最終門檻。A-only 為衰減後 `0.05 < s ≤ 0.10`。移除這些低分框不會影響更高分候選的歷次衰減。既有 Cal 彙總 A 1,345 框、B 1,137 框，差 **208 框**。B 的配對 TP、背景 FP、Duplicate FP 與 Small TP 淨差為 **−21、−43、−100、−11**。配對淨差不可直接當成區間內 GT 身分。原信心、尺寸和重疊在部署可取，但未有針對 A-only 的分離曲線或獨立驗證。
- **非 E5 可保留方向。** 已證實可直接重用的是 A 的 Soft-NMS、R1 的重疊抑制，以及 E1 的完整封存與統一配對。E4-H 的獨有 89 GT（Small 33）支持研究「僅接受可辨識的 E4-H 獨有候選」。E2 在 Full 有獨有命中和背景控制效果，支持保留較少背景誤報的對照。這兩種選擇性整合仍為 U，缺可靠的選框訊號與隔離驗收。不能把跨模型並集、WBF 或原 Soft-NMS 路徑的優點當成疊加收益。

### 影響決策的資料缺口與方案對照

| 缺口或方案 | 需要的最小證據與比較條件 | 本次處置 |
|---|---|---|
| A-only 可部署選擇 | 需要可比較的框級分離與 B 配對保護證據。若日後授權診斷，可用現有 E1 Calibration 原浮點封存，同圖對齊 A/B 身分，再對 A-only 的真正新增 GT、競爭和背景框分類。單用最後分數只能識別區間 | 無須補交新資料。目前只有歷史淨變化，不選門檻、不跑新組合 |
| B × Learned Quality | 需 B 與品質分數組合的直接結果，再同時對 A、B 及 A＋品質比較。既有 A＋品質資料不能回答 B 上是否優先保留真正命中 | 所需 E1／模型來源已驗收，缺的是該組合證據。現階段不執行 |
| 代理與 E1 的完整 Distribution Shift | Pilot 私有 `RSNA_Project/E7/learned-quality/e7-quality-pilot-v1.2/quality_{fit,dev}/` 的 `predictions.jsonl`、`predictions_manifest.json` 與既有批次回執 | 目前只能比較 E1 分布與代理的彙總，不能證實完整跨域分離。暫不為此補測 |
| 用 E5 做框選擇的三案 | A 新增門控用 E5-only 命中與背景控制消融，B 動態介入須照原 A 衰減並查整圖誤傷，C 局部排序須與無 E5 的幾何重排對照。均須重算配對、保護原 Small、核查 Duplicate；已有分析不足以支持增加一輪 | CPU 封存皆可用，缺的是能穩定辨識新增背景與保護真命中的訊號。不選新的 `g` 或權重 |
| E4-H／E2 選擇性整合 | E4-H 已有經核對的逐框來源，缺分離獨有命中與誤報的證據。E2 有 Full 配對與 Manifest，若另案只做 Calibration，須先鎖定對齊切分、候選資料和政策 | 保留假設。沒有必要取得新 GPU 推論、Holdout 或 Kaggle 資料 |

## 第 15 章｜十類圖表資訊對照

| 項目 | 現有載體與覆蓋 | 結論 |
|---|---|---|
| 1 Calibration TP/FP gain-loss | [歸因圖](lq-e5-attribution.svg) 左，三權重詳見原報告表及摘要 | 已覆蓋。圖聚焦 0.05 |
| 2 背景 FP 增加機制 | 歸因圖右，25 個跨門檻與 17 個原無框 | 已覆蓋 |
| 3 E5 分數群組分布 | [分離圖](lq-e5-separation.svg) 左，完整組別計數及可公開四分位數在摘要 | 已覆蓋。部分小群只保留計數 |
| 4 E5 可分離程度 | 分離圖右及 `separation` JSON，框與影像曲線在主臂重合 | 已覆蓋 |
| 5 孤立與競爭候選差異 | 歸因圖右及 `groups.*.flags` | 部分。0.05 新增背景群涵蓋孤立與重疊，不含全候選分層效益 |
| 6 Distribution Shift／極端外推 | [瓶頸圖](lq-e5-bottlenecks.svg) 右及摘要 | 部分。E1 可畫，代理逐框原件缺失 |
| 7 Small 病灶瓶頸 | 瓶頸圖左、各臂 Small 計數及 Oracle D | 已覆蓋 |
| 8 Oracle 改善空間 | [Oracle 圖](lq-e5-oracle.svg) 及摘要完整指標 | 已覆蓋 |
| 9 跨實驗互補矩陣 | 原報告 Markdown 表與本頁補充 | 已覆蓋，保留文字來源與證據分類 |
| 10 推薦架構流程 | 原報告 Mermaid，標示待審選擇性門控 | 已覆蓋，屬備查草案 |

## 第 17 章｜15 個研究問題答覆

| 問題 | 答覆 |
|---|---|
| 1 新增 TP 的主要機制 | 0.05 的 7 個新增 GT 均由原信心 ≤0.10 經融合跨越入場門檻 |
| 2 背景 FP 為什麼增加 | 25 個新增背景框同樣跨入場，3 個移除，淨增 22 |
| 3 哪些 FP 可介入 | 候選索引可定位新晉級框，17/25 來自 A 原無框。0/25 無鄰居或具有極端特徵，無可靠真偽選擇標記 |
| 4 E5 有沒有辨識證據 | 7 對 25，影像與框 AUC 0.497，Average Precision 0.235 |
| 5 E5 會否誤傷 | 全保留只能最多排 1/25。保留至少 80% 時可排 9/25，但可能少 1/7 真命中 |
| 6 局部排序較適合嗎 | 未驗證。固定候選集合內的 Small Oracle 重排沒改善，已觀察新增 TP 主要依賴入場 |
| 7 Distribution Shift 的影響 | 代理與 E1 候選量不同。0/25 新背景是極端特徵，2/2 失去命中對應框有極端值；樣本太小，代理逐框缺失，因果未知 |
| 8 Small 主要瓶頸 | 未命中主因 232 入場信心，其後為 29 定位、6 衰減／終門檻、3 無候選；配對首要瓶頸 0 |
| 9 未發揮的局部能力 | E4-H 的 89 個獨有 GT 與 E2 Full 的 66 個 E1 獨漏個案有直接證據；與 A/B 合用仍待驗 |
| 10 Oracle 可改善多少 | C AP 0.198865，對 A +0.004572。D AP 0.313319、305 Small 命中，依賴 GT 選框，不可部署 |
| 11 哪種融合值得執行 | 現有證據不足以核准最後一輪。若取得新的可比較分離證據，選擇性門控才優先評估 |
| 12 如何實作 | 以共同索引算 `J_Q − J_A`，只依 E5 分數處理新增框，保留共留框並重跑配對；報告有公式、對照與消融 |
| 13 是否有備選 | 有條件式競爭區局部重排的草案。非 E5 的 A-only 或 E4-H 獨有候選辨識，也可保留為未驗證假設 |
| 14 值不值得用餘額 | 目前不值得。兩次 Kaggle 額度與最後兩小時均保留 |
| 15 成功與停止條件 | AP>A、整體 Recall 降幅 ≤1 pp、Small ≤2 pp、至少一項預定效益改善。Conditional 用原門檻，無合格候選即停止且不 Freeze |

**結論。** 保留 Soft-NMS A 為目前平衡方法，B 為分數導向探索方法，Learned Quality 為 Research Value。停止追加本輪 E5 × Learned Quality。既有廣域 WBF／並集、用單一 E5 分數區分 0.05 新增框、單靠集合內 Small 重排均已有負面證據。B × Learned Quality、A-only 與 E4-H／E2 獨有框選擇仍保留為未驗證方向，值得保留假設但無法支持立即執行。建議下一階段交接 E6 審查。
