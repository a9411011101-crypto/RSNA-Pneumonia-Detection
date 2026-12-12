# 最終獨立 Colab Notebook

現行入口為 [獨立 Notebook](../notebooks/RSNA_Final_YOLOv8n_TTA_D3.ipynb)、[Smoke 驗收](final-colab-smoke-acceptance.md)及[執行指引](final-colab-runbook.md)。研究者自行修復的 [Snapshot 版](../notebooks/RSNA_Final_YOLOv8n_TTA_D3_Smoke.ipynb) 保留用於執行身分核對。正式執行的含輸出 Notebook 已在私有收件驗收。新權重、正式 Validation 及 Test CSV 見 [Phase 7](final-colab-formal-intake.md)，教師端以[私有交付清單](final-delivery-phase9.md#三方一致性與交付驗收)所列原件為準。歷史 0.14161 對應原提交與凍結權重。 [最終結案](../results/E6/final-model-closure.md)

## 歷史規劃快照

對照 [歷史 Notebook 目錄](../notebooks/archive/)與[正式 Intake 接收清單](final-colab-runbook.md#正式-intake-接收清單)。下方記錄保留當時的規劃。

雙候選 CPU Holdout 已驗收，Test CSV 的專用 CPU 命令見結果頁。 [正式驗收](../results/E7/round2/soft-nms-dual-holdout.md)

實驗與模型選擇完成後，在 repo 根目錄建立正式 Colab Notebook。繳交時一併提供 GitHub Repository 連結。

1. 環境設定與資料載入。記錄依賴版本與 Drive 掛載方式。
2. 資料前處理與固定切分。記錄資料、前處理及切分版本。
3. 最終模型架構與訓練設定。引用設定檔及 Git commit。
4. 載入已訓練模型或執行訓練。說明兩種流程的輸入條件。
5. Ultralytics mAP、本機 RSNA-style AP 與可取得的 Kaggle Score。分開標示版本、切分與參數，附官方一致性稽核狀態。
6. 預測結果與錯誤分析。呈現可公開的摘要及圖表。
7. Kaggle Submission CSV 產生方式。說明輸出位置及格式檢查。
8. 最終模型結果摘要。分列 Research Best、Leaderboard Best 的評估來源與選擇依據，記錄官方分數是否曾參與開發。 [最終研究範圍](E3-E6-research-decision-review.md#final-research-scope)

最新報告引用 A 的 Balanced AP、B 的探索 AP／Private 與 E5-F2 的 Public，並保留 R1 凍結對照及 Hidden Test 已參與方向選擇的限制。 [Soft-NMS 結案](../results/E7/round2/soft-nms-closure.md) · [最新圖表索引](visualization-index.md)
