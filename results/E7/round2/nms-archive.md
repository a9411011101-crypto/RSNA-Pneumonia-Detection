# E7｜重用 E3 NMS 封存的候選品質試驗

Run `e7-e3-nms-archive-probe-v1`。Calibration 2,668 張、957 個 GT，CPU only。E7-R1 保持 Research Best 與 Private Best。E7-R2 跨模型融合的 No-Go 保留。

## 研究轉折

同主題組別報告促使重新檢視 TTA、資料增強、高解析度及後處理。基於效益未確認與執行成本，暫緩水平翻轉 TTA，排除本輪高解析度及新增大型架構。研究者在 Drive 搜尋的 29 個可能項目中，回報未找到明確的 detector-unseen／OOF 訓練候選，但找到 E3 的歷史 NMS 封存。因此先用 CPU 衡量候選增加量及第二次抑制的效益。

## 來源驗證

- **PASS（本機封存）**。ZIP 1,352 個唯一成員通過 CRC。0.70／0.80 合併預測的位元組數、SHA-256、設定、E1 checkpoint 回執、固定 Calibration 順序均吻合。兩臂的 GT 與分組完全一致，固定操作點 TP／FP／FN、Precision、Recall、背景 FP/image 重現 E3 歷史表。0.50／0.60 在包內，本輪未逐一重驗其預測回執。
- NMS 候選地板 0.001，正式評估保留分數嚴格 >0.10。E3 receipt 記錄 512 推論尺寸、batch 16、max_det 300。原始權重與快取位元屬回執證據。兩臂均無影像恰達 300 框，其他前段截斷與被抑制框仍無法從封存檢查。
- ZIP、來源和參數摘要見機器可讀產物。於 repository 根目錄執行 `python -m results.E7.round2.nms_archive_probe`。 [摘要](nms_archive_summary.json) · [參數](nms_archive_protocol.json) · [E3 對照](../../E3/phase2/calibration_nms.csv)

## 候選差異

使用每圖完整候選記錄的精確多重集合比較，數值容差為零。0.70／0.80 分別有 47,884／94,018 框，信心中位數 0.003348／0.003281。完全共同 36,048 框，0.80 獨有 57,970 框，0.70 獨有 11,836 框。精確記錄差異也會納入微小數值變化，同位置近似框未去重。0.80 獨有框中，34,340 框在背景影像，163 框高於 0.10。

在診斷用嚴格 IoU >0.50 下，0.70／0.80 的 GT 最大覆蓋為 919／928，最大一對一配對也是 919／928。Small 為 305／312，Medium 為 298／300，Large 皆為 316。理想移除全部 FP 時，保留 R1 並加入 0.80 精確差集，最多可多配對 436 個 GT。此上限用 GT、包含低信心候選，亦可能包含原有近似框。單看兩臂全候選上限只差 9 個，因此 436 不可歸因於提高 NMS 門檻，也不代表部署可救回數量。八門檻覆蓋與配對均保存在摘要。

## 有限 Soft-NMS Calibration

只在已做 Hard NMS 的封存上再衰減分數。Linear 對 IoU >0.50 使用 1−IoU，Gaussian 使用 sigma 0.50。維持嚴格 >0.10，平手按來源索引。參數在執行 Soft-NMS 前落檔。此方法只會降低既有分數。

| 設定 | AP | TP／FP／FN | 背景 FP | 重複 FP |
|---|---:|---:|---:|---:|
| E7-R1 | 0.191814 | 481／905／476 | 431 | 153 |
| 0.70 E1 | 0.176668 | 489／1065／468 | 460 | 236 |
| 0.70 Linear | 0.216492 | 457／680／500 | 371 | 36 |
| 0.70 Gaussian | 0.211491 | 447／682／510 | 362 | 60 |
| 0.80 原始 | 0.140343 | 500／1643／457 | 593 | 526 |
| 0.80 Linear | 0.213808 | 459／699／498 | 373 | 42 |
| 0.80 Gaussian | 0.209320 | 447／689／510 | 362 | 65 |

**No-Go**。四個 Soft-NMS 設定皆改善自身來源的 AP 並壓低背景與重複誤報。0.70 Linear 的 AP 較 E1 高 0.039824、較 R1 高 0.024678，但 Recall 較 R1 低 2.51 個百分點，超過 1 pp 容許下降。0.80 Linear 的 Recall 降幅最小，仍下降 2.30 pp。四者均未通過原 Go 條件，無 Freeze，未啟動 Holdout。

## 下一步與文獻

- **A 候選後處理**。暫緩完整 Pre-NMS 生成。兩臂在全候選覆蓋有差，但現有 Soft-NMS 不能保住 Recall。完整 Pre-NMS 的價值仍未知。若另行核准，先用固定 Calibration 小樣本驗證能否從同一輸出重建兩臂及量出截斷成本，再決定是否全量。未做 GPU benchmark。 [Bodla 等，Soft-NMS，2017](https://arxiv.org/abs/1704.04503)
- **B Learned Candidate Quality**。優先保留 Train-only detector-unseen 方案，待合格來源及授權。以 Logistic Regression 起步，定位品質與幾何特徵有技術動機，成效仍須獨立驗證。 [可行性](learned-quality-readiness.md) · [Küppers 等，2020](https://arxiv.org/abs/2004.13546) · [Jiang 等，2018](https://arxiv.org/abs/1807.11590)
- **C ROI CNN**。只在前兩條路線證據支持、合法影像來源及時間允許時再評估。WBF 文獻支持融合方法，E7-R2 的結果仍是 No-Go。RSNA 標註論文與參賽團隊報告提供資料及技術脈絡，其方法未在本輪重現。 [Solovyev 等，WBF](https://arxiv.org/abs/1910.13302) · [Shih 等，2019](https://doi.org/10.1148/ryai.2019180041) · [參賽技術報告](https://www.cs.toronto.edu/~guangweiyu/pdfs/rsna2018.pdf)

自主 Kaggle 預算原則上剩餘 4 次。本輪無提交，GPU、正式 Holdout 與後續訓練皆未啟動。 [提交治理](../../../docs/leaderboard-submission.md#提交治理與台帳)
