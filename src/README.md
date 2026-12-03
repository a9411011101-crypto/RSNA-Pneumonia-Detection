# 共用程式

- `dataset.py` 讀取固定切分、核對 SHA-256、檢查 ID 洩漏、轉換 DICOM／YOLO 標註，以及在 SSD 暫存已驗證的 Drive ZIP。
- `run.py` 執行 SSD 訓練、保存與驗證 Drive checkpoint、核對完成狀態、執行 YOLO Validation 和分組錯誤分析。

[Colab 呼叫範例](../docs/reproducibility.md)可供 E0～E6 共用。
