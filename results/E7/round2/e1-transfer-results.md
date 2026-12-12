# E7｜E1 Learned Quality Transfer Calibration

2026-12-10。**唯一完整 Go：w=0.05，已凍結，Holdout 待另行授權。** A 仍為 Balanced Research Best。B 是描述性對照，其一次性例外未延伸到本輪。執行前固化三個權重、融合與排序規則。沒有重新擬合 scaler 或 LR，也沒有讀取 Holdout 預測、GT 或 Kaggle Test。 [預先固定協議](e1-transfer-protocol.json) · [唯一 Freeze](e1-transfer-freeze.json)

## 來源與分布

使用 E3 的 E1 NMS 0.70 Calibration 封存。核對預測成員 SHA-256、E3 receipt、固定 2,668 個 Calibration ID 順序、E1 checkpoint、512 推論對應 1024 XYWH、0.001 候選 floor、max_det 300 及原順序。兩個凍結基準的 Calibration AP 精確重現；A 的八 IoU AP、診斷與分尺寸結果也精確重現。品質模型直接使用已驗收 Train-only ZIP 的 full 模型、原 fit scaler／係數及十項特徵順序。源版本與 frozen A/B 檔雜湊均核對通過。

Pilot 的代理逐框 JSONL、批次原件及 checkpoint 不在收件包。此次只套用可驗證係數及既定特徵，依既有驗收維持該證據界線。若要逐框比較代理各分位數與品質分數，最小補件為 `RSNA_Project/E7/learned-quality/e7-quality-pilot-v1.2/quality_{fit,dev}/predictions.jsonl` 與對應 Manifest。逐批去重與斷點核對另需該兩目錄的 `prediction_batches/`。無須重訓。

| 指標 | E1 Calibration | 代理 quality fit／dev |
|---|---:|---:|
| 平均每圖候選 | 17.95 | 21.49／21.18 |
| Confidence 中位數 | 0.003348 | 0.002860／0.002895 |
| 平均正規化面積 | 0.04354 | fit 0.05406 |
| 平均 log 長寬比 | −0.12386 | fit −0.11435 |
| 平均最大鄰居 IoU | 0.65453 | fit 0.65262 |
| 平均 IoU ≥0.10 鄰居數 | 14.31 | fit 18.38 |
| 品質分數 P05／中位數／P95 | 0.000057／0.003992／0.065821 | N/A |

代理幾何與鄰居欄僅能使用 fit scaler 的均值。E1 共 47,884 框，無 NaN／Inf 或缺失特徵。以 |z| >8 的描述性警示，confidence／Linear 分數／Linear 損失分別有 677／635／425 框（可重疊），其餘七項為 0。品質分數有 61 框 ≤10⁻⁶，沒有 ≥1−10⁻⁶。原契約未針對這些尾端指標設拒絕門檻。所有值按原 scaler 處理。 [分布、八門檻 AP、逐權重彙總](e1-transfer-summary.json)

## Calibration 對照

| 方法 | RSNA-style AP | Precision／Recall／F1 | TP／FP／FN | 背景／重複／定位 FP | Small／Medium／Large Recall | 相較 A 新增／失去 GT | 判定 |
|---|---:|---:|---:|---:|---:|---:|---|
| A | 0.194293 | 35.54%／49.95%／0.4153 | 478／867／479 | 414／136／265 | 19.88%／51.64%／80.38% | — | 主要基準 |
| B | 0.216492 | 40.19%／47.75%／0.4365 | 457／680／500 | 371／36／227 | 16.62%／48.68%／80.06% | — | 描述性 |
| **0.05** | **0.194734** | 35.15%／50.47%／0.4144 | 483／891／474 | 436／130／271 | 19.88%／51.64%／81.96% | 7／2 | **Go** |
| 0.10 | 0.192754 | 34.74%／50.89%／0.4129 | 487／915／470 | 455／126／274 | 19.88%／52.63%／82.28% | 13／4 | Research Value |
| 0.15 | 0.191592 | 34.46%／51.10%／0.4116 | 489／930／468 | 465／122／282 | 19.29%／53.95%／82.28% | 18／7 | Research Value |

定位 FP 指陽性影像未配對且最大 GT IoU 介於 (0,0.50) 的輸出框。零重疊或其餘未配對陽性框另列。相較 A，0.05／0.10／0.15 改變 Soft-NMS 前排序的影像各為 1,424／1,568／1,630；跨越入場閾值的提升／下降候選數為 41／27、93／47、126／74。最終框數 1,374／1,402／1,419，A 為 1,345。

0.05 較 A **ΔAP +0.000442、Recall +0.522 pp**，Small 與 Medium 淨命中不變，Large 淨增 5。重複 FP 少 6，背景 FP 多 22，定位 FP 多 6，總 FP 多 24。AP 為正、Recall 達標且重複 FP 改善，因此符合完整 Go；幅度很小，Precision 與 F1 略降。0.10 和 0.15 有 Recall／重複 FP 的局部價值，但 AP 下降、Small 沒有符合互補改善條件，沒有通過 Go 或 Conditional Go。不得以 B 的歷史 AP 擴大搜尋。 [AP 比較圖](e1-transfer-calibration.svg) · [Recall／FP 取捨圖](e1-transfer-tradeoff.svg)

## 執行與下一步

共用 `src.execution_monitor` 實際啟動 worker 並記錄 stdout／stderr，8 個整體階段；來源、2,668 張特徵／47,884 框、三權重及每張 RSNA 評分均有即時進度。CPU 壁鐘 worker 約 3.55 秒、含外層監控約 4.0 秒，低於 20 秒 heartbeat，所以此 Run 未觸發定時資源列。完成後另實測本機約 13.0 GiB 可用 RAM、244.2 GiB 磁碟。GPU 未用於運算。私有日誌在 `_inbox/E7/e1-transfer-monitor/`。

可另外核准一次 **CPU Holdout** 驗證唯一 Freeze，首要問題是極小 AP 增益能否承受背景 FP 代價，並照原規格報配對不確定性、Small Recall 和 FP。驗證未完成前保留 A；本次不建議以 Calibration 結果消耗 Kaggle 額度。無新推論、無模型重訓、無 Holdout 或 Kaggle 執行。
