# E7 路線 B｜v1.2 Train-only Pilot 驗收

**Train-only Gate：Go，僅可提出轉移驗證申請。** 全特徵 LR 提高候選 AP，且固定操作點的整體和 Small Recall 均改善；背景 FP 同時增加。尚未取得 E1 轉移、正式 Holdout 或外部驗證結果。Soft-NMS A 仍為 Balanced Research Best，B 仍為探索 AP 與 Private Best，Public Best 仍為 E5-F2。

## 證據驗收

| 項目 | 驗收 |
|---|---|
| ZIP／版本 | **PASS，本機直接驗證**。12 個預期唯一成員、CRC、必要成員 SHA-256 及位元組數通過。ZIP SHA-256 `d2f06c0c4b40c768db3e56bc2f094a4f8e92f962bfe3e02fbb65771b5dfa575e`。比對原 Commit `2aa025e316f8caf8f3301e72f42661b606ea3ff8` 的實作及設定。 |
| 角色／隔離 | **PASS，計畫已重現**。本機正式 Train CSV 重建四組互斥角色，序列化私有角色清單的 SHA-256 與 Colab 逐位元一致。四角色分別 15,370／1,708／3,202／1,067。正式 split、標註、來源及 quality-fit 訓練 digest 在回執中相符。實際 GPU loader 的 ID 原始日誌未附，執行隔離由工具檢查與回執支持。 |
| Detector／Checkpoint | **PASS，回執及算術核對**。五輪 mAP50–95：0.00583、0.02722、0.07639、0.11517、0.11746。Epoch 5 符合最高值、同分最早規則，兩組候選都指向相同 epoch 5 checkpoint digest。Checkpoint 原件未附，內容未獨立重雜湊。 |
| 候選與續跑 | **回執一致，逐批 INCONCLUSIVE**。依固定 batch 16，3,202／1,067 張應有 201／67 批，與研究者回報一致。兩組候選 Manifest 相互連結，設定、角色、checkpoint、座標與執行環境吻合。逐批文件未附，無法獨立證明續跑沒有重複、遺漏及順序偏差。 |
| 品質模型 | **PASS，回執與係數檔**。兩臂權重 JSON、特徵順序、係數、fit 封存 Manifest 與設定 digest 相符。Colab 完成係數分數重現；本機沒有逐框特徵／dev 原件，無法重算原始 AP 或逐 GT 配對。 |

候選設定中名為 `roles_sha256` 的欄位依 v1.2 實作內涵指向 **plan receipt** 的雜湊；真實角色清單雜湊由該 receipt 的 `private_roles_sha256` 單獨驗證。研究者回報中斷發生於候選及批次回執已寫出後，後續完成封裝與下載。下載時 `files` 名稱遮蔽由重新匯入解決，回傳包通過現有回執驗證。

如需逐框、逐批獨立重核，只需從私有 `RSNA_Project/E7/learned-quality/e7-quality-pilot-v1.2/` 補 `quality_{fit,dev}/predictions.jsonl`、兩組 `prediction_batches/`、`candidate_gpu_budget.json`、`detector/epoch-05.{pt,json}`，必要時補 Colab 串流／loader 日誌與 `preflight.json`。无需重訓或重推論。 [驗收 JSON](quality-pilot-acceptance.json)

## 候選品質閘門

| 指標 | Quality fit | Quality dev |
|---|---:|---:|
| 影像／候選框 | 3,202／68,830 | 1,067／22,599 |
| TP／FP 標籤 | 1,055／67,775 | 360／22,239 |
| TP／FP 比例 | 1.53%／98.47% | 1.59%／98.41% |
| Background FP／Duplicate FP | 37,526／5,242 | 11,718／1,770 |
| Localization FP | N/A | N/A |
| Small GT 與 Candidate Coverage | 400，307／400 = 76.75% | 145，121／145 = 83.45% |
| Medium GT 與 Candidate Coverage | 365，356／365 = 97.53% | 119，114／119 = 95.80% |
| Large GT 與 Candidate Coverage | 394，392／394 = 99.49% | 125，125／125 = 100.00% |
| Confidence P05／中位數／P95 | 0.00109／0.00286／0.03548 | 0.00109／0.00289／0.03583 |
| 既定 TP、FP、Small GT 與 Small Coverage 閘門 | **全數 PASS** | **全數 PASS** |

Coverage 以任一候選 IoU ≥0.50 計算，與一對一 TP 和固定操作點 Recall 分母不同。陽性影像候選的最大 GT IoU 中位數約 0.310／0.305。定位失敗的 FP 子類別未在彙總中獨立輸出；不能用扣除背景與重複框後的剩餘量替代。 [各尺度覆蓋圖](pilot-coverage.svg)

## Train-only quality-dev 三組比較

候選 Precision／Recall／F1 使用已保存的嚴格 >0.50 診斷門檻。固定操作點使用代理 A 的 Soft-NMS 規則，LR 臂使用固定 blend 0.10。

| 指標 | Proxy A／原 Confidence | Confidence-only LR | Full-features LR |
|---|---:|---:|---:|
| Candidate AP | 0.281406 | 0.281406 | **0.336542** |
| Candidate ROC-AUC | 0.898784 | 0.898784 | **0.917930** |
| Candidate Precision／Recall／F1 | 0%／0%／0.0000 | 59.34%／15.00%／0.2395 | 65.93%／16.67%／0.2661 |
| 操作點 Precision／Recall／F1 | 47.14%／25.45%／0.3306 | 46.26%／25.45%／0.3284 | 43.62%／27.25%／0.3354 |
| 操作點 Small Recall | 3／145（2.07%） | 3／145（2.07%） | 5／145（3.45%） |
| 操作點 TP／FP／FN | 99／111／290 | 99／115／290 | 106／137／283 |
| 操作點背景 FP／重複 FP | 41／15 | 41／19 | 55／14 |
| 重新排序影像／首位原標籤 TP | 0／137 | 0／137 | 724／138 |
| 相較 Proxy A 新增／失去 GT | — | 0／0 | 7／0 |

全特徵 Candidate AP 較 confidence-only **+0.055136**（約 +19.59%），整體 Recall **+1.799 pp**、Small Recall **+1.379 pp**，皆符合原閘門。正式固定操作點的 Medium／Large Recall 或新增 TP 分配未隨 ZIP 匯出，只有兩者合計淨增 5 TP 可由表推得。Localization FP 為 N/A。操作點 FP 增 26，含背景 FP +14，重複 FP −1。這支持候選資訊能改善排序及回收命中，背景誤報代價仍需要轉移驗證。

標準化係數中，較高分鄰居數 **−2.993** 最強，同圖總鄰居數 **+0.575**，最大重疊 **+0.227**，衰減後信心 **+0.173**、衰減損失 **−0.154**、原信心 **+0.098**。結果與區分主候選和重複候選的假設相容。特徵彼此相關，並受配標順序影響，係數無法單獨證明機制。Candidate AP 是逐候選分類量，YOLO mAP50–95 是 detector-dev 選模量，本次無正式 RSNA-style AP。 [學習曲線](pilot-map-learning.svg) · [品質取捨](pilot-quality-tradeoff.svg)

## 耗時、預算及建議

Detector **1,139.921 秒**，候選 GPU budget 回執值 **77.259 秒**，相合約 **20.29 分鐘**；相對 90 分鐘記帳上限約餘 **69.71 分鐘**，不包含 staging、Smoke、CPU，也不代表可自動延長正式 Pilot。峰值 GPU 配置 **2,220,250,624 bytes（2.07 GiB）**。品質 CPU **6.403 秒**。研究者回報 Smoke 壁鐘約 50.6 秒、封裝約 0.3 秒；ZIP 的 Smoke 計時僅記 detector 20.353 秒與測試推論 0.325 秒，口徑不同。自主 Kaggle 提交額度仍餘 2 次，最後兩小時結案預留維持。

待另授權後，優先用**既有 E1 Calibration 候選**做 CPU 轉移，無需 GPU 或重訓。先核對私有合格模型參數、候選特徵契約及分布差異。代理 detector 最終 mAP50–95 為 0.11746，訓練長度、分數、定位能力與 E1 不同。僅比較原定 **0.05／0.10／0.15**，主要對照 Soft-NMS A，B 為描述性；依既定 Go／Conditional 閘門最多產生一個 Freeze。來源或移轉不合格即停；暫估 CPU **5～15 分鐘**，未實測。後續 Holdout 與 Kaggle 均須分別核准。本研究未啟動 Transfer。
