# E6｜Multi-IoU Quality CPU 前置研究

**可建立學習目標，正式 Pilot 待批准。** TTA v1.1 維持 Research Value，全域及局部 TTA 後續實驗結束，逐框資料、快取及一致性特徵保留。第 5、6 次自主 Kaggle 額度保留。 [TTA 診斷](tta-local-audit.md)

## 來源與標籤盤點

沿用已驗收 ROI 私有補件內的原 E7 候選與標註。重核 ZIP sidecar、兩份 JSONL 成員 SHA-256，使用原候選順位重建既有十項有限數值特徵及配對。未讀取 ROI embeddings、Holdout 或 Kaggle 資料，也未擬合。 [機器可讀盤點](multi-iou-inventory.json)

| 項目 | quality-fit | quality-dev |
| --- | ---: | ---: |
| 影像／候選 | 3,202／68,830 | 1,067／22,599 |
| 既有 TP／Duplicate／Background | 1,055／5,242／37,526 | 360／1,770／11,718 |
| Localization FP | 20,292 | 7,089 |
| 最大 GT IoU >0.50／一對一 IoU >0.50 | 6,297／1,055 | 2,130／360 |
| 最大 GT IoU >0.65／一對一 IoU >0.65 | 2,068／933 | 741／313 |
| 最大 GT IoU >0.75／一對一 IoU >0.75 | 689／574 | 218／186 |
| 原信心 (0.05,0.10] 且一對一 IoU >0.65 | 165 | 48 |
| Small 原一對一正例 | 307 | 121 |

最大 GT IoU `m` 是原浮點框對同圖所有 GT 的最大重疊，背景或零重疊取 0。一對一 TP 依原分數順位與指定 IoU 重新配對，GT 已被占用的框可能有高 m，但仍會是重複 FP。陽性圖內零重疊與無 GT 背景分別記錄。八個門檻的一對一標籤須各自算，個別候選可因競爭而更換 TP 身分，不直接拿它們訓練巢狀累積標籤。背景、重複及定位 FP 各有獨立成效欄位。所有 GT 指標只在訓練目標或評估區使用。

候選重疊充足，支持檢驗排序與低信心補位。高 IoU 標籤和實際 TP 的差距也提示，僅學 m 可能抬高重複框。IoU-Net、GFL 與 VarifocalNet 分別提供連續定位信心、品質導向聯合分數及 IoU-aware ranking 的先例。這裡保持原框與十項特徵，檢驗輕量後處理可否找回已有高 IoU 框。正式 RSNA-style AP 仍採原逐影像、八門檻、一對一與排除雙空規則。 [IoU-Net](https://arxiv.org/abs/1807.11590) · [GFL](https://arxiv.org/abs/2006.04388) · [VarifocalNet](https://arxiv.org/abs/2008.13367) · [原評分器](../../src/rsna_ap.py)

## 最小比較與隔離

![固定資料、四臂及雙軌驗收](multi-iou-design.svg)

| 組別 | 唯一固定設定 |
| --- | --- |
| Q0 | 原 confidence `s`，維持 E7 Proxy A |
| Q1 | 原 E7 既有十項 LR／Scaler，目標為原一對一 TP。先查 dev Candidate AP 0.3365422741，按原政策重現代理結果 |
| Q2 | 十項 StandardScaler＋Ridge `alpha=1`，fit 學連續 m，輸出裁至 [0,1] |
| Q3（唯一主要候選） | 十項 StandardScaler＋八個 Logistic Regression（C=1、lbfgs、max_iter=500），各學 `m>t`，t 為 0.40 至 0.75 每 0.05。以依門檻排序的預測累積最小值強制非遞增，再取八門檻等權平均 |

Q2／Q3 用全部既有 quality-fit 候選。無抽樣、無類別重加權、無模型或參數搜尋。Q1 保留原權重與標籤用途，其歷史加權策略與新模型不同，結果差不能獨立歸因於標籤。三種品質分數均用原固定 `q=0.9s+0.1quality`，共用入場 >0.10、Linear Soft-NMS IoU >0.50、終值 >0.05、原順序平手，固定座標。另報品質分數本身的候選排序、預測校準或連續誤差，但不據此更改操作點。Q2 是機制對照。

保留原 E7 Train-only 角色。quality-fit 的 Scaler 與擬合完全隔離 quality-dev。quality-dev 曾用於 ROI、TTA 與其他決策，僅供一次探索評估。若支持後續研究，再提 detector-unseen、未參與此輪決策的患者來源；原架構沒有剩餘未用角色。沒有合法新來源時，只保留探索結果。禁止使用 Holdout 或 Kaggle 進行選模。

## 待核准的 Pilot 判定

- **共通護欄**。來源與 Q0／Q1 parity 通過，Q3 對 Q0 的 Overall Recall 降幅 ≤1 pp、Small Recall 降幅 ≤2 pp，Background FP 增幅 ≤5%。Q0 為零時 Q3 亦須為零。列出 Precision、F1、三尺寸 Recall、TP／FP／FN、背景／重複／定位 FP。
- **Research 軌**。固定原信心 (0.05,0.10] 的 5% 背景候選預算，採原保守同分規則。Q3 對 Q1 至少多 3 個一對一真命中且 +10 pp，配對 97.5% CI 下界 >0。至少 20 正例、20 背景候選、10 個 Small 正例，並列 Small Gain／Loss。固定偵測 AP 對 Q0 下降至多 0.002。另報 10% 預算及定位 FP。即使這一軌通過，只代表選擇性救援值得另審。
- **Competition 軌**。Q3 的 RSNA-style AP 對 Q0 ≥+0.005，且對 Q1 的配對 97.5% CI 下界 >0。以固定原順位的一對一嚴格 IoU >0.65 作高 IoU Candidate AP 標籤，Q3 對 Q1 ≥+0.010，至少 20 正例。另列八個偵測 IoU、全域 Candidate AP 及 IoU 0.70／0.75 的改善方向；候選品質改善不等於定位座標修正。
- **不確定性與停止**。按患者、原三類分層，1,000 次 paired bootstrap、seed 42，共用抽樣，兩主要終點提供名目 95% 與 Bonferroni 個別 97.5% CI，至少 950 次有效。來源失敗、樣本不足或任一 guard 失守時不推進。未達完整條件只記局部研究價值或停止，不擴搜尋。若達一軌也只提獨立確認。既有正式四級規則、Freeze 與 E1 Transfer 門檻維持。

資料盤點為 CPU；下一輪擬合、三臂之外一個機制對照、八個 IoU 與 bootstrap 合計估 **CPU 3–10 分鐘、RAM 2 GiB 內**，無需 GPU 或再推論，尚未實測。輸出僅需既有候選、GT 與特徵，不依賴 TTA／ROI。現有證據僅確認可行、可檢驗，尚無 AP 增益、定位 FP 下降或 Small 實測改善。

## Visualization Acceptance

| 驗收 | 判定 | 證據 |
| --- | --- | --- |
| 圖、數值與可重現性 | PASS | 版控 SVG 與本次彙總，流程與四臂對照採繁中及莫蘭迪 |
| 本機渲染與排版 | PASS | 瀏覽器實際核對 |
| Markdown、入口與歷史 | PARTIAL | 已檢查相對嵌入、同步增量入口，遠端畫面待驗；TTA 原圖保留 |
| 隱私、執行及待驗 | PASS | 只公開彙總，盤點有真實影像及門檻計數，正式效益圖待批准後產生 |
