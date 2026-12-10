# E6｜ROI Quality Pilot v1 執行與預登記

**已核准單次 T4 Train-only Pilot。正式原件及 GPU 執行待 Colab。** 執行這套工具前的候選、分類器、Soft-NMS 與評分契約維持原樣。結果僅判定新訊號是否值得進入 E1 Transfer 申請。

## 資料入口

| 位置（相對於 Drive 的 `MyDrive/RSNA_Project`） | 用途 |
|---|---|
| `E7/learned-quality/e7-quality-pilot-v1.2/quality_{fit,dev}/{predictions.jsonl,predictions_manifest.json}` | 兩份真實候選與來源回執。JSONL 合計 9,775,415 bytes，來源封存不可替換 |
| 同 E7 Run 目錄的 `e7-quality-pilot-v1.2-results.zip` | 備份中已有的 Pilot 驗收包。本機有原件，可直接上傳至 Drive，不重推論。也可調整 Notebook 的 `evidence` 路徑 |
| `E0_rerun/splits/stage2_seed42_v1/{train_split.csv,val_split.csv,manifest.json}` | 重建四角色。Validation ID 僅驗互斥 |
| `stage_2/{stage_2_train_labels.csv,stage_2_detailed_class_info.csv}` | SHA-256、原 1024 XYWH GT、三類及候選對齊 |
| `dataset_cache/stage2_yolo512_seed42_v1.{zip,json}` | 只從驗明完整 SHA 的官方快取解出已選 Train PNG。ROI 依原候選座標重建，無 DICOM 重轉換 |
| `E6/roi-quality/e6-roi-quality-pilot-v1/` | 新私有 Run。保留 LR、索引、批次、Manifest、圖與日誌 |

使用 [Torchvision ResNet18 IMAGENET1K_V1](https://docs.pytorch.org/vision/main/models/generated/torchvision.models.resnet18.html) [官方權重](https://download.pytorch.org/models/resnet18-f37072fd.pth)，本機直接下載後 SHA-256 `f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec`。Colab 自動下載並核對完整 SHA。E5-B 的 RSNA 權重有 853 張 quality-dev 曾參與擬合、214 張曾參與選模，維持隔離禁用。候選庫若不符原始回執，程式停止，無候選補生成路徑。

## 預登記比較

- **歷史重現。** 從全量 quality-fit 重新擬合原十項 LR，核對原係數容差與全量 dev Candidate AP 絕對差 ≤0.000001。原 checkpoint 係數、來源 Manifest、框數與配標先對帳。歷史完整 fit 重現成功後，才執行公平的同樣本 ROI 比較。
- **A／B／C 對照。** A 為十項特徵，B 為十項加 512 維 ROI，C 為 ROI-only。三者均用相同的 fit/dev 框、原檢測信心一對一 IoU ≥0.50 TP 配標、相同 C=1 LR、fit-only StandardScaler。Fit 收全數正例與至多 7,000 個負例，依背景、重複、定位、其他錯誤及原信心區間決定抽樣。Dev 使用全量候選及原盛行率。
- **ROI 契約。** 1024 XYWH 映射 512 PNG，原框每側擴 25%，向外取整並限制有效區域，固定 Bilinear 保持比例，黑色置中 Padding 到 224×224。灰階複製三通道與 ImageNet normalization。ResNet18 原分類頭換成 Identity，凍結全 Backbone，取 512 維 avgpool，T4 FP32、batch 64。全程沒有 dev 對裁切或權重選擇。
- **實際偵測對照。** 三臂的候選分數使用原 Pilot 固定 blend 0.10，入場嚴格 >0.10、Linear Soft-NMS IoU >0.50，終值嚴格 >0.05。用相同候選與正式評分器重算八個 IoU AP、三尺寸 Recall、背景／重複／定位 FP，保存配對變化與實際出框身分變化的彙總。此 Test 是代理 detector 的 Train-only dev，沒有對 E1 或官方排行榜的外推效度保證。
- **分離診斷。** 主低信心群為原信心 `(0.05,0.10]`。在該群報 5%／10% 背景候選 FP 預算下的命中與 Small 命中、80%／90% 真命中保留下的背景框量。預算是未篩選同群背景候選數的比例。dev 分數切點只作描述，既不儲存為推論閾值也不替代正式 Calibration。另列容易 Normal、Not Normal、Duplicate、Localization、候選尺寸與高 IoU；小群以實際計數判讀。

## Pilot 判定

B 相較 A 是唯一主要對照。C 供獨立訊號診斷。依原三組按患者 ID 分層共用抽樣，1,000 次 bootstrap、seed 42，報百分位 95% CI。須至少 950 筆有效抽樣才使用該區間。在本篩選階段，三條進入路徑有選擇性，區間名目 95% 且未校正多重比較；正式驗證須另訂主要終點及多重比較。下列門檻已寫入 [固定配置](../../configs/E6-roi-pilot.json)，正式 Run 不更動。

| 順序 | 條件 |
|---|---|
| 0 | 來源／baseline 未通過則停止。固定偵測操作點整體 Recall 較 A 下降 ≤1 pp、Small Recall 下降 ≤2 pp 為共同風險護欄 |
| A | Candidate AP Δ ≥+0.020 且配對 95% CI 下界 >0；主要 5% 背景預算下低信心命中率同時改善。該群須至少 20 TP、20 背景候選、10 個 Small TP |
| B-救援 | 同一低信心群滿足樣本最低數，在 5% 預算下至少多 3 個真命中、命中率 +10 pp，配對 95% CI 下界 >0 |
| B-定位 | 一對一嚴格 IoU >0.65 至少 20 個正例，高 IoU 候選 AP +0.020 且配對 CI 下界 >0。整體 Candidate AP 下降至多 0.010 |
| 未達 | 只有局部正效應記 Research Value；樣本不足且其他路徑也不可用記資料不足；缺乏改善記 Pilot No-Go。沒有正式 Go、Freeze 或權重搜尋 |

原始 E1/A/B/Pilot 層級名稱與四級正式判定不變。遇到意外耗時或資源不足，保留批次與日誌，由研究者決定下一次運行。授權預算約 **60–115 分鐘**，預留最後兩小時及兩次自主提交額度。

## Colab 步驟及續跑

1. 開啟 [Notebook](../../notebooks/RSNA_E6_ROI_Pilot.ipynb)，選 T4。上傳同一次交付的工具 ZIP 及 `.zip.sha256`。Cell 1 核對版本、CRC、路徑、成員及 SHA。保留 Colab 自帶配對的 Torch/Torchvision，由 GPU Smoke 檢查並固定在 Run。
2. Cell 2 掛載 Drive、列出缺件，CPU 核對來源與歷史 baseline。原件缺失時以該格回報為準，單獨從 Drive 對應目錄找回兩份 JSONL。Cell 2 在沒有 T4 的情況下也可先執行。
3. Cell 3 下載／驗證權重、將需用的 PNG 放 SSD、先完成真實 Smoke 並驗證第二次讀取同批回執。再寫正式 ROI batches。中斷後使用同 ZIP、雜湊、T4 及 Drive Run 重跑 Cells 1–3。已寫回執的批次先驗證 SHA-256、序列錨與 dtype/shape。未有回執的暫存 batch 才能重做。Tool 不覆寫任何舊 E7 Run。
4. Cell 4 在正式結果存在後生成 SVG，下載私有結果 ZIP，含 summary、LR 回執、特徵與 Run Manifest、批次回執、日誌及結果雜湊。Embedding 與索引留 Drive，回傳 ZIP 至本機 `_inbox/E6/`。分析圖、統計及是否 Go 依回傳結果登錄，空報告不可當成結果。

```mermaid
flowchart LR
    I["既有 Train-only 候選與原 PNG"] --> V["來源、座標和 baseline 對帳"]
    V --> A["十項特徵 A"]
    V --> R["T4 Smoke → 凍結 ROI embedding"]
    R --> C["ROI-only C"]
    A --> B["十項特徵加 ROI B"]
    R --> B
    A --> D["同一 dev、固定政策、共用患者抽樣"]
    B --> D
    C --> D
    D --> G["雙軌 Pilot Gate｜後續 Transfer 另審"]
```

交付狀態分為工具／CPU synthetic 可驗、Colab GPU Smoke、正式 Train-only Pilot。正式運行前無 ROI 效益、耗時、競賽成績或新 Transfer 結論。
