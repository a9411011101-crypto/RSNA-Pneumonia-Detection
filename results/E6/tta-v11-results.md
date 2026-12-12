# E6｜TTA v1.1 探索性 Pilot 驗收

**整體未通過預登記門檻，低信心尾部保留 Research Value。** 不晉升既有最佳模型。 [預登記](tta-consistency-protocol.md) · [公開彙總及收件雜湊](tta-v11-summary.json)

## 來源

本機收到 summary 與原視角 Smoke 診斷。研究者確認同一次 Colab 產出。Smoke 為兩批 16，差異陣列空，rtol=0、atol=1e-5；T4 及封存 runtime 欄位對應。v1.1 工具 ZIP CRC 和固定 SHA 核對通過，T0 的 AP 與 99／111／290 可對回原基準。正式樣本口徑為既有 Train-only 代理 quality-dev 1,067 張、22,599 候選。獨立驗收仍缺 Drive 上 v1.1 Run 的 `identity.json`、`identity-smoke.json`、`logs/`、67 組 `batch-*.json`／`batch-*.sha.json` 及 `private-consistency.json`。目前可驗彙總與 Smoke 診斷，逐批來源、推論時間、續跑完整性及逐框轉移待補。

## 結果

| 指標 | T0 原分數 | T1 單調位移 | T2 一致性 |
| --- | ---: | ---: | ---: |
| RSNA-style AP | 0.152994 | 0.152659 | 0.164133 |
| Candidate AP | 0.281406 | 0.281406 | 0.285931 |
| Overall Recall | 25.45% | 30.08% | 34.45% |
| Small Recall（145 GT） | 2.07% | 3.45% | 7.59% |
| TP／FP／FN | 99／111／290 | 117／168／272 | 134／207／255 |
| Precision | 47.14% | 41.05% | 39.30% |
| Background／Duplicate／Localization FP | 41／15／50 | 64／25／71 | 81／32／87 |
| 低信心 TP（5%／10% 背景預算） | 5／14 | 5／14 | 8／15 |
| 5% 預算下的 Small TP | 0 | 0 | 1 |
| 高 IoU Candidate AP（>0.65） | 0.206342 | 0.206342 | 0.205524 |
| 偵測 IoU 0.70／0.75 | 0.106605／0.069074 | 0.103904／0.067599 | 0.105011／0.066836 |

![TTA 三臂 AP、Small Recall、背景 FP 與低信心救援](tta-v11-comparison.svg)

### 預登記判定

- **Guardrails FAIL。** T2 對 T0，AP +0.011139（+7.28%），Overall Recall +9.00 pp，Small Recall +5.52 pp，兩個 Recall 護欄通過。背景 FP 41→81（+97.56%，上限 +5%）使共同護欄失敗。
- **Research FAIL。** 5% 背景預算下維持 7 個背景 FP，真命中增加 3，達框數門檻，但 60 個正例中只增加 **5 pp**，低於 +10 pp。配對 95% CI 為 [−5.17,+15.72] pp，Bonferroni 97.5% CI [−5.94,+18.11] pp，兩者跨 0。
- **Competition FAIL。** AP 點估計超過 +0.005，且高於 T1，但 AP 差的配對 95% CI [−0.010832,+0.032868]、97.5% CI [−0.014216,+0.034753] 均跨 0。高 IoU Candidate AP 差 −0.000818，未達 +0.010。兩個終點各有 1,000 次有效抽樣。

### 門檻效應與局部價值

T1 保留原排序，Candidate AP、5%／10% 背景預算命中均與 T0 一致。固定偵測操作點多 18 TP、57 FP，AP 微降，顯示單調位移已能換取 Recall。T2 對 T1 多 17 TP、39 FP，AP 點估計 +0.011474。固定背景預算多 3 個低信心命中、低信心 Candidate AP 0.179899→0.236711，表明跨視角有局部重排訊號。T2 對 T1 未保存配對 CI，無法確認增益穩定性。T2 同時有 8,383 個已配對背景候選，13 個真命中未配對，其中 10 個為 Small。嚴格定位端沒有同步受益。

**建議保留局部救援假設，停止全域 T2 打分作為預設整合。** 若補回逐框封存，可在同一固定背景預算追蹤新增命中與競爭，再決定是否提案以原 T0 為底、只介入低信心候選。現有 quality-dev 仍是探索資料，任何新操作規則需另行核准及獨立確認。Freeze、既有最佳模型及提交預算維持。

## Visualization Acceptance

| 驗收 | 判定 | 證據 |
| --- | --- | --- |
| 必要圖表、風格、數值、可重現性 | PASS | 四個面板採正式彙總、繁中與莫蘭迪、零起點與明示尺度。執行 `python -m results.E6.plot_tta_v11` 重繪。區間及八個 IoU 見 JSON |
| 實際渲染、文字與版面 | PASS | 本機 Edge 版面核對 |
| GitHub 嵌入、連結與研究進度 | PARTIAL | Markdown 相對引用及現行階段已同步，遠端實際渲染待驗 |
| 隱私 | PASS | 只公開彙總與雜湊，逐框與醫學資料留私有 |
| 執行監控及待補件 | PARTIAL | 原 Smoke 診斷存在，缺 Colab 完整日誌與批次回執 |
