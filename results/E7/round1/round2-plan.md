# Round 2 待審計畫

本頁保存執行前規劃。正式 Calibration 已完成，E4-H 原件已核對，Freeze 無可行候選。 [正式執行結果](../round2/README.md)

**本次僅規劃。** E4-H 的 Calibration 獨有命中提供融合動機。它也增加背景 FP，故應逐項隔離貢獻。 [驗收證據](external-acceptance.md)

| 順序 | 方法與候選 | 所需資料與預估 |
| --- | --- | --- |
| 1 | E4-H 抑制。固定 confidence >0.10，額外 suppression IoU 0.60／0.66／0.70，對照無額外抑制。檢查去重是否犧牲 Small Recall。 | E4-H Validation 封存，CPU 3～10 分鐘。 |
| 2 | Agreement rescoring。配對 IoU 0.50／0.65，分數加成 0／0.01／0.02、上限 1.0。評估共同框與獨有框的 FP 成本。 | E1／E4-H 同圖原候選，CPU 5～15 分鐘。 |
| 3 | WBF。IoU 0.55／0.65、E1:E4-H 權重 1:1／2:1。座標與分數加權平均，獨有框保留原分數，對照未融合並集。 | 同一份原生座標候選，CPU 5～20 分鐘。 |
| 4 | 融合後抑制。只對已通過的融合設定測無抑制／0.66／0.70。比較 E7-R1、最佳單項和組合。 | 重用相同封存，CPU 3～10 分鐘。 |
| 5 | Train-only 品質模型。先測 logistic regression C 0.1／1／10，使用信心、排名、幾何與一致性特徵。 | 可驗證的隔離 Train-only 或 OOF 候選及 GT。既有封存可用時估 CPU 20～60 分鐘，缺原件即停，額外 GPU 工作依原授權與成本判定。 |

估時未實測，另計 Drive I/O。CPU 方法沿用原封存。先核對權重、GT、切分、座標、候選下限與 NMS。Calibration 依 AP、背景 FP、Small Recall、成本與登記順序選擇。Go 條件是 AP 改善、整體 Recall 降幅 ≤1 個百分點，並改善預先指定的尺寸 Recall 或 FP 指標。另報配對 GT 增損，若無可行解保留 E7-R1。品質模型只用 Train-only 訓練及選超參數。

Holdout 前凍結唯一主要候選、對照 E7-R1、來源、參數與 20,000 次 seed 42 的分層配對 Bootstrap。只評估凍結組，禁止用 Holdout 或 Kaggle 分數回搜。若實質改善且 CSV 驗收去重通過，才建議使用剩餘四次中的一次由研究者手動提交。沿用 Plan B 最多三輪、最後至少兩小時留作結案。

## 來源就緒狀態

E1 本機以正式 loader 驗證 5,337 張、96,036 個封存候選與固定切分 2,668／2,669。E1 權重來源 SHA-256 為 `bceac1dafe1151c35173cbfdfbe5cd4220c866e304e9b6cb09ab2771508218c8`。私有本機 `_inbox/E1/` 的原 ZIP 與上層回執可放入 `MyDrive/RSNA_Project/E3/intake/E1/`，已在該處存放時可沿用。

| Drive 預期位置（相對於 MyDrive/RSNA_Project） | 預期 SHA-256／來源檢查 | 本機狀態 |
| --- | --- | --- |
| `E3/intake/E1/evaluation-20261204T181422Z-1-001.zip` | `a879eecf248a7f11532322844f2cb13956acbc728b5362b102d615beaa94fa33` | 已核 |
| `E3/intake/E1/evaluation_manifest.json` | `9ac9a827e92de7511ce99c9f76ffa58c4f72a5c392241ddf18595360cee90ac6` | 已核 |
| `E3/runs/e3_confidence_phase1_v1/private_split.json` | `7916f558016fa63f5924e596a9adb68a1088984de144166eca4531ffd513f366` | 已核 |
| `E4/training/formal-e4-v1/evaluation/protocol.json` | `1419b75dc46f7f034dc77225f592b2314933c4926f50acffebe0b55697f94479` | 本機私有研究 ZIP 已核 |
| `E4/training/formal-e4-v1/evaluation/E4-H/predictions.jsonl` | `2e900b0deaaa19f938260572483f7ea185fbec15a2f86ee3a264d2b2d1d6465f` | 有前次 Colab 回執，本機缺原件 |
| `E4/training/formal-e4-v1/evaluation/E4-H/predictions_manifest.json` | 整檔 SHA-256 無已知公開值。取原件後核對正式 protocol、arm、逐框檔 SHA-256 與大小 | 本機缺原件 |
| `E4/training/formal-e4-v1/E4-H/epoch-5.pt` | `48c00870a3f4e0b8bed80a55e5550c2d71cb67c727fd4d83c4f612605d34e4eb` | 來源回執支持，未重讀權重；封存分析不需下載 |

若在本機執行，最小補件是下載既有 E4-H 逐框檔與其 Manifest，保留原位元。若在私有 Colab 使用 Drive 原件，先讀取同一對檔案核對雜湊，無需另上傳。CPU 封存分析不需要權重或 GPU。後續若需低於原封存下限的候選，須先讀取正式設定及另行評估成本。目前只完成來源核對，未執行 Round 2。
