# E6｜水平翻轉 TTA 一致性 Pilot 待核准協議

**狀態：Designed／待核准。** 檢驗同一代理偵測器的跨視角穩定度，是否在既有 confidence 之外提供可用的選框資訊。研究軌看低信心救援、Small 與背景誤報，競賽軌看固定操作點 RSNA-style AP 與高 IoU 表現。維持既有 ROI Pilot、E1 Transfer 驗收規則與最佳模型定位。所有門檻是本 TTA 草案的事前提案，未讀取任何新翻轉輸出。 [ROI 結果](roi-pilot-results.md) · [歷史方法](competition-methods.md)

## 機制與可否反駁

```mermaid
flowchart TD
  I["同一 Train-only 影像及凍結代理 checkpoint"]
  I --> O["原視角：讀取既有 NMS 後候選"]
  I --> F["翻轉視角：一次水平翻轉前向"]
  F --> M["翻轉框逆映射回原座標"]
  O --> K["僅為原框計算一致性特徵"]
  M --> K
  K --> P["固定原框重排／篩選<br/>保留背景穩定與真病灶不穩定反例"]
  classDef base fill:#e4e9ed,stroke:#70859a,color:#293941;
  classDef method fill:#e1ebe2,stroke:#62826e,color:#293941;
  class I,O base;
  class F,M,K,P method;
```

傳統 TTA Ensemble 會將逆映射後的框或分數合併，例如 Detectron2 先將各視角框回投原座標，再合併並做 NMS。本 Pilot 只附加一致性資訊到**相同的原候選框集合**，沒有 WBF、跨視角候選並集、座標平均或 box refinement。預測集合可以因固定分數門檻改變。翻轉獨有框只報覆蓋 Oracle，記錄未被原視角覆蓋的 GT 及代價，沒有新增框進入正式對照。高 IoU 品質是**排序區分**的驗收軌，和移動框的位置分開。 [Detectron2 原始實作](https://github.com/facebookresearch/detectron2/blob/main/detectron2/modeling/test_time_augmentation.py)

- RSNA 第 18 名原始 write-up 提供水平翻轉與分割集成的競賽先例。其模型、遮罩預測及集成結果不能直接替代本 Pilot 的固定原框品質驗證。 [競賽作者說明](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/writeups/osciiart-18th-solution-senet-deeplabv3)
- Wang 等用變換後的預測分布估醫學分割的不確定性。分割與胸腔 X 光偵測的標籤不同，且單一翻轉的穩定度沒有校準成不確定性的證據。 [Neurocomputing 原論文](https://www.sciencedirect.com/science/article/pii/S0925231219301961)
- Gilg 等顯示偵測 confidence 與框尺寸相關，TTA 可能加重偏差。預先報固定 confidence 區間與候選面積分層，觀察穩定背景框和不穩定 Small 真命中。Yoo 等研究 IoU、中心接近與可靠性的關係，但使用同次前向前後的框。兩篇均未證明本專案兩視角訊號有效。 [Gilg 等，WACV 2023](https://openaccess.thecvf.com/content/WACV2023/papers/Gilg_The_Box_Size_Confidence_Bias_Harms_Your_Object_Detector_WACV_2023_paper.pdf) · [Yoo 等，ICCV 2025](https://openaccess.thecvf.com/content/ICCV2025/papers/Yoo_Automated_Model_Evaluation_for_Object_Detection_via_Prediction_Consistency_and_ICCV_2025_paper.pdf)

## 影像、資料角色與翻轉映射

| 角色或材料 | 設計與限制 |
| --- | --- |
| 原 detector | E7 v1.2 Epoch 5 代理 YOLOv8n，使用原 checkpoint SHA-256 `6d9ec9038f78339b0198063cfa1e621ddcd81c961881ca7757de7e16c81e6532`，搭配原 `detector/trained.json`。先驗 SHA、角色、原候選 Manifest 及 cache。Ultralytics 8.3.40、FP32、512 px、batch 16、floor 0.001、NMS 0.70、max_det 300，單獨執行兩視角的原生 NMS。保持原前處理與候選順序 |
| detector-fit／detector-dev | 15,370／1,708，分別曾訓練／選模，排除於驗收。點位、Box 與矩陣不得用這兩角色的資料充當 detector-unseen 測試 |
| quality-fit | 3,202 張，曾擬合既有 LR。原封存只做來源核對。首輪不翻轉、不重擬合，保留為日後另審訓練材料 |
| quality-dev | 全 1,067 張、389 GT，以既有 22,599 原候選作固定 universe。對代理 detector 是未見患者，但曾影響 Learned Quality、ROI 與路線選擇，**僅具探索性證據**。用私有規則確認 Train 及 E1 Validation 名單互斥，不公開 ID |
| 後續獨立確認 | 已有 21,347 Train 張已由四角色用完，現有代理沒有可宣稱為全新獨立的 Train 子集。先確認是否存在已核准、從未參與選模且代理未見的帶標籤患者，取決於來源證據及另行授權。若無，只能另審不同未接觸資料／合法 OOF；原 E1 歷史 Holdout 重用最多是內部確認，Hidden Test 與 Kaggle 不納入。任何新擬合只能在 Train-only fit |

只在原 512×512 PNG 上做整數水平像素翻轉。像素索引為 `u′=511−u`，而連續框邊界使用寬度 W 的 `x′=W−x−w`，兩者不可混用。翻轉輸出按原 512→1024 浮點座標映射，原尺度框的 y、w、h 不變。保留至評分前的原始精度。原圖與翻圖均使用同一模型，控制光照、尺度、裁切及方向標記。影像標記或非對稱解剖可能影響模型，列為反例來源。

![水平翻轉與逆映射的純幾何示意](tta-flip-mapping.svg)

## 候選配對、特徵與標籤

```mermaid
flowchart TD
  A["原框＋逆映射翻轉框<br/>每圖、同類"] --> B["IoU ≥ 0.50 的候選邊"]
  B --> C["IoU 降序、原順位、翻轉順位<br/>貪婪一對一"]
  C --> D["Any／Matched IoU、分數差<br/>中心、尺寸、鄰框"]
  C --> E["未配與競爭未配分開<br/>不憑空補箱"]
  D --> P["固定重排與驗收"]
  E --> P
  classDef base fill:#e4e9ed,stroke:#70859a,color:#293941;
  classDef method fill:#e1ebe2,stroke:#62826e,color:#293941;
  class A,B,C base;
  class D,E,P method;
```

- 全圖內建立同類候選邊，以連續面積無 +1 的 IoU。依 IoU 由高到低排序，破同分先原候選順位再翻轉順位。貪婪占用雙方唯一端點，只收 IoU ≥0.50。配對只用幾何與順位。以最多 300×300 逐圖處理，不跨影像配對。
- 保存 `any_iou`（翻轉候選最大重疊），`paired`（一對一存在）、`paired_iou`、原信心 s、翻轉信心 s′、`s′−s`、`|s′−s|`、信心比例，以及按原框寬高正規化的中心位移。尺寸用 `ln(w′/w)`、`ln(h′/h)` 及面積比。形態與差值在未配對時標 N/A，區分沒有鄰框與被較高實際 IoU 競爭占用。另計原框在兩視角 IoU ≥0.50 的鄰框量及較高分競爭者數量。
- 以 `paired_iou ≥ 0.50／0.65／0.75` 分層描述幾何穩定度；只有 0.50 參與固定配對，後兩個門檻不形成新候選參數。多 IoU 品質的標籤另用原框對 GT 的一對一命中，按原置信排序，主要固定嚴格 IoU >0.65，另報八個 RSNA-style IoU。GT 只在結果區配標。
- 對原封存固定候選，按原 confidence order 產生候選 AP／ROC 的 TP／FP 標籤，重複看已占 GT 的候選，背景區分 Normal 與 Not Normal，定位型至少有重疊卻未達配對門檻。Candidate AP 跨框，RSNA-style AP 按影像與 IoU 評分。固定偵測 AP 另照輸出分數重新配對。
- 分開報告「穩定的背景 FP」與「未重現的真框」、低信心 `(0.05,0.10]`、Small GT、重複和各類 FP。按原信心 `≤0.05、(0.05,0.10]、>0.10` 和沿用 E7 尺寸三分層檢查。E2／E4-HNM 的獨有候選需要相同影像、各自合法雙視角與模型來源，現有代理不能充當兩模型的穩定度。本輪保留獨有命中與 Oracle 證據作條件式延伸。

## 對照組與固定偵測政策

```mermaid
flowchart TD
  U["同一原框、原切分及正式配對規則"]
  U --> O["T0｜原分數 s"]
  U --> C["T1｜固定仿射分數<br/>量測門檻移動"]
  U --> K["T2｜固定加權<br/>量測實際一致性"]
  O --> E["同一入場、Soft-NMS 與終值<br/>真命中、FP、AP、大小分層"]
  C --> E
  K --> E
  classDef base fill:#e4e9ed,stroke:#70859a,color:#293941;
  classDef method fill:#e1ebe2,stroke:#62826e,color:#293941;
  class U,O,C base;
  class K,E method;
```

| 組別 | 唯一打分公式 |
| --- | --- |
| **T0 基準** | `q=s`。沿用歷史 Proxy A 的原分數 |
| **T1 單調位移控制** | `q=0.95s+0.05×0.5`。保持原候選排名，固定門檻下的輸出量可變，用來檢查收益是否只是改變 operating point |
| **T2 一致性** | `q=0.95s+0.05r`，配對時 `r=paired_iou × sqrt(min(s,s′)/max(s,s′))`，未配時 r=0。計算只用取值合法的原分數及翻轉分數。其他特徵僅作分層診斷，不擬合、不選權重 |

三組共用原 E7 代理流程，嚴格 q >0.10 入場、Linear Soft-NMS IoU >0.50、終值嚴格 >0.05。排序平手保留原候選順位。先復核 T0 固定操作點、原圖角色與原封存結果，維持所有原候選位置。E6 ROI A/B/C 是歷史診斷基準，列在另一欄，禁止把 ROI A、Soft-NMS A 或 E1 混成 T0。T1、T2 與既有結果均不自動產生正式 Freeze。

## 成功、風險與停止

```mermaid
flowchart TD
  V["來源、逆映射、T0 對帳與樣本要求"] -->|通過| H["兩條路徑共用 Recall 與 FP 護欄"]
  V -->|缺件或不符| S["停止｜保留已驗回執"]
  H --> R["研究軌｜固定背景預算的低信心救援"]
  H --> Q["競賽軌｜偵測 AP 與高 IoU 品質"]
  R --> J["配對區間與單調位移對照均支持"]
  Q --> J
  J --> T["僅可提議獨立確認<br/>待重新授權"]
  J -->|未達| N["僅報 Research Value 或 No-Go"]
  classDef base fill:#e4e9ed,stroke:#70859a,color:#293941;
  classDef method fill:#e1ebe2,stroke:#62826e,color:#293941;
  classDef stop fill:#eee7df,stroke:#a88873,color:#293941;
  class V,H base;
  class R,Q,J,T method;
  class S,N stop;
```

- **共同護欄對 T0**：Overall Recall 下降至多 **1 pp**、Small Recall 下降至多 **2 pp**、固定偵測背景 FP 增幅至多 **5%**（T0 為 0 時 T2 亦須為 0）。兩軌均要求來源可重現。分開報 TP／FP／FN、Precision／Recall／F1、Background／Duplicate／Localization FP、三尺寸 Recall、八個 IoU AP，並列 Candidate AP、ROC-AUC 與兩視角覆蓋率。
- **研究軌**：原低信心群需 ≥20 正例、≥20 背景候選、≥10 Small 正例。主要 5% 背景預算以實際背景框數向下取整，跨相同分數群用較保守整群排除，不用 GT 作部署選框。T2 至少多 **3** 個候選真命中且 **+10 pp**，用整數交叉乘積檢查門檻。配對 **97.5% CI 下界 >0**，固定偵測 AP 下降至多 **0.002**。T2 須在相同 5% 預算優於 T1。10% 背景預算及固定 80%／90% 真命中保留作次要診斷。
- **競賽軌**：T2 的固定操作點 RSNA-style AP 對 T0 **≥+0.005**，配對 **97.5% CI 下界 >0**，且點估計亦優於 T1。嚴格 IoU >0.65 的 Candidate AP 改善 **≥+0.010**（至少 20 正例），全域 Candidate AP 下降至多 **0.010**。另報 0.70／0.75 的方向，保持競賽潛力與外部能力的區分。
- **統計與判定**：以患者為單位，在原三類影像內分層、共用配對抽樣，1,000 次、seed 42。兩條主要終點各用個別 Bonferroni 97.5% 百分位區間，同報未調整 95%，有效抽樣至少 950。高 IoU 支持條件與 T1 比較作事前次要證據，不另宣稱顯著。資料不足標不足，僅局部支持列 Research Value，全部失敗停止。即使通過亦只申請獨立確認，既有 Go／Conditional Go／Freeze 規則保持。

## 資源、資料入口與停止位置

依原私有 E7 Run（相對於 `MyDrive/RSNA_Project`）取 `E7/learned-quality/e7-quality-pilot-v1.2/detector/epoch-05.pt` 與 `detector/trained.json`、`quality_dev/{predictions.jsonl,predictions_manifest.json}`、原 `pilot_plan/` 及 `dataset_cache/stage2_yolo512_seed42_v1.{zip,json}`。原工具按 `detector/trained.json` 的 `selected_epoch` 取得 `epoch-05.pt`，再比對 `checkpoint_sha256`。權重來源有誤即停止，不切換其他 detector。

核准後先做不讀評估結果的固定 32 張 Smoke（2 批，依影像組別固定選取，原視角做輸出／座標核對，翻轉批次保存入正式 cache），再完成全 1,067 張的 **67 個翻轉批次**。最後一批 11 張。按相同 checkpoint、版本、影像順序及前處理的回執續跑，異常時保留已驗批次。階段與批次進度、20 秒 Heartbeat、GPU／VRAM／RAM、磁碟、即時日誌與原始退出碼依專案規範執行。

E7 上次 4,269 張候選的 GPU 預算回執為 77.259 秒，若線性換算 1,067 張約 **19 秒**，只作暖快取核心吞吐量參考。翻轉實測尚無。暫估單 T4 暖快取 **2–8 分鐘**（含啟動、Smoke、封存），若需冷啟／Drive staging **另估 10–30 分鐘**。CPU 配對、評分及 1,000 次 bootstrap 預估 **5–20 分鐘**。按原封存參考，另需約 **5–10 MiB** 私有翻轉候選與回執空間。Smoke 出現來源、座標、T0 parity 或資源錯誤，或暖快取外推超過 **15 分鐘**，停止並回報。這些是計畫上限與估計，等真實 Smoke 確認。

多 IoU 品質學習與 E2／E4-HNM 的選擇性救援仍是獨立方向。原 E2／E4-HNM 的 Oracle、ROI 的 Research Value、Balanced／Score-oriented Best 不變。兩次自主 Kaggle 額度保留。**本次只交付設計，不執行任何 GPU、擬合、Calibration 搜尋、Freeze、Holdout 或 Kaggle。**

## Visualization Acceptance

| 驗收項目 | 判定 | 證據 |
| --- | --- | --- |
| 必要圖表 | PASS | 本頁機制、映射、配對、對照、判定五圖，另有 [ROI 補件診斷圖](roi-supplement.md#私有補件後的-cpu-診斷) |
| 視覺規範 | PASS | 繁中、莫蘭迪配色、原候選／一致性／停止按色與文字區分 |
| 數值一致性 | PASS | 幾何示例計算可逆；其餘為事前門檻或歷史來源數字 |
| 可重現性 | PASS | Mermaid 原始區塊及手寫 SVG 皆版控 |
| 實際渲染 | PASS | Edge 本機實際渲染 5 張 Mermaid 與 1 張 SVG |
| 版面／文字 | PASS | 840／420 px，核對寬度、字型、內容及 SVG 文字邊界 |
| GitHub Markdown 嵌入 | PARTIAL | Markdown 與相對路徑已核對，遠端頁面渲染尚未實測 |
| 圖表與來源連結 | PASS | 設計圖及 ROI 補件診斷圖均由對應章節直接進入 |
| 里程碑與歷史圖 | PASS | 設計入口增量同步，沒有新增正式研究結果或改寫歷史比較 |
| 隱私與公開範圍 | PASS | 只使用幾何及流程設計，無醫學影像、逐圖資料或模型權重 |
| 即時工作監控 | PARTIAL | ROI 腳本的完成、壞檔拒絕及重用經小型 CPU 測試；Colab 真實 Drive、未來 TTA 執行待驗 |
| Pending | PARTIAL | ROI 精確 ROC／fit-dev／逐框歸因待私有補件；TTA 全部結果待核准後執行 |
