# E6 #5 P1｜固定 Holdout 與私有來源驗收

E2 的 Colab 回執與本機正式 Manifest SHA 完全一致，188 批及 3,000 張由 Colab 支持。E2 checkpoint、0.001 floor、0.70 NMS、batch 16、max_det 300、512 XYXY 及 Test/Sample 身分已核對。P1 的 GPU 推論不需重做。E1 正式翻轉三個 split 均未驗收。

P1 凍結後一次 Holdout 使用 2,669 張。B AP 0.225822，P1 與信心對照 AP 0.223488，差 -0.002334，95% CI [−0.006851, +0.002628]。70 張介入，P1 對 B 新增 10 個 GT、失去 0，Small／Medium／Large 為 2／6／2。背景 FP 375→418。P1 與信心對照的 AP 差為 0，CI [0,0]，沒有新增或失去的 GT。維持 Research Value。核心 CPU 3.72 秒，監控總時間 6.6 秒。P1 Calibration 沿用既有產物。 [Freeze](p1-external-freeze.json) · [Holdout 完整數據](p1-external-holdout.json)

Hidden Test 原始批次留在私有 Drive。CPU 匯出入口驗證 E1 與 B CSV 位元等價、完整 ID 順序、格式及兩次序列化一致，拒絕與 B 完全相同的候選。此入口尚待私有 Colab 實際執行。兩案 CSV 待完成共同驗收，方能送件。

## Visualization Acceptance

| 項目 | 判定 | 證據 |
| --- | --- | --- |
| 真實進度 | PASS | 2,669 張、三組評分、20,000 次 Bootstrap，私有監控日誌 |
| 圖表數值及重現 | PASS | 由正式 Holdout JSON 直接讀取 |
| 版面與 GitHub | PARTIAL | SVG 結構有檢查，尚無瀏覽器渲染 |
| TTA 正式結果視覺化 | N/A | 正式翻轉批次待產出 |

![P1 固定 Holdout 配對 AP 差](p1-external-holdout.svg)

## Colab ZIP 初始化修復

Colab 的 Git 遠端讀取在認證階段返回 status 128。初始化改為驗證與安全解開本機私有收件工具包，不調整 URL、實驗參數或既有 Freeze。來源工具 commit `d682b5710de3ca6ce491c53c5fb5d0d15fe3cc1b`。工具包 `rsna-e6-external-execution-v1.2.zip` 的 SHA-256 為 `df7674e866231a18ce1f1db6b09a396c65fb4431c016e645af4fde3ae51dcd55`，含 178 個成員。封裝保留 P1 Freeze 綁定的 CRLF 源碼位元。Drive、P1 匯出和 TTA 推論 Cells 沿用原流程。實際 Colab 私有資料與 GPU 執行仍待實測。

重建工具包使用 `python -m results.E6.package_external <新 ZIP 路徑>`。在安裝 Pillow 的本機執行 `python -m results.E6.smoke_external_zip <ZIP 路徑>` 以檢查隔離啟動與封裝契約。

## v1.3｜正式 Validation 暫存修復

研究者回報 P1 CPU 匯出 Exit 0、124.7 秒，已完成。續跑跳過 P1 匯出。v1.2 的 TTA Calibration 在 GPU 推論前以 Exit 1 停止，13.4 秒，ROI Train-only 暫存器錯用 images/train。正式 E1 資料契約是 images/val；E3 Calibration 與 Holdout 的聯集須等於正式 Validation。預設切分路徑修正為 E3/runs/e3_confidence_phase1_v1/private_split.json，正式 SHA-256 為 `7916f558016fa63f5924e596a9adb68a1088984de144166eca4531ffd513f366`。

CPU 前置 Cell 在 GPU 前檢查正式快取 ZIP 成員、Validation 角色、Test DICOM 與 Sample 及兩個原始 ZIP SHA。新工具只抽取正式 Validation PNG 原位元，保留影像順序與既有翻轉設定。批次與日誌寫入新 flip-v1.3 目錄。實際 Drive 與 GPU 待研究者續跑。

v1.3 ZIP SHA-256 為 `388bfbac038ea306d5ad75305c704436341a25b516e8b9d311067983e6128f45`，來源 commit `6fe3b47aff0cefe0ae2c617ee96033871e852ba7`。隔離啟動、來源 Freeze、三個 CLI 載入及 10 項增量測試通過。 [Colab Notebook](../../notebooks/RSNA_E6_External_Execution.ipynb)

## v1.4｜翻轉批次契約與 GPU Smoke

v1.3 在第一個批次寫入後交由通用 Stage 2 reader 讀回，缺少 native size，引發 KeyError。Validation PNG 的真實解碼尺寸以 source_png_size 記錄，Test size 為 DICOM native W/H。兩者 frame_size 均為候選的 512×512 flipped XYXY 窗格。專用 validator 在寫入前及讀回時核對欄位、型別、候選範圍與 ID 順序，通用批次仍驗 provenance、內容與 Manifest SHA。匹配轉接先換算至 1024 XYWH，再由既有 TTA matcher 反轉一次。

v1.4 另用 flip-v1.4 私有目錄。v1.3 失敗批次不沿用、不清除。三組各首 16 張正式 E1 GPU Smoke 須通過實際推論、批次與 Manifest 回讀，續跑會重新驗既有回執。GPU Smoke 實際 Colab 尚待驗。CPU 已驗合成批次寫入、模擬中斷、續跑、讀回、格式拒絕、Manifest 竄改拒絕及座標映射。P1 已由研究者回報手動提交，Private 0.13961、Public 0.05555，本項工具修復未獨立核對分數截圖或伺服器端位元。

工具 ZIP SHA-256 `7602a304bf6981f555ca8cb26308b8bc90ffb1f1db82605dad9a9e7b76bc2c57`，來源 commit `a909375c31b52e49bcda99e38ae53c80d222825e`。
