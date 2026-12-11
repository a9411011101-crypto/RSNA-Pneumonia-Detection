# 最終獨立 Colab｜Smoke 收件驗收

Run `smoke-final-v1`。本機驗收私有 `_inbox/final-colab/smoke-final-v1/` 的 Intake。研究者在原 Runtime 完成固定快照重封裝，沿用既有訓練與推論。

| 項目 | 判定 | 證據與限制 |
| --- | --- | --- |
| Intake ZIP | PASS | SHA-256 `1de98ea66d32017862c91584b0d52eec67e1a90d1953ce8c83bad17a46abf140` 與 sidecar 相同；14 個成員、CRC 通過，manifest 所列 13 個成員 SHA 全部相符。 |
| Smoke 回執與相容性 | PASS | 外部 `smoke-pass.json` 的 split、env、contract 與 ZIP 內回執一致。固定快照及候選診斷未更改 `e1-t2-d3-v1`；正式開關比較的三個欄位仍相同。 |
| 原始來源與固定切分 | PASS（執行證據） | Colab 共同切分與 SHA 階段 Completed。輸出兩個 SHA 都與 E1 Manifest 一致。原始 CSV 的雜湊在該 Cell 是強制驗收；Intake 未附原始 CSV 或 DICOM，本次未在本機直接重算。 |
| 套件與初始化 | PASS | Tesla T4、Python 3.13.18、Torch 2.14.1+cu130、Torchvision 0.29.1+cu130、CUDA 13.0；Ultralytics 8.3.40、NumPy 2.4.6、pandas 2.2.3、scikit-learn 1.6.1、pydicom 3.0.1、Pillow 11.3.0、Albumentations 2.0.8。獨立從官方發布下載，實測初始化 SHA 與 Smoke 一致。 |
| 訓練與推論 | PASS（執行證據） | Smoke 選取 32 張 Train，args 為 batch 32，results.csv 只有 epoch 1，best.pt 與訓練及 CSV 回執逐位元吻合。日誌顯示雙視角 Validation／Test 完成，各 16 張；ZIP 未附 Train 逐張清單或私有候選，無法逐批獨立重驗。 |
| AP 0 與空預測歸因 | PARTIAL | Validation 有 8 張陽性、13 GT，評分輸入 0 框；Test CSV 逐列核對 16 個唯一 ID、16 空、0 框。Trainer 原生 mAP50–95 為 0.00026，支持單輪模型辨識很弱。缺少浮點候選封存與診斷 JSON，無法分辨 detector 無候選或 T2／Soft-NMS 過濾。固定非空 CPU fixture 可走完整鏈。 |
| Visualization Acceptance | PARTIAL | Intake 內三張 PNG 經雜湊與本機解碼；瀏覽器版面與含輸出 Notebook 尚未驗收。 |
| 跨 Runtime 恢復 | PARTIAL | 本次證明同一 Runtime 可重封裝；未作跨 Runtime 訓練續跑。 |

## Ready for Formal Training

現有 Smoke 回執可沿用。正式訓練 Cell 仍會要求當前環境與 Smoke `env` 完全相同，讀取 Drive 原位置的 Smoke 回執，並在本 Run 再計算原始 CSV 及完整切分 SHA。若新 Runtime 版本、來源或回執不符，會停止。AP 及非空預測數沒有被設定為隔離 Smoke 的成功門檻。

```python
MODE = "formal"
RUN_ID = "formal-final-v1"
EXPECTED_INIT_SHA256 = "f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36"
ENABLE_FORMAL = True
```

使用 [固定 Notebook](../notebooks/RSNA_Final_YOLOv8n_TTA_D3.ipynb) 順序執行。保持 `PROJECT` 指向同一 Drive，保留 `final-colab/smoke-final-v1/smoke-pass.json`。若 `formal-final-v1` 已用於其他執行，首次執行改用一個未使用的 `formal-...` Run ID。真正續跑則沿用該次正式 Run ID。若需要精確追查 Smoke 的候選去向，使用[只讀候選診斷及重封裝格](../notebooks/final_intake_recovery_cell.py) 在原 Runtime 對既有批次執行，或補件 `smoke-candidate-diagnostics.json`。
