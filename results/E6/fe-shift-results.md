# FE-SHIFT｜固定平移正式驗收

**Research Value，未通過事前閘門，停止。** 2,668 張 Calibration 上，凍結 S2 比 S1 多救援 6 個 GT，但 AP、paired CI、Small Recall 與背景 FP 四項不達標。[事前協議](final-exploration-protocol.md) · [完整資料與八 IoU AP](fe-shift-results.json)

| 指標 | S0 Original+A | S1 Original+Flip | S2 加固定 Shift |
|---|---:|---:|---:|
| RSNA-style AP | 0.194293 | 0.173769 | 0.174000 |
| TP／FP／FN | 478／867／479 | 552／1,368／405 | 558／1,442／399 |
| Precision／F1 | 35.54%／0.41529 | 28.75%／0.38373 | 27.90%／0.37741 |
| Overall Recall | 49.95% | 57.68% | 58.31% |
| Small／Medium／Large Recall | 19.88%／51.64%／80.38% | 25.52%／61.84%／87.97% | 25.82%／62.83%／88.61% |
| 高 IoU 命中 | 330 | 377 | 379 |
| 背景／重複／定位 FP | 414／136／265 | 720／180／375 | 770／180／387 |
| 有框零分背景影像 | 256 | 408 | 408 |

Shift 封存本身有 **922** 個 GT 在 IoU >.50 可覆蓋，其中 **370** 個在 S1 正式輸出無同門檻覆蓋，依 Small／Medium／Large 為 **220／112／38**。IoU >.65 的各尺寸缺口覆蓋為 201／142／66；門檻變動也改變了 S1 的參考集合。這是封存覆蓋上限，包含低分框及同圖競爭。固定無 GT 規則實際只介入 **80** 張，共新增 **6** 個一對一命中（Small 1／Medium 3／Large 2），流失 0。FP 增 74，含背景 +50、定位 +12、其他 +12。限定 S1 已有框的影像維持零分背景影像數。

| S2−S1 閘門 | 實際 | 判定 |
|---|---:|---|
| ΔAP ≥ +0.005 | +0.000231 | FAIL |
| AP 95% CI 下界 >0 | [−0.001326, +0.002005] | FAIL |
| Small ≥+3 pp | +0.30 pp | FAIL |
| Overall／Medium／Large ≥−1／−5／−5 pp | +0.63／+0.99／+0.63 pp | PASS |
| 高 IoU 不降 | +2 | PASS |
| 背景 FP 增幅 ≤5% | +6.94% | FAIL |
| 有框零分背景不增 | 0 | PASS |

20,000 次、seed 42 的配對 AP 95%／97.5% CI 已從封存抽樣值獨立重算分位數，未重抽。JSON 的 `control` 在此 run 指 S0。

![FE-SHIFT 八個 IoU 門檻 AP](fe-shift-ap.svg)

## Intake 證據與限制

- **PASS**：匯出端 sidecar、研究者提供值與本機重算均為 `2b0cf59de5cedf8c8ce745c69fddb17cfbb2d238f01545f713e4a69c836e2ef5`。177 個唯一成員、CRC、完整成員雜湊、固定 E1／Flip／cache／Calibration 綁定、16 張 T4 Smoke 及 167 批已驗。逐框座標亦符合逆映射後右界 1008 的有效區間。用本機既有浮點封存重現全部固定臂指標、GT 增失與覆蓋。
- **執行差異**：研究者修正了 Calibration ZIP 位置，並加入 TTA Intake 上傳機制。實際絕對路徑及變更 Notebook 未隨包；已驗兩個內容指紋仍指向核准的封存。未重做 CUDA 或逐像素比對。Colab 成功來源階段 76.0 秒、Smoke 12.6 秒、推論 37.3 秒、CPU 評估 12.2 秒；匯出結束耗時未封裝。
- **Visualization Acceptance：PARTIAL**。莫蘭迪 SVG 與 JSON 數值、連結已核對。收到 Colab PNG，但 GitHub 實際渲染未驗。

不以覆蓋上限申請融合、Holdout 或外部提交，不追加其他平移。
