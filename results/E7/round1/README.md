# E7 · Plan B Round 1

第一階段在 E1 Calibration 跑完 15 組預先保存的規則，正式 AP 0.1766679863 重現。全部初始規則未達 Go。IoU 0.35 重疊抑制 AP 0.229451，但 Recall 由 51.10% 降至 45.87%。影像分數門檻 0.50、候選信心 >0.05 的空影像救回增加 9 個 Small TP，背景 FP 由 460 增至 594，AP 降至 0.169177。 [完整初始網格](calibration.json) · [S3 診斷](../../S3/README.md)

結果支持細化較溫和的抑制。較深的低信心重評分仍需候選級訊號，已測簡單救回未通過 AP 條件。運算僅 CPU，初始搜尋、S3、來源驗證及保存實測約 4.9 秒。尚未使用 Holdout 選參數。

## 凍結確認

初始 0.65 門檻把 AP 提至 0.195133，Recall 偏離限制約 0.15 個百分點。依此預先保存九個較溫和門檻（0.655 至 0.695，每 0.005）。八個通過 Go，依 Calibration AP 選 0.660。其 Calibration AP 為 0.191814，Recall 50.26%，背景 FP 431、重複 FP 153。從原 YOLO NMS 後、分數嚴格 >0.10 的候選，以分數與原索引穩定排序，貪婪抑制與保留框 IoU ≥0.660 的候選。框座標、信心、權重均沿用 E1。推論時無需 ResNet18。

| 固定 Holdout（2,669 張） | E1 | 凍結 0.660 |
| --- | ---: | ---: |
| RSNA-style AP | 0.191981 | 0.204820 |
| Precision | 32.35% | 35.76% |
| Recall | 53.88% | 53.24% |
| F1 | 40.43% | 42.78% |
| TP／FP／FN | 507／1,060／434 | 501／900／440 |
| 背景 FP | 466 | 426 |
| 重複 FP | 201 | 121 |
| Small／Medium／Large Recall | 24.66%／52.13%／82.97% | 23.99%／50.91%／82.97% |

唯一主要比較 ΔAP **+0.012839**，20,000 次患者配對、依原始三類標籤分層重抽樣，seed 42，百分位 95% CI **[+0.009023, +0.016959]**。每次重算各臂有效影像分母。固定 Holdout 曾用於前期研究，區間也不涵蓋模型訓練 seed 或外部資料變異。整體 Recall −0.64 個百分點，失去六個 TP，無新增 TP。背景 FP −8.58%，重複 FP −39.80%。達基本 Holdout AP 與 Recall 限制，小病灶及背景 FP 10% 目標尚未達成。Grade A 依本次預先指定的 AP、Recall 與局部改善條件判定。

[凍結設定、完整九組結果、Holdout 指標與區間](confirmation.json) · [比較圖](round1_evidence.png) · [程式](../../../src/e7_confirm.py) · [Colab Notebook](../../../notebooks/RSNA_E7_Plan_B.ipynb)

這是目前 Research Best 候選，單項最小消融是 E1 原始操作點對「只增加重疊抑制」。尚無支持多策略整合的本機結果。E4-H 仍為目前 Private 候選。尚無新 Submission 或官方分數。正式 Holdout 階段 CPU 約 4.7 秒、牆鐘約 9.1 秒，含驗證與 Bootstrap。第二輪需有可核對的 Train-only 候選，第三輪的 ROI 或高解析度尚無充分理由，尤其 Small 的候選覆蓋已達 90.50%。

## 私有資料與重現

- 本機已核對 E1 Validation、E5-B Validation 分數、E3 分割與 S1 分層。E4-H 原始 Validation 候選留在 Drive 的 `E4/training/formal-e4-v1/evaluation/E4-H/`，需要 `predictions.jsonl`、`predictions_manifest.json` 及上層 `protocol.json`。Notebook 第 3 格只讀既有檔，輸出 Calibration 的共同／獨有命中與背景／重複 FP。
- 正式 CSV 待既有 Drive Test 產物。Notebook 第 4 格使用 `leaderboard/external-stage2-v1/archives/E1/` 批次與 Manifest、`leaderboard/input/stage_2_sample_submission.csv` 及工具包內 Freeze 回執。核對 E1 歷史 CSV 位元重現後產生新 CSV，與已提交的八份摘要雜湊去重。只在私有 Drive 保存。
- 學習式 E7 尚未找到隔離且已驗證的 Train-only 候選或 OOF 預測。若後續有具來源的 Train-only 封存，可先用輕量模型測試。若需先從既有 detector 產生候選，必須標明 in-sample 偏差並限為探索性基準，仍以不碰 Calibration／Holdout GT 的 Train-only 設計驗證效益。GPU 可用性與時間須先實測。

圖表重繪 `python results/E7/round1/plot_round1.py`。重跑初始搜尋使用 `python -m src.e7_round1`，細化與獨立凍結確認使用 `python -m src.e7_confirm refine` 及 `confirm`。兩指令均以 `--help` 列出 E1 Archive、Upper Manifest、E3 split、E5-B ZIP、獨立輸出，後者另需 `--first`。重跑只使用相同來源與實作的回執。
