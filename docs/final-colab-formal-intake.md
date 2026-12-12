# Phase 7｜正式 Colab Intake 驗收

Run ID `formal-final-v1`。正式結果包與實際執行 Notebook 已對帳，**具備進入 Phase 8B 的條件**。正式執行原件限私有交付。原始 DICOM、optimizer／RNG、官方評分一致性及教師端驗收界線如下。

## 來源與執行驗收

| 項目 | 判定 | 證據及限制 |
| --- | --- | --- |
| ZIP、旁檔、CRC、Manifest | PASS | ZIP SHA-256 `25a6bc0d580beada3a990dbe7559a854657cd0911c9cf9b51094b5f13c9ba425` 等於旁檔。14 個唯一成員，13 個資料成員逐檔 SHA-256 相符，CRC 通過，包含權重、訓練與評估、提交、圖表、環境身分與階段日誌。 |
| Run 身分及環境回執 | PASS | `identity.json` 指定 formal、formal-final-v1、e1-t2-d3-v1。Tesla T4、Python 3.13.18、PyTorch 2.14.1+cu130、Torchvision 0.29.1+cu130、CUDA 13.0、Ultralytics 8.3.40、NumPy 2.4.6、pandas 2.2.3、scikit-learn 1.6.1、pydicom 3.0.1、Pillow 11.3.0、Albumentations 2.0.8。 |
| 初始化及共同切分 | PARTIAL | 初始化回執 SHA `f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36` 符合 [Smoke 驗收](final-colab-smoke-acceptance.md)。Train／Validation 兩個 SHA 與定版 Notebook 常數及前處理回執一致。實際 Notebook 已核對初始化 SHA、正式開關及共同切分 Cell；初始化權重與切分 CSV 原件未隨本次 Intake 提供。 |
| 前處理快取 | PARTIAL | 外附 `preprocessing-complete.json` 本機 SHA `5a90566f08f3b96cd97e21edfa88947885485ec24a30cce90d53dfb2326d1c5e`，Run ID 與切分 SHA 交叉吻合。Train 21,347 張／167 批，Validation 5,337 張／42 批。209 批範圍連續、名稱與雜湊格式有效。回執載明 SSD 重用 2 批、回復 207 批、重建 0 批。FAST_RESUME 以原始 DICOM 自既存來源指紋建立後未變更為前提。本次沒有重新雜湊全體 DICOM，批次快取原件亦未隨包提供。 |
| 訓練設定與 30 輪 | PASS | `args.yaml` 的 36 項 [Final Model Freeze](../results/E6/final-model-freeze.json) 訓練設定逐值吻合，包含 512×512、batch 32、seed 42、AdamW。原生 CSV 30 輪連續、各欄均有限值，完成回執為 30。 |
| Best checkpoint | PARTIAL | 依逐輪四捨五入值重算 fitness 0.1×mAP50＋0.9×mAP50–95，同分取末輪，最佳為 epoch 29，吻合訓練回執。權重位元 SHA 與訓練及提交回執相符，PyTorch 封裝 CRC 通過。原始未捨入 fitness 與最佳權重選取當下的訓練回呼證據未附。 |
| 續跑及資源 | PARTIAL | `args.yaml` 記錄以 `last.pt` 續跑，日誌有前次訓練啟動及後次完成，亦有前處理失敗後完成。Notebook 保留輸出確認從第 28 輪接續並保存第 28–30 輪。缺少 resume checkpoint，無法獨立驗證 optimizer／RNG 恢復。完成的一段訓練 1,341.34 秒，Validation 雙視角 2,365.18 秒，Test 雙視角 1,333.71 秒。CSV 最末時間欄為 1,243.72 秒，與階段計時分列，含首次中斷的完整訓練工時及峰值 VRAM／RAM 未驗證。 |
| 最終 Pipeline | PASS | 目標順序為 YOLOv8n → 原圖／水平翻轉 → T2 Consistency → Soft-NMS A → D3 Midpoint → CSV。Run 契約 ID、雙視角階段日誌、嚴格大於 0.05 的評估回執及輸出與定版入口相容。實際 Notebook 的演算法及推論評估 Cell 與定版版本逐字一致。逐視角候選未附，未獨立重播。 |
| Test CSV | PASS | 本機 Sample Submission SHA 與 Freeze 相符，3,000 個 ID 及排序逐列相同。CSV 欄位、5 欄框組、分數範圍、整數座標、正尺寸及 1024 邊界通過。2,310 框、1,982 張空白，與回執相同。 |
| 正式執行 Notebook | PASS | 已補交含輸出的正式 Notebook，核對開關、核心 Cell、執行順序與同 Run 產物。乾淨 Runtime 重跑及教師端呈現另列限制。 |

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

## 正式 Notebook 補件

來源為私有收件的 `RSNA_Final_YOLOv8n_TTA_D3_Formal.ipynb`，SHA-256 `a2747de95fb7dcc99f30b3a613df1081c8783eb8cfd78ef0ee9eda9948a7df42`。

- 共 20 個 Cell，其中 12 個程式 Cell 均可解析。檔內順序涵蓋 Drive／環境、共同切分、批次檢查、前處理、訓練、雙視角演算法、Validation／Test、圖表與封裝、正式驗證及下載。保存的執行序號單調遞增，有跳號，表示保留的是各 Cell 的末次輸出。
- `MODE=formal`、`RUN_ID=formal-final-v1`、`ENABLE_FORMAL=True`。環境與初始化、共同切分、訓練、雙視角演算法、推論評估五個核心 Cell 與 GitHub 定版逐字一致。實際程式內嵌核心邏輯，使用 Google Colab、既定套件、官方初始化權重、私有 Drive 資料與同 Run 持久化產物。未發現 Git clone 或歷史 Notebook import 依賴。乾淨 Runtime 未重跑。
- 訓練輸出記錄 `last.pt` 從 epoch 28 續跑至 30。完整 1–30 輪由同包 `results.csv` 支持。Notebook 輸出的 Validation AP、Test 影像與框數、空白數、CSV SHA、權重 SHA、封裝 SHA 均與先前驗收回執一致。
- 已保存的輸出沒有 Jupyter error 物件或 traceback。仍有套件警告與先前前處理失敗的階段日誌。不能由末次 Cell 輸出推論整次 Run 曾無失敗。
- Notebook 包含醫學影像示例、私有 Drive 路徑與 Colab widget／下載 JavaScript。常見憑證和電子郵件格式掃描未命中，需按私有原件交付。下載 Cell 將 Colab 模組命名為 `files`，偏離協作規範的 `colab_files` 命名。當次輸出有三份檔案的下載觸發紀錄，本輪保留原件。

### 五項手動修正

| 修正 | 判定 | 實際 Cell 證據 |
| --- | --- | --- |
| 固定快照打包 | PASS | 先複製成員，再對同一份快照計算 SHA 及封裝，逐成員驗證通過後才發布。 |
| FAST_RESUME | PASS（有來源假設） | 核對 ID 順序、切分、配方、既有指紋格式、ZIP SHA、精確成員集合與 CRC。SSD 已有檔案逐位元核對，最後核對資料集 ID。DICOM 解碼、512 雙線性轉換與 YOLO 標籤公式維持既定契約。 |
| 前處理完成回執 | PASS | 核對資料集成員後寫出本 Run、切分、快取、配方及 YAML 雜湊。保留外附回執身分。 |
| 改讀正式 ZIP | PASS | 最後驗證讀取已發布 ZIP 與 SHA 旁檔，再核對 30 輪及最佳權重 SHA。 |
| 正式下載移除 Smoke 回執 | PASS | 正式下載只觸發 ZIP、SHA 旁檔及前處理完成回執。 |

## 獨立驗收

- **Visualization Acceptance PARTIAL**。本機實際檢視 Notebook 內嵌的 Loss／YOLO／IoU、LR 和尺寸 Recall，版面可讀，內容與正式 PNG 一致。Notebook 另含一張 GT 與兩張雙視角定位示例，保留於私有原件。PR 圖、完整資源曲線與教師端實際呈現尚未驗收。
- **Data Discovery & I/O Acceptance PASS**。以指定私有目錄、定版入口與先前已驗收小型回執作增量對帳。
- **Notebook Acceptance PARTIAL**。正式執行文件、方法一致性及產物綁定已核對。未在乾淨 Runtime 重跑，未獨立核對 optimizer／RNG，未驗證教師端權限與顯示。
- **Phase 8B 就緒**。正式 Notebook 原件與結果包已齊，後續可核對紙本、GitHub 與教師端私有交付的同源性。本階段保留 Official Metric Parity 為 INCONCLUSIVE，以及歷史 Kaggle 成績與本次權重的區別。
