# RSNA Stage 2｜本機競賽式 AP

Stage 2 沿用相同評分規則。逐張影像以 IoU **0.40、0.45、0.50、0.55、0.60、0.65、0.70、0.75** 評估，須嚴格大於門檻。按 confidence 由高至低一對一配對，在每個 IoU 門檻計算 TP／(TP + FP + FN)，再平均八個門檻與有效影像。無 GT 又無預測的影像排除；只有預測或只有 GT 的影像以 0 分納入。 [Kaggle 評分說明](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/overview/evaluation) · [Stage 2 資料說明](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/data?select=stage_2_train_images) · [主辦方的空影像說明](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/discussion/64341)

本機實作為每個預測選可用 GT 中 IoU 最高者，分數相同保持輸入順序，GT IoU 同分取後者。以公布規則重建本機分數，未以原 Kaggle 評分服務核對多重配對同分及座標解析的邊界行為。

## E1／E2 固定 Validation

從正式 Evaluation ZIP 與上層 Manifest 讀取同一組 **5,337 張影像及 1,898 個 GT 框**。核對預測、所屬權重摘要、切分、影像 ID 與框座標。預測皆為 1024px 座標系的 XYWH，採相同 post-NMS IoU 0.70、保存地板 0.001、max_det 300。 [分數、各 IoU 明細與來源摘要](../results/rsna_ap_validation.json)

| 模型 | RSNA 式 AP，conf > 0.001 | 有效影像 | RSNA 式 AP，conf > 0.10 | 有效影像 | Native YOLO mAP50／mAP50–95 |
| --- | ---: | ---: | ---: | ---: | --- |
| E1 | 0.013473 | 4,483 | 0.184400 | 1,731 | 0.378120／0.155125 |
| E2 | 0.012573 | 4,352 | 0.183365 | 1,687 | 0.382356／0.156553 |

| 模型 | Confidence > | 有 GT | 無 GT、有預測 | 雙空排除 | 有效分母 |
| --- | ---: | ---: | ---: | ---: | ---: |
| E1 | 0.001 | 1,203 | 3,280 | 854 | 4,483 |
| E1 | 0.10 | 1,203 | 528 | 3,606 | 1,731 |
| E2 | 0.001 | 1,203 | 3,149 | 985 | 4,352 |
| E2 | 0.10 | 1,203 | 484 | 3,650 | 1,687 |

| IoU 門檻 | E1 > 0.001 | E1 > 0.10 | E2 > 0.001 | E2 > 0.10 |
| --- | ---: | ---: | ---: | ---: |
| 0.40 | 0.015231 | 0.253776 | 0.014460 | 0.252906 |
| 0.45 | 0.015148 | 0.238881 | 0.014363 | 0.237899 |
| 0.50 | 0.014964 | 0.222258 | 0.014152 | 0.222680 |
| 0.55 | 0.014707 | 0.202448 | 0.013702 | 0.202773 |
| 0.60 | 0.014180 | 0.183886 | 0.013237 | 0.183583 |
| 0.65 | 0.013279 | 0.159234 | 0.012132 | 0.153786 |
| 0.70 | 0.011587 | 0.128755 | 0.010665 | 0.124229 |
| 0.75 | 0.008691 | 0.085960 | 0.007873 | 0.089064 |

門檻升至 0.10 後，E1／E2 的有效分母分別減少 2,752／2,665 張，全部是原先以零分納入的背景影像。保留的陽性影像仍可能失去 TP 或減少 FP，因此 AP 變動同時反映分母與逐圖分數變動。

同一門檻、候選政策和切分可比較。有效影像數可依模型不同，因有誤判框的背景影像被納入。從 0.001 改至 E3 已使用的 0.10，移除了大量低置信框，也改變有效影像數。這是既定兩個操作點的比較。低於保存門檻的候選、曾被 NMS 壓掉的框以及被模型上限裁除的框均無法還原；兩組存檔中未見任何影像達 300 框。表中使用內部 Validation，不是 Kaggle Test Public／Private 分數，也不與 YOLO mAP 混算。

## 重現

從 repo 根目錄執行下列命令。使用已存在的 E1／E2 正式 ZIP 及上層回執，只輸出彙總與雜湊。

```bash
python -m src.rsna_ap --inbox _inbox --output _inbox/rsna_ap_verify.json
python -m unittest discover -s tests -p test_rsna_ap.py -v
```

E4 已凍結以 confidence > 0.10、NMS IoU 0.70 的本機 RSNA 式 AP 作為主指標。 [E4 評估與 Phase 0 審計](../experiments/E4.md) · [機器可讀協定](../configs/E4.json)
