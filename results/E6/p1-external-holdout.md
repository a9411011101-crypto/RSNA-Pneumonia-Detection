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
