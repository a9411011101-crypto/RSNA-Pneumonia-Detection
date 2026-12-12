# Phase 7｜正式 Colab Intake 驗收

Run ID `formal-final-v1`。整體 **PARTIAL**，正式結果包已取得並通過完整性驗證，實際執行且保留輸出的正式 Notebook 待補。Phase 8B 的完整交付驗收門檻仍未達成。

## 來源與執行驗收

| 項目 | 判定 | 證據及限制 |
| --- | --- | --- |
| ZIP、旁檔、CRC、Manifest | PASS | ZIP SHA-256 `25a6bc0d580beada3a990dbe7559a854657cd0911c9cf9b51094b5f13c9ba425` 等於旁檔。14 個唯一成員，13 個資料成員逐檔 SHA-256 相符，CRC 通過，包含權重、訓練與評估、提交、圖表、環境身分與階段日誌。 |
| Run 身分及環境回執 | PASS | `identity.json` 指定 formal、formal-final-v1、e1-t2-d3-v1。Tesla T4、Python 3.13.18、PyTorch 2.14.1+cu130、Torchvision 0.29.1+cu130、CUDA 13.0、Ultralytics 8.3.40、NumPy 2.4.6、pandas 2.2.3、scikit-learn 1.6.1、pydicom 3.0.1、Pillow 11.3.0、Albumentations 2.0.8。 |
| 初始化及共同切分 | PARTIAL | 初始化回執 SHA `f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36` 符合 [Smoke 驗收](final-colab-smoke-acceptance.md)。Train／Validation 兩個 SHA 與定版 Notebook 常數及前處理回執一致。初始化權重原件、正式訓練切分 CSV 原件與正式 Notebook 開關未隨本次 Intake 提供。 |
| 前處理快取 | PARTIAL | 外附 `preprocessing-complete.json` 本機 SHA `5a90566f08f3b96cd97e21edfa88947885485ec24a30cce90d53dfb2326d1c5e`，Run ID 與切分 SHA 交叉吻合。Train 21,347 張／167 批，Validation 5,337 張／42 批。209 批範圍連續、名稱與雜湊格式有效。回執載明 SSD 重用 2 批、回復 207 批、重建 0 批。FAST_RESUME 以原始 DICOM 自既存來源指紋建立後未變更為前提。本次沒有重新雜湊全體 DICOM，批次快取原件亦未隨包提供。 |
| 訓練設定與 30 輪 | PASS | `args.yaml` 的 36 項 [Final Model Freeze](../results/E6/final-model-freeze.json) 訓練設定逐值吻合，包含 512×512、batch 32、seed 42、AdamW。原生 CSV 30 輪連續、各欄均有限值，完成回執為 30。 |
| Best checkpoint | PARTIAL | 依逐輪四捨五入值重算 fitness 0.1×mAP50＋0.9×mAP50–95，同分取末輪，最佳為 epoch 29，吻合訓練回執。權重位元 SHA 與訓練及提交回執相符，PyTorch 封裝 CRC 通過。原始未捨入 fitness 與最佳權重選取當下的訓練回呼證據未附。 |
| 續跑及資源 | PARTIAL | `args.yaml` 記錄以 `last.pt` 續跑，日誌有前次訓練啟動及後次完成，亦有前處理失敗後完成。缺少 resume checkpoint 與 epoch 邊界回執，無法獨立驗證 optimizer／RNG 恢復。完成的一段訓練 1,341.34 秒，Validation 雙視角 2,365.18 秒，Test 雙視角 1,333.71 秒。CSV 最末時間欄為 1,243.72 秒，與階段計時分列，含首次中斷的完整訓練工時及峰值 VRAM／RAM 未驗證。 |
| 最終 Pipeline | PARTIAL | 目標順序為 YOLOv8n → 原圖／水平翻轉 → T2 Consistency → Soft-NMS A → D3 Midpoint → CSV。Run 契約 ID、雙視角階段日誌、嚴格大於 0.05 的評估回執及輸出與定版入口相容。缺正式 Notebook 及逐視角候選，無法直接核對實際程式順序、配對及評分演算法。 |
| Test CSV | PASS | 本機 Sample Submission SHA 與 Freeze 相符，3,000 個 ID 及排序逐列相同。CSV 欄位、5 欄框組、分數範圍、整數座標、正尺寸及 1024 邊界通過。2,310 框、1,982 張空白，與回執相同。 |
| 正式執行 Notebook | PARTIAL | 收件目錄及 ZIP 缺少實際執行版。正式啟用開關、程式差異、獨立執行、Cell 錯誤及敏感輸出均待驗。 |

## 正式結果

| 指標 | 正式重訓 |
| --- | --- |
| Best epoch（捨入值重算） | 29／30 |
| YOLO 原生 mAP50／mAP50–95（epoch 29） | 0.37503／0.15517 |
| YOLO 原生 Precision／Recall（epoch 29） | 0.40152／0.41939 |
| RSNA-style AP（共同 Validation 5,337 張） | 0.1812874419208 |
| Small／Medium／Large Recall | 31.12%（633 GT）／63.13%（632 GT）／88.47%（633 GT） |
| Validation 框數／有框背景影像／計分影像 | 3,976／816／2,019 |
| Background／Duplicate／Localization／Other FP | 1,452／348／828／192 |
| Test | 3,000 張／2,310 框／1,982 張空白 |
| 正式 best.pt SHA-256 | `8c166c4555fb3ee7b3198a508b22ac8fe334d27125a0b320fec338c02a7cbad6` |
| 正式 submission.csv SHA-256 | `f55b9864c57fd6bcd9e7edbecc30a442645f1418d48650b5da27a99d1d467bce` |

| IoU | 0.40 | 0.45 | 0.50 | 0.55 | 0.60 | 0.65 | 0.70 | 0.75 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Validation RSNA-style | 0.250323 | 0.235682 | 0.218983 | 0.203938 | 0.181635 | 0.157110 | 0.120473 | 0.082155 |

八個門檻均值與回執 AP 一致。分組 Recall 與各類 FP 源自 Intake 彙總，缺逐框資料獨立重算。Official Metric Parity 維持 INCONCLUSIVE。

### 歷史比較

| 共同 Validation 原生逐輪指標 | 歷史 E1 epoch 30 | 本次 epoch 29 | 本次 − 歷史 |
| --- | ---: | ---: | ---: |
| mAP50 | 0.37697 | 0.37503 | −0.00194 |
| mAP50–95 | 0.15537 | 0.15517 | −0.00020 |
| Precision | 0.40467 | 0.40152 | −0.00315 |
| Recall | 0.42655 | 0.41939 | −0.00716 |

同切分及逐輪原生評估口徑的描述性比較，保留不同執行環境與權重的限制。歷史 E1 該輪值出自 [逐輪 CSV](../results/E1/results.csv)。歷史 D3 的 RSNA-style AP 0.175053 為 Calibration，缺同條件共同 Validation 結果，無可比較差值，也沒有獨立 Holdout。歷史 Private 0.14161 屬截止後探索性提交及歷史 E1 權重。本次新權重的 CSV 未提交。 [歷史 D3 結案](../results/E6/final-model-closure.md)

## 五項手動修正核對

| 修正 | 產物支持 | 待實際 Notebook 核對 |
| --- | --- | --- |
| 固定快照打包 | stage-log 的 Manifest 雜湊與 ZIP 位元相符 | 快照對象、建立時機與寫入順序 |
| FAST_RESUME | 209 批快取命中回執 | 快取及原始來源未變更假設的實作 |
| 新增前處理完成回執 | 外附完成回執可解析且跨來源吻合 | 產出與綁定方法。該回執不在內部 Manifest |
| 讀正式 ZIP 驗收 | 正式檔與 SHA 旁檔已收到，CPU 讀取通過 | 最終 Cell 是否使用正式路徑 |
| 移除 Smoke 下載 | 正式 ZIP 未含 smoke-pass.json | 下載 Cell 源碼和執行輸出 |

## 獨立驗收

- **Visualization Acceptance PARTIAL**。三張原始 PNG 逐檔 SHA 通過，實際開啟檢視 Loss／原生 YOLO／IoU、尺寸 Recall 與 LR 圖。軸、圖例與趨勢可讀，三條 LR 線重合。原件標籤為英文，沿用原始輸出作證據。PR 圖與資源曲線未附，正式 Notebook 內嵌和教師端版面待驗。
- **Data Discovery & I/O Acceptance PASS**。以指定收件與固定 Sample Submission 路徑驗收，未全域搜尋 Drive、未解壓資料集。僅在私有目錄另存三張供視覺檢查的圖。
- **Notebook Acceptance PARTIAL**。補交 `formal-final-v1` 的實際執行版 `.ipynb`，含全部 Cell 輸出，置於本次私有收件目錄。完成差異、來源、錯誤及隱私掃描後，才能進入 Phase 8B 的完整交付驗收。
