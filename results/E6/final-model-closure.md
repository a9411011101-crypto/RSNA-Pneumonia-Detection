# E6｜最終外部評估與模型凍結

最終繳交方案為 **E1 YOLOv8n + TTA T2 + TFM-01 D3**。D3 以 **0.14161** 更新外部 Private Best，保留原 **Research Value** 判定。T1 保留原分數位移對照角色。兩次提交均為截止後探索性外部評估。自主預算 **8／8 已用，剩餘 0 次**。新增模型開發、策略探索及外部提交結束，FE-SMALL-30 已取消。E7 A 仍是 Balanced Research Best，E7 B 仍是 Exploratory Holdout AP Best，E5-F2 仍是 Public Best。

| 方法 | Calibration AP | Holdout AP | Public | Private | 證據 |
| --- | ---: | ---: | ---: | ---: | --- |
| #7 T1 | 0.182003 | 0.204214 | 0.07936 | 0.13425 | 截圖核對通過 |
| #6 T2 | 0.173769 | 0.196126 | 0.06423 | 0.14064 | 歷史正式回執 |
| #8 D3 | 0.175053 | — | 0.07465 | **0.14161** | 截圖核對通過 |

D3 Private 與 0.15000 目標相差 **0.00839**，達目標值的 **94.41%**。相對下列基準的改善幅度以各基準 Private 為分母。

| 基準 | Private | D3 絕對差 | D3 相對改善 |
| --- | ---: | ---: | ---: |
| E0 Historical（歷史回報） | 0.11762 | +0.02399 | +20.40% |
| E0-Rerun | 0.10323 | +0.03838 | +37.18% |
| E1（研究者回報） | 0.12297 | +0.01864 | +15.16% |
| P1 | 0.13961 | +0.00200 | +1.43% |
| TTA T2 | 0.14064 | +0.00097 | +0.69% |

![Stage 2 完整外部成績及 D3 相對基準的差異](../external/stage2-historical-comparison.svg)

原[最後三案圖](final-stage2-scores.svg)保留為結案快照。現行全圖由外部成績 CSV 生成，與本頁兩筆最終回執核對一致。

## 定位與研究限制

D3 改動已配對 T2 候選的中心，固定浮點框寬高、Confidence、排序及每圖框數。序列化時依原契約取整，輸出的整數寬高可能因端點取整改變。兩案各 2,207 框、1,999 張空預測；D3 有 995 張序列化座標變動。候選覆蓋取決於生成哪些框，候選選擇取決於打分與抑制，空間定位決定保留框的位置。D3 只介入第三項。

Calibration ΔAP **+0.001284**，95% paired CI **[+0.000496, +0.002115]**。高 IoU 命中維持 377，74 個既有 TTA 新命中保留 72 個。IoU 0.50 新增 3 個、流失 2 個 GT，未達原門檻。D3 缺獨立 Holdout 結果；重複使用的 Kaggle Test 無公開 GT。外部增益無法證明所有病灶定位改善或獨立泛化。 [TFM-01](tfm01-results.md) · [T1／T2 內部比較](tta-external-results.md)

## 最終模型 Pipeline

![E：原圖與翻轉、T2 一致性、Soft-NMS A、D3 與 CSV](../../docs/figures/e-final-pipeline.svg)

圖 E 中 s 為原圖分數，q 為翻轉來源分數。同類別配對採 IoU 降序，再依原圖與翻轉候選索引升序。未匹配或移動後越界的框保留原座標；原生尺寸投影後取整可能改變 CSV 整數寬高。最後分數嚴格大於 0.05，維持既有序列化順序，以 UTF-8／CRLF 產生 CSV。 [聯合 Freeze](final-stage2-pair-freeze.json) · [匯出實作](export_final_pair.py)

## 最終 Freeze 與證據

歷史權重為 E1 `e1_yolov8n_30ep_v1/weights/best.pt`，SHA-256 `bceac1dafe1151c35173cbfdfbe5cd4220c866e304e9b6cb09ab2771508218c8`。來源封存、固定訓練參數、切分及共用程式雜湊見 Freeze。當前選定權重沿用歷史實驗，未來獨立 Colab 重訓權重須另立身分與驗收。

實際順序為原始 DICOM 解碼與 512 bilinear RGB 前處理 → 原圖與水平翻轉 E1 推論 → 逆映射翻轉框並配對 → 對原圖候選計算 T2 分數 → A Linear Soft-NMS → 已配對且不越界者做中心中點修正 → 投影至原生座標並依 Sample Submission 序列化。程式入口為 `export_final_pair.py`，使用 `run_tta_external_cpu.py`、`src/e6_tta.py`、`tfm01.py`、`archive_e1_flip.py` 及 `src/leaderboard.py` 等凍結依賴。

截圖逐欄支持兩筆完整檔名、分數及 Complete (after deadline)。原始 PNG 保存在私有收件區，SHA-256 記入回執。私有 CSV 逐檔核對原匯出 SHA，伺服器上傳位元、Submission ID 及絕對提交時間尚無法獨立驗證。賽後評估無正式競賽排名。 [最終模型 Freeze](final-model-freeze.json) · [外部成績回執](final-stage2-external-score.json) · [原聯合驗收](final-stage2-pair.md) · [外部成績 CSV](../external/current_scores.csv)

## Visualization Acceptance

| 驗收 | 判定 | 證據 |
| --- | --- | --- |
| 成果圖、來源數值、繁中及莫蘭迪配色 | PASS | 由截圖成績回執及既有 T2 回執生成 |
| 重現、嵌入、連結與隱私 | PASS | 可重跑產圖程式，公開圖僅含彙總成績 |
| 目前嵌入圖的實際渲染 | PARTIAL | Phase 4 已驗本機瀏覽器；GitHub 實際頁面尚未驗。 [視覺化驗收](../../docs/visualization-index.md#phase-4-visualization-acceptance) |
| 即時執行視覺化 | N/A | 本次未執行長時間實驗 |

## 正式 Colab 重訓的獨立交付

歷史 D3 的賽後成績仍歸原權重與提交檔。formal-final-v1 的新權重、共同 Validation 及 Test CSV 另列於 [Phase 7](../../docs/final-colab-formal-intake.md)；新權重未提交 Kaggle。 [Phase 8B](../../docs/formal-research-audit-phase8b.md) · [Phase 9](../../docs/final-delivery-phase9.md)
