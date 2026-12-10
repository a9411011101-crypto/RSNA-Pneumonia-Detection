# E6｜最後改善研究協議草案

**推薦先做單 detector 的 ROI 訊號 Pilot。** 在既有 Train-only quality fit/dev 候選上，比較固定的非影像特徵與同一特徵加上局部 X 光 ROI embedding。第一步只回答「局部像素能否區分低信心真命中與容易被救回的背景 FP」。正式的 Calibration、Freeze、Holdout 和外部評估各自有獨立進入條件。

本頁承接 [E6 Phase 1](README.md) 與 [E7 完成度驗收](../E7/round2/e1-transfer-complement-acceptance.md)。成本在研究價值及可實現性評估後量化，未實測的成本不作為先驗淘汰理由。E6 未結案，本頁所有新方案皆待授權。

## 研究價值排序

| 排序 | 方案與新資訊 | Track A 研究改善 | Track B 競賽機制 | 反證與不確定性 |
|---:|---|---|---|---|
| 1 | **ROI 驗證＋選擇性低分救援**。用局部像素特徵檢查病灶紋理及周圍上下文，與既有全圖 E5 分數、幾何與 confidence 有不同資訊 | 最直接處理 Small 入場信心與背景 FP 的共同機制。只用 ROI 判斷額外候選，保留 A 既有輸出，觀察重複與原 TP 競爭 | 排除低品質新增框可減少對逐圖 AP 分母的代價。若能在多個 IoU 門檻保持定位精度才有競賽價值。ROI 紋理跨資料是否穩定待驗 | 512px 前處理可能已掉失細節。小樣本、代理至 E1 轉移、多框相依、影像設備差異皆可能讓訊號失效 |
| 2 | **ROI 多 IoU 品質排序**。沿用候選局部 embedding，以多個定位門檻的目標取代二元 TP 目標。優先評估 B 已入場框的排序／去重，保持入場與框幾何契約 | 可能降低重複或定位 FP。Small 召回是保護條件，既有低信心救援機制不直接併入這一臂 | 最直接對準突破 RSNA-style AP。以預先固定的高 IoU 品質排序改善嚴格 IoU 的配對，與一般信心融合或只在既有集合內把已知 Small TP 提前不同 | E7 的固定集合重排對 Small 無益。若局部特徵只辨識有無病灶、無法辨識框對準程度，排序很可能沒有收益 |
| 3 | **E2／E4-H 的獨有候選驗證與條件式第二 detector**。ROI 證據負責候選驗證。第二 detector 提供單模型封存缺少的候選來源 | E4-H 的獨有 Small 數量最支持此方向。需要能分開其真正獨立命中及背景誤報。能處理第一個 detector 根本沒產生合格候選的情況 | E2 的已測加回 Oracle 對 A／B AP 約 +0.01135／+0.01349，是有量化證據的候選來源空間。部署能否接近取決於能否區分跨模型的 false support | 既有 WBF、並集及重疊支持失利。現有跨模型 Calibration 封存可評估凍結規則，缺合法的 detector-unseen 跨模型 Train 候選可供學習。把 ROI 從 E1 代理直接外推到 E2/E4 尚無證據 |

方案 1 最可能改善原研究問題，也最有機會同時保護背景 FP 與提升救援價值。方案 2 是最直接的 AP 突破假設，需先證明局部訊號能辨識定位品質。方案 3 有較大的候選來源增益和獨立機制。若方案 1 的 ROI 訊號成立，但其固定候選來源限制了 Small 提升，方案 3 才作條件式備選。就可執行性加上雙軌目標而言，資源優先投入方案 1。

### 已知可改善的上限與限制

- E6 的 **208 個 A-only** 有 21 個真命中。用 GT 加回能讓 B 多 **11 個 Small**，AP +0.003350。這組適合研究「減少多餘的衰減後刪除」，成功幅度不能直接外推至 A 的新增救援。既有信心、Learned Quality、E5、幾何與重疊訊號不足。
- E7 的 Small Oracle 依賴 GT 選框。未命中 Small 的首要原因有 **232 個入場信心不足**、**29 個無合格定位框**、**3 個無候選**。ROI 重評分可作用於前者的部分候選，後兩類需要新候選或幾何能力。主方案不使用 Oracle 數字當預期效應。 [E7 誤差與 Oracle](../E7/round2/e1-transfer-complement.md)
- E4-H 的 **89 個獨有 GT 含 33 個 Small**，相對 E1 的已知數量適用於該固定 Calibration 對照。E2 的獨有 **35／43／58** 對應 E1／A／B。E2 Oracle 對 B 依機器摘要全精度相減為 **+0.013494263**，先前文字摘要為 +0.013495。原結果未重算。跨模型數量不能與 A-only 或 E1 低分候選直接相加。 [E4-H 配對](../E7/round1/external-acceptance.md) · [E2 校準對照](README.md) · [全精度摘要](phase1-summary.json)
- 更強的學習器值得做**有對照的增量測試**。先對比相同 LR 有無 ROI。僅當新資訊在隔離 dev 有效果且線性頭仍有可解釋的缺口，再選一個 LightGBM 或小 MLP 作消融。先換學習器、沿用原資訊反覆追網格，無法釐清已失敗融合的原因。若像素 ROI 被 512px 限制，再評估原解析度或共享 detector 特徵圖，並分別量測新增資訊及成本。

## 來源、資料隔離與最小補件

| 原件／資產 | 此次確認 | 下一個核准階段需要 |
|---|---|---|
| Pilot v1.2 Train-only 候選 | 本機 12 成員 ZIP 含兩份候選 Manifest。沒有逐框 JSONL。候選 payload 的 Manifest 位元組是 **7,357,892／2,417,523** | Drive `RSNA_Project/E7/learned-quality/e7-quality-pilot-v1.2/quality_{fit,dev}/predictions.jsonl` 及 `predictions_manifest.json`。只需先同步兩組原件，批次回執留待出現驗收差異時查核 |
| Train 角色與標註 | 正式 Train CSV 可重建四角色，角色摘要與 Pilot 回執吻合。質量 fit/dev 共 **3,202／1,067** 張，歷史候選 **68,830／22,599**，原一對一 TP 標籤 **1,055／360** | 先比對成員、影像順序、checkpoint 身分、每框座標、stage 2 GT 與固定尺寸切點。使用 Drive 原 `stage_2/stage_2_train_labels.csv`、`stage_2/stage_2_detailed_class_info.csv`，校對原 split |
| 512px 影像快取 | 正式來源及路徑有回執，原始快取此次未在本機驗證 | 優先沿用已驗收 SSD staging 或 Drive `RSNA_Project/dataset_cache/stage2_yolo512_seed42_v1.{zip,json}`。只解出需用的 Train 影像，原影像只放私有工作區 |
| E5-B ResNet18 | 本機 `best.pt` 有原件，44,783,627 bytes，實際 SHA 與已完成分類器 Manifest 一致。E5-B 訓練／選模與 quality-fit 各交集 **2,558／644**，與 quality-dev 各交集 **853／214**，兩個 Pilot 子集外於 E5 的人數均為 **0** | 可重用架構及 ImageNet 前處理。主 Pilot 需另驗無 RSNA 擬合的固定初始化 `IMAGENET1K_V1` 原件、版本及 SHA，現未驗證該原件。若使用 E5-B 監督權重，須先有符合新任務的患者隔離與未參與上游選模的 dev，不能用現有 Pilot 當成乾淨外推 |
| E1/E2/E4-H 封存 | E1/E2 Calibration 封存及 E4-H 正式候選／配對有既有驗收。無已驗收的 E2/E4 detector-unseen Train 候選 | 可供日後凍結後評估。若另案建立雙模型品質學習，先查隔離封存。缺件時可提案在 Train-only 保留池以獨立代理建立候選，不採用曾訓練於該患者的正式 detector 原地產生訓練標籤 |

模型擬合、normalizer、hard negative 採樣、固定操作點或其他超參數學習限 Train-only。quality-dev 只作事先定義的判斷，訓練看不到 dev。正式 Calibration GT 僅用於比較預登記候選，不參與擬合；只選模型、規則的有限版本。部署特徵不使用 GT、GT 尺寸或「是否救回」標籤。外部資料、Holdout 細節和分數不參與設計。ID 隔離證據限可核實的資料集 ID，仍需保留自然人層級或跨 ID 重複風險。

## 需先核准的實驗與停點

### 第一階段｜ROI 有無新增訊號

1. 核對原件 SHA 及角色後，只處理原 Pilot 的 quality fit/dev。先公開群組數及正例數，特別計數原候選信心 `0.05 < s ≤ 0.10` 的低分框和在代理 A/B 後處理的差異框。兩群分開報告，重疊框按原索引只計一次或在分群中明示重疊。
2. 對每個候選，把原 1024px XYWH 精確映射到 512px，候選框每邊加 (25%) 的寬／高，裁到影像有效邊界。保留 detector 原輸出框。ROI 以等比例補邊至 224px，沿用灰階轉 RGB、ImageNet normalization，無隨機增強。固定 ResNet18 權重，取全域平均池化後的 512 維向量。ROI encoder、插值及 padding 配方在讀 dev 前寫入 Run manifest。
3. 兩個同樣本的固定 LR 對照。第一臂用既有十個部署可得特徵。第二臂在同特徵加上 ROI embedding。使用相同的 `C=1`、只由 fit 求標準化、同一標註和種子 42。Fit 可固定納入全部正例並最多依背景／重複／定位及分數帶抽 **7,000** 個負例，兩臂重用相同採樣。Dev 保持原始候選普及率，不重採或挑例。TP 標籤沿用原置信度排序的一對一 IoU 0.50 指派。另報未見 GT 的最終真實配對，避免把訓練標籤當作部署命中。
4. **Pilot 進入條件草案。** quality-dev 整體 Candidate AP 的 ROI 增量至少 **+0.020**，且主要低分候選群在同背景誤報預算帶有較多命中。固定報告背景排除 90% 與 95% 的兩個診斷切片及 Small 救援結果，切片不是正式門檻。每切片檢查 PR 曲線可辨識範圍。低分 dev 若少於 **20 個真命中**或 **10 個可評估 Small 真命中機會**，該群標記資料不足，禁止用全體 AP 取代。報候選／影像計數和 patient-level 共用抽樣的 95% CI；CI 跨零時若其它診斷一致，僅作探索證據，不得自動進 Calibration。無訊號、分離只在容易的背景例、覆蓋不足或超出整體／Small 風險門檻時，停止並保留負面結果。**此為 Pilot 準備門檻，正式 Go／Conditional 標準完全沿用。**

### 第二階段｜模型學習或最小整合

- 先固定 ROI head 與計算契約。若凍結 ROI＋LR 已有增益，優先維持原模型。僅可另提一次相同資料下的輕量 nonlinear head 或 ROI 微調申請。訓練及調整限 quality-fit 或在其內部預先指定的小切分，原 dev 保留作一次確認。沒有 ROI 訊號時，直接換成 MLP／LightGBM 需要新的可測假設。
- 方案 1 的最小推論順序固定為 E1 原候選 → A 原 Soft-NMS → 對未入場且 `0.05 < s ≤ 0.10` 的小池計算 ROI 判分 → 以 Train-only 門檻接受 → 以原分數、原幾何附加並重新排序。剔除與 A 保留框最大 IoU ≥0.50 的救援框，每圖最多一個符合條件且 ROI 得分最高的救援候選，平手用原索引。既有 A 集合及分數原樣保留。重新用正式配對驗證新增框是否搶到 A 的 GT。A/B 差異框只作事先指定的副組，不追加新搜尋。
- 若主 Pilot 有局部定位品質訊號，方案 2 另案在 Train-only 對既定 IoU 集合 `T = {0.40, 0.45, …, 0.75}` 擬合二元可對準標籤，以候選的最大 GT IoU 為目標，同圖重複仍由下游既有 Soft-NMS 處理。部署先封住 B 的原 `s > 0.10` 入場集合，保留幾何，以八頭 sigmoid 平均作 `r`，只試一個預登記係數 `q = 0.95s + 0.05r` 作排序、衰減和終值 `>0.10`。正式比較包含 B 固定分數、同資料非 ROI 品質頭、ROI 品質頭，並回報排序與最終留框數的差異。量測多 IoU AP、Duplicate／Localization FP 與 Small 保護。定位 IoU 只作標籤。此草案不宣稱改善真正的幾何座標。
- 方案 3 若另核准，先選 **E4-H 小病灶路徑或 E2 多 IoU/AP 路徑之一**。以第一 detector 的預存不確定性條件（例如原入場無框而低分池有候選）決定是否執行第二 detector。第二 detector 的獨立候選仍須通過新訊號驗證，固定報告觸發率、額外延遲以及在未觸發影像漏掉的獨有 GT。先證明驗證器對合法 detector-unseen 候選可用，無須一開始就擬合全域雙模型。過去重疊加權或 WBF 不重開。

### 第三階段｜正式 Calibration 與選模

另案先登記唯一主要參考 **A**、**B** 描述性對照、主要路徑與至多五項額外設定。方案 1 的最小消融為 A、相同候選池與門控流程只用非 ROI 分數、同流程加 ROI 分數，必要時引用 B。新模型只以已驗收的固定權重和 Train-only 設定進入 Calibration。報八門檻 AP、Small／Medium／Large 和整體 Recall、TP gain/loss、背景／重複／定位 FP、Precision、F1，並計算延遲及觸發分布。Track A 以病灶救援與風險為重。Track B 同時檢視 0.60–0.75 的形狀與排名、多 IoU 總 AP 及整體代價。低於目前最佳 AP 仍可維持局部 Research Value。Small 增益不是競賽路徑的先決條件，Small 風險上限仍適用。

完整 Go 維持 AP 優於基準、整體 Recall 降幅 ≤1 pp、Small 降幅 ≤2 pp，及 Small TP、背景或重複 FP 至少一項改善。Conditional 的共同風險上限為整體／Small／Medium／Large **3／2／5／5 pp**。AP 路徑須 **ΔAP ≥+0.005** 且背景或重複 FP 降至少 5%。互補路徑須 **Small Recall ≥+3 pp、ΔAP ≥−0.002、背景 FP 增幅 ≤5%**。沿用 Go 優先、以核准路徑排序、既有平手規則和最多一候選。局部利益仍不足的候選標 Research Value 或 No-Go，停止下階段。

### 第四階段｜Freeze、Holdout、外部驗證

僅對合格的候選另行核准並凍結一份，保存權重、源資料、候選身份、觸發與推論順序、指標及成本回執。以固定 Holdout 一次評估，沿用原配對分層病患 bootstrap **20,000 次、seed 42**。先固定主要比較與既有多重比較條件。CI 跨零只能報不確定性，Holdout 多次使用的限制保留。正式績效或風險未延續即停止，保留負面結果；不從 Holdout 回調。

現有最佳分列為 A Balanced、B 最高 Holdout AP **0.225822** 與 Private **0.13407**、E5-F2 Public **0.09126**、Learned Quality **Research Value**。Small Lesion Research Best 需另有相同切分、足夠樣本、可重現的 Recall 及代價證據。競賽理想目標 Public **0.100**、Private **0.150**，僅作歷史目標。外部競賽收益可能來自局部訊號對可見病灶和定位的辨識，亦可能受前處理或分布差異影響，Official Metric Parity 保持原有不確定性。Oracle 與內部 AP 都不能換算 Kaggle Score。

**兩次提交額度都保留。** 一份通過凍結、正式驗證且具明確研究或競賽目的的新候選，可申請使用其中一次。第二次保留給另一個有獨立價值的方案，若未出現則保留額度。現階段無理由申請增加。所有 CSV 及提交需另行核准，歷史和新 Kaggle 分數不作回搜依據。

## 預算與資源

以下範圍為待核准的計畫估計。Pilot 實測由首批影像與 ROI 量外推，無法取得穩定吞吐率時先報 unknown。

| 方案／階段 | 資料＋實作＋驗證 | 額外運算 | Colab 與部署 |
|---|---|---|---|
| 1 ROI 訊號 Pilot | Drive 元件可用時準備 **10–25 分**，實作及最小測試 **25–45 分**，回執與報告 **10–15 分** | 約 30,654 ROI 上限（22,599 dev ＋ 1,055 原 fit TP ＋ 7,000 fit FP）。估 T4 批次前向含取樣 **8–20 分**，CPU LR 與診斷 **3–10 分**。合計 **約 60–115 分**，不含等候補件或核准 | 單 T4、建議可用空間 **10–20 GB**，先小批實測峰值。約 30,654×512 的 float32 embedding 約 **63 MB**，不落地存所有 ROI。部署附加 ROI encoder，候選上限及延遲待測 |
| 2 多 IoU 品質排序 | 新標籤與評估程式 **20–40 分**，可沿用方案 1 的已驗證 embedding | CPU 多任務頭 **5–15 分**，等權特徵臂一起比較。無需第二 detector；若缺 embedding，另需擷取時間。合計 **25–55 分** | 晶片、ROI 幾何及可用資料沿用方案 1。若預估排序品質對 ROI resolution 敏感，才審查額外 GPU 工作 |
| 3 第二 detector 選擇性救援 | 來源已隔離時候選比較與對齊 **25–50 分**。確缺 Train-only 雙模型候選時，先做來源與資源提案 | 部署候選完整資料的成本至少含第二個 detector。已有封存與可移轉 ROI 頭時，額外 CPU/GPU baseline **15–35 分**。需新代理或隔離候選時，額外 **約 1–2 小時以上**，尤其等預算 HNM 可能更久 | E2 已量測 forward-only **6.04 ms/張**；糾合暫無量測。部署增量約 (p_{trigger}\times T_{detector2}+T_{ROI}) 另加 I/O 與載入，需同時量測峰值 VRAM、平均及 P95。只在隔離與金額／研究效益通過後申請 |

擷取 embeddings 的未來工具須用共用監控報真實 image/ROI 數、累計耗時、吞吐、可估 ETA、GPU/VRAM/RAM、SSD、heartbeat 與退出碼。每個完成批次綁定來源、權重、前處理指紋並原子寫入。Resume 先驗批次雜湊與固定計數。資料來源／VRAM／預估超出單次核准資源而無法在保留最後兩小時的條件下完成時，保存進度並要求研究者決定是否另增預算。本站的初步估算不是 benchmark。 [監控與續跑規範](../../docs/reporting-workflow.md#長時間工作監控驗收)
