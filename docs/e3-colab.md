# E3 Colab 與計算準備

Phase 1 已使用正式輸入完成。正式試驗條件及輸出見 [E3 實驗設計](../experiments/E3.md)。

## 只讀驗證

CPU 可執行。使用有 GitHub 讀取權限的環境取得 `experiment/E3-postprocessing` 分支。Colab 掛載 Drive，並從已 checkout 的 Repository 根目錄執行。建議先在私有 Drive 準備 `RSNA_Project/E3/intake/E1/`、`E2/`，每組放原始 `evaluation-*.zip` 與上層 `evaluation_manifest.json`。本機預設路徑為已存在的 `_inbox/`。ZIP 中需有正式預測、逐圖表、Validation 和 Predictions 回執等完整成員。

```python
from google.colab import drive
drive.mount("/content/drive")
```

```bash
!python -m src.e3 preflight --inbox "/content/drive/MyDrive/RSNA_Project/E3/intake"
!python -m unittest discover -s tests -p test_e3.py -v
```

Preflight 讀取和核對正式回執、資料分組及 GT，確認權重是否在 intake 且雜湊吻合。CPU 掃描使用既有候選，無須權重、圖片或 CUDA。以上指令只做準備檢查。下列命令用 CPU 重現正式 Phase 1，直接備份到私有 Drive 的新目錄。既有路徑會被拒絕。

```bash
!python -m src.e3 phase1 --inbox "/content/drive/MyDrive/RSNA_Project/E3/intake" --output "/content/drive/MyDrive/RSNA_Project/E3/runs/phase1_repeat_v1"
```

公開產物限 calibration_sweep.csv、selection.json、results.json、recall_vs_background_fp.png 及 manifest.json。private_split.json、private_receipt.json 與日誌留在私有輸出目錄。

## 如核准 NMS 實驗

需要 Drive 上 `E1/runs/e1_yolov8n_30ep_v1/weights/best.pt` 與 `E2/runs/e2_yolov8s_30ep_v1/weights/best.pt`，以及已驗證的 YOLO ZIP Cache、sidecar、固定切分與 Stage 2 標註。用正式回執核對權重，沿用 `src.dataset.stage_cache` 檢查容量並備妥 SSD；運行時以 CUDA NMS 預檢確認版本。資料已在 SSD 時可重用有效快取。

設計沿用 `src.e1.predictor` 與 `src.analysis.prediction_evidence` 按批保存可驗證回執，配合 `src.progress.run_log` 紀錄。每個模型及 NMS 值使用獨立子目錄，在私有 `RSNA_Project/E3/runs/<run_id>/` 記錄模型權重、切分及設定雜湊。只跳過已驗證批次；回執或設定不符應停止。同一分組的正式 E1／E2 成果維持原位。日誌、摘要、圖表與最終文件大小和 SHA-256 一併備份。GPU 路徑仍待接線及真實 Colab 驗證。

若四個 NMS 值都各推論一次，兩模型共 42,696 張次；確認 baseline 可直接重用後，新增三個值共 32,022 張次。以參考 E2 T4 forward 約 6.04 ms/image 估量，分別約 4.3／3.2 分鐘純 forward（以兩組均同速度作估算），另有 SSD staging、解碼、NMS、資料轉換、核對和 Drive I/O，不能當作端到端時間。正式前可用 128 張小批量測總時間，再外推。若後續改為儲存可重用的 pre-NMS 候選，先評估私有儲存成本並用原操作點驗證輸出一致。
