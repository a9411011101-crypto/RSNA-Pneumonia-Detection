# Phase 2｜內容治理與流程圖規格

沿用 [Phase 1](final-organization-phase1.md) 的盤點與[原 51 項矩陣](phase1-audit-matrix.csv)。歷史結果及證據保留原檔。正式重訓依研究者回報執行中，其新資料標為 **Pending Formal Intake**。

## 語意重複治理

| 主題／重複入口 | 權威位置 | 本輪處理與保留證據 |
| --- | --- | --- |
| 歷史最佳與提交額度散見 README、實驗矩陣、Insights、E7 決策和早期報告 | [結案](../results/E6/final-model-closure.md)、[外部 CSV](../results/external/current_scores.csv)、[台帳](leaderboard-submission.md) | 主要入口引用同一權威。原先 B／T2 曾為 Private Best、舊預算及例外決策保留在有範圍的歷史快照。 |
| 內外部成績矩陣在首頁、結果索引和外部結果頁 | [權威數據入口](../results/README.md#權威數據與證據入口) | 首頁僅留代表性比較；完整 Public／Private 列引用 CSV。歷史樣本、別名、Full Validation 及原生 mAP 仍可從索引回查。 |
| 研究狀態與提案散見實驗頁、開發日誌、組員指南 | [實驗總表](experiment-matrix.md) | E6 子實驗集中導覽，組員指南與實驗頁保留歷史段落原有時間語境；開發日誌仍按當時事件閱讀。 |
| 決策原因與假設散見 Insights、決策回顧及實驗驗收 | [現行決策導覽](E3-E6-research-decision-review.md#現行決策導覽) | 以決策 ID 連回門檻、CI、例外及版本；Insights 保留問題與解釋，不代替原判定。 |
| 舊正式 Notebook 規劃與新的獨立交付 | [Notebook 入口](final-notebook.md) | 清楚標示正式程式、使用者 Snapshot 版、已驗 Smoke 及正式 Run 待收件。 |
| TTA 圖、里程碑、T2／D3 與外部比較圖 | 下方規格；[視覺化索引](visualization-index.md) | 合併未來主要入口的重疊說明。既有定位示意、同資料集內部誤差、賽後分數各自保留。 |

**刪除或搬移候選：無。** 兩份作用範圍不同的 `.gitattributes`、歷史圖與各種回執維持原路徑。後續若要改名或搬移，須另列出入鏈、程式依賴與還原方案供核准。

## 六類流程圖節點與來源

| 圖 | 節點與分支的權威規格 | 保留、整合與放置 |
| --- | --- | --- |
| A 研究演變 | E0／E1／E2 基準 → E3／E4／E5 策略 → S1–S3 錯誤回饋。E7 分成 R1、融合 No-Go、Soft-NMS A／B、LQ。E6 分成候選救援、ROI／品質、TTA 與定位、Resolution、FE 最後探索，逐線標停止或例外，再收斂到歷史 D3 及正式重訓。 [總表](experiment-matrix.md) | 更新既有 [里程碑 Mermaid](research-milestones.md)，README 只展示主圖。 |
| B 資料切分與隔離 | Stage 2 CSV／DICOM → 患者共同 Train 21,347 與 Validation 5,337。Train-only 分支另畫 Fit／Dev；正式重訓以同一 Validation 選模並報告內部結果。歷史 E3 策略分支 Validation → Calibration 2,668、Holdout 2,669；Holdout 僅凍結後評估且曾重複使用。另列 Hidden Test 3,000、無 GT，禁止回流選參數。 [E1 Manifest](../results/E1/report-manifest.json) · [E3](../results/E3/README.md) | 放重現性入口。代理 Study 的重複 Dev、D3 無獨立 Holdout 以註解呈現，避免誤認為 Test 可用於開發。 |
| C 訓練與技術架構 | 原始尺寸 DICOM → Pillow bilinear 512、正規化 YOLO 標籤 → 官方初始化 YOLOv8n、AdamW、batch 32、seed 42、30 epochs → 歷史或本次 `best.pt` 身分各自追溯 → 雙視角推論與內部評估。 [E1 Manifest](../results/E1/report-manifest.json) · [Notebook](final-notebook.md) | 放重現性與正式 Notebook 入口。E4 mining 圖保留在歷史實驗。 |
| D 研究決策 | 問題 → 原協議是否預設門檻 → 結果、CI、隔離與護欄 → Go／Conditional Go／Research Value／No-Go。探索性證據走另線。B／P1／TTA／D3 外部例外或選擇節點連回原判定，FE 停止與 FE-SMALL-30 取消各分支。 [決策導覽](E3-E6-research-decision-review.md#現行決策導覽) | 整合現有決策概覽。歷史四級細則放 [原決策](../results/E7/decision-review.md)。 |
| E 最終 Pipeline | 原圖及水平翻轉 E1 推論（512、batch 16、FP32、候選 conf .001、NMS .70、max_det 300）→ 翻回 1024 XYWH → 同類配對 IoU ≥ .50 → 原框 T2 `0.95s+0.05r`，`r=IoU×sqrt(min(s,q)/max(s,q))`，無配對 r=0 → A 入場 >.10，IoU >.50 衰減，終值 >.05，同分按原索引 → D3 在已選框保持分數和浮點寬高，只取配對中心中點，越界留原框 → 原生座標裁切及起點 floor／終點 ceil，按 Sample Submission 序列化。 [聯合 Freeze](../results/E6/final-stage2-pair-freeze.json) · [匯出實作](../results/E6/export_final_pair.py) | 放最終方法段。保留局部翻轉示意圖，主圖補上 A 後才做 D3、無第二次 NMS。 |
| F 重現與交付 | 原始輸入 SHA、共同切分 SHA → 官方初始化 SHA → 隔離 Smoke 已驗 → 正式訓練 30 epochs → epoch checkpoint 及分片持久化 → Validation／雙視角 Test／CSV → 固定 Snapshot、CRC／SHA → GitHub／紙本／含輸出 Notebook 三方核對。末段標 Pending Formal Intake。 [Smoke](final-colab-smoke-acceptance.md) · [Runbook](final-colab-runbook.md) | 放 Runbook。舊發生的活動日誌 SHA 競態及修復證據仍在歷史回執。 |

六圖於下一階段製作。桌面與窄版均需實際渲染，再驗證箭頭、中文、色彩、嵌入、單位及來源。本輪 Visualization Acceptance 為 **PARTIAL**，完成內容規格與既有嵌入引用核對，保留實際渲染待驗。
