# 視覺化索引與維護

E7 × E5 診斷新增 [候選歸因](../results/E7/round2/lq-e5-attribution.svg)、[分類分布與分離](../results/E7/round2/lq-e5-separation.svg)、[小病灶與特徵瓶頸](../results/E7/round2/lq-e5-bottlenecks.svg) 與 [Oracle 比較](../results/E7/round2/lq-e5-oracle.svg)。互補矩陣及待審架構見 [診斷報告](../results/E7/round2/e1-transfer-complement.md)。

E7 0.05 Holdout 新增 [Calibration／Holdout 增益與 CI](../results/E7/round2/e1-transfer-holdout-ci.svg)、[Recall／FP 取捨](../results/E7/round2/e1-transfer-holdout-tradeoff.svg) 與 [各尺寸 Recall](../results/E7/round2/e1-transfer-holdout-size.svg)，使用唯一 Freeze 的正式彙總。

E7 v1.2 Pilot 新增 [五輪學習曲線](../results/E7/round2/pilot-map-learning.svg)、[候選排序與 Recall／FP 取捨](../results/E7/round2/pilot-quality-tradeoff.svg) 及 [分尺寸覆蓋](../results/E7/round2/pilot-coverage.svg)。僅從本次已驗收彙總生成；外部圖、Soft-NMS 與其 Freeze 保留。

盤點包含追蹤中的 56 張既有 PNG／SVG，以及 Notebook、圖表生成程式和兩處 Mermaid。原 E0～E7 單次實驗圖與首批 External Evaluation 的三張 PNG 皆是歷史快照。首批三張圖的比較用途有最新對應版，保留原圖以維持歷史引用。原 Roadmap v2 與 E4 流程圖範圍較窄，本次新增六階段專案里程碑。 [逐檔盤點](../results/external/visual_inventory.csv)

| 最新視覺化 | 資料來源與適用範圍 |
|---|---|
| [六階段里程碑](research-milestones.md) | 正式結果、開發日誌、Checkpoint 2 tag 與雙候選結案；繁體中文 Mermaid 原始碼 |
| [共同 Holdout、Public、Private 及相較 E1](../results/external/current_performance.svg) | 首批外部 CSV、R1 回執、雙候選 Holdout 及外部回執；更新首批 leaderboard 比較用途 |
| [Internal vs External](../results/external/current_internal_external.svg) | 同一 2,669 張 Holdout、有外部分數的十方法；更新首批散點圖用途 |
| [Test 預測分布](../results/external/current_test_predictions.svg) | Learned Quality 匯出回執含 E1／R1／A／B／Learned Quality 的同 Test 比較 |
| [Private 改善里程碑](../results/external/private_progression.svg) | 當前比較表中的歷史改善節點 |
| [Soft-NMS Calibration](../results/external/soft_nms_calibration.svg) | 最後一次有限修正摘要 |
| [E7 凍結方法取捨](../results/external/soft_nms_tradeoff.svg) | 雙候選與 Learned Quality Holdout，及各方法的外部回執 |
| [Holdout 配對區間](../results/external/soft_nms_intervals.svg) | 正式雙候選摘要的 95% 及 Bonferroni 97.5%，沿用原重抽樣 |
| [目標達成](../results/external/research_targets.svg) | Plan B 原目標、最新最佳及 A／B 分層錯誤 |

在 repo 根目錄執行 `python -m results.external.update_milestones`。共用輸入為正式 JSON／CSV，輸出最新 CSV、描述統計 JSON 及八張 SVG。程式只重算彙總與圖，不載入候選原件或執行模型。里程碑的可編輯來源為 Markdown Mermaid；只有新增正式證據時更新節點與連結。Notebook 先沿用正式報告引用，不重跑已保存的訓練與驗證輸出。

正式實驗完成、最佳方法更新、Kaggle 外部驗證、研究決策變更、Freeze、研究結案或 Checkpoint 完成時，均核對首頁、實驗矩陣、開發日誌、結果索引、決策、里程碑、最新圖及歷史快照、報告指引、Notebook 引用、最佳分數、研究目標、進度、資源與提交預算，以及重現與來源回執。只有受影響的現行圖重新生成。驗收至少檢查確定性、各協議數值、缺值、圖表渲染與可讀性、相對連結及私有資料掃描。
