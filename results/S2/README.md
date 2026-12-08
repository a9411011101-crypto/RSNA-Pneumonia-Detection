# S2｜固定倍率 Bounding Box Scaling

**完成，保留 1.00 原框。** 在事先指定的五組倍率中，沒有任何縮框方案提高 E3 Calibration 的主 RSNA-style AP。Holdout 僅比較 Baseline 與凍結的 1.00，兩者相同。S2 保留為負面研究結果，暫不將全局縮框列為 E6 候選。

## 設計與來源

沿用正式 E1 封存浮點 XYWH、正式 GT、候選地板 0.001、confidence >0.10、原 NMS 0.70、max_det 300。只以原中心等比調整寬高，保留所有預測的 confidence、類別、順序及數量。原始像素邊界經核對，沒有取整、裁切或重跑 NMS。主指標用既有 RSNA-style AP；框級 Precision／Recall 用正式診斷的一對一配對及 IoU ≥0.50。

私有 E3 分割與公開回執的 SHA-256 一致，並用 E1 封存分組重建相同的分割。2,668 張 Calibration 與 2,669 張 Holdout 互斥，聯集等於 5,337 張。S1 的固定 GT 面積 tertile 切點沿用 46,255.33／88,339 px²。S1 已分析完整 Validation，E3 Holdout 也曾用於內部報告，這次仍只屬內部確認。 [S1 切點與來源](../S1/README.md) · [E3 分割證據](../E3/README.md) · [S2 來源及完整統計](summary.json)

候選僅為 1.00、0.96、0.90、0.875、0.81。Gabruseva、Poplavskiy、Kalinin 的原文第 6 節記載其模型使用過 87.5% 的 Test 框尺寸重縮放。這是文獻先例，適用於該團隊的模型與後處理。0.81 則是引用主辦標註論文兩組平均 GT 面積的平方根比值約 81.09% 後，採用的預指定候選。兩者在本次 E1 設定下都需由 Calibration 評估。 [原論文第 6 節](https://arxiv.org/pdf/2005.13899#page=6) · [官方標註研究](https://pmc.ncbi.nlm.nih.gov/articles/PMC8017407/)

## Calibration

| 倍率 | RSNA-style AP | Precision | Recall | TP／FP／FN |
| --- | ---: | ---: | ---: | ---: |
| 1.00 | **0.176668** | 31.47% | 51.10% | 489／1,065／468 |
| 0.96 | 0.175784 | 31.79% | 51.62% | 494／1,060／463 |
| 0.90 | 0.168476 | 31.66% | 51.41% | 492／1,062／465 |
| 0.875 | 0.163165 | 31.53% | 51.20% | 490／1,064／467 |
| 0.81 | 0.142737 | 29.34% | 47.65% | 456／1,098／501 |

0.96 雖淨增 5 個固定診斷 TP，但主 AP 較原框低 0.000884，IoU 0.65、0.70、0.75 的 AP 均下降。Calibration 中 0.96 的 Small Recall 由 21.66% 升至 24.63%，Large 由 80.38% 降至 79.11%。0.81 的 Small Recall 27.30%，Large 64.56%，顯示單一倍率在不同框大小間有取捨。各候選八門檻及分層完整數字見摘要。

選擇規則先取 Calibration 主 AP。絕對差 ≤1e−12 視作同分，保留較接近原框的倍率。沒有倍率優於 Baseline，因此保存 1.00 的固定選擇後才觸及 Holdout。 [凍結選擇](selection.json) · [Calibration AP 圖](calibration_ap_by_factor.png)

## Holdout 內部確認

Baseline 與 Selected 1.00 均為 AP **0.19198097145036505**、Precision **32.35%**、Recall **53.88%**、TP／FP／FN **507／1,060／434**。ΔAP、ΔRecall、新增 TP、失去 TP 均為 0。TP／FN 轉換以正式配對後同一影像的同一 GT 索引辨識。兩組使用同一份原框評分結果，無需為恆等差值做 Bootstrap。未重算 E4 Bootstrap。

| GT 大小 | GT | TP | Baseline／Selected Recall | ΔRecall | 新增／失去 TP |
| --- | ---: | ---: | ---: | ---: | ---: |
| Small | 296 | 73 | 24.66%／24.66% | 0 pp | 0／0 |
| Medium | 328 | 171 | 52.13%／52.13% | 0 pp | 0／0 |
| Large | 317 | 263 | 82.97%／82.97% | 0 pp | 0／0 |

八個 IoU 門檻的 AP 兩組相同，依序為 0.265198、0.247063、0.231628、0.214103、0.194214、0.167138、0.131010、0.085494。 [Holdout 對照圖](holdout_baseline_vs_selected.png) · [分層 Recall 變化圖](recall_change_by_gt_size.png)

## 研究銜接與重現

本次固定網格沒有支持把全局縮框預設納入 E6。此結論限於該網格、既有 confidence 和內部資料。E5 仍為 Planned，後續應分開檢查背景 FP 抑制、低信心候選回收與小病灶 Recall。若分類融合只做原偵測信心乘以 0～1 的分數，在同一門檻下無法讓原本低信心的框通過。後續需事前設定有意義的門檻對照，例如 detector-only 的門檻基準與融合門檻在 Calibration 獨立選定，再比較相同 Recall 約束下的誤報及漏檢。 [E5 研究紀錄](../../experiments/E5.md)

```powershell
python -m src.s2_scaling --archive _inbox/E1/evaluation-20261204T181422Z-1-001.zip --receipt _inbox/E1/evaluation_manifest.json --private-split _inbox/E3/e3_confidence_phase1_v1/private_split.json --output _inbox/s2-reproduce
```

本次 CPU 實測 **2.45 秒**，包含驗證輸入、五組 Calibration、凍結選擇、Holdout 與三張圖，不含人工報告及單元測試。 [分析程式](../../src/s2_scaling.py) · [產物 Manifest](manifest.json)
