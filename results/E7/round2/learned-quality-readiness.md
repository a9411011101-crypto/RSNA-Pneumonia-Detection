# Learned Candidate Quality｜資料與執行可行性

**後續準備更新。** 下方為歷史來源盤點與初始設計，現行主要對照已改為 Soft-NMS A；正式訓練仍待授權。 [準備協議與 Colab](learned-quality-preparation.md)

**正式品質模型訓練暫未就緒。** 本次只做來源驗證及方案設計，未訓練、推論、重跑 Holdout 或開啟 Round 3。Round 2 的 WBF 在 Calibration 相對 E7-R1 新增 94 個命中、失去 1 個，Small TP 68→104，同時背景 FP 431→884、AP 0.191814→0.157216。下一個有效問題是能否以候選層級訊號保住互補病灶並降低新增 FP。現行 Research Best 與 Private Best 皆為 E7-R1。 [Round 2 結果](README.md) · [原協定](../round1/round2-plan.md)

## 資料盤點與隔離

狀態以本機可見證據為界。MISSING 指本機及既有索引沒有合格產物，私有 Drive 仍可能有未登錄版本。

| 來源 | 狀態 | 核對結果 |
| --- | --- | --- |
| E1 Train-only 完整 detector 候選 | MISSING | 本機正式 E1 ZIP 是 Validation，5,337 張、96,036 框。既有 T4 Mining 只涵蓋陰性子集。 |
| E4-H Train-only 完整候選 | MISSING | 本機 `_inbox/E4/predictions.jsonl` 是 Validation，5,337 張、151,987 框。與 E1 ID、GT、分組及正式 E4 回執相符。 |
| OOF 或 detector 未見過的 Train-only Development 候選 | MISSING | 未找到逐 fold 候選與可證明 detector 訓練排除評分患者的 checkpoint／成員回執。E5-B Development 是分類器子切分，其成員不代表 E1／E4-H detector 未見過。 |
| E4 HNM Training Negatives | PASS（來源回執）；原件 MISSING | 本機 `E4_Research_Results.zip` 有 `mining/mining_manifest.json`。E1 teacher 僅對 16,538 張訓練陰性在 confidence >0.10 進行 Mining，屬可能 in-sample 的陰性資料；缺陽性、低分候選與中性重抽，僅供 FP 診斷。完整逐框原件未附。 |
| Train／Validation／E3 隔離 | PASS（資料 ID） | 原 Train CSV SHA-256 與 E1 正式回執一致。21,347 個唯一 Train ID 與 5,337 Validation ID 無交集；後者固定為 Calibration 2,668／Holdout 2,669。跨 ID 的自然人重複風險仍未知。 |
| Train 陽性 GT 與原始資料來源 | INCONCLUSIVE（本機原件） | Train CSV 可驗成員，原 Stage 2 訓練框標註 CSV 與資料快取在私有 Drive 的既有位置，本機未重讀原件。正式候選配標前重驗來源雜湊、ID、類別與 1024px XYWH 邊界。 |
| E5-B Train-only／OOF 分類分數 | MISSING | 本機 E5-B ZIP 的 `classification_scores.csv` 只有 2,668 Calibration 與 2,669 Holdout。分數、E5-C Freeze、權重與切分回執通過，但正式 Validation 的分數不參與品質模型擬合。若加入分類特徵，需同圖且隔離的 Train-only 分數，並證明來源對應的分類器沒有用該 fold 擬合或選模。 |
| 模型與前處理 | PASS（來源與可重用程式） | E1／E4-H checkpoint 與來源 digest 可查；E5-B 原權重在私有驗收 ZIP。可用既有 512px SSD 快取、`dataset.py`、`e1.predictor`、E4 checkpoint loader 及 prediction batch 回執。新 detector 或新推論均未執行。 |

資料隔離來自逐檔來源核對，**正式 Validation 的低分候選可用於凍結比較，所有 GT 僅按既有 Calibration／Holdout 用途使用**。用已訓練的 E1／E4-H 對自己的 Train 推論，即使事後把候選分成 fit/dev，也只能做探索性 in-sample 分析。

### 最小必要私有原件

下列路徑相對於 `MyDrive/RSNA_Project/`。已有本機 Train／E1／E4-H Validation 原件無須再上傳。

| 來源 | 路徑及檔案 | 需要提供什麼 |
| --- | --- | --- |
| 既有 Train-only／OOF | **沒有已知正式位置** | 若另有未登錄的私有 Run，只需先提供實際 Drive 路徑、逐 fold 的 detector checkpoint SHA-256、訓練／被評分患者清單、候選 Manifest 及前處理版本；來源通過後才取逐框檔。 |
| E4 Mining（選用 FP 診斷） | `E4/mining/hnm-e4-v1/` 的 `predictions.jsonl`、`predictions_manifest.json`、`hardness.json`、`mining_manifest.json` | 只需唯讀核對回執與原件。這批不能補足正式訓練集的陽性。 |
| 固定切分、Train GT | `E0_rerun/splits/stage2_seed42_v1/{train_split.csv,val_split.csv,manifest.json}`；`stage_2/{stage_2_train_labels.csv,stage_2_detailed_class_info.csv}` | 先在 Drive 核對來源 digest；只有建立私有特徵時才需要讀兩份標註原件。 |
| SSD 快取及已訓練模型 | `dataset_cache/stage2_yolo512_seed42_v1.{zip,json}`、`E1/runs/e1_yolov8n_30ep_v1/weights/best.pt`、`E4/training/formal-e4-v1/E4-H/epoch-5.pt` 與其 `epoch-5.json`／`protocol.json` | 既有封存驗證不用下載快取或權重。若日後核准 B／C，只在私有 SSD 使用原快取，並保存新 detector 的來源。 |
| E5-B | `E5/classifier/resnet18-train-only-v1/{classification_scores.csv,prediction_manifest.json,training_manifest.json,best.pt}` | 既有正式分數只供推論端解讀。採用此特徵前，先提供獨立 Train-only 分數及配對的排除回執；目前先省略。 |

## 資料準備方案與成本

| 方案 | 隔離與來源 | 成本與決策 |
| --- | --- | --- |
| **A · 重用合法封存** | 逐患者驗證其沒有被對應 detector 用於訓練、HNM 或 checkpoint 選擇。OOF 時每人只在排除該人的 fold 取得候選。 | 有原件時不重訓、不推論，粗估 CPU 20～60 分鐘含特徵、基線及小網格。成本最低，**先查有無封存與回執**。 |
| **B · 單一隔離 development detector** | 在原 Train 內患者層級分出 detector fit（建議約 80%）及未見候選池（約 20%）。以來源獨立的公開預訓練權重初始化，另在 fit 內選 detector checkpoint；E1／E4-H 權重已見原 Train，不能用作未見 detector 的暖啟動。候選池再按患者分品質 fit/dev。若要雙模型，兩個 detector 都須排除候選池；HNM teacher 也依同樣隔離。 | 先規劃單 detector、原 512px、少輪數 Pilot。T4 可行性待 Smoke，單支 GPU 推估 **45～90 分鐘**含快取與候選生成，CPU **15～40 分鐘**；雙支另計，可能觸及授權上限。約 4,270 張的候選池須確認三類與 Small GT 足夠。代理 detector 的排序轉移至正式 E1／E4-H 仍有風險。 |
| **C · 完整 OOF** | 預先凍結三至五折患者切分，各折獨立訓練／選模／挖負例後只預測未見 fold，預測合併後每人只留合法版本。分類特徵同樣要 OOF 或省略。 | 每個 detector 至少三至五次訓練。T4 粗估單支三折短程 **2.25～4.5 小時**，兩支另計，CPU 特徵和擬合粗估 **30～90 分鐘**。成本高，屬 Plan B 高成本授權，現階段不優先。 |

上述為**排程估計**。E1 歷史完整 30 epochs 日誌約 12,220 秒。E4 的 335.18 秒僅為研究者回報的 T4 陰性 Mining，操作點 >0.10，無法直接當成 0.001 候選產生 benchmark。可把 Smoke 的 staging、每批推論、寫入和峰值顯存分開測量，再外推。僅用歷史 E1／E4-H 權重生成 Train 候選不需重新訓練，T4 雙模型粗估 15～40 分鐘含快取與寫入，未實測。這仍是 in-sample，價值限探索，不能取代 B／C。 [E1 運算紀錄](../../E1/E1_analysis_summary.md) · [E4 私有回執流程](../../../docs/e4-colab.md)

依 Validation 平均每圖 E1 約 18 框、E4-H 約 28.48 框，外推 21,347 張約 **38.4／60.8 萬框**，雙模型共約 **99 萬框**。以現有 JSONL 大小線性外推，原框檔約 **105.5 MB**，20% 池約 **21 MB**。加批次回執、特徵及 checkpoint 預留更大空間；不含醫學影像快取。實際 Train 分布與代理 detector 不同，這些數字僅供容量估算。使用 SSD 快取、按 fold／批次原子保存，回執綁定權重、切分、前處理與候選設定，續跑只重用已驗證的批次。先保留最後兩小時結案，確認剩餘時間後才決定是否投入 B。

## 模型、特徵與標籤

先以 **Logistic Regression** 比較 detector confidence-only 與單步特徵消融，Train-only Development 選 C 0.1／1／10。按患者分組處理交叉驗證、標準化、類別權重與校準；比較模型來源 one-hot，避免把兩 detector 信心當成同一個已校準機率。只有簡單模型在 Development 顯示未解非線性，再測淺層 LightGBM；輕量 MLP 作較高變異的備選，需更多樣本與獨立早停。品質 AUC／AP 只能當診斷。

消融順序為信心 → 模型來源、同圖 rank／score margin → 正規化面積、長寬、中心位置 → 同模型最大 IoU、鄰近框數 → 跨模型最大 IoU／一致性。分類分數需通過來源門檻才另增一臂。所有特徵只用推論前後可得資料，GT 只用於配標或計分。

| 標籤 | 研究價值 | 限制 |
| --- | --- | --- |
| 一對一 TP／FP | 對齊既有 IoU ≥0.50 診斷，直接反映可保留命中的候選。 | 同圖重複框只允許一框命中；未配對框仍可能定位良好。固定穩定的現行分數排序，記錄同分規則。 |
| Max IoU／多 IoU 定位品質 | 表達幾何品質，可分辨定位勉強及穩定。 | 多個框可有相同高 IoU，單獨使用會鼓勵重複；背景影像應明確記為無 GT。 |
| Background FP | 聚焦 WBF 增加的無 GT 影像誤檢。 | 只看背景會忽略陽性影像上的 FP，陰性 Mining 有選樣偏差。 |
| Duplicate FP | 保持原一對一配對後，FP 若重疊已命中的 GT 則記為重複。 | 依候選排序與配對結果而變，重評分後需重新配對。僅供配標或診斷，不放入特徵。 |

主要擬合標籤先用一對一 TP／FP，另列 max IoU、背景與 duplicate 分層誤差。雙模型時記錄原模型及其原始配對，使用同一最終候選集合重新計算正式指標，避免把兩個高品質重複框都算作救回。所有訓練與學習率／正則化等超參數選擇限 Train-only。

## 正式實驗閘門

1. **Train-only** 固定 fit/dev 與候選來源摘要。比較原信心、規則式 E7-R1、只用信心的品質模型和新增特徵消融。在 Development 報告患者層級誤差、背景與重複標籤、候選覆蓋及切分驗證。
2. **Calibration** 僅比較凍結品質模型的少量部署選項，例如原分數／品質分數的權重及操作點。沿用原 Go，AP 須優於相應基準、且 Recall 降幅 ≤1 pp，Small Recall、背景 FP 或重複 FP 至少一項改善。另對照 E7-R1，達標才有替代資格。依 AP、背景 FP、Small Recall、成本及登記順序選擇。
3. **Freeze 與 Holdout** 先存全部 Calibration 結果、唯一主要候選、來源、特徵、品質權重及操作點雜湊。只一次正式 Holdout，報現行 RSNA-style AP、各 IoU 指標、Precision／Recall／F1、TP／FP／FN、Small／Medium／Large、背景與重複 FP、新救回及新增漏檢。以 E7-R1 為唯一主要比較，沿用 20,000 次、seed 42 三類分層患者配對百分位 95% CI，重算有效分母。歷史 Holdout 已反覆使用，無候選通過則不開啟。
4. **Kaggle** 僅在凍結候選有實質 Holdout 證據、Recall 與成本符合條件，且私有 Test 產物可驗收與去重時，才建議由研究者手動使用額度。Hidden Test 已參與方向選擇，Official Metric Parity 仍為 INCONCLUSIVE。本次仍剩四次額度。

**建議順序** 先查 A 的原件及排除回執。若確認無可重用版本，等待核准後採 B 的單 detector 短程 Pilot，優先證明候選分數與背景區分力，且不以歷史 E1／E4-H 作暖啟動。若可用時間不足，保留 E7-R1 與 No-Go 結果，暫緩 C。
