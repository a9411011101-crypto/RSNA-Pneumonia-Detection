# E4 Colab｜Phase 1 與後續執行準備

本階段驗證程式與 CPU 資料載入。正式 GPU Mining、模型推論與訓練仍待核准。 [實驗紀錄](../experiments/E4.md) · [固定預算與評估設定](../configs/E4.json)

## CPU 驗證

從具 GitHub 權限的環境取出 `experiment/E4-hard-negative-mining`，安裝原有 `requirements.txt`，在 Repository 根目錄執行：

```bash
python -m unittest discover -s tests -p test_e4.py -v
```

整合測試使用合成 PNG 和 YOLO 標註，透過真實 Ultralytics 8.3.40 `DetectionTrainer.get_dataloader` 讀取兩臂 batch。CPU 只處理資料，不載入權重。驗證 loader 委派原 Trainer。測試包含切換 Epoch 後回到同一 Epoch 的抽樣重現，端到端 checkpoint 恢復另待授權 Smoke。

## 私有輸入與保留位置

從 `MyDrive/RSNA_Project/` 取得：

- `E1/runs/e1_yolov8n_30ep_v1/run_config.json` 與同 Run 的 `weights/best.pt`，需符合正式 E1 雜湊。
- `E0_rerun/splits/stage2_seed42_v1/` 中的固定 split CSV 及 Manifest。
- `stage_2/` 的原始標註及影像細分類 CSV，與原切分的來源雜湊相符。
- `dataset_cache/stage2_yolo512_seed42_v1.zip` 與同名 JSON sidecar。程式對照正式 E1 的快取摘要，並以共用 staging 驗證 ZIP。

經核准後，用私有 `E4/mining/<run_id>/` 保存已驗證的預測批次、排名與 Manifest。 `src.e4.mine` 需明確傳入 `confirmed=True`，只讀取 SSD 的 `images/train` 中已確認沒有 GT 的影像。恢復時沿用相同權重、協定、執行環境、On-drive Run 路徑，已驗證批次會重用。取樣時將該 Run 的私有回執交給 `save_sampling_plan`，產物使用另一個私有目錄。GitHub 只發布可公開彙總。

## 追加訓練前的驗收

1. 用正式私有資料核對各陰性細分類及陽性數量是否足以達成配額。保留計畫及有效的 SHA-256。
2. 核准 GPU Mining 與訓練 Smoke，再驗證 Torch／CUDA、NMS、實際裝置記憶體與運行時間。先記錄固定的批數及更新數，避免用內部 Validation 反覆改動配置或挑選輪次。
3. 接上原有按 Epoch 備份的做法，E4-R 與 E4-H 使用不同私有 Run ID。固定使用第 5 輪最終 checkpoint 作正式比較，保存 optimizer、scheduler、Epoch、兩組實際 optimizer 更新數、取樣計畫摘要與程式版本。中斷後只從已驗證的完整 Epoch checkpoint 恢復同一臂，從下一 Epoch 用相同計畫；抽樣順序可重現，增強 RNG 與完整訓練狀態仍須以 Smoke 核對。

E1 的同卡日誌約每 Epoch 407 秒，峰值 CUDA allocated 約 2.29 GiB。E4 每臂的讀取次數約相當於兩輪 E1 全資料，僅按讀取量比例推算約 **13 分鐘／臂**。E4 採 FP32、每 batch 更新且另有驗證及備份，實際可能更久，VRAM 也可能更高。建議以 16 GB T4 作初始 Smoke 目標並實測；顯存不足時暫停並由使用者審查預算。Mining 另記時間與推論張數。
