# E1 Stage 2 Late Submission｜Pipeline Audit

## Official Metric Parity Audit

**INCONCLUSIVE（2026-12-08）。** 兩套本機實作在已驗證的 E1 封存輸入與相同規則下逐框配對一致。公開說明足以核對評分的主要結構。官方服務程式、可餵相同輸入的官方測試入口、Hidden Test GT 均未取得，無法確認服務端的邊界實作與實際分母。

### 官方規則與實作證據

查閱日期為 2026-12-08。官方 Evaluation 直開未回傳可讀正文，搜尋索引與同一競賽的官方 Overview 版面提供可讀 Evaluation 段落。Stage 2 Data 明示沿用既有評分與格式。既有雙空討論連結本次未能讀取正文。沒有把第三方做法當作官方程式。 [Evaluation](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/overview/evaluation) · [可讀官方 Overview](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/overview/cvpr-26-and-clef-26-context) · [Stage 2 Data](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/data?select=stage_2_train_images) · [雙空討論](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/discussion/64341)

| 規則 | 證據等級 | 現行／參考實作 |
| --- | --- | --- |
| IoU 交集／聯集，框為左上 XY、寬、高 | 官方明確支持。內部像素端點與計算精度未公布 | 皆採連續面積、無額外加 1。另測端點加 1 的反事實版本。 |
| IoU 0.40 至 0.75，間距 .05，嚴格越過門檻 | 官方明確支持 | 現行將門檻移至下一個浮點值再用 ≥，獨立實作直接用 >。 |
| Confidence 由高至低 | 官方明確支持。相同信心值的排序尚未確認 | 兩者同分維持原順序。另測反轉同分順序。 |
| 一個命中關聯一個預測與一個 GT | 官方 TP／FP／FN 定義支持一對一解讀。多可配 GT 的優先順序、同 IoU 決勝與重複框的精確服務端行為尚未確認 | 皆採預測優先、當下最高可用 IoU、同 IoU 取最後 GT。GT 不重用，多餘框計 FP。另測第一個合格 GT、GT 優先及同 IoU 取第一個。 |
| 單影像分數 TP／(TP＋FP＋FN)，平均八門檻，再平均影像 | 官方明確支持 | 兩者皆同。另以全資料框數加總的 micro 平均作負對照。 |
| 無 GT 有框、或有 GT 無框 | 官方明確支持背景誤判以 0 納入。有 GT 無框由公布公式可推導為 0 | 兩者皆計 0，皆納入分母。 |
| 無 GT 又無框與分母 | 既有研究紀錄引用主辦討論支持排除，本次未獨立讀回正文。公開公式未定義 0／0，服務端分母尚未確認 | 兩者沿用雙空排除，另測納入雙空為 0。 |
| PredictionString 五欄、空列、多框 | 官方格式明確支持。伺服器接受的小數精度、裁切、取整與解析邊界尚未確認 | 內部檢查實際 formatter 的數字往返。分離分數解析與整數座標效果。 |
| 保存地板、confidence >0.10、NMS 0.70、max_det 300 | 專案固定 operating point | 沿用 E1 正式回執，未改候選或查找更有利設定。 |

### 程式呼叫與比較範圍

- E0 歷史與重現的原生 YOLO Validation 由 Ultralytics 評分。Historical Kaggle 分數屬外部歷史紀錄。E1／E2 也維持原生 YOLO mAP，另有固定診斷 TP／FP／FN 與封存 RSNA-style AP。
- 現行 RSNA-style AP 由 `src/rsna_ap.py` 的 `score`／`image_precision` 經 `src/run.py:box_assignments`。E3 Confidence 與 NMS 掃描經 `src/e3.py:operation` 使用固定 **IoU ≥0.50**，優先比較背景 FP/image 並限制 Recall。E4 評估同時呼叫 `score` 與 `operation`，其配對 Bootstrap 直接用 `image_precision` 的逐影像貢獻。YOLO Native mAP 採另一套 PR 定義。
- Leaderboard 的 `prediction_string` 負責裁切、取整與串列，Replay Audit 用正式 `score` 檢查序列化，未另定正式評分器。本次 [獨立參考實作](../src/rsna_reference.py) 自行計算 IoU 矩陣、匹配與影像平均。只有比較入口才呼叫現行分支；預先指定 AP 絕對容差 `1e-12`，框數及配對 ID 要求完全一致。 [正式評分器](../src/rsna_ap.py) · [E4 評估管線](../src/e4_eval.py) · [Submission 工具](../src/leaderboard.py)

### E1 同資料評分與跨資料集分差

5,337 張、1,203 陽性、4,134 背景、1,898 GT。嚴格操作點保留 3,121 框，含 355 張無預測陽性及 528 張有預測背景。兩套實作均以 1,731 張計分，排除 3,606 張雙空影像。兩套實作的逐影像分數、框級三計數及配對沒有差異，涵蓋八個門檻、浮點與整數兩份輸入。

| 評分 | 資料／來源 | AP 或分數 |
| --- | --- | ---: |
| 現行 Floating | E1 Internal Validation 封存 | 0.18439967263624107 |
| 現行 Submission Coordinates | 同資料，套用正式格式 | 0.18436648923000742 |
| Independent Reference Floating | 同資料，實際 CPU 計算 | 0.18439967263624107 |
| Independent Reference Submission Coordinates | 同資料，實際 CPU 計算 | 0.18436648923000742 |
| Kaggle Private | 既有研究者正式提交回報 | 0.12297 |
| Kaggle Public | 同次提交回報 | 0.07936 |

Replay 回執核對了提交 CSV SHA-256，沒有包含 Kaggle 官方出分頁、Submission ID 或 Hidden Test GT。因此 Kaggle 分數的證據層級維持研究者回報。Internal AP 減 Private 為 **0.06142967（相對 Internal 低 33.31%）**，減 Public 為 **0.10503967（56.96%）**。Private 減 Public 為 **0.04361（Public 相對 Private 低 35.46%）**。即使用整數 Internal AP，兩道分差仍為 **0.06139649／0.10500649**。這些都是跨不同資料的觀察差距，未作因果分解。

| IoU | 浮點 AP | 浮點 TP／FP／FN | 整數 AP | 整數 TP／FP／FN | 取整造成框計數變化的影像 |
| --- | ---: | --- | ---: | --- | ---: |
| 0.40 | 0.253775687 | 1107／2014／791 | 0.254401530 | 1108／2013／790 | 3 |
| 0.45 | 0.238880636 | 1059／2062／839 | 0.237725235 | 1055／2066／843 | 4 |
| 0.50 | 0.222257985 | 996／2125／902 | 0.221892108 | 994／2127／904 | 4 |
| 0.55 | 0.202448351 | 929／2192／969 | 0.201601056 | 926／2195／972 | 5 |
| 0.60 | 0.183885588 | 854／2267／1044 | 0.184232208 | 856／2265／1042 | 2 |
| 0.65 | 0.159234271 | 752／2369／1146 | 0.158309950 | 749／2372／1149 | 7 |
| 0.70 | 0.128755055 | 631／2490／1267 | 0.130424885 | 634／2487／1264 | 15 |
| 0.75 | 0.085959809 | 445／2676／1453 | 0.086344942 | 446／2675／1452 | 9 |

| 單項擾動 | 浮點 ΔAP | 整數 ΔAP | 實測差異 |
| --- | ---: | ---: | --- |
| Confidence 格式往返，保留浮點框 | 0 | 0 | 3,121 個分數完全往返。 |
| 改用正式提交整數座標 | −0.0000331834 | — | 49 張在至少一個 IoU 門檻有計數變化。裁切取整造成框幾何差，部分 IoU 跨門檻或配對改變。相對浮點 AP 下降約 0.018%。 |
| 現行換成獨立參考 | 0 | 0 | 0 張改變，配對完全相同。 |
| 改成 ≥、第一個合格 GT、GT 優先、相同 confidence 反序、相同 IoU 改取第一個 | 0 | 0 | 五項各自測試，均無配對與框數變化。 |
| IoU 面積端點加 1 | +0.0007081992 | +0.0007023534 | 18／23 張計數變化。浮點在 0.75 最多（4 張），整數在 0.65 最多（7 張）。 |
| 雙空視為零並納入 | −0.1245915720 | −0.1245691512 | 框配對不變，分母由 1,731 改為 5,337。 |
| 先全資料加總框再算 micro | +0.0215358338 | +0.0213571132 | 框配對不變，變動來自不同影像權重。官方文字支持逐影像平均。 |

前兩項可用同資料量測；最後三項為各自獨立擾動，不能用來解釋 Kaggle 分數，也不可加總。各 IoU 的差異病例留在本機私有收件區。重算安全彙總可執行：

```powershell
python -m src.rsna_reference --archive _inbox/E1/evaluation-20261204T181422Z-1-001.zip --receipt _inbox/E1/evaluation_manifest.json
```

### 對既有研究與下一步的影響

沒有觀察到現行與參考評分邏輯在 E1 的差異。取整造成極小的整體 ΔAP，仍可在固定 IoU 0.50 移動兩個淨 TP。端點、雙空分母及平均定義在不同資料或模型上可能有不同效應，E1 單臂不能用於認證 E0～E4 排序。E0／E1／E2 Native mAP 與 E3 固定操作點選擇不由本次 RSNA-style AP 比對重算。E4-R／H 以逐影像 AP 做比較，若未來有官方可執行證據證明計分改變，才應對齊各臂封存預測、重算正式結果及配對區間後更新 Forest Plot 與決策。

已將 E4 原始 Summary 的 Bootstrap 與正式 CSV 核對一致。20,000 次配對重抽、seed 42、5,337 張驗證影像的既有區間為 H−R **+0.017609 [+0.012942, +0.022320]**、R−E1 **−0.029997 [−0.039318, −0.020815]**、H−E1 **−0.012388 [−0.020452, −0.004256]**。未重抽或改動圖表。 [正式 Bootstrap CSV](../results/E4/bootstrap.csv)

目前沒有足夠證據校正正式評分器、正式重新評分、重跑推論或訓練。最小工作是取得可驗證的官方服務實作、官方可重算案例或主辦確認，先釐清雙空分母、多候選匹配及解析，再安排唯讀檢查已有 Hidden Test 端到端證據、標註／資料分布與 Validation 選模偏差。Hidden Test 分數不參與參數選擇。E5／E6 保持 Planned。

## Replay v2 驗收紀錄

**正式驗收 PASS（2026-12-08）。** Colab Tesla T4 的 FINAL SUMMARY 為 `SUCCESS`。在候選門檻 0.001 與嚴格 confidence >0.10 下，Archive／PNG、Archive／DICOM、PNG／DICOM 各 **5,337／5,337** 同序精確一致。準備圖像素與 PredictionString 差異均為 **0**。本機核對四份私有收件並重跑 `--verify-run`，退出碼為 **0**。收件中的 Colab Verify 日誌輸出與 Summary 相同，錄得退出碼亦為 **0**。

| 證據 | SHA-256 或驗收狀態 |
| --- | --- |
| 正式 E1 Evaluation Manifest | `9ac9a827e92de7511ce99c9f76ffa58c4f72a5c392241ddf18595360cee90ac6`，本機原檔符合公開回執。 |
| 正式 E1 Predictions | `154ea7fef1ed2162f479221013d34a366296e5f8ca509eba50b81ace2e9a44b5`，本機 ZIP 內檔案通過上層與 Predictions Manifest 的大小及雜湊檢查。 |
| 正式 E1 best.pt | `bceac1dafe1151c35173cbfdfbe5cd4220c866e304e9b6cb09ab2771508218c8`。Colab 私有環境原檔查核通過，本機比對 Replay、來源雜湊回執及正式評估回執。 |
| 已提交 CSV | `3219ed74abf611d05dc69267ce5d18dfef58c2982920b9675ad066bea7173e57`。Colab 私有環境原檔及提交回執查核通過，本機比對 Replay 及來源雜湊回執。 |
| Replay Summary 與 Manifest | 私有 Drive 的 `leaderboard/replay-audits/e1-validation-replay-v2/`。本機直接核對 Summary 為 11,280 bytes，SHA-256 為 `cf0889fc9c9246cca4e25fa8894d5aa536e64435f341f26ffb4bf1354a733de3`，與 Manifest 相符。 |

本機從正式存檔重算浮點 AP **0.18439967263624107**，套用 Submission 座標取整後 **0.18436648923000742**，差 **−0.00003318340623365**（約 **−0.003318 個百分點**）。兩者均保留 3,121 框，有效評分影像 1,731 張，雙空排除 3,606 張。框級 TP／FP／FN 分別為浮點 **996／2,125／902**、取整後 **994／2,127／904**。以上是本機對存檔預測的座標重算。

驗收範圍限於固定 Internal Validation 與本次權重、設定、執行環境。證據支持這批影像的像素、框與序列化等價。Kaggle 官方評分服務的一致性、獨立的資料外洩審計，以及 Hidden Test 的端到端流程仍待獨立驗證。

本階段必要補件為無。`_inbox/e1-replay-v2-receipts.zip` 含 `replay_summary.json`、`manifest.json`、`verify_run_log.txt`、`source_hash_verification.json`。本機另對照 v2 程式包中 Audit 與提交程式的 SHA-256。原始 CSV、權重及逐張 Predictions 維持私有。

## 結論與證據狀態

| 項目 | 結果與證據 |
| --- | --- |
| Kaggle 接受並評分 | 使用者回報 E1 Stage 2 Late Submission 成功。Public **0.07936**、Private **0.12297**。目前工作區未取得登入後的提交紀錄、Submission ID 或實際 CSV。 |
| CSV 格式 | 靜態核對與 CPU 測試通過。實際提交 CSV 的原檔雜湊和提交回執已於私有 Colab 核對。 |
| E1 正式存檔 | 本機以已公開的正式回執雜湊驗證 E1 Evaluation ZIP、內層 Predictions 回執、`best.pt` 登錄雜湊及 Validation 一致性。正式存檔含 5,337 張影像、1,898 個 GT 框。 |
| 推論等價性 | 固定 Validation 已在 Colab 完成三方重播。像素、框順序與座標、Confidence 及序列化結果通過。 |
| 外部表現 | 此次提交有可記錄的外部成績。單次分數不足以評定模型優劣、穩定性或臨床表現。正式 Internal Validation RSNA-style AP **0.184400** 依 [本機評分文件](rsna-ap.md) 獨立解讀。 |

## 前處理、推論與座標

| 檢查 | E1 正式診斷與提交工具對照 |
| --- | --- |
| DICOM 解碼、Windowing | 正式資料準備直接讀取 pydicom `pixel_array`，要求 1024×1024，再以 Pillow bilinear 縮成 512×512 並存 PNG。提交直接把同樣的原生解碼像素縮成 512×512，要求單幀、灰階 uint8；寬高從 DICOM 讀取。兩條程式均無額外 VOI Window、Modality LUT、反相或逐圖 min–max。固定 Validation 是否能由原 DICOM 得到逐像素一致的快取，需實測。 [正式資料程式](../src/dataset.py) · [提交程式](../src/leaderboard.py) |
| 通道與 Normalization | 正式診斷以 PNG 路徑清單交給 Ultralytics，8.3.40 的 loader 透過 Pillow 轉成三通道，再提供 BGR 陣列。提交路徑直接複製灰階到三通道。Predictor 在兩條路徑都做 BGR→RGB、HWC→CHW、浮點與除以 255。灰階三通道相同，因此通道交換在預期輸入下無影響。 [Ultralytics 8.3.40 loader](https://raw.githubusercontent.com/ultralytics/ultralytics/v8.3.40/ultralytics/data/loaders.py) · [Predictor](https://raw.githubusercontent.com/ultralytics/ultralytics/v8.3.40/ultralytics/engine/predictor.py) |
| Letterbox | 兩條路徑都使用 Ultralytics 對已是 512×512 的輸入執行 `LetterBox`。在 512 目標與 YOLOv8n stride 條件下比例為 1、padding 為 0。框回到 512 準備圖座標後才做原圖還原。 [Predictor](https://raw.githubusercontent.com/ultralytics/ultralytics/v8.3.40/ultralytics/engine/predictor.py) · [Detection Predictor](https://raw.githubusercontent.com/ultralytics/ultralytics/v8.3.40/ultralytics/models/yolo/detect/predict.py) |
| 推論與門檻 | 核對正式 `best.pt` 的 SHA-256 為 `bceac1dafe1151c35173cbfdfbe5cd4220c866e304e9b6cb09ab2771508218c8`。診斷與提交都使用 `imgsz=512`、候選 floor 0.001、NMS IoU 0.70、max_det 300 和 device 0。正式診斷按 16 張提供路徑清單，提交預設按 16 張提供陣列清單；正式診斷的 `predict()` 未顯式指定 batch 參數。嚴格 `score > 0.10` 在 NMS 後執行。已四捨五入顯示為 0.10 的 float32 值仍依原浮點值判定。比較對象為正式逐圖診斷，YOLO 原生 `val()` 的彙總另計。 [正式 E1 Predictor](../src/e1.py) · [E1 Manifest](../results/E1/report-manifest.json) |
| 反縮放、裁切、取整 | YOLO 輸出的 XYXY 已由 Ultralytics 映射至 512 準備圖。正式 E1 保存時各軸乘 2，寫入浮點 XYWH。提交分別乘 DICOM 寬／512、高／512，裁切到原圖邊界，捨棄非法或零面積框。左上取 floor，右下取 ceil，再相減得到寬高。這個向外取整是本工具的序列化選擇。 |
| Kaggle PredictionString | 官方要求每影像一列，框為 `confidence x-min y-min width height`；多框以空格串接、無框第二欄留空。工具依 Stage 2 連同實際 sample 的 ID、列序驗證，另查有限分數、框邊界和 pandas round-trip。max_det 300 為凍結模型設定。 [Kaggle Stage 2 資料與格式](https://www.kaggle.com/c/rsna-pneumonia-detection-challenge/data?select=stage_2_train_images) |

## 本機實測｜只改序列化

對已核對的正式 E1 存檔執行提交生產程式內的門檻、裁切及取整。保留相同信心與框順序，共 **3,121 框**，全部至少有一個座標變動。兩種輸入的有效評分影像都為 **1,731 張**。

| 固定操作點 | RSNA-style AP | TP | FP | FN |
| --- | ---: | ---: | ---: | ---: |
| 正式存檔的浮點座標 | 0.184399673 | 996 | 2,125 | 902 |
| 提交格式整數座標 | 0.184366489 | 994 | 2,127 | 904 |
| 取整後減取整前 | −0.000033183 | −2 | +2 | +2 |

取整在此次 Validation 上確實能改變 IoU 邊界的配對；平均 AP 變化小，不能用這個實測量值估計 Kaggle 隱藏測試的取整影響。這次也無法從固定門檻的序列化實驗判定兩種 DICOM 路徑的推論等價。

## Public／Private 差異

本次 Private − Public 為 **0.04361**，即 4.361 個百分點。Kaggle 表示 Private 使用約 **99%** 的 Test 資料；因此在此競賽，以 Private 作為本次預先固定操作點的主要外部報告值。Public 較小的評分集容易受樣本組成與有效影像分母影響，現有分數無法區分這些因素，亦無從算患者層級信賴區間。Internal Validation 與 Kaggle 的資料、標註可見性和評分服務不同，不能直接把差距歸咎於資料分布或前處理。 [Kaggle 官方 Leaderboard](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/leaderboard)

## 私有 Colab 重播與判讀

使用原提交程式包的 `src/leaderboard.py` 及相同相依版本，在 `src/` 另放 [唯讀 Audit 工具](../src/leaderboard_audit.py)。沿用 [Colab 安裝與 Drive 掛載流程](leaderboard-submission.md#colab-逐格操作)。替換下列提交 Run 目錄為實際路徑。

```python
import subprocess, sys
root = "/content/drive/MyDrive/RSNA_Project"
subprocess.run([
    sys.executable, "-u", "-m", "src.leaderboard_audit",
    "--project", root, "--replay",
    "--submission-run", f"{root}/leaderboard/e1-stage2-v1",
    "--output", f"{root}/leaderboard/replay-audits/e1-validation-replay-v1",
], check=True)
```

本機唯讀工具包為 `_inbox/e1-validation-replay-v1.zip`。解壓至 Colab SSD，安裝其中的 `requirements.txt`，即可使用 T4 Runtime 執行。獨立驗證輸出回執可執行 `python -m src.leaderboard_audit --verify-run /content/drive/MyDrive/RSNA_Project/leaderboard/replay-audits/e1-validation-replay-v1`。該指令使用 CPU，核對 `replay_summary.json` 的 SHA-256 和大小、固定條件及比較筆數。目錄已存在時另取新 Run 名稱。

`SUCCESS` 需要兩種門檻下的三組逐圖比較全部同序一致、準備圖像素與 PredictionString 一致，且已提交 CSV 回執通過。`PARTIAL` 表示尚未執行重播、未提供提交回執，或差異僅為同一組框重新排序、同序框在明列的數值容差內、或最終序列化有差異。`FAILED_EQUIVALENCE` 表示像素、框數或框值超出核對條件，彙總照常保存。原件驗證或執行錯誤時程式中止。DICOM 集合 SHA-256 採固定切分順序先逐檔取二進位 SHA-256，再對串接摘要取一次 SHA-256，用來辨識本次讀到的來源。

工具讀取 Drive 上原始 E1 Evaluation、固定切分、Stage 2 raw DICOM、快取 ZIP／sidecar、`run_config.json` 及正式權重；提交 receipt 選項會另外核對實際 CSV SHA-256、權重、操作點及提交來源程式。若先驗證 Validation，暫可省略 `--submission-run`，此時 `submitted_csv` 顯示 null。正式 Evaluation 若採 ZIP 匯出，可再加 `--archive` 與 `--receipt`。只算取整影響時，去掉 `--replay`；使用 ZIP 模式亦可省略 Drive 參數。

GPU 模式僅暫存已核對的 Dataset ZIP 及 Validation PNG，在同一 Runtime 對 5,337 張 Validation 分別執行 PNG 與 DICOM 兩條推論。三組對照分別統計候選集與 >0.10 操作點的逐圖、逐框結果，包含完全同序、僅順序不同、同序數值容差（confidence 1e−5、座標 0.01 原圖像素）、框數差與超容差框差；另核對準備圖像素及最終 PredictionString。報告只輸出彙總。驗收時需逐類查看差異數。像素一致但兩個即時路徑同時偏離正式存檔時，優先核對歷史與現行執行環境；有差異時保留原結果及 Audit 狀態。全程保留凍結設定，程式不會寫回正式研究產物。

## 有依據的後續方向

1. 先完成三方重播與提交回執核對。若出現差異，先定位在原生像素、快取、框座標、序列化或 GPU 環境，再解讀外部結果。
2. 提升 Recall 應優先針對內部可量化的漏檢。原固定操作點有 **355 張陽性影像完全無預測**、**143 張有預測但無 TP**，兩種失敗可能需要不同改善方法。按同一固定門檻與保留資料，分別檢驗有無候選與定位品質。
3. 延續 E4 的誤報／漏檢取捨，後續背景抑制可用獨立校準與保留集審查，同步要求 Recall 下限與 RSNA 式 AP。以 [E4 正式誤差證據](../results/E4/error-analysis.md) 為依據，固定 Kaggle 操作點及提交紀錄，避免用 Hidden Test 回饋選參數。
