# FE-SMALL｜等預算小病灶導向訓練驗收

**Research Value，未通過事前閘門，停止。** 固定五輪的 Small 臂在 Train-only Dev 有較高 AP 與 Small Recall，但 Small 增益不足 +3 pp，背景 FP 增幅又超過 5%。結論限定本次短預算、單 seed 與選模用 Dev。[事前協議](final-exploration-protocol.md) · [完整數據與逐輪回執](fe-small-results.json)

| Train-only Dev 1,708 張 | Uniform | Small |
|---|---:|---:|
| RSNA-style AP | 0.143290 | 0.157782 |
| TP／FP／FN | 171／189／465 | 178／193／458 |
| Precision／F1 | 47.50%／0.34337 | 47.98%／0.35353 |
| Overall Recall | 26.89% | 27.99% |
| Small／Medium／Large Recall | 0.47%／19.02%／56.49% | 2.35%／18.48%／58.16% |
| 高 IoU 命中 | 114 | 118 |
| 背景／重複／定位 FP | 89／18／67 | 94／9／80 |
| 有框零分背景影像 | 68 | 71 |

Small 共有 **38 新命中／31 流失**，依 Small、Medium、Large 為 **5／1、14／15、19／15**。High-IoU +4，重複 FP 少 9 個而定位 FP 多 13 個。八個 IoU AP 均上升。

| Small−Uniform 閘門 | 實際 | 判定 |
|---|---:|---|
| Small ≥+3 pp | +1.88 pp（1／213 → 5／213） | FAIL |
| Small 95% CI 下界 >0 | [+0.44, +3.94] pp | PASS |
| AP 點估及 95% CI 下界 ≥−0.002 | +0.014492、CI [−0.001355, +0.030483] | PASS |
| Overall／Medium／Large ≥−1／−5／−5 pp | +1.10／−0.54／+1.67 pp | PASS |
| 高 IoU 不降 | +4 | PASS |
| 背景 FP 增幅 ≤5% | +5.62% | FAIL |
| 每臂 ≤90 分、固定 5 輪 | 約 18.2／18.3 分，各 5 輪 | PASS |

20,000 次、seed 42 的配對 AP 及 Small CI 已從封存抽樣值獨立重算分位數。AP CI 通過非劣閘門，其區間仍跨零。Dev 同時用於 checkpoint 選模，CI 不包含選模偏差或不同 seed 的訓練變異。

![FE-SMALL 八個 IoU 門檻 AP](fe-small-ap.svg)

## 暴露與訓練公平性

使用正式 Train CSV 與固定 E3 成員重建原四角色 SHA，重現 1,708 Dev 與 13,662 個 Uniform Fit；確認排除歷史 Quality Fit／Dev、detector-dev 與正式 Validation。Small 名單為 13,339 個唯一 Fit ID、323 個 ID 各兩次、323 個 Uniform ID 被置換，無 Dev 重疊。兩臂每 epoch 的計畫曝光均 13,662，5 輪各 68,310；batch 16 對應每輪 854 個 batch 及五輪 4,270 個 batch 的計畫，AdamW 會累積梯度，不能把 batch 數當成 optimizer step。

共用官方 COCO 初始化指紋、FP32、batch／seed、兩臂相同逐輪 LR 及固定訓練參數均有回執支持。既有 loader 驗收是在開始訓練時對 occurrence 名稱對帳；ZIP 未含實際 loader／optimizer 逐步記錄、訓練 GT 或權重位元組。因此實際重複權重生效、確切 optimizer step、Fit 的 Small GT 數及被重複者的尺寸歸屬仍為回執支持或 INCONCLUSIVE。Dev 的 213 個 Small GT 已從逐批 Dev GT 與正式重配確認；來源 Preflight 已完成，原地驗收流程要求 Fit／Dev 各不少於 100 Small GT。名單上可獨立證明 Small 抽樣發生替換，實際 Small 曝光比例須以原始 Fit GT 核對。

| Epoch | Uniform Train／Dev Loss 合計 | Small Train／Dev Loss 合計 | Uniform／Small Dev mAP50–95 |
|---:|---:|---:|---:|
| 1 | 8.32639／11.67659 | 8.15938／7.87047 | 0.00033／0.04265 |
| 2 | 7.60068／7.91122 | 7.51076／7.55383 | 0.05981／0.02175 |
| 3 | 7.24968／7.87471 | 7.12552／7.06178 | 0.04749／0.05688 |
| 4 | 6.91829／7.08430 | 6.82138／6.64405 | 0.07784／0.10292 |
| 5 | 6.74174／6.58209 | 6.65424／6.45643 | **0.10748／0.11069** |

訓練／驗證 loss 下降但 mAP 中途有波動。兩臂各自最高 Dev mAP50–95 均在 epoch 5，依原規則選出。原始各 loss 分量與 LR 均在 JSON。曲線不足以外推長訓練、不同 seeds 或資料外泛化。

## Intake 與 Cell 6 恢復證據

- **PASS（匯出內容）**：sidecar 與重算 SHA-256 `da73f84d35b6eb655f42e42b6e86458eb0d44b56451af96f01060ade471a200a` 一致；237 個成員、CRC、完整成員 SHA、兩臂各 5 個逐輪回執與 107 個 Dev 批次均通過。Smoke SHA 與兩臂不同。
- **Cell 6**：日誌有一次短暫 Dev 啟動與後來完整執行；研究者回報前次 `weights` 未定義。未取到修復程式。以每臂的選擇回執、epoch-5 checkpoint SHA 與各批 Dev ID 重建所有 batch binding，全部相同；重新重配後完整重現摘要及 GT 增失。這核對的是兩臂匯出的權重身分綁定，無法從未附的權重位元組獨立驗推論。
- **Visualization Acceptance：PARTIAL**。公開莫蘭迪 SVG 與 JSON 核對；已收到 Colab 原曲線 PNG，GitHub 實際渲染待驗。

保留短預算內的局部效果，依原條件停止，不申請長訓練、Holdout 或外部提交。
