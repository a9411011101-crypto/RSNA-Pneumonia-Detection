# E6 主線 A｜解析度 Pilot 結果

固定 E1、單視角、後處理 A，Calibration 2,668 張。v1.3 正式收件，判定 **No-Go**。完整 Go 及兩條 Conditional Go 均未達標。參考的小病灶候選增益條件亦未達到。[凍結協議](resolution-pilot-protocol.md)

| 指標 | R512 | R768 | 差異 |
|---|---:|---:|---:|
| RSNA-style AP | 0.194293 | 0.193013 | −0.001280 |
| Overall Recall | 49.95% | 50.26% | +0.31 pp |
| Small Recall | 19.88% | 19.88% | 0.00 pp |
| Medium Recall | 51.64% | 53.29% | +1.64 pp |
| Large Recall | 80.38% | 79.75% | −0.63 pp |
| Precision／F1 | 35.54%／0.41529 | 35.63%／0.41699 | +0.09 pp／+0.00170 |
| TP／FP／FN | 478／867／479 | 481／869／476 | +3／+2／−3 |
| 高 IoU 命中（>0.65） | 330 | 308 | −22 |
| 背景 FP | 414 | 418 | +4 |
| 重複 FP | 136 | 107 | −29 |
| 定位 FP | 265 | 290 | +25 |
| 零分有框背景影像 | 256 | 269 | +13 |

新命中／流失依 Small、Medium、Large 分別為 15／15、22／17、11／13，合計 48／45。背景空轉有 54、反向 41。背景分母淨增 13 張，相對原有 256 張約 +5.08%。Small 定位合格且過入場的候選覆蓋由 73／337 減至 72／337（−0.30 pp）。成對分層 bootstrap 20,000 次、seed 42 的已交付 95% CI 為 [−0.012642, +0.010144]，個別 97.5% CI 為 [−0.014130, +0.011861]。

![八個 IoU 門檻 AP](resolution-pilot-ap.svg)

圖中使用收件 summary 的八門檻 AP。IoU .40–.55 提升、.60–.75 下降；.70 降 0.013700。各尺寸 Recall 降幅在既有護欄內。重複 FP 降 21.32%，但 AP 點估計下降，排除完整 Go 與 Conditional AP 路徑。互補路徑所需的 Small +3 pp 未達。CI 跨零，負向點估計不足以證明普遍劣化。既有權重的 768 推論測試不足以支持切換解析度，也無法回答以 768 訓練的表現。

主線 B 已確認 E2／E4-H 的獨立候選覆蓋，仍缺可信的部署選框訊號。主線 A 揭示了較低 IoU 的改善與高 IoU 的代價，未建立足以推進新模型的訊號。保留現有各用途最佳定位。[主線 B](existing-rescue-complement.md)

## 收件驗證

| 階段 | 判定與證據 |
|---|---|
| ZIP | SHA-256 `e61b73aa22fb79e939ac39e3581ad84bb6b612c2134312443576e40a05c4abb7` 為收件端重算，與研究者對實際上傳檔案的重算一致。183 成員、CRC、無重複名稱均核對。Colab 匯出當時的獨立端點 SHA 未見。 |
| Preflight | 日誌顯示成功。另附的 SSD 回執記載 DICOM hash、原圖解碼及 512 parity 各 2,668 張。其來源指紋與 Smoke／R768 settings 一致，逐檔清單、雜湊格式與 ID 覆蓋已核對。未取得原始 DICOM 與全部 PNG 位元組供獨立像素重驗。 |
| Smoke | PASS 回執，固定首批 16 張。實作 SHA 配對 v1.3 工具包。Tesla T4、Torch 2.14.1+cu130、Ultralytics 8.3.40。Smoke 推論本輪未重播。 |
| R768 | 167 批全數核對 Manifest 長度與 SHA、批次 provenance、逐批內容 SHA、2,668 張固定 Calibration 順序與座標契約。固定 split SHA、E3 archive、checkpoint 和 PNG cache 指紋與正式來源吻合。模型權重與 cache 位元組未重新下載驗收。 |
| CPU evaluate／export | 使用者提供完成輸出，分別 7.7／2.8 秒。摘要具雙臂指標、GT 增失與 CI。本輪以既有摘要核對差值，未重算正式評分或 bootstrap。 |

**v1.3 Delivery Acceptance：PARTIAL。** 匯出工具未封裝 `pixels/receipt.json`，本次依研究者另附的原始回執補強。未見匯出當時獨立 SHA 或單獨摘要雜湊；v1.3 同樣未產出 v1.4 的摘要回執。這是交付證據缺口。只公開彙總，不公開患者 ID、逐框預測或私有檔案。

**Visualization Acceptance：PARTIAL。** SVG 顯示八個固定 IoU 門檻的原始 AP，標明切分和基準，已核對結構及座標對應。瀏覽器與 GitHub 實際渲染尚待驗。研究數值分析僅使用 Calibration，原始研究產物維持不變。
