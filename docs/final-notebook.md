# RSNA_Final.ipynb 規劃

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

當前內部候選為 E1 加凍結 0.660 重疊抑制，官方 Private 由 E7-R1 領先，Public 由 E5-F2 領先。Hidden Test 已參與方向選擇。 [Round 1 正式驗收](../results/E7/round1/external-acceptance.md) · [外部評估](../results/external/README.md)
