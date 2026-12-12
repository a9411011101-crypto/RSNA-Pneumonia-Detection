# Colab、GitHub 與 Google Drive

## 資料切分與隔離

![B：共同患者切分、Train-only 開發及外部隔離](figures/b-data-isolation.svg)

圖 B 分開歷史策略驗證與重訓 Validation。Test 獨立列示，禁止依外部分數回搜。共同名單與樣本數見 [E1 Manifest](../results/E1/report-manifest.json)；子研究見 [E3](../results/E3/README.md)、[E5-B](../results/E5/README.md)、[E7 Pilot](../results/E7/round2/quality-pilot-results.md)及 [FE-SMALL](../results/E6/fe-small-results.md)。

## 模型訓練與技術架構

![C：從 Stage 2 DICOM 到 Validation 與 Test](figures/c-training-architecture.svg)

圖 C 的 batch 32 為 E1 訓練，batch 16 為雙視角推論。重訓與歷史 checkpoint 分開追溯；正式重訓已完成，方法與可重現性限制見 [Phase 8B](formal-research-audit-phase8b.md)。 [訓練設定](../results/E1/report-manifest.json) · [正式 Notebook 入口](final-notebook.md)

## 歷史重現紀錄

E7-R2 雙候選協議先於 Holdout 提交。重現使用正式封存與固定 split。 [正式驗收](../results/E7/round2/soft-nms-dual-holdout.md)

E7 Quality Pilot v1.2 於 CLI subprocess 內加入 NumPy AP 積分相容層。依賴、模型與計分規則維持。Preflight 與 GPU runtime 回執記錄 NumPy 版本及積分模式。實作變更後須使用新 Run、核對既有 SSD 來源，再從 epoch 0 重做失敗的 Smoke。 [版本化操作手冊](../results/E7/round2/learned-quality-pilot-runbook.md)

Plan B 目前以 [E7-R1 後續驗收](../results/E7/round1/external-acceptance.md) 為現況入口。原凍結報告及 Manifest 照原樣保存。 [Round 2 私有來源](../results/E7/round1/round2-plan.md#來源就緒狀態) · [內部評分可靠性](internal-evaluation-reliability.md)

E7 Round 2 另驗證 E4-H 私有封存、E1 對齊及固定切分。先保存協定，逐設定可驗證續作；空 Freeze 不進入 Holdout。 [正式 Round 2 證據與重現](../results/E7/round2/README.md)

最新四項最佳值、正式來源及外部證據界線已更新；原 Freeze 與歷史圖保留。 [結案紀錄](../results/E7/round2/soft-nms-closure.md) · [圖表生成與維護驗收](visualization-index.md)

| 位置 | 職責 |
| --- | --- |
| GitHub | 保存程式、設定、實驗紀錄、可公開指標與圖表 |
| Google Drive | 保存資料、標註、切分清單、權重、原始執行產物與 Submission CSV |
| Colab | 取得指定 Git 版本，掛載 Drive，讀取輸入並寫回執行產物 |

## 未來重現流程

1. 在 Colab 取得記錄中的 Git commit，依其依賴清單設定環境。記錄 Python、套件及 GPU 版本。
2. 掛載有權存取的 Drive，透過執行環境設定資料與權重路徑。共用文件使用 `<DRIVE_ROOT>` 等占位符。
3. 讀取指定資料版本與固定切分清單，核對切分單位與資料版本。如果無法查證 E0 的原始切分，記錄限制並為後續比較建立固定切分。
4. 補齊設定後，依該實驗的模型、種子、訓練及評估條件執行，保存實際設定和 commit。
5. 將權重、原始輸出與含識別碼的產物保留在 Drive。GitHub 保存經檢查可公開的彙總指標及圖表，並註明來源。

## E1～E6 固定切分

使用 Drive 的 `stage2_seed42_v1/`，內含 `train_split.csv`、`val_split.csv`、`manifest.json`。狀態為「重建切分，尚未與原 E0 核對」。輸入順序來自 Stage 2 類別 CSV 的原順序，按 patientId 保留第一列，依三類分層、test_size=0.2、seed 42。Train 21,347、Validation 5,337，兩組無重複或重疊。雜湊和版本見 [E0 設定](../configs/E0.json)。原始 Stage 2 CSV 若可存取，可一併核對來源雜湊與全集。單憑 patientId 不能判斷跨 ID 的重複影像。

## E1 Colab 執行入口

E1 正式訓練、Validation 與 Replay 已完成。下列命令保留為原有重現入口，執行須沿用記錄的程式版本、固定切分與獨立 Run 路徑。需要查核正式結果時，優先讀回執與封存產物。 [正式 E1 紀錄](../results/E1/E1_analysis_summary.md) · [Replay](leaderboard-audit.md#replay-v2-驗收紀錄)

```python
from google.colab import drive
drive.mount("/content/drive")
%cd /content/RSNA-Pneumonia-Detection
%pip install -r requirements.txt
```

```bash
# 查驗路徑、ZIP 目錄、容量與 GPU。這一步不複製完整 ZIP。
python -u -m src.e1 preflight --project "/content/drive/MyDrive/RSNA_Project"
# 從原分組擷取 Train 12 張、Validation 6 張，跑真實 YOLOv8n 一個 epoch。
python -u -m src.e1 smoke-e2e --project "/content/drive/MyDrive/RSNA_Project"
python -u -m src.e1 verify-smoke --project "/content/drive/MyDrive/RSNA_Project"
# 確認後才啟動 30 epochs 和自動分析。
python -u -m src.e1 train --project "/content/drive/MyDrive/RSNA_Project"
# 用已保存的預測、GT、指標和 epoch CSV 在 CPU 補分析圖。
python -u -m src.e1 offline --project "/content/drive/MyDrive/RSNA_Project"
# 獨立核對完整交付。
python -u -m src.e1 verify --project "/content/drive/MyDrive/RSNA_Project"
```

在 Colab 的程式格，逐次在上述終端指令前加 `!`。準備以下私有 Drive 資料：

- `E0_rerun/splits/stage2_seed42_v1/` 的原 manifest 與兩份切分。
- `dataset_cache/stage2_yolo512_seed42_v1.zip` 與同名 JSON。兩者皆缺時可以加 `--prepared` 指向已驗證的 E0 前處理資料夾，流程會建立並備份快取一次。
- `stage_2/` 的兩份 Stage 2 CSV，或指定 `--raw`。訓練後以原始標註與固定清單保存 GT 及分組，離線重畫再也不必讀原始 CSV。
- 可選 `--e0-zip` 指向私有 E0 SSD 匯出 ZIP，供 E0 逐 epoch 曲線與耗時比較。缺少這份檔案時，圖表會標註 Not Available，也能在日後補上後只跑 offline。E0 正式指標與分組統計從既有結果頁讀取。

端對端 Smoke 在 `/content/rsna_e1/smoke` 執行。首次會串流讀取 ZIP 核對 SHA-256，SSD 只解壓 18 張影像和標註。Smoke 的資料清單和產物分別保存在 `E1/smoke/splits/e1_smoke_yolov8n_1ep_v2/` 與 `E1/smoke/runs/e1_smoke_yolov8n_1ep_v2/`。診斷與 26 張圖走正式分析流程，圖表標示 **SMOKE / NOT FOR RESEARCH**。與正式 E0 的比較標為 Not Available。流程保留診斷成果，結束後由使用者另行啟動正式訓練。

SSD 工作目錄為 `/content/rsna_e1`，Drive 產物目錄為 `E1/runs/e1_yolov8n_30ep_v1/`。同一 Run ID 請一次只開一個 Colab 階段。完整訓練在複製前檢查 ZIP 與解壓資料能同時容納於 SSD。每 epoch 只備份 best.pt、last.pt、results.csv、args.yaml 與雜湊收據。原始資料和圖片不參與每 epoch 同步。中斷後使用相同設定、程式版本、工作路徑和 Run ID，在新的 Colab 階段重跑相同命令。若本機 run 目錄仍存在，流程會保護其內容。收尾或繪圖失敗不會重訓已驗證的 30 epochs。

訓練後先跑原生 YOLO Validation，另以低信心門檻進行診斷預測，逐批寫入 Drive。這樣可以維持與 E0 相同的評估方法，又保存調整信心門檻所需的資訊。完成後產物如下：

| 位置 | 內容 |
| --- | --- |
| Run 根目錄 | results.csv、args.yaml、模型權重、run_config.json、training_complete.json、各階段與最終 manifest |
| evaluation/ | metrics.json、原生 YOLO 指標 CSV、evaluation_settings.json、predictions.jsonl、配對與 IoU、逐圖統計、threshold sweep、分組統計、比較 CSV、plot_data.json、E1_analysis_summary.md |
| evaluation/plots/ | 26 張 PNG 與獨立圖檔驗證紀錄 |
| evaluation/prediction_batches/ | 中斷恢復用私有批次預測與雜湊 |

26 張報告圖都可離線重畫。診斷曲線只代表保存的 NMS 後候選。改 NMS IoU、提高候選上限或降到保存信心門檻以下，需載入同一 best.pt 重新推論。不需要重新訓練。YOLO 原生分數與診斷固定 IoU 的曲線各自解讀。本機 RSNA-style AP 可重現，與 Kaggle 官方評分的一致性仍為 INCONCLUSIVE。

Colab 會即時顯示有實測分母的 ZIP 位元組、解壓檔數、診斷影像數及報告圖數。Ultralytics 的 Epoch／Batch、GPU 記憶體、loss 及每輪驗證仍直接輸出到儲存格。日誌按每次呼叫分檔，正式模式寫入 `E1/run_logs/e1_yolov8n_30ep_v1/`，Smoke 寫入 `E1/smoke/run_logs/e1_smoke_yolov8n_1ep_v2/`。這些是帶 UTC 時間的階段事件與每 epoch 摘要。批次進度只顯示在儲存格，Drive 日誌不逐 batch 寫入。Colab 若被強制回收，最後一筆記錄可能是中斷階段的 START。

已有未完成的 run 應沿用建立它時的程式版本。續跑會核對原始程式摘要，包含本次進度顯示更新前後的版本差異。

本機驗證涵蓋容量不夠時不複製、子集擷取不複製完整 ZIP、Smoke 產物隔離及 26 張圖。正式 E1 的訓練與評估證據見 [E1 結果索引](../results/E1/E1_analysis_summary.md)。固定 Validation 已完成 T4 Replay v2，可用正式存檔、快取 PNG 與原始 DICOM 對照。

## Python 3.13 與評估相容性

維持已驗證 E0 的 NumPy 2.4.6 與 Ultralytics 8.3.40。NumPy 2.4 已移除 trapz，E1 沿用 E0 Notebook 的程序內別名，讓 Ultralytics 原本的 AP 程式呼叫同一個梯形積分 API。Preflight 先跑 CPU AP 探針、核對增強啟用情況，再驗證 Colab CUDA 的 torchvision NMS。Torch、torchvision 及 CUDA 由 Colab 提供，啟動時記錄實際版本，避免在安裝任務依賴時更換 CUDA 配對。

Albumentations 固定使用 2.0.8，啟動前核對 Blur、MedianBlur、ToGray、CLAHE 及 E0 日誌記錄的機率與參數。原 E0 的 Albumentations 確切版本未知。舊 ImageCompression 的 quality_lower 警告出現在 E0 日誌，該操作在相容性檢查中必須維持 p=0。這項核對可攔截可見增強設定差異，各版本或硬體的逐像素輸出仍可能不同。

更新分支與安裝依賴後重新啟動 Colab，再掛載 Drive。新版 GPU Smoke 使用 v2，保留 v1 的訓練暫存、權重或日誌。正式訓練前先讓 preflight、smoke-e2e 和 verify-smoke 通過。

## Research Audit Gate

| 稽核 | 目前證據及範圍 |
| --- | --- |
| 正式產物完整性 | E0～E4 沿用既有各 Run 的回執與證據界線。此次通過 E1 Replay 與正式 Evaluation 存檔交叉核對。 |
| 資料品質與 Data Leakage | 已盤點固定切分、標註關聯、E3 校準與 E4 train-only 回執。跨 ID 重複或近似重複、標註品質及跨階段選模偏差的獨立查核待辦。 |
| Official Metric Parity Audit | INCONCLUSIVE。E1 封存資料上兩套本機實作逐影像及八個 IoU 門檻一致。官方服務的精確實作尚未確認。 [稽核結果](leaderboard-audit.md#official-metric-parity-audit) |
| 推論與 Submission 流程 | E1 固定 Validation 三方重播及提交雜湊回執通過。Hidden Test 已盤點，原件完整性、分布與官方出分關聯待查，端到端未驗收。 [唯讀查核](leaderboard-audit.md#官方證據補強與-hidden-test-稽核) |
| 實驗可重現性 | E1 固定權重及 Validation 推論已重現。全系列重現性彙整待辦。 |
| 泛化能力與錯誤分析 | 保留既有內部錯誤分析與 E1 Kaggle 分數回報。跨實驗外部泛化未驗收。 |
| E0～E4 統一重新評分與結果確認 | 尚未執行。 |

E5 已完成凍結 Holdout 及配對 Bootstrap。外部評估核對八份 CSV 與七張新官方截圖。Plan B 另用固定切分完成 E1 Oracle／S3 與凍結重疊抑制 Holdout。GPU 逐批與官方上傳位元查核仍有限，Official Metric Parity 及其他未關閉的 Research Audit Gate 沿用原判定。 [Round 1 重現與 Freeze](../results/E7/round1/README.md#私有資料與重現) · [正式外部驗收](../results/external/external_evaluation_findings.md) · [E1 Replay](leaderboard-audit.md#私有-colab-重播與判讀)

### Research Sprint｜最低資料完整性檢查

2026-12-08，以 `7772fb47e1a1420675f13e07f70846aa8a9117d6` 為基準，只查閱既有歸檔、程式與回執。以下判定適用於 Sprint 的最低條件，完整 Research Audit Gate 仍未結案。

| 檢查 | 判定 | 證據及界線 |
| --- | --- | --- |
| Train／Validation Integrity | **PASS（固定切分與快取的既有證據）** | `stage2_seed42_v1` 為 21,347 Train、5,337 Validation。正式 E1／E2 公開回執與 E4-R／H 私有訓練 Protocol 的 Train／Validation 及來源 CSV SHA-256 相同。E3 從同一 E1／E2 Validation 按 ID 分為 2,668 校準及 2,669 保留，Phase 2 既有 Verify 已核對兩階段的 ID、分組與 GT。既有切分程式檢查重複及互斥，快取檢查成員集合，E1 Replay v2 已通過。E0 Historical 原始切分、異 ID 重複／近似影像與自然人層級消歧維持未確認。 [E1 回執](../results/E1/report-manifest.json) · [E2 回執](../results/E2/report-manifest.json) · [E3 結案](../results/E3/README.md) · [切分與快取檢查](../src/dataset.py) |
| E4 HNM Integrity | **PASS（既有 train-only 流程與回執）** | Teacher 為 E1 best.pt。Mining 來源限定原始 Train 陰性，採樣及 Trainer 驗證依 Train pool，Validation 保留給後續評估。私有收件 `_inbox/E4_Research_Results.zip` 的兩臂 Protocol 具有相同切分、Mining、合併計畫及預算摘要。初始權重、正例、類別位置與配額、5 輪／1,280 更新一致。R 跨輪重抽、H 固定排名池，因此難度與跨輪多樣性並未分離。原始排名、逐患者 Private Plan 與醫療影像未重新覆核。 [正式報告與來源](../results/E4/README.md) · [Mining 檢查](../src/e4.py) · [Trainer 計畫驗證](../src/e4_train.py) |
| E5 Data Isolation Readiness | **INCONCLUSIVE（分類器權重來源）** | 可用固定 Train ID 篩選 Stage 2 影像與 `Target`，同影像多框聚合為單一影像標籤。有框的 Lung Opacity 當正例，Normal 與 No Lung Opacity／Not Normal 當負例並保留群組。分類器的訓練、增強、早停與 checkpoint 選擇均應限於 Train 或其內部子切分。既有 ResNet18 只知回報 AUC 0.8852，缺實際訓練／選模 ID、切分及程式來源。確認與 Validation／Test 無交集前，不得以該權重產生正式 E5 結論。 [ResNet18 紀錄](../results/resnet18/README.md) · [E5 草案](../experiments/E5.md) |
| S1 Localization Analysis Readiness | **PASS（封存框與 GT 的 CPU 診斷）** | 本機 `_inbox/E1/evaluation-20261204T181422Z-1-001.zip` 內有正式 `evaluation/predictions.jsonl`、`predictions_manifest.json`、`per_image.csv`、`plot_data.json`。上層 `_inbox/E1/evaluation_manifest.json` 已在 E1 驗收核對。封存有相同 5,337 影像、1,898 GT 框、原圖 1024px XYWH、confidence 與已 NMS 的候選。另一來源在私有 Drive 的 `E1/runs/e1_yolov8n_30ep_v1/evaluation/` 及上層 Manifest。框級 S1 暫無資料阻礙。 [E1 正式摘要](../results/E1/E1_analysis_summary.md) · [Replay 回執](leaderboard-audit.md#replay-v2-驗收紀錄) |
| S2 | **INCONCLUSIVE（尚未提供資料範圍）** | 可沿用上述固定切分與來源回執。S2 的輸入、選擇規則及資料隔離要求需依其已有方案核對，未納入本次啟動判定。 |

**E5 最小隔離方案。** 在確認分類器 Train-only 來源及逐影像分數可按同一 ID 對齊後，重用 E3 已凍結的 2,668／2,669 分割。以相同 E1 detector-only 作對照，先凍結搜尋網格、主要指標和 Recall 約束。融合強度與門檻只用校準集挑選。保留集一次性測試凍結方法，並報背景 FP、漏檢及 AP。該保留集已用於先前報告，屬內部確認，無法提供全新獨立測試證據。若確認保有任何 Test 資料，也不得在 E5 中用作訓練、校準或選模。

E5-B 按 Dataset Patient ID 核對 Stage 2 詳細類別與 Target。多框影像可有相同 ID 的多筆一致標籤，標籤衝突或成員不符會中止。診斷計數保存於私有 split manifest。新版 Notebook 的第 2 格會以新 ZIP 隔離載入程式並清除舊版 `src` 模組快取。 [E5-B 查核與操作](../experiments/E5.md#colab-preflight-修正2026-12-09)

原版正式 Run 沿用 `e543a34`；驗收可用新版唯讀 `verify_run(output, private_split)`，只核對封存與成員，無須使用 GPU。真實結果已獨立核對封存分數與 E3 切分。補入後已核對原始 `train_split.csv` SHA-256、Train 全集、與 Validation 互斥及分類器子切分重現。E5-C 正式執行已沿用整體、逐組、處理量與 ETA 規範。可執行 `python -m src.e5_fusion verify --output results/E5/calibration` 唯讀驗證凍結及表格；正式搜尋入口只接受與回執相同的 E1／E5-B ZIP、E1 評估回執和 E3 私有切分，已驗證的組別可安全重用。E5-D 以獨立 `src.e5_holdout` 核對 Commit `4c6ae4f`、五個凍結方法、E1／E3 與分類分數，先驗 S2 D0，再評固定 Holdout。每法與 Bootstrap 批次回執綁定來源及配置。正式中斷後重用了五法和前 3,750 個 draws。 [E5-D 驗收](../results/E5/README.md#e5-dcompleted正式內部-holdout) [E5-C 正式校準](../results/E5/README.md#e5-ccompletedcalibration-only) [E5-B 正式證據](../results/E5/README.md) · [即時進度規範](reporting-workflow.md#即時進度與完成回報)

**S1 已有與待做。** 正式 E1 已有 IoU by threshold、TP IoU 分布及分組誤差，S1 可補同一 GT 的框面積比、寬高比及中心偏移，按 GT 大小分層，區分有候選但定位不足與無門檻以上候選。封存限制於既有後 NMS 座標與候選地板，無法揭示被抑制框、像素成因或 Hidden Test 真實 GT。若要正式推斷重縮框的效果，須先凍結校準與報告分割，另行核准。現有資料只需讀取正式 ZIP 與上層 Manifest，估計單機 CPU **1～5 分鐘**可做基本框級統計，**10～20 分鐘**含核對及報告整理，未實測，視 I/O、分層及輸出量而異。

**官方證據界線。** E1 Validation Replay 保持 **PASS**，Official Metric Parity 保持 **INCONCLUSIVE**。主辦團隊論文報告 Train／Test 平均 GT 面積約 77,663／51,063 px²。假設各向同性縮放，兩組平均面積比的平方根約為 81.09%，僅是群體平均數的換算，沒有驗證為本模型的最佳 Bounding Box Scaling 比例，也不能用於 Hidden Test 調參。 [主辦標註論文](https://pmc.ncbi.nlm.nih.gov/articles/PMC8017407/)

**Sprint Step 2。** S1 已完成固定 Validation 的探索性診斷，保留正式與診斷配對的區別。S2 尚未執行，E5 仍待分類器來源。完整 Audit Gate 維持未結案。 [S1 報告與重現](../results/S1/README.md)

**Sprint Step 3。** S2 完成 E3 凍結切分上的固定網格比較，Calibration 選回 1.00，Holdout 為恆等對照。E5 仍待分類器來源，完整 Audit Gate 維持未結案。 [S2 回執與重現](../results/S2/README.md)
