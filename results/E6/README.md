# E6｜第一階段有效元件篩選

本頁是 E6 篩選階段的歷史結果。最終研究與外部評估已結案；各子實驗判定見[完整總表](../../docs/experiment-matrix.md#e6-子實驗與結案)，歷史最終方案見[結案](final-model-closure.md)。

**篩選完成。建議保留原單模型，不進入正式融合試驗。** Soft-NMS A 仍是 Balanced Research Best，B 是 Score-oriented／Exploratory AP Best 與 Private Best，E5-F2 是 Public Best，Learned Quality 0.05 維持 Research Value。既有角色分開保存，外部分數未參與本輪篩選。

Run `e6-phase1-calibration-v1`，基於 E7 驗收 commit `a8191270de00a393dc4187433313a88fa43b561f`。固定 E3 Calibration **2,668 張、957 GT**，E1／E2 各 **47,884／50,432** 個浮點候選。沿用原 E1、E2、A/B、E5-B 及 Learned Quality 凍結來源，八個 RSNA-style IoU 計分與診斷一對一 IoU ≥0.50 分開。E2 E3 Phase 2 Calibration NMS 0.70 的 checkpoint、成員 SHA-256、順序、同圖 GT／分組、固定條件及既有 E3 TP／FP／FN、背景 FP 已核對。E1/A/B 亦精確對帳。只讀 Calibration 逐框及對齊的 E5 分數，固定切分 ID 僅用於隔離檢查。未重做 E7 三權重歸因。 [機器可讀摘要](phase1-summary.json) · [程式與 CLI](phase1.py) · [前階段驗收](../E7/round2/e1-transfer-complement-acceptance.md)

| 方向 | 改善空間與可取得訊號 | 抵銷、成本與決策 |
|---|---|---|
| **A · B × Learned Quality** | 唯一固定權重 0.05 搬至 B。7 個新增 GT、1 個失去，Small +1。新增 GT 均為新入場，與 B 的 A-only 救援不同 | AP 0.216492 → 0.216340，背景 FP +24、重複 FP −2，對 A 或 B 均為 Research Value。單 detector 成本低，當前排除 |
| **B · A-only 差異框** | 208 框有 21 個真命中。GT Oracle 對 B AP +0.003350、Small +11。用原信心、衰減後分數、品質、E5、幾何及候選重疊的單變量區分有限 | 最貼近已知 Small 損失，仍缺可靠選框。Oracle 上述特定反事實低於 Conditional AP +0.005，Small +3.26 pp 即使有空間也尚未證實可部署。作條件式方向，現階段停止 |
| **C · E2 局部能力** | E2 分別對 E1/A/B 有 **35／43／58** 個獨有命中。GT 理想加回對 A/B AP **+0.011345／+0.013495**。固定交叉重疊呈現大量誤報，未找到可部署訊號 | CPU 封存已齊，雙模型增加推論與部署成本。Oracle 達成本效益目標不代表可實現。暫停投入，保留研究價值 |
| **D · E4-HNM 選擇性救援** | E4-H 對 E1 獨有 89 GT、33 Small 已有直接 Calibration 證據。相同機制需要獨有框辨識 | 既有並集／加權／WBF 失利，無新增獨立區分訊號。保留元件歸因，不重開試驗 |

## 單模型診斷

B × 品質固定 (q_i=0.95s_i+0.05r_i)。以 (q_i>0.10) 入場，完全沿用 B 原有的 Linear Soft-NMS (IoU>0.50) 衰減與嚴格最終 (>0.10)，平手按原索引。此為一次固定診斷，未調權重或門檻。B 457/680/500 TP/FP/FN，加入品質後 463/707/494。整體 Recall +0.627 pp，Small 從 56/337 至 57/337（+0.297 pp），Precision 40.19% → 39.57%。多留 41 框、移除 8 框，41 個新增框中 **0 個**屬 A-only。新增 GT 共 7 個，A 均未命中。A 與 B 方向都在處理 Recall 損失，但本次固定轉移實際救援的是不同候選集合，無法將兩種效益相加推為整合增益。

A-only 是同一 E1 候選索引在 A 末端保留、在 B 過濾者。實際驗證 B 每圖逐框等於 A 終值 (>0.10) 子序列。171 張影像的 208 框分成 **TP 21、背景 FP 43、Duplicate FP 100、Localization FP 38、其他 FP 6**。21 個 TP 為 A 命中、B 未命中的 GT。B 加回這 21 框的 GT Oracle 使用 A 原終值及索引，保留 B，重新配對和計分。AP **0.219842**，TP/FP/FN **478／680／479**。部分改善來自較佳的配對與分母取捨，不能從淨 TP 直接推算 AP。

A-only 的描述性 AUC（原方向）為原信心 **0.394**、衰減後信心 **0.435**、品質 **0.560**、E5 **0.501**、B 最大 IoU **0.406**、E2 最大 IoU **0.415**、面積 **0.330**、長寬比 **0.610**、鄰居數 **0.471**。以正向長寬比取得分類 AP **0.170**，對照群正例比例 **0.101**。較小面積的訊號方向屬事後描述。這些同一分割的單變量結果沒有支持可部署的固定門檻，也未嘗試學習組合。E2 確有空間重疊，但固定 (IoU≥0.50) 支持 **21/21** 個真命中及 **185/187** 個其他候選，難以幫助選擇。

## E2 Calibration 與額外部署成本

| 同一 Calibration 方法 | RSNA-style AP | TP／FP／FN | Background／Duplicate FP | Recall／Precision | Small TP |
|---|---:|---|---|---|---:|
| E1 | 0.176668 | 489／1065／468 | 460／236 | 51.10%／31.47% | 73 |
| A | 0.194293 | 478／867／479 | 414／136 | 49.95%／35.54% | 67 |
| B | 0.216492 | 457／680／500 | 371／36 | 47.75%／40.19% | 56 |
| E2 | 0.180554 | 483／958／474 | 406／214 | 50.47%／33.52% | 73 |
| E1＋E2 GT Oracle | 0.186709 | 524／1065／433 | 460／236 | 54.75%／32.98% | 86 |
| A＋E2 GT Oracle | 0.205638 | 521／867／436 | 414／136 | 54.44%／37.54% | 85 |
| B＋E2 GT Oracle | 0.229986 | 515／680／442 | 371／36 | 53.81%／43.10% | 80 |

E2 相對 E1、A、B 的同圖新增／失去 GT 為 **35／41、43／38、58／32**，其中新增 Small **13／18／24**。E2 較 E1／A 少背景 FP **54／8**，較 B 多 **35**。以上為 Calibration 對照，未以既有完整 Validation 數字代替。

Oracle 只保留由 E2 匹配且基準漏掉的 GT 對應框，沿用原 E2 分數、使用獨立候選索引，維持基準輸出並重新配對。無 GT 時無法排除其餘候選。以 B 為例，E2 的 58 個獨有命中有 **38** 個仍與 B 某框 IoU ≥0.50，同一條重疊規則也支持 **339 個 E2 背景 FP**。把「跨模無直接支持」定義為最大 B IoU <0.50 後，20 個救援框與 128 個其他框的 E2 Confidence AUC **0.486**、E1 完整候選最大重疊 AUC **0.545**、面積 **0.577**。弱訊號不足以靠既有單一規則實現 Oracle 的增益。

本輪分析重用兩模型現有封存，**新增 GPU 成本為零**。若未來部署 E2，需要第二模型每圖推論。E2 歷史 T4 原生 forward-only 為 **6.04 ms/張**。E3 E2 Calibration 封存記錄 **48.59 秒／2,668 張**（含 I/O 及流程開銷，非雙模型延遲量測）。E2 權重約 **22.50 MB**，此 Calibration 候選 JSONL 約 **5.43 MB**。雙模型同時載入的 VRAM／峰值延遲尚未實測，歷史 E2 訓練峰值不能用作部署預測。E4-H 替換或雙載入的確切部署記憶體同樣缺配對量測。 [E2 容量與時間來源](../E2/capacity_comparison.csv)

## 最終整合協議與停點

- **Balanced 主線直接沿用 A。** E1 YOLOv8n 的既有單模型，已驗證 NMS 0.70 封存與原生浮點框。保留 (s>0.10) 入場，以原索引決勝，依原 Soft-NMS 契約 (s_j\leftarrow s_j(1-IoU))（僅 (IoU>0.50)），終值嚴格 (>0.05) 輸出。B 保留同流程的終值 (>0.10) 歷史對照，維持探索及 Private Best 身分，不採用它的 Small Recall 例外作通用規則。
- **保留已完成的最小消融。** 直接引用同切分的 E1 原輸出、R1 重疊抑制、A、B、A＋既有 Learned Quality 與本次診斷的 B＋既有 Learned Quality。報告分列 AP、Small、整體 Recall、背景／重複 FP 及 CPU／部署成本。A、B 或 R1 的已驗證元件不互相疊加；本輪無第二個符合納入條件的元件。
- **有條件的唯一優先方向。** 若未來有直接、隔離且可重現的 A-only 區分證據，才提出單模型選擇性復原。先照 A 取同索引與終值，再建立 B 子集。只對 (A\setminus B) 使用事前固定且無 GT 的候選判定，通過才連同 B 輸出，依終值／原索引排序並重新配對。對照 A、B 及至多一個選擇性設定，以 A 為平衡基準，B 描述性檢查。此輪未確定篩選訊號或參數。E2／E4-H 目前沒有值得核准的獨立備選。
- **成功與停止。** 完整 Go 沿用 AP 增益、整體 Recall 下降 ≤1 pp、Small 下降 ≤2 pp，及 Small 命中、背景或 Duplicate 優勢至少一項。Conditional 沿用原 +0.005 AP／誤報路徑及 +3 pp Small 互補路徑與風險上限，不修改原規則。若為 E2／E4-H，多模型還須有可部署訊號與實質收益，至少 +0.005 AP 潛力、理想 +0.010，或原 Small 互補門檻。若只見 Oracle／弱訊號或代價抵銷，停止追加。正式 Holdout／Bootstrap、Freeze 與提交均未啟動。
- **時間與資料缺口。** CPU worker **5.77 秒**、監控壁鐘 **37.5 秒**、退出碼 **0**。監控記錄一次 heartbeat、各階段與影像／候選數、資源及私有串流日誌，載入初期正確標示工作量未知。現有來源可複驗本輪，未驗證配對部署延遲與代理逐框分布。若採本建議，後續只需研究者核准最終基準、完成引用既有證據的消融表、重現清單與結案文件，估 **20–40 分鐘**，另保留最後兩小時。兩次自主提交額度均保留。A/B 的凍結輸出已有外部結果，重複提交不會新增可比較證據。

重現參數可由 `python -m results.E6.phase1 --help` 查詢，使用 `src.execution_monitor` 包裝，只向指定的全新私有輸出路徑寫入彙總。增量驗收含 **3 項 E6 合成測試、32 項 E7 回歸、4 項共用監控測試**。核對三份既有 Freeze、九組八門檻 AP 與 TP／FN 對帳，公開摘要無影像 ID 或逐框資料。本階段沿用現有視覺化和比較表。

- E6 P1 Calibration 已完成（Research Value），兩組均救回 15 個 GT，定點選擇沒有淨新增命中。P2 待核准。 [正式結果](p1-calibration.md)

- P2 Calibration ???No-Go??????P1 ?? Research Value?? 5?6 ?????? [????](p2-calibration.md)

- 正式 E1 TTA 已完成 CPU 評分與 CSV 驗收，維持 Research Value，第 6 次建議保留。 [報告與圖表](tta-external-results.md)

- E6 背景 FP 逐影像 AP 歸因完成，新增影像介入方案待審。 [正式診斷與比較圖](background-ap-diagnostic.md)

- [Research Insights 與 Discussion](../../docs/research-insights.md)

- 固定 E5-B 選擇性背景抑制完成 Calibration，ΔAP +0.000587，未達 +0.005 門檻，判定 FAIL 且不啟動 Holdout。 [正式結果與圖表](e5-background-gate-calibration.md)
