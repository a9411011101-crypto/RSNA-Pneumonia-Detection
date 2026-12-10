# E6｜ROI Quality Pilot v1 執行與預登記

本頁保留已核准的單次 T4 Train-only Pilot 預登記與工具操作。原 v1 已於 Colab 執行，實際數據、視覺化與限制見 [正式結果](roi-pilot-results.md)。v1.1 為後續工具版本。

## 資料入口

| 位置（相對於 Drive 的 `MyDrive/RSNA_Project`） | 用途 |
|---|---|
| `E7/learned-quality/e7-quality-pilot-v1.2/quality_{fit,dev}/{predictions.jsonl,predictions_manifest.json}` | 兩份真實候選與來源回執。JSONL 合計 9,775,415 bytes，來源封存不可替換 |
| 同 E7 Run 目錄的 `e7-quality-pilot-v1.2-results.zip` | 備份中已有的 Pilot 驗收包。本機有原件，可直接上傳至 Drive，不重推論。也可調整 Notebook 的 `evidence` 路徑 |
| `E0_rerun/splits/stage2_seed42_v1/{train_split.csv,val_split.csv,manifest.json}` | 重建四角色。Validation ID 僅驗互斥 |
| `stage_2/{stage_2_train_labels.csv,stage_2_detailed_class_info.csv}` | SHA-256、原 1024 XYWH GT、三類及候選對齊 |
| `dataset_cache/stage2_yolo512_seed42_v1.{zip,json}` | 只從驗明完整 SHA 的官方快取解出已選 Train PNG。ROI 依原候選座標重建，無 DICOM 重轉換 |
| `E6/roi-quality/v1.1/e6-roi-quality-pilot-v1/` | v1.1 的獨立私有輸出。研究 Run ID 不變，保留 LR、索引、批次、Manifest、圖與日誌 |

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

1. 開啟 [Notebook](../../notebooks/RSNA_E6_ROI_Pilot.ipynb)，選 T4。上傳 `rsna-e6-roi-quality-pilot-v1.1.zip` 與同名 `.zip.sha256`。Cell 1 核對版本、CRC、路徑、成員及 SHA。保留 Colab 自帶配對的 Torch/Torchvision，由 GPU Smoke 檢查並固定在 Run。已用 v1 啟動的 Run 應續用 v1 Notebook、ZIP 和原資料夾。
2. Cell 2 掛載 Drive、列出缺件，CPU 核對來源與歷史 baseline。原件缺失時以該格回報為準，單獨從 Drive 對應目錄找回兩份 JSONL。Cell 2 在沒有 T4 的情況下也可先執行。
3. Cell 3 下載／驗證權重、將需用的 PNG 放 SSD、先完成真實 Smoke 並驗證第二次讀取同批回執。再寫 ROI batches。中斷後使用同 ZIP、雜湊、T4 及 Drive Run 重跑 Cells 1–3。帶回執的批次驗證 SHA-256、序列錨與 dtype/shape 後顯示已驗證量、最近保存時間及續跑位置。20 秒 heartbeat 回報 GPU、CPU、RAM、SSD 與 Drive，真實進度由批次計數顯示。未有回執的暫存 batch 才能重做。
4. Cell 4 驗證已完成的結果回執，再生成、顯示並封裝 SVG。下載的私有 ZIP 包含 summary、LR 回執、特徵與 Run Manifest、批次回執、執行日誌及結果雜湊。Embedding 與索引留 Drive，匯出日誌另存 `export-logs/`。回傳 ZIP 至本機 `_inbox/E6/`。可用 `python -m results.E6.plot_roi_pilot <summary.json> <圖表目錄>` 從同一摘要重繪。

## Pilot 流程與 ROI 示意

```mermaid
flowchart TD
    I["既有 Train-only 候選與原 PNG"] --> V["來源、座標和 baseline 對帳"]
    V --> A["十項特徵 A"]
    V --> R["T4 Smoke → 凍結 ROI embedding"]
    R --> C["ROI-only C"]
    A --> B["十項特徵加 ROI B"]
    R --> B
    A --> D["同一 dev、固定政策、共用患者抽樣"]
    B --> D
    C --> D
    D --> G["共同風險護欄｜Overall／Small Recall"]
    G --> Q["研究軌｜低信心救援與固定背景 FP 預算"]
    G --> P["競賽研究軌｜高 IoU 品質與固定操作點 AP"]
    Q --> X["依預登記 Pilot Gate 判定"]
    P --> X
    X --> Y["通過｜提出 E1 Transfer 申請"]
    X --> Z["未達｜保留局部證據或停止"]
    classDef base fill:#e2e7ec,stroke:#70859a,color:#283741;
    classDef roi fill:#dee8df,stroke:#5f8271,color:#283741;
    classDef third fill:#eae1d9,stroke:#a88873,color:#283741;
    classDef decision fill:#ebe6ed,stroke:#96869f,color:#283741;
    class I,V,A,D base;
    class R,B,Q roi;
    class C third;
    class G,P,X,Y,Z decision;
```

![ROI 裁切、上下文與 Padding 示意](roi-pilot-crop.svg)

## Visualization Acceptance

| 圖表／功能 | 狀態與驗證範圍 |
| --- | --- |
| 架構、A／B／C、雙軌與決策 | 上方沿用的 Mermaid 已補全決策節點。門檻以本頁預登記表為準 |
| ROI 原座標、上下文與輸入 | 上方 SVG 為幾何示意，對照固定 crop 設定，不含影像或研究結果 |
| `roi-pilot-diagnostics.svg` | [原 v1 正式圖](roi-pilot-diagnostics.svg)。PR、Candidate AP／ROC-AUC、固定背景 FP 預算。v1 ROC 曲線待逐框分數 |
| `roi-pilot-detection.svg` | [原 v1 正式圖](roi-pilot-detection.svg)。固定操作點四指標、三尺寸 Recall、FP 類型與八個 IoU |
| `roi-pilot-intervals.svg` | [原 v1 正式圖](roi-pilot-intervals.svg)。B 對 A 的配對區間、各尺寸命中新增／失去 |
| 監控與匯出 | 批次進度與 Resume 核對、20 秒 Heartbeat、CPU／GPU／RAM／SSD／Drive、即時日誌與結果封裝。真實 Colab／T4 待驗 |

正式公開圖由原 v1 已提交的摘要重繪並嵌入 [正式結果頁](roi-pilot-results.md)。v1.1 工具的完整 ROC／匯出功能仍按該版本回執驗收。

本機以 Edge 渲染 840／420 px 的原設計 SVG 排版，並以 Mermaid 渲染設計流程及研究里程碑。正式圖及 Colab v1 的執行範圍請見結果頁。
