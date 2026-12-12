# Phase 8B｜正式產物獨立研究稽核

基準 `b9bce7bc8104ccf6ad55ebad45e22609c2d951ec`，Run `formal-final-v1`。**具備進入 Phase 9 的條件。** 本輪未發現阻擋最終交付的重大研究矛盾。沿用 [Phase 7](final-colab-formal-intake.md) 的收件完整性與公開界線。本輪直接檢視私有正式 Notebook 及已驗收的訓練、評估與前處理回執。

## 關鍵風險與證據

| 項目 | 判定 | 證據與剩餘限制 |
| --- | --- | --- |
| 固定切分與角色 | PASS | 正式 Notebook 的共同切分 Cell驗證兩份標註來源和兩份切分 SHA，並驗證 Train／Validation ID 唯一、互斥及全集覆蓋。21,347 張 Train、5,337 張 Validation。前處理按角色建圖與標籤，YAML 指向各自目錄。訓練更新只讀 Train，Validation 用於 checkpoint 選擇及最終評估，屬重用的共同 Validation。 |
| Test 資料流 | PASS | 3,000 個 Test ID 由固定 SHA 的 Sample Submission 取得，依其順序讀 Test DICOM。GT 查詢與範例產生只在 Validation 迴圈，Test 分支使用無標籤候選並輸出 CSV。程式未讀取 Test 成績或回饋到模型選擇。 |
| 獨立跨集合身分檢查 | PARTIAL | 原件未附三份完整 ID 名單供獨立交集重查，Notebook 未設 Test 對 Train／Validation 的交集斷言。共同 Train／Validation 的 ID 級斷言已核對，自然人層級或不同 ID 下的相同影像仍未獨立查證。 |
| 最終方法 | PASS | 核對實際雙視角與評分 Cell，並用同源 Cell 的 CPU fixture 對照歷史權威匯出程式。見下節。 |
| 評分器與彙總 | PASS | 評分規則與專案參考程式吻合，八個門檻平均與樣本分母、尺寸命中及 FP 加總一致。 |
| 逐影像獨立評分 | PARTIAL | 本機 Intake 有正式彙總與 Test CSV，缺完整 Validation 逐影像 GT／預測輸入及兩視角候選快取。無法獨立重算該 Run 的逐影像評分或全量重播後處理。 |
| 30 epochs 與 checkpoint | PASS | 獨立讀取逐輪 CSV，epoch 1–30 無缺漏。以 0.1×mAP50＋0.9×mAP50–95 重算，捨入值採同分末輪，最佳 epoch 29，對應正式回執與已驗收權重。實際訓練用 Ultralytics 的 best.pt，未隨包提供完整未捨入 fitness 或逐輪權重。 |
| 恢復與 bitwise reproducibility | PARTIAL | 保留 log 明示從 epoch 28 接續到 30，且顯示三輪已保存。FAST_RESUME 209/209 批命中，原始 DICOM 指紋來自既存回執。未獨立核對 optimizer／RNG 或完整重跑乾淨 Runtime，亦未重新驗證每份原始 DICOM。 |
| Official Metric Parity | INCONCLUSIVE | 專案評分器與本地參考規則通過 CPU 比對，無新增 Kaggle 官方評分器等價證據。 |

## 最終方法與評分

- 訓練依 Freeze 採 YOLOv8n、512×512、batch 32、seed 42、30 epochs。推論用同一 best.pt，按批 16 處理原圖及水平翻轉視角，固定 conf 0.001、NMS IoU 0.70、max_det 300。
- 512 XYXY 轉為 1024 XYWH。翻轉逆映射為 x′ = 1024 − x − w。同類候選在 IoU ≥ 0.50 依 IoU 由高到低及原始索引穩定排序，Greedy 一對一配對。T2 使用 0.95s + 0.05r，配對時 r = IoU × √(min(s,q)/max(s,q))，未配對 r = 0。只使用原圖候選。
- Soft-NMS A 嚴格分數 > 0.10 入場，每輪按目前分數降冪、原始索引升冪取首框。IoU > 0.50 才乘以 1 − IoU，剩餘分數 ≤ 0.05 移除。D3 只移動已保留且已配對的框，兩來源中心取中點，原框寬高維持不變。越界沿用原框。D3 保留分數、框數與順序，無二次 suppression。最後投影原生尺寸後裁切，左上 floor、右下 ceil，以分數 repr、UTF-8 CSV 及 Sample Submission 次序輸出。
- RSNA-style AP 使用 IoU 0.40 至 0.75、步長 0.05。只接受 confidence > 0.05，依 confidence 由高到低，對未分配 GT 選最大 IoU。評分要求 IoU 嚴格大於各門檻。每圖 TP／(預測數＋GT 數−TP)，雙空排除，單端有框計零，每門檻先取逐圖平均，再平均八個門檻。正式 1,203 個陽性影像加 816 個有框背景影像共 2,019 個計分影像，另 3,318 張雙空。
- 診斷用 IoU ≥ 0.50，一對一配對。GT 面積切點為 ≤ 46,255.333333333336 與 ≤ 88,339，三組命中分別 197/633、399/632、560/633。無 GT 的未匹配框列 Background；與已命中 GT IoU ≥ 0.50 列 Duplicate；最大 IoU 介於 0 與 0.50 列 Localization；其餘列 Other。1,156 個命中＋1,452 Background＋348 Duplicate＋828 Localization＋192 Other ＝ 3,976 框。這些診斷命中與八門檻評分的 TP 定義不同。

權威參照：[Final Model Freeze](../results/E6/final-model-freeze.json)、[歷史匯出](../results/E6/export_final_pair.py)、[評分器](../src/rsna_ap.py)、[共同配對器](../src/run.py)。

## CPU 檢查

| 檢查 | 結果 |
| --- | --- |
| 既有 [Notebook 合約測試](../tests/test_final_colab_contract.py) | 5/5。使用與既有 NumPy 套件相容的 Python 3.11。初次 Python 3.12 嘗試因套件與 ABI 不符未進入測試。 |
| 既有 [RSNA 分數測試](../tests/test_rsna_ap.py)與[獨立參考邊界](../tests/test_rsna_reference.py) | 9/9。包含分數排序、門檻等值、匹配衝突、分母及雙空等案例。 |
| 正式 Notebook 診斷 Cell 的小型合成 fixture | PASS。以五張合成影像單獨餵入框與 GT，涵蓋三尺寸 Recall、四種 FP、空影像分母及 AP 0.3125，無模型推論。 |
| 正式彙總與 epoch 檢查 | PASS。獨立重算八門檻平均 0.1812874419208、計分影像、框數對帳及捨入 fitness 最佳輪。 |

## 結論與交付界線

- 可支持的方法結論是正式重訓實作沿用定版 E1＋T2＋D3；共同 Validation 的逐輪原生 mAP50–95 為 0.15517，歷史 E1 為 0.15537，差 −0.00020。同口徑描述性比較維持各 Run／環境差異。正式 RSNA-style AP 為 0.18128744，限共同 Validation。
- 歷史 D3 Calibration AP 0.175053 與上述共同 Validation AP 缺可比切分，無獨立 Holdout。Kaggle Private 0.14161 屬歷史權重及截止後探索性提交。新權重的 Test CSV 未提交。現有證據不足以宣稱外部泛化、官方評分等價、完整患者層級隔離或位元級重現。
- Phase 9 可接續核對紙本、GitHub 彙總及教師端私有 Notebook 的分數歸屬與呈現。若需要逐影像重算，候選補件為本次 Run 的 Validation 逐影像 GT 與正式輸出，或有來源回執的雙視角快取；這些缺件已揭露，並不阻擋以受限結論交付。私有原件不納入公開提交。

**Data Discovery & I/O Acceptance PASS**。使用固定 Inbox 與已知證據路徑，僅讀取必要彙總及程式，未執行全域搜尋或模型運算。**Visualization Acceptance N/A（本輪未新增或修改圖表）**。正式圖表沿用 [Phase 7](final-colab-formal-intake.md#獨立驗收) 的實際檢視與教師端限制。
