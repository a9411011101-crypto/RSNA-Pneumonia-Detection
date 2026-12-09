# E7 路線 B｜單一 detector 隔離 Pilot 執行

**Colab 工具已準備。GPU Smoke、正式 detector、未見池封存與實際品質結果均待研究者執行。** 本輪只授權 Train-only Pilot。Soft-NMS A 是後續唯一正式比較基準，B 為描述性競賽對照。 [上一階段](learned-quality-preparation.md) · [固定 Pilot 設定](../../../configs/E7-pilot.json) · [Colab Notebook](../../../notebooks/RSNA_E7_Quality_Pilot.ipynb)

## 固定輸入與停止條件

| 路徑（相對於 `/content/drive/MyDrive/RSNA_Project/`） | 用途 |
|---|---|
| `E0_rerun/splits/stage2_seed42_v1/{train_split.csv,val_split.csv,manifest.json}` | 核對固定 ID 與 15,370／1,708／3,202／1,067 四角色 |
| `stage_2/{stage_2_train_labels.csv,stage_2_detailed_class_info.csv}` | SHA-256 與 Train 角色的原 1024 px GT |
| `dataset_cache/stage2_yolo512_seed42_v1.{zip,json}` | 驗收原快取並在 SSD 只解出 Train 成員 |
| `E7/learned-quality/initialization/yolov8n-coco-v8.3.0.pt` | 缺件時自官方 release 下載並核對；可先放入同一官方檔 |
| `E7/learned-quality/e7-quality-pilot-v1/` | 固定私有 Run，保存所有權重、候選及回執 |

使用 Ultralytics **8.3.40**、官方 COCO YOLOv8n release v8.3.0 資產 ID 195719301，6,549,796 bytes，SHA-256 `f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36`，本機直接下載與核對。正式設定為 AdamW，512 px、batch 16、seed 42、5 epochs；固定 augmentation 見 config。使用 FP32，避免 AMP 自檢載入額外 detector。每輪以 detector-dev mAP50–95 選模，最高優先，平手取最早輪。實際 Trainer 載入的 image ID 須精確符合允許角色。禁止用 E1／E4 checkpoint，僅同一 Pilot 的已驗證 Checkpoint 可續跑。

候選僅由 frozen proxy 生成，原 NMS 0.70、候選 floor 0.001、max_det 300、完整分數與順序，保留低分框。**事先固定** quality fit 至少 300 TP 標籤、300 FP 標籤、40 Small GT；quality dev 至少 100 TP、100 FP、20 Small GT；兩組 Small 的同圖最大 IoU ≥0.50 候選覆蓋均須達 20%。實際分布與背景／重複數會在擬合前計算。任何門檻未通過則保存診斷後 No-Go，不擬合也不增加 detector 或 epochs。

## Colab 逐格執行

1. **安全解包／環境。** Colab 選 T4，開啟固定版 Notebook，上傳工具 ZIP，核對輸出的整包 SHA-256、Commit 及成員雜湊。安裝固定依賴並做合成 Smoke。
2. **資料與初始化。** 掛載 Drive，核對原切分、標註雜湊、角色及官方權重。SSD 需有 ZIP 與解開 Train 成員的空間。只解 Train 影像／標註，私有 Role 清單與 Preflight 回執留在 Run。
3. **GPU Smoke。** 使用獨立目錄與 Train 內分層 64 fit／32 dev；第一輪保存，再由該 checkpoint 續訓至第二輪，驗證載入 epoch、完整 Train-only 名單、分數和 512→1024 座標。使用另外 16 張 Smoke dev 推論計時並提供外推 ETA。少於 7 GiB 空閒 VRAM、Smoke ETA 超過 90 分鐘、來源失敗或 CUDA OOM 時停止，保留回執與固定設定。
4. **正式 detector。** 使用原始 COCO 初始化及完整 detector-fit／dev，不匯入任何 Smoke 權重。每輪將可續跑 checkpoint 與耗時、峰值顯存、mAP50–95 和 SHA-256 同步 Drive，首輪以全量時間重估。超過固定 90 分鐘上限則停止，不提升資源或改 batch。中斷後用相同 ZIP、GPU 類型、Torch／CUDA、SSD 路徑與 Run 重跑第 2 格及中斷階段，從最後已提交完整 epoch 接續；未完成輪次可重做。驗收的是流程與 epoch，跨 Runtime 位元一致性仍待驗證。
5. **候選封存。** 使用唯一選定 checkpoint，按 quality 角色成員生成並組裝 JSONL。進度與 ETA 由現有 batch progress 顯示，Resume 校對逐批 SHA-256、候選設定與順序。已發布驗證失敗的 batch 會停止，尚未提交的批次才可重做。正式訓練與候選階段共用 90 分鐘停止預算，Smoke、SSD staging 與 CPU 另計。
6. **CPU 品質驗收。** 先記錄候選量、TP／FP、IoU 與信心分布、各尺寸覆蓋、背景與重複框；通過才擬合既有兩個 Logistic Regression 臂（C=1）。僅以 quality-fit 學習 scaler 與係數。ROC-AUC 與 binary candidate AP 與 RSNA-style AP 分開。候選 dev 在固定分類閾值 0.50 報 Precision／Recall，偵測操作點另以固定 blend 0.10 比較代理 A 的 Recall、Small Recall、背景／重複 FP 和新增／失去 GT。兩模型保存參數、欄序、來源與雜湊並用反序列化係數重現分數。
7. **封裝並下載。** 最後一格下載 `e7-quality-pilot-v1-results.zip`，包含可審查彙總、方案、Smoke／detector／候選 Manifest 與品質係數回執。將原 ZIP 放入本機 `_inbox/E7/`。原始患者清單、逐框候選、影像、detector 權重保留 Drive。若發生早期停止，回傳 Colab 錯誤、GPU 與已生成的私有彙總回執。

固定 Train-only dev 閘門：全特徵 candidate AP 必須高於 Confidence-only，且同固定操作點相較代理 A 整體 Recall 降幅 ≤1 pp、Small Recall 降幅 ≤2 pp。AP 無增益為 No-Go；有增益但超 Recall 風險標 Research Value；通過只表示可提出 E1 轉移申請。最多保留既有三個權重 0.05／0.10／0.15，**本輪不執行 Calibration、Holdout、Kaggle 或第二支 detector**。

正式 GPU Pilot 估計 45～90 分鐘，另有首次 staging；CPU 特徵與驗收預留 15～40 分鐘。兩者尚未實測。保留原最後兩小時結案要求。
