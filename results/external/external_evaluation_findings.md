# External Evaluation 驗收與研究發現

正式 Run `external-stage2-v1` 涵蓋 3,000 張 Stage 2 Test 影像、六份模型封存、八份 CSV 與七筆新 late submissions。官方分數是 Kaggle 截圖顯示的 after-deadline 結果。Cell 6 的 14.73 秒 CPU 耗時由研究者回報。完整資料與逐檔指紋見 [正式比較表](external_evaluation_summary.csv) · [來源雜湊](external_evaluation_manifest.json)。

| 驗收項目 | 判定 | 證據層級 |
| --- | --- | --- |
| 私有 ZIP 完整性、必要檔案及 SHA-256 | PASS | 本機核對 27 個唯一成員、ZIP CRC、原版與成功補丁兩份程式雜湊。 |
| Test 人數、集合、順序、座標、信心、排序與空列 | PASS | 八份各 3,000 個唯一 ID，依正式 Sample 順序。Test ZIP 雜湊與每張 DICOM 原始尺寸直接核對。八份 CSV 皆通過既有 validator。 |
| CSV 與來源回執 | PASS | CSV 內容、大小、雜湊跨 index、提交 Manifest 與追蹤表一致。六個模型回執與批次清單齊全。 |
| E5 凍結及共用候選 | PASS | 正式 Freeze 雜湊、方法與參數一致。三個融合引用相同的 E1 候選及 E5-B 分數回執。 |
| E1 歷史 CSV 與四個 alias | PASS | 歷史本機 CSV 和重建 CSV 同 SHA-256。E3 Selected、S2 Selected、E5-D0、E5-D1 的 index 指向同一檔案、權重、設定與雜湊。 |
| 七筆官方分數 | PASS | 逐張比對官方 Submission Details 顯示的檔名與兩個分數。E1／E0 Historical 另以研究者回報標示。 |
| 官方上傳位元、Submission ID、絕對時間 | INCONCLUSIVE | 截圖可連結檔名與分數。尚缺官方保存的 CSV 位元或官方回執，公開欄位留空。 |
| 模型與逐批封存直接重現 | INCONCLUSIVE | Test、Sample 和現有權重／來源證據可核對。原始逐批內容及部分權重未包含在驗收 ZIP。六個 GPU 通道有來源回執，未重新推論。 |
| E4 共同 Holdout | PASS（Colab 彙總與切分） | E4-R／H 均為 2,669 張、602 張陽性影像。兩組切分雜湊與本機 E3 原件一致。私有逐框資料未在本機重算。 |

### 已確認的表現差異

- **E4-H** 共同 Holdout AP 為 0.182594，低於 E1 的 0.191981，高於 E4-R 的 0.162517。Full Validation 與 Public／Private 上 H 也高於 R。E4-H Private 0.12882，較 E1 歷史回報 +0.00585（+4.76%），Public 則 −0.01671。HNM 的內部錯誤取捨已記錄在 E4，外部排序支持保留 H 為第二偵測器候選。其泛化優勢與互補性仍待驗證。 [E4 正式對照與 Bootstrap](../E4/README.md)
- **E5-F2** Public 0.09126，較 E1 +0.01190（+14.99%），Private 0.12293，差 −0.00004。共同 Holdout AP 由 0.191981 降為 0.184177。Recall 從 53.88% 至 56.32%，Small Recall 24.66% 至 27.36%，Precision 32.35% 降至 29.99%。原有 GT 命中損失 5 個、新命中 28 個，FP 淨增 177。候選級選擇比再次放寬全域門檻更值得驗證。
- **E5-F3** Private +0.00023（+0.19%），Public 等於 E1。Holdout AP 差 −0.000108，配對 CI 跨零。少 9 個背景 FP、少 2 個 TP。在沒有更穩定證據前，額外 ResNet18 成本不足以支持把 F3 列為預設。 [E5-D 正式證據](../E5/README.md)
- **E2** 原生 YOLO mAP 略高，內部 RSNA-style Full AP 0.183365、共同 Holdout AP 0.186114、Private 0.11872 均低於 E1。Public 0.08293 高於 E1。模型容量、內部評分和外部表現應分別解讀。 [E2 正式報告](../E2/E2_analysis_summary.md)
- **E0 Historical／Rerun** Public 0.05952／0.03645，Private 0.11762／0.10323。歷史切分、環境及提交身份證據有限，兩者保有各自來源與證據等級。 [E0 來源](../E0/README.md)

### 預測分布

以整數原生像素 XYWH 統計。Validation 5,337 張，Test 3,000 張。E1 有框比例 25.78%／25.83%，空列 74.22%／74.17%，框數 3,121／1,835，每圖 0.585／0.612。Test 上 E4-R→H 有框比例 40.67%→36.50%，框數 3,259→2,469，每圖 1.086→0.823。中位信心 0.17023→0.15214，面積占影像比例 6.87%→6.98%。同方向的 Validation 框數下降可作為取樣策略改變預測行為的線索。F1／F2／F3 在 Test 相對 E1 分別為 −17／+203／−5 框，F2 的信心分位數是融合 q。面積占比、長寬比、中心位置、信心分位數、空列、極小框（面積比例 <0.0001）與接觸邊界框均在 [分布彙總](prediction_distributions.json)。

純 E5-B sigmoid 分布未包含在 Cell 6 輸出。若需要，只從既有私有 E5-B `classification_scores.csv` 及 Test `archives/E5-B/batch-*.json` 驗證回執後彙總，預估 CPU 1～3 分鐘，視 Drive I/O。Test 沒有 GT，預測分布無法量化真實盛行率、Recall 或 FP／FN，也無法單獨辨認域偏移或標註差異。

### 結案界線

目前 **Research Best 候選 E1**（共同 Holdout AP 0.191981），**Leaderboard Best 候選 E4-H**（Private 0.12882），Public 最高為 **E5-F2**（0.09126）。Hidden Test 結果已用於研究方向選擇。Official Metric Parity 維持 INCONCLUSIVE。本表分開保存原生 mAP 的正式來源、內部 RSNA-style AP 和 Kaggle 外部分數。Kaggle 截圖與私有結果 ZIP 維持原件。

已可依現有證據使用公開報告。若要把官方分數與本機位元獨立綁定，請在原 Kaggle Submission Details 下載原上傳檔，再核對 SHA-256，另保存 Submission ID 及可見的絕對時間。若要補驗逐批 GPU 資料與 E4 共同 Holdout，直接在原私有 Drive 核對 `archives/<model>/batch-*.json` 與 E4 兩臂 `predictions.jsonl`、`predictions_manifest.json`，可沿用 CPU Cell 6。缺少這些證據不妨礙本次已核對的分數與比較摘要。
