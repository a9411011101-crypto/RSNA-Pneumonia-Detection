# E3～E6 研究決策

## 現行決策導覽

![D：四級研究決策與外部例外](figures/d-research-decisions.svg)

圖 D 的四級判定依[原研究協議](../results/E7/decision-review.md)。各實驗的不同門檻及是否預先設定均以原紀錄為準，B 與 D3 的歷史外部地位另列。

研究模型開發及外部提交已結案。最終歷史外部最佳為 D3，原 Research Value 不變。正式重訓與交付另依 [Notebook 入口](final-notebook.md)。下方舊計畫均以當時授權、分數及額度閱讀。

四級制度保留 **Go、Conditional Go、Research Value、No-Go**。Go 依各次凍結閘門，Conditional Go 只給有條件研究資格，Research Value 保存可解釋的研究線索，No-Go 保留未達門檻證據。資料隔離與來源必要條件獨立驗收。探索若未預設門檻，維持探索標記。 [原決策及 280 筆回顧](../results/E7/decision-review.md)

| 決策索引 | 原問題與判定 | 後續演變與原證據 |
| --- | --- | --- |
| D-E3／E4／E5 | 固定操作點、HNM 與分類融合有各自對照。E3 選回原操作點；局部效益依原切分呈現。 | [各階段實驗索引](experiment-matrix.md) 保留失敗與別名，F2 的 Public 最佳另列。 |
| D-E7-A／B | Calibration 與正式 Holdout 依事前閘門。A 通過 Balanced；B 原 No-Go，Small Recall 護欄未達。 | 一次性探索例外未改原判定。數值、CI 與來源見 [A／B正式 Holdout](../results/E7/round2/soft-nms-dual-holdout.md)（`873886f`）。 |
| D-E7-LQ | Train-only Pilot Go；固定 Transfer 的正式 Holdout AP 小幅增量且 CI 跨零，Research Value。 | [轉移驗收](../results/E7/round2/e1-transfer-holdout.md) 與 [E5 互補停止](../results/E7/round2/e1-transfer-complement-acceptance.md)。 |
| D-E6-P1／TTA | P1 與 TTA T2 保留 Research Value。固定內部評估顯示 P1 相對 B、T2 相對 A 的 Holdout AP 下降。 | 探索性外部提交例外；[P1 Holdout](../results/E6/p1-external-holdout.md)、[TTA 結案](../results/E6/tta-external-closure.md)。P1 實際提前提交的時間順序保留。 |
| D-E6-LOC | 同病灶定位互補成立，方向性選框證據 INCONCLUSIVE。 | [補充更正](../results/E6/tta-localization.md)（`48f53ff`）連回前次早停，維持原歷史紀錄。 |
| D-E6-FE | Shift 與 Small 各依原事前規則未達閘門，Research Value，停止探索。 | [FE 協議](../results/E6/final-exploration-protocol.md)、[實測索引](experiment-matrix.md#e6-子實驗與結案)（`5120ad1`）。FE-SMALL-30 取消。 |
| D-E6-D3 | Calibration 對 T2 固定中心修正 AP +0.001284，配對 CI 見原報告；高 IoU 命中持平且有 GT 流失，Research Value。 | #7 T1 是固定對照；#8 D3 以歷史 Private 0.14161 成為外部最佳。兩案賽後、D3 無獨立 Holdout。[原診斷](../results/E6/tfm01-results.md) · [外部選擇](../results/E6/final-model-closure.md)（`22d4218`）。 |

這些索引 ID 用於目前導覽，原決策日期、門檻與 CI 保存在各來源。

Phase 5＋6 核對重點：A 的 Holdout 下界門檻通過，B 的 Calibration Small Recall −3.56 pp 超出通用 2 pp 護欄。P1 在聯合匯出驗收完成前已提交，第 5 次仍依實際提交記入台帳；第 6 次為 TTA。第 7／8 次先鎖定 T1／D3，合併驗收後，依回執列為第 7／8 次。FE-SMALL 未達 Small 增益、背景 FP 閘門，與 FE-SHIFT 一併依協議停止，延伸 FE-SMALL-30 另由研究者取消。D3 的正向 Calibration AP 區間與高 IoU 持平、既有 TTA 命中流失並存，故 Research Value 保留。 [A／B](../results/E7/round2/soft-nms-dual-holdout.md) · [P1／TTA 聯合協議](../results/E6/exploratory-external-plan.md) · [T1／D3 共同驗收](../results/E6/final-stage2-pair.md) · [FE-SMALL](../results/E6/fe-small-results.md) · [D3 原判定](../results/E6/tfm01-results.md)

## 歷史計畫與決策快照

E6 Phase 1 已完成 Calibration 元件篩選。B 固定加權未改善 AP，A-only 的可判別訊號弱，E2／E4-H 的獨有命中缺乏部署級選擇，建議以 A 作平衡結案、保留 B 為分數導向。 [最新 E6 決策](../results/E6/README.md)

E7 路線 B 的隔離 Pilot 通過 Train-only 開發閘門，後續經唯一 0.05 Freeze 完成 Holdout 與外部驗證，維持 Research Value。E5 在固定 Calibration 的新增命中與新增背景框可分離度不足，當時建議停止追加本輪融合，交接 E6 審查。 [Pilot 結果](../results/E7/round2/quality-pilot-results.md) · [互補性診斷與決策](../results/E7/round2/e1-transfer-complement.md)

路線 B 的單 detector 隔離 Pilot 已取得研究者核准，Colab 工具已準備並待執行。只評估 Train-only dev，完整 Go／Research Value／No-Go 依固定閘門；E1 Calibration、Holdout 與 Kaggle 另待授權。 [Pilot 手冊](../results/E7/round2/learned-quality-pilot-runbook.md)

路線 B 已保存單 detector Train-only 隔離方案、A 為主要基準、三個重評分權重與轉移閘門。CPU 合成階段及私有分割準備已實作，正式執行仍待授權。 [準備協議](../results/E7/round2/learned-quality-preparation.md)

四級制度與量化門檻於 2026-12-09 經核准生效。0.050 已通過 Balanced 更新條件，0.100 為一次性探索例外。 [正式驗收](../results/E7/round2/soft-nms-dual-holdout.md)

A 的 Balanced 外部表現與 B 的競賽分數取捨均已驗證至截圖證據層級。一次性例外已用畢。 [外部回執](../results/E7/round2/soft_nms_external_receipt.json)

四級量化制度已生效，原完整 Go 的 Recall 1 pp 與 Conditional 的 Small Recall 2 pp 維持。路線 A 已結案，B 的一次性例外已用畢。 [結案紀錄](../results/E7/round2/soft-nms-closure.md)

E7 路線 A 的 Soft-NMS 操作點搜尋已結束。唯一通過原 Recall 約束與 Go 規則的最終門檻 0.050 已凍結，待授權正式驗證。既有 R2 融合及原操作點 No-Go 結論保留，Learned Candidate Quality 仍需隔離候選來源。 [決策與 Freeze](../results/E7/round2/soft-nms-final.md)

Balanced Research Best 為 A（0.210057），Score-oriented AP 與 Private Best 為 B（0.225822／0.13407），Public Best 為 E5-F2（0.09126）。自主預算共 6 次，已用 4 次。Learned Quality 的 Private 0.13177 為第二高，維持 Research Value，外部分數建立凍結方法的比較基準。 [外部驗證](../results/E7/round2/e1-transfer-external.md) · [結案紀錄](../results/E7/round2/soft-nms-closure.md)

## Plan B 執行更新

研究者已開放分級自主執行。以 8～12 小時為整體目標，最多三輪、預留最後兩小時，Level C 高成本運算與 Kaggle 官方提交仍需研究者確認。E1 Calibration 的 Oracle／S3 與兩階段規則搜尋完成。凍結重疊抑制提升 Holdout AP 至 0.204820，整體 Recall 損失在 1 個百分點內。E4-H 互補性待 Drive 原件核對，學習式品質模型需隔離的 Train-only 候選。E6 先保留單項消融證據，證據增加後再考慮組合。下文保留先前規劃。 [S3](../results/S3/README.md) · [凍結比較與限制](../results/E7/round1/README.md)

## E5 結案更新

E5-D 的 F3 校準 AP 優勢未維持，正式 Holdout 的差異為 −0.000108 且配對區間跨零。F2 可回收特定低信心候選但 FP 增加。下一階段預設保留 E1，E4 取樣機制拆解與候選品質辨識仍為待審研究，E6 未執行。 [E5-D 證據](../results/E5/README.md#e5-dcompleted正式內部-holdout) · [E6 最小矩陣](../experiments/E6.md#e5-結案後的待審最小矩陣)

## Research Roadmap v2

以 `bcd940940caa29b9014882a77abcab876d6a8891` 為證據基準。E0～E6 的正式實驗名稱與主軸沿用原計畫。下列 RQ 是現行路線圖的索引，整理各組原有問題、補入 S1／S2 與外部驗證議題。原始實驗假設保留在個別紀錄，E5／E6 新假設形成於觀察 S1／S2 之後。E5 已完成內部驗證，E6 維持待審。課程階段報告主線到 E4，Repository 另保存已完成的 S1／S2。 [正式實驗總表](experiment-matrix.md) · [報告素材](report-guide.md)

### 研究問題與證據

下表保留 Roadmap v2 的六項問題及當時假設。本次研究共識採用下方四項核心問題與編號對照。 [Final Research Scope](#final-research-scope)

| 問題 | 已有實驗證據 | 下一個可驗證的問題 |
| --- | --- | --- |
| **RQ1 訓練策略與模型規模如何影響偵測？** | E0 建立 YOLOv8n 基準。E1 在同切分與模型下延長訓練，mAP 與 Recall 上升，FP 也上升。E2 固定 30 輪、影像尺寸與切分，v8s 的原生 mAP 略升但固定診斷 Recall 下降，成本較高。 | 以 E1 作低成本參照。E0 歷史切分仍未與重現版對齊，E1 時長和排程一起變動。單次 seed 的比較無法分離訓練變異。 [E0](../results/E0/README.md) · [E1](../results/E1/E1_analysis_summary.md) · [E2](../results/E2/E2_analysis_summary.md) |
| **RQ2 後處理與難負例如何影響誤報及漏檢？** | E3 在 Recall 約束與預先指定網格內選回原操作點。E4 固定 E1 起點、配額與更新預算，H 優於 R，但主 AP 未超越 E1。H 減少 FP 的同時增加 FN。 | E4 的難度與跨輪取樣多樣性同時改變。若採樣策略值得投入，應用固定／重抽對照拆解。E3 結論限於已測網格。 [E3](../results/E3/README.md) · [E4](../results/E4/README.md) |
| **RQ3 定位、信心與病灶大小如何影響結果？** | S1 顯示低信心候選及小病灶是主要線索。S2 固定 E1 封存候選、門檻與 NMS，五倍率中原框主 AP 最佳。 | 先追蹤低信心回收與小病灶 Recall。全局縮框暫不納入 E6，尺寸感知定位仍可在符合條件時探索。 [S1](../results/S1/README.md) · [S2](../results/S2/README.md) |
| **RQ4 分類資訊能否在控制誤報下改善低信心漏檢？** | S1 證明封存內有低信心重疊候選，也存在大量背景 FP。 | **E5 假設**：在相同偵測候選、Recall 約束和門檻搜尋資源下，分類訊號相對 detector-only 可降低背景 FP 或回收低信心 TP，且小病灶 Recall 不受不可接受的損失。 [E5 設計](../experiments/E5.md) |
| **RQ5 各策略是否有獨立或互補貢獻？** | E4 有有效對照但同時改變取樣難度與多樣性，S2 無 AP 增益。 | **E6 假設**：有個別證據的策略可能互補。單項、組合與移除對照須能辨認貢獻，並允許組合沒有增益或出現負交互作用。 [E6 設計](../experiments/E6.md) |
| **RQ6 Internal Validation 與 Hidden Test 分數差異受到哪些因素影響？** | E1 Validation Replay PASS。兩個本機評分器一致且取整效應小；主辦標註程序差異可追查。 | 匹配與雙空等服務端細節、實際 Test 送件鏈、標註分佈與反覆使用 Validation 的偏差待查。Official Metric Parity INCONCLUSIVE。 [Leaderboard Audit](leaderboard-audit.md) |

S1 對 5,337 張影像、1,898 個 GT，得到 902 個正式 FN。其中 839 個有 IoU ≥0.50 的低信心封存候選，是否能成為正式 TP 仍取決於門檻、FP 與一對一匹配。Small／Medium／Large Recall 為 23.06%／52.69%／81.67%。2,125 個 FP 分為背景 926、重複 437、其他陽性影像 FP 762。正式 TP 面積比中位數 1.079。分析限定 Internal Validation 與 NMS 後候選。 [S1 正式診斷](../results/S1/README.md)

S2 僅在 Calibration 比較 1.00、0.96、0.90、0.875、0.81。原框主 AP 0.176668 最佳。0.96 改善部分小病灶 Recall，但整體 AP 降低。凍結 1.00，Holdout 只確認原框與選定設定一致。結論限定於本次固定網格。 [S2 正式對照](../results/S2/README.md)

### 研究流程與狀態

```mermaid
flowchart TD
    A["E0 固定基準"] --> B["E1 時長與 E2 容量"]
    B --> C["E3 後處理與 E4 難負例"]
    C --> D["S1 定位診斷與 S2 縮框對照：完成"]
    D --> P["E5：Completed，凍結融合未優於 E1"]
    P --> Q["校準集選擇與凍結，歷史 Holdout 內部確認"]
    Q --> F["External Evaluation：正式執行完成，來源驗收有界線"]
    F --> G["Oracle／S3 與 E7-R1：完成"]
    G --> H["E7-R2：Calibration No-Go；E7-R3：Conditional"]
    H --> R["E6 與 Final Evaluation：依證據整合"]
    B --> V["E1 Replay PASS"]
    V --> W["Official Metric Parity INCONCLUSIVE"]
    W --> X["Hidden Test 已盤點，私有原件待查"]
```

- **完成**：E0～E4、S1／S2、E5-A～D（含 20,000 次配對 Bootstrap）、Checkpoint 2 Release 與 E1 Replay。歷史 E4 Bootstrap 沿用原歸檔。
- **已執行**：External Evaluation。七張官方截圖與八份 CSV 已核對，官方上傳位元及私有逐批封存仍有驗收限制。 [外部評估](../results/external/README.md)
- **追加完成**：E1 Oracle／S3、E7-R1 凍結 Holdout 及外部驗收、E7-R2 Calibration。Round 2 無可行候選，保留 E7-R1。**待執行**：條件式 E7-R3、E6 與 Final Evaluation。 [Round 2 正式結果](../results/E7/round2/README.md)
- **暫緩**：完整 Official Metric Evidence Closure、Hidden Test 私有驗證及 E0～E4 統一重新評分。完整 Research Audit Gate 未結案。 [稽核狀態](reproducibility.md#research-audit-gate)

### 條件式延伸

| 方向 | 動機與現有證據 | 尚待驗證及啟動條件 | 預期資源 |
| --- | --- | --- | --- |
| P2 Detection Head、高解析度、多尺度特徵 | S1 小 GT Recall 最低 | F3 未改善小病灶 Recall，F2 增加 Recall 同時多誤報。若另行核准，固定資料及訓練預算逐一比較尺度或架構。 | 高。GPU 訓練及較高記憶體。 |
| Confidence Calibration、自適應融合 | 839 個 FN 有低信心重疊候選 | 核對分類器來源與同圖分數，再對照簡單固定門檻。其他分布上的校準穩定性待驗證。 | 低至中。封存分數可用 CPU，缺分數才需分類推論。 |
| Size-aware Bounding Box Refinement | S1 尺寸效應分層不同，S2 原框最佳 | 推論端須有可用的尺寸代理，GT 大小只供驗證分層。需預先凍結資料及範圍。 | 低至中。封存後處理可用 CPU，學習式修框需額外訓練。 |
| 重複框抑制、Loss 與樣本學習 | S1 有 437 個重複 FP，E4-H 背景 FP 少但 FN 增 | 先量化可得候選與新增 FN。若需比較 NMS 前策略，要有 NMS 前候選。若要辨識 HNM 機制，先設同曝光對照。 | 後處理低至中，原候選補推論或 Loss／採樣重訓較高。 |
| Multi-task Learning | 分類與定位可能互補，已測的簡單融合未提升 Holdout AP | 有新證據與可驗證的共訓假設時，才另立獨立對照。 | 高。GPU 訓練、分類及定位消融。 |
| Hidden Test、資料／標註差異、重複影像、不同切分和 seed | 外部分差存在，固定 Replay 已一致，標註流程有差異證據 | 先核對既有 Test／提交回執與研究資料隔離。跨 ID 去重及不同 seed 須另行核准。本批凍結對照不回搜參數。 | 回執與集合比較低，像素去重需 I/O，新切分及多 seed 訓練高。 |

條件式方向待證據與資源確認，未分配正式實驗編號。

## Final Research Scope

用可重現、公平且有統計支持的實驗改善胸部 X 光肺炎病灶偵測，檢查內部改善能否延伸至 Kaggle。研究由診斷轉入實作與驗證，按「發現問題 → 提出假設 → 實作 → 評估 → 調整」循環。E4-H 優於 E4-R、未超越 E1。E5 已測三種融合的 Holdout 改善證據不足。保留負向結果及設定邊界，替代方法須提出可驗證假設。

| 核心研究問題 | 舊版 Roadmap 對應 |
| --- | --- |
| RQ1 訓練策略與模型容量如何影響病灶偵測？ | 舊 RQ1 |
| RQ2 後處理、負樣本取樣及分類融合能否改善偵測？ | 舊 RQ2、RQ4 |
| RQ3 主要錯誤瓶頸為何，針對性方法能否改善？ | 舊 RQ3、RQ4 的低信心面向 |
| RQ4 有效策略能否改善偵測及官方外部泛化？ | 舊 RQ5、RQ6 |

| 問題與正式證據 | 待授權候選 | 驗證方式與界線 |
| --- | --- | --- |
| 902 個 FN 中 839 個有 IoU ≥0.50 的低信心封存候選 | 候選品質估計、分類、校準、重排序或選擇性救回 | AP、Precision／Recall、TP／FP／FN、GT 新命中與損失。重疊候選數不等於可救回數。 |
| Small／Medium／Large Recall 23.06%／52.69%／81.67% | ROI／局部特徵、尺寸感知或解析度對照 | 固定尺寸分層 Recall、定位品質、高 IoU AP、FP 與 GPU 成本。解析度是否為原因仍待驗證。 |
| 926 個背景 FP | 區域分類、HNM、影像與區域融合或條件式門檻 | 背景 FP、FP/image、TP 損失、Recall 與 AP。 |
| 437 個重複 FP | 同圖排名、重疊特徵、品質重排或去重 | 重複 FP、保留的 GT 命中、AP 與 Recall。 |
| 定位失敗涉及尺寸與中心偏移，S2 選回原框 1.00 | 條件式修框、幾何特徵或 IoU 品質估計 | 定位品質、高 IoU AP、分層 Recall。已測全域縮框不納入最終模型。 |
| F2 在 Calibration／Holdout 新命中 17／28 個 GT 且增加 FP，F3 背景 FP 減少但 AP 改善證據不足 | 候選品質、ROI 特徵、影像與候選資訊互補 | 以偵測 AP 與錯誤轉移驗證，分類 ROC-AUC／AP 僅供診斷。 |
| E1 內部與外部有分差，E4-H 的内部／Private 排序反轉 | 首批七組外部對照已完成，E1／E4-H 的 Calibration 互補性已有回執 | 在同資料集比較排名與改善方向。跨集差距無法單獨辨認評分器問題，Official Metric Parity 維持 INCONCLUSIVE。 |

來源見 [S1](../results/S1/README.md)、[S2](../results/S2/README.md)、[E5](../results/E5/README.md)、[外部評估](../results/external/README.md) 與 [Leaderboard Audit](leaderboard-audit.md)。

- **Track A（Scientific Evaluation）** 延用公平控制、資料隔離、參數凍結、統計驗證、必要消融及可重現性。保留全部正式結果與負向證據。
- **Track B（Performance Optimization）** 另行授權後才執行 CPU 搜尋、GPU Pilot、必要訓練或融合。每輪記錄目標、假設、方法、對照、時間與算力、驗收指標及停止條件。Oracle 提供診斷上限。若用 Kaggle 選模或調參，標記 Leaderboard-guided Optimization、另建可追蹤版本，並揭露該資料已參與開發。
- **結案預算** 在剩餘兩天內最多三輪針對性最佳化及五次額外排行榜導向提交。七組凍結對照與必要的最終凍結提交另計，遵守 Kaggle 實際限制。時間用完、三輪完成、連兩輪無實質增益、Oracle／Pilot 不支持且無時間驗證替代方案，或取得合理且可重現的模型，任一成立即停止。至少留下兩小時做最終評估、整理與封存，即使未超越 E1 仍如實結案。
- **最終模型** Research Best 依公平內部 AP、Precision／Recall、錯誤、統計證據、重現性與成本決定。Leaderboard Best 以 Kaggle Private 為主、Public 為輔，附完整提交與最佳化紀錄及選擇偏差。E6 僅整合具正向證據的有效策略，證據不足時可保留單一模型。
- **效能努力目標** E1 Internal AP 0.1843996726，Common Holdout AP 0.1919809715，Kaggle Public／Private 回報 0.07936／0.12297。基本目標為 Holdout AP 約 0.1970 以上、超越兩個官方回報基準、Small Recall 約 +5 個百分點、背景 FP 約 −10%、Overall Recall 下降不逾 1 個百分點。理想目標為 Holdout AP 約 0.2100、Private 約 0.1500、Public 約 0.1000、Small Recall 約 35%。這些是努力方向。若外部對照確認更強基準，後續同列比較，沿用原指標及切分。

## 外部評估後的改善執行計畫

以下均待授權，耗時為推估。 [外部驗收及證據範圍](../results/external/external_evaluation_findings.md)

| 優先級／階段 | 證據、可能機制及要實作的方法 | 資料、成本、Go／No-Go 與替代方案 |
| --- | --- | --- |
| P0 · Oracle | S1 有 839 個低信心重疊候選，且小病灶 Recall 最低。用 E1 NMS 後封存與 E3 Calibration GT 做一對一診斷上界，以最大匹配估計可覆蓋病灶數，另用正式評分器量化固定 FP 預算下的取捨。分開量化同圖候選競爭、重複框及 Small 的可恢復空間。 | 既有 E1 Calibration 封存即可，CPU 約 5～15 分鐘，無訓練或推論。Oracle 直接看 GT，適用於候選可得性的診斷，不能部署，也不等於正式排序下可救回的 TP。若相對 E1 的 Small Recall 上界連 +5 個百分點都達不到，先縮小低信心救回範圍。 |
| P0 · S3 | 先核對 E1／E4-H 的共同命中、獨有命中、背景與重複 FP。若有互補，優先用現有候選評估小網格的同圖支持度、重疊抑制及有界降門檻，保留 E1／H 各自的 detector-only 門檻對照。 | E1 與 E4-H Validation 逐框及 GT，E5-B 分數供輔助，Test 部署需對應的私有雙封存。E4-H 原始 Validation 封存需在 Drive 核對候選下限、NMS 及完整性。CPU 約 10～25 分鐘，無新推論；低信心封存不足時只測既有操作點附近。若沒有互補或新增 FP 吃掉 AP，跳過融合，先做 E1 候選排序。 |
| P1 · E7 | 首選候選品質重排，使用偵測分數、排名、候選面積／長寬、局部重疊及可得的影像級分數。比較 E1、E4-H、規則基線及候選級分數，檢查 Small 收益與新增 FP。只有兩模型存在明確互補時，才考慮限定範圍的 WBF 或 E4-H＋已凍結 ResNet18。 | 規則版重用封存，CPU 約 15～40 分鐘。學習版需要 Train-only 候選與標籤。優先患者層級 out-of-fold 候選，若只有 detector 對自身 Train 的預測，標記 in-sample bias，且無可靠資料時跳過學習版。缺 OOF 可能需要訓練或推論，須另核准。若分類特徵無增益，回退至純偵測信心與幾何重排。 |
| P2 · E7 延伸 | ROI 分類或高解析度只在 P0／P1 證據支持且仍有時間時做小型 Pilot。S2 固定網格選回原框，不重跑全域縮框。 | ROI 需要 Train-only 影像、候選與群組隔離。推估 GPU 30～90 分鐘以上，未實測。解析度改動還需新推論及公平對照。成本超過預算或收益未通過 Calibration 門檻即停。 |
| P0 · E6 與最終評估 | 只整合已通過確認的策略。保留 E1、E4-H、單項與組合的最小消融。若僅一項有益，保留單模型。 | 重用凍結封存，CPU 約 10～30 分鐘。正式 Holdout 只評估凍結方法與基準。按既定分數、Recall、配對區間、互補性及成本判定，預留至少最後兩小時。 |

每輪只用 Calibration GT 預選及凍結，Holdout GT 不參與訓練、特徵擬合、選擇或回搜。沿用歷史 Holdout 已反覆使用的限制。建議最低 Go 條件為 Calibration AP 優於對應基準、整體 Recall 下降不逾 1 個百分點，且 Small Recall 或背景／重複 FP 至少一個預先指定目標改善。Holdout 報告正式一對一 TP 增損、分尺寸 Recall、FP、AP 與配對不確定性。未延續即保留負向結果並回到已驗證基準。整體維持兩天、最多三輪、五次額外排行榜導向提交及連兩輪無實質增益停止的原範圍。

歷史階段中，E1 是共同 Holdout 基準，R1 曾為 Research Best 與 Private Best。現行定位及路線 B 資料門檻見結案報告。 [結案紀錄](../results/E7/round2/soft-nms-closure.md)

## 先前決策與研究演變

同圖配對顯示背景誤判率下降，但陽性完全無 TP 的比例上升，主要來自無門檻以上預測。E3 應先設最低 Recall，並把完全無預測、有預測但未配對分開追蹤，觀察降低 Confidence 能否補回漏檢及其背景 FP 代價。E4 可先私下審閱異常無陰影候選，訓練負例仍從訓練分割選取。E5 同樣應檢查分類閘門新增的完全漏檢。 [配對證據與區間](../results/E2/E2_analysis_summary.md#e1e2-同圖配對)

以 E1 作低成本主基準，E2 保留容量對照。E2 的 mAP50–95 提高 0.143 個百分點、Recall 下降 1.689 個百分點，固定診斷門檻下少 85 個背景 FP 框而多 28 個 FN 框。優先檢驗決策門檻能否改善取捨。 [E2 正式比較](../results/E2/E2_analysis_summary.md)

| 次序 | 假設與驗收方式 | 計算需求 | 限制與替代方案 |
| --- | --- | --- | --- |
| E3｜Threshold／NMS／Postprocessing | 在預先指定的最低 Recall 或 FN 上限下，降低背景 FP/image。兩組先用同一目標比較 Pareto 曲線。 | 既有 post-NMS confidence sweep 可用 CPU。改 NMS 需保留適當的 pre-NMS 候選或用權重重新 GPU 推論。 | 先限定候選與 tie-break；固定 NMS 的掃描不能評估已被 NMS 移除的框。先做 threshold-only 作為低成本對照。 |
| E4｜Hard Negative Mining | 優先減少異常無陰影 FP，並檢查陽性 Recall 是否維持。 | 建議先分析訓練分割的 FP，再以同一模型用有限的採樣實驗比較。需要額外 GPU 訓練。 | 從訓練資料挖掘，禁止用固定評估集挑負例。若 E3 已達預定目標，先做訓練分割上的低成本案例分析。 |
| E5｜ResNet18 + YOLO | 影像級分數在相同 Recall 約束下減少背景 FP。比較軟分數調整、硬閘及 detector-only。 | 若同圖分類分數存在可離線融合；否則用可追溯既有權重推論。缺少相容分類器才評估新訓練。 | 先查分類器訓練資料與固定評估集是否重疊。比較融合與單純調高 YOLO 門檻，檢查閘門造成的額外 FN。 |
| E6｜整合與 Ablation | 分離 E3、E4、E5 個別改善與交互作用。固定基礎模型、切分、seed、評估器。 | 優先重用無需訓練的消融、既有 checkpoint 與預測；含 E4 的組合需要對應訓練產物。 | 先報基準、各單項、完整組合，再逐一移除有效元件。樣本或算力不足時先做最重要的配對組，說明未測的交互作用。 |

執行前預先登記主要指標、最低 Recall、容許的 FN 變化、候選範圍及算力預算。用校準資料選門檻，保留未參與選擇的資料做確認；若只有目前固定 Validation，可先用預先固定的患者層級校準／確認分組，清楚標示與既有全量指標的分母差異。既有已查看的結果屬探索證據。保留全部試驗記錄與負面結果，既有凍結對照不使用 Kaggle 分數選參數。日後若核准排行榜導向最佳化，另依本頁雙軌規範記錄。後續正式設定仍維持 Planned。

E2 結案圖支持同時監看背景 FP/image 與陽性完全無 TP 率。E3 的門檻比較應先鎖定可接受的 Recall，再比較 FP 下降幅度，避免以降低 Recall 換取較少 FP。E1 可作為低成本主基準，E2 保留容量對照。 [配對區間與成本圖](../results/E2/E2_analysis_summary.md#跨模型簡報圖)

E3 已完成兩階段。Confidence 與 NMS 各自掃描都選回原設定 0.10／0.70。較低的 NMS 降低背景 FP 卻未達 Recall 下限。E4 因此值得以 E1 固定操作點為基準，檢驗僅由訓練分割挖掘異常無陰影負例能否降低 FP 並維持 Recall。 [E3 正式結果](../results/E3/README.md)

E4-H 主 AP 優於 E4-R 且 FP 減少，Recall 同時下降；E1 主 AP 仍最高。E5 建議先以 E1 測試分類軟融合，追蹤相同 Recall 下限及背景錯誤。 [E4 報告](../results/E4/README.md)

最新 E6 假設演變及待審規則見 [Research Insights](research-insights.md)。
