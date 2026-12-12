# E7 歷史決策回顧與四級研究資格

本頁保留 E7 當時的候選排名、預算與規則沿革。現行自主額度已用 8／8，後續 E6 的原判定及外部例外見[現行決策導覽](../../docs/E3-E6-research-decision-review.md#現行決策導覽)。

**結案更新。** 下方保留 280 筆歷史回顧及規則生效時的研究背景。B 的一次性例外已用於固定 Holdout 與 Kaggle 提交，Private 0.13407，Small Recall 風險及 No-Go 保留。A 為 Balanced Best。路線 A 已結案，自主預算餘 2 次。 [正式結案](round2/soft-nms-closure.md)

**2026-12-09 生效更新。** 研究者已核准以下四級制度及原量化提案，自本次授權起生效。下方「待確認」是歷史提案狀態。另逐次授權 0.100 於本次雙候選 Holdout 作探索例外：Small Recall 的 −3.56 pp 超過通用 2 pp 上限，仍保留歷史 No-Go。通用上限維持。 [鎖定協議](round2/soft_nms_dual_protocol.json) · [例外 Freeze](round2/soft_nms_score_freeze.json)

回顧基準 `09a89f33280eb39a8bdcf7b4f5dc0012170ef521`。2026-12-09 起採用四級標籤整理研究資格。量化申請門檻仍待研究者確認，確認後才可對新試驗生效。本次制度修正源於已觀察的 Soft-NMS Calibration 取捨，屬事後探索。歷史結果、判定與 Freeze 仍按當時協議解讀。

## 決策制度

| 等級 | 定義與處置 |
|---|---|
| Go | 通過原完整條件。E7-R2 維持 AP 高於基準、整體 Recall 降幅不超過 1 pp，且至少一項背景 FP、重複 FP 或 Small TP 改善。 |
| Conditional Go | AP 或互補性存在實質證據，輔助指標有明確取捨。可保留研究資格，提出有上限的修正或一次獨立驗證申請。 |
| Research Value | 可解釋的局部效益，保存結果及可重用證據。部署、最佳模型與正式驗證資格須有額外證據。 |
| No-Go | 原比較問題缺少足夠收益，停止投入該設定或方法。 |

患者隔離、來源可驗證、評分一致及固定資料切分是必要前提。資格不改變 Research Best，也不授權 Holdout、GPU 或 Kaggle。原 Soft-NMS 的正式 No-Go 維持，另記 0.70 Linear 為 **Conditional Go（歷史探索資格）**。其唯一修正機會已用於最後一次門檻比較。後續僅保留已取得完整 Calibration Go 的 0.050 Freeze 待審。

### 量化條件式驗證提案，待確認

1. 先固定相同 Calibration、基準、評分與統計口徑。整體 Recall 最多下降 **3 pp**、Small Recall 最多下降 **2 pp**、Medium 與 Large 各最多下降 **5 pp**。一併記錄各組 GT 數、Recall 與新增／失去命中。超出任一上限的候選只保留為研究證據。
2. 在風險上限內，符合以下一條才可提出申請。AP 路徑要求 **ΔAP ≥ +0.005**，且背景或重複 FP 至少降低 **5%**。互補路徑要求 **Small Recall ≥ +3 pp**、**ΔAP ≥ −0.002**，且背景 FP 增幅至多 **5%**。二者均用同一基準與分母。Precision、F1 與其他錯誤分層同步報告，不用單一 AP 掩蓋漏檢。
3. 新試驗須先選一個路徑、凍結最多五個額外設定與時間預算，並取得同意。優先完整 Go。沒有完整 Go 時，AP 路徑按 AP、Small Recall、較少背景 FP 排序，互補路徑按 Small Recall、AP、較少背景 FP 排序，仍同分採預存順序。僅提交一個凍結候選申請正式驗證。
4. 沒有合格候選、完整性失敗、預登記組數或時間用完，即停止。已完成的 Soft-NMS 搜尋維持結案。若核准條件式 Holdout，僅進行一次凍結比較，報告 AP 差、分組 Recall、各類 FP 與既有流程要求的配對不確定性。若增益消失或觸及風險上限，停止該候選的後續投入，禁止回搜。此提案的風險上限用於研究申請；完整 Go 的 1 pp 不變。

按上述尚未生效的量化提案，原 0.70 Linear 的 Small Recall 由 68/337 降至 56/337（−3.56 pp），即使 AP 增加 0.024678，也不能直接申請驗證。歷史 Conditional Go 表達可以解釋且值得一次有限修正的取捨。

## 歷史決策逐組回顧

逐設定的已保存數值與 Pareto 標籤見 CSV。下表重新評估的是下一步研究資格，原判定按原始結果保持。 [逐設定 CSV](decision_frontiers.csv)

| 研究／假設 | 原結果與原決策 | 新版資格、機會與成本風險 |
|---|---|---|
| E0 歷史、E0-Rerun／建立基準 | 歷史 Kaggle Private 0.11762，重跑 0.10323。歷史帳號分數證據較弱，訓練與切分來源有差 | Research Value。保留可重現基準，無充分理由重訓追歷史分數。 |
| E1／延長訓練 | 原比較支持 30 epochs 做基準。共同 Holdout AP 0.191981，歷史 Private 0.12297 | Go，已驗證對照。重用，無新增訓練需求。 |
| E2／容量可能改善 | Native mAP 略升，共同 Holdout AP 0.186114，Private 0.11872；Public 0.08293 高於 E1 | Research Value。不同資料切分的順位有變，維持容量消融，不擴大模型。 |
| E3 Confidence／固定 Recall 下壓背景 FP | 兩模型各 51 個候選。未選點包含低檻高 Recall 多 FP、高檻反向。正式保留 0.10 | Research Value。來源 CSV 無可比 AP 或 Small Recall，不能從診斷前緣推斷競賽收益。 |
| E3 NMS／減少誤報 | 兩模型各四點，選 0.70。0.80 多命中也增加 FP，0.50／0.60 的召回及誤報取捨未勝正式點 | Research Value。0.80 封存已重用於 E7，無須再推論或做網格。 |
| E4-R／同預算隨機陰性；E4-H／硬陰性 | H 對 R 的內部 AP 有配對改善，H 的 Recall 較低且共同 Holdout AP 0.182594 低於 E1。Private 0.12882 高於 R 的 0.12520 與 E1 回報 0.12297 | R 為 Research Value 對照。H 為 Research Value 的互補元件及路線 B 證據。外部名次反轉值得保留，但測試集真值與官方評分等價仍未確認；H 同時改變難度與跨輪多樣性。 |
| E5 D0/D1／門檻對照 | 凍結後與 E1 相同 | Go，已驗證對照。外部 alias 排除於獨立候選計數。 |
| E5-B／影像級分類器 | Train-only Development 選模已驗收，歷史 ResNet18 來源限制另存。候選 epoch 見訓練曲線與表 | Research Value，已凍結的分類分數可支援特徵假設。ROC-AUC 僅衡量分類，無法直接推論偵測 AP。無重訓需求。 |
| E5-F1／分類硬閘 | Holdout ΔAP −0.000658，95% CI 跨零；Private 0.12259 | Research Value。FP 控制證據可保留，額外分類成本與漏檢代價不足以支持重開硬閘搜尋。 |
| E5-F2／連續分數救援 | Holdout ΔAP −0.007804，95% CI 低於零；救回低分候選同時增加 FP。Public 0.09126 居首，Private 0.12293 | Research Value。Public 優勢值得報告，內部與 Private 未提供一致改善。保留特徵動機，不追 Public 重調。 |
| E5-F3／條件式門檻 | Holdout ΔAP −0.000108，95% CI 跨零。Private 0.12320，Public 與 E1 相同 | Research Value。微小差異和額外分類成本不足以取代 E1。 |
| E6／組合及最小消融 | 待執行。既有單項結果及凍結資料可當對照 | Research Value，保留規劃。等待已有證據的元件及明確交互作用假設。 |
| S1／定位與低信心漏檢 | 839/902 FN 有診斷性低信心 IoU ≥0.50 候選，Small Recall 約 23.06% | Research Value。支持候選品質研究。候選重疊數不等於可恢復 TP。 |
| S2／全局縮框 | 五倍率中 1.00 的 Calibration AP 最佳，凍結維持原框；0.96 有局部 Small 收益 | 未選倍率 No-Go。少數 Small 改善保留為 Research Value 的診斷，不重開倍率搜尋。 |
| S3／Oracle 與互補性 | E4-H 單測獨有 89 命中，33 Small；Oracle 依 GT 診斷上限 | Research Value。支持 B 的低信心品質問題。Oracle 不能部署，互補性尚未抵銷融合 FP。 |
| E7-R1／重疊抑制、救援與精修 | 初輪 15 個、精修 9 個；選 0.660，Holdout 0.204820，Private 0.13029 | Go，維持 Research Best 與 Private Best。其他精修值及救援只留局部取捨證據，無須回搜。 |
| E7-R2 A／將抑制轉移 E4-H | 0.66 相較 E4-H AP +0.012720，Recall −1.36 pp。0.60 的 AP 0.186071 仍低於 R1 | Research Value，可能被單項門檻低估。仍有對照差異，留作 B 設計證據，暫不開新 A 搜尋。此處 A 指融合試驗臂。 |
| E7-R2 B／一致性加權與並集 | 正加成未增 TP 卻增 FP；並集相較 R1 新增 97 個命中但 AP 0.100837 | 固定方案 No-Go。保留並集作候選診斷，無須擴展權重網格。 |
| E7-R2 C／WBF | 最佳臂相較 R1 新增 94、失去 1 個 GT，Small TP 68→104；背景 FP 431→884，AP 0.157216 | 固定方案 No-Go。定位與互補證據屬 Research Value，供 B 設計，禁止用前緣身分掩蓋 FP。 |
| E7-R2 Soft-NMS／衰減重複候選 | 原四組未過 1 pp。0.70 Linear AP 0.216492、背景 FP 371，Recall −2.51 pp | 原 0.70 Linear 為事後 Conditional Go，已完成一次有限修正。其餘原點只保留 Research Value。 |
| E7-R2 最終 Soft-NMS | 0.050 唯一完整 Go；AP +0.002479、Recall −0.313 pp、Small TP −1、背景及重複 FP 各 −17 | Go（Calibration），只驗證已凍結設定。其他新增點保留 Research Value，搜尋已停止。 |
| E7-R3、完整 Pre-NMS、TTA、高解析度、ROI CNN | 條件式或暫緩；缺正向小樣本證據、隔離來源或預算 | Research Value 僅作假設。當前無 GPU、訓練或新實驗授權。 |
| External Evaluation | 共同比較及官方成績回執已保存。E5-F2 Public 居首、E7-R1 Private 居首 | Research Value。依不同分區分開解讀，將結果用於機制假設而非門檻搜尋。 |

來源：[實驗總表](../../docs/experiment-matrix.md) · [E4 比較](../E4/comparison.csv) · [E5 Bootstrap](../E5/holdout/bootstrap_summary.csv) · [E7-R2](round2/README.md) · [最終 Soft-NMS](round2/soft-nms-final.md) · [外部評估](../external/README.md)

## Pareto 與可比界線

同組內最大化 AP、Recall、Small Recall、Precision、F1（依可用欄位），最小化背景及重複 FP。某列至少一軸嚴格較佳且其餘不差才支配另一列，相同向量並列。各協議實際採用軸見 CSV 欄位及程式。缺欄位不填零。全 Validation、Calibration、Holdout、Public、Private 分開。E0/E2 native mAP 與 E5-B 訓練 epoch 使用各自協議，無法併入偵測策略前緣。S1/S3 為診斷，E6/E7-R3 無正式方法結果。

| 協議 | 前緣／候選 |
|---|---|
| E3 Confidence Calibration | E1 50/51，E2 49/51 |
| E3 NMS Calibration／兩階段 Holdout | 兩模型各 4/4；各 Holdout 的基準與選定點並列 |
| E4 Full Validation | 4/4，以共同內部 AP 與診斷軸衡量 |
| E5 Calibration／Holdout | 44/61、5/5（含同結果 D0/D1） |
| S2 Calibration／Holdout | 5/5、2/2（Holdout 為相同設定） |
| E7-R1 初輪／精修 Calibration／Holdout | 11/15、8/9、2/2 |
| E7-R2 融合／原 Soft-NMS／最終修正 Calibration | 11/17、6/7、7/7 |
| 共同 Holdout，僅具足夠證據的 AP | 1/8，E7-R1 0.204820 |
| Kaggle Public／Private，各分開單軸 | Public 1/10，E5-F2 0.09126；Private 1/10，E7-R1 0.13029 |

前緣可能很寬，例如最終 Soft-NMS 每降一檻以誤報與 AP 換 Recall。前緣只描述取捨，不衡量配對不確定性、泛化、成本或風險。外部歷史回報的證據強度依原驗收紀錄，已證實 alias 不重複計入。Official Metric Parity 仍為 INCONCLUSIVE；Holdout 已多次使用，Kaggle 分數已影響研究方向，事後多目標分析有選擇偏差。

## 優先候選與剩餘預算

| 順位／路線 | 保留候選 | 成本、風險與下一個閘門 |
|---|---|---|
| 1／A 候選框後處理 | **已凍結 Linear 0.050** | 有 Calibration Go。先確認私有 Holdout 來源及凍結切分，待獨立授權一次驗證。已有封存時 CPU 約 10～30 分鐘（規劃估計，含驗收及配對分析）。AP 增益小且 Small 有淨損失。 |
| 2／B Learned Candidate Quality | **Train-only Logistic Regression** | E4-H、S1/S3 與 E7 融合提供互補證據。OOF／detector-unseen 來源仍待確認；若已有合法封存，估計 CPU 20～60 分鐘，否則隔離試驗另估 T4 45～90 分鐘。待 A 驗證及資源審查後決定，不使用正式 Calibration/Holdout GT 擬合。 |
| C ROI CNN | 本次不推薦候選 | 需合法 ROI 來源與更多運算；等待 A/B 顯示框級特徵不足且時間允許。 |

維持最多三輪及預留最後兩小時結案。已完成 R1 與 R2（含封存重用及最後操作點修正），第三輪仍為 Conditional。自主 Kaggle 預算已使用 1 次、原則上剩 4 次，平台實際可用量與例外授權另計，本回顧使用 0 次。現有發表資料未保存所有歷史設定的七項指標，缺少逐設定 Small Recall 或外部結果時只保留有來源的軸。 [提交治理](../../docs/leaderboard-submission.md#提交治理與台帳) · [Learned Quality 成本](round2/learned-quality-readiness.md)

在 repo 根目錄用 `python -m results.E7.decision_review` 重現 CSV。此流程只讀公開彙總，無評分器重跑。 [程式](decision_review.py)
