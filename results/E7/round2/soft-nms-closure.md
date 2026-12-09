# E7-R2｜Soft-NMS 正式結案與 Stage 2 外部驗證

2026-12-09｜**路線 A 已完成。** 研究者手動提交兩個凍結候選，截圖支持兩筆皆為 `Complete (after deadline)` 及下列分數。截圖顯示截短檔名及相對時間。私有畫面的 SHA-256 已保存。兩份本機 CSV、Freeze 與匯出回執雜湊一致。伺服器實際上傳位元組、Submission ID 與完整時間仍未獨立驗證。原始截圖與 Submission CSV 保留在私有儲存位置。 [外部證據回執](soft_nms_external_receipt.json) · [CPU 匯出回執](soft_nms_dual_export_receipt.json)

| 研究定位 | 方法 | Holdout AP | Public | Private |
|---|---|---:|---:|---:|
| Balanced Research Best | A，Linear Soft-NMS >0.050 | 0.210057 | 0.07936 | 0.12976 |
| Score-oriented Exploratory AP Best、Private Best | B，Linear Soft-NMS >0.100 | 0.225822 | 0.05555 | **0.13407** |
| Public Best | E5-F2 | 0.184177 | **0.09126** | 0.12293 |

B 的 Private 絕對差值相較 R1／E1／E0 Historical 分別為 +0.00378／+0.01110／+0.01645，相對約 +2.90%／+9.03%／+13.99%。後兩組外部基準為歷史研究者回報值。A 的 Holdout AP 較 R1 +0.005237，但 Private −0.00053。B 的 Holdout AP 與 Private 同向改善，Public 較 R1 −0.02381。這些反轉顯示內部 AP 與 Public 各有選模限制。B 在內部背景 FP 426→375、重複 FP 121→30，提供誤檢控制的研究價值；外部資料無逐圖 GT，無法歸因 Private 改善。B 整體 Recall −1.913 pp、Small −3.04 pp，保留原始 No-Go 及一次性探索例外。 [共同分割完整分數](../../external/current_scores.csv)

## 決策演變

1. 原研究保留不超過 1 pp 的 Recall 降幅。首輪 Linear Soft-NMS 降低背景及重複 FP，AP 上升，Recall −2.51 pp 判為 No-Go。研究者因競賽價值要求重新審視單項門檻的作用。
2. 只做一次有限操作點修正，先尋找原命中衰減後遭剪除的證據。0.050 是唯一通過原 Calibration Go 的新增設定，停搜並凍結。 [有限修正](soft-nms-final.md)
3. 以 280 筆歷史比較回顧失敗與取捨，建立 Go／Conditional Go／Research Value／No-Go 四級制度，於 2026-12-09 生效。制度受已觀察 Calibration 結果啟發。B 的 Calibration Small Recall −3.56 pp 超過通用 2 pp，研究者逐次核准一次性探索驗證例外。通用門檻及原判定維持。 [歷史決策](../decision-review.md)
4. 在讀取 Holdout 前鎖定兩個 Freeze、比較對象、配對 Bootstrap、Bonferroni 區間與更新規則。A、B 的 Calibration 與 Holdout AP 改善同向。A 取得完整 Go 及正向校正下界，成為 Balanced Best。B 維持探索定位。 [鎖定協議](soft_nms_dual_protocol.json) · [Holdout、錯誤轉移及統計](soft-nms-dual-holdout.md)
5. 使用已驗收封存 CPU 匯出，E1／R1 歷史 CSV 逐位元重現。以固定 CSV 各手動提交一次，A 的 Private 略低於 R1，B 創 Private 新高。本次例外用畢，不再擴大搜尋。

研究採證據與錯誤導向改善、先固定假設與有限驗證範圍，保存負向結果及可重現的決策依據。已觀察的 Holdout 與 Kaggle 分數均有選擇偏差。Official Metric Parity 仍為 INCONCLUSIVE。 [更新版內外部描述統計](../../../docs/internal-evaluation-reliability.md)

## 計畫目標與後續資源

原 Balanced Holdout 理想目標 0.210 已達。Private 0.13407、Public 0.09126 分別高於 E1 基準，仍低於理想 0.150、0.100。Small Recall 的 A 23.31%、B 20.95% 皆未達基本 29.66% 或理想 35%。背景 FP 相較 E1 466，A 減少 11.80%、B 減少 19.53%，都達 10% 基本目標，仍低於 20% 理想目標。 [目標圖](../../external/research_targets.svg)

路線 B 保留 Train-only Logistic Regression 規劃。A 是 Balanced 基準，B 是 Score-oriented 基準，正式研究須預先指定主要對照。須取得可驗證的 OOF 或 detector-unseen 候選、切分與 provenance。Holdout GT、Kaggle 分數及不合格 in-sample 候選不得用於正式擬合或調參。ROI CNN 維持 Conditional，完整 Pre-NMS 暫緩。E6 與 Checkpoint 3 尚未執行。 [既有來源與預算稽核](learned-quality-readiness.md)

自主提交預算 5 次，R1／A／B 各使用 1 次，剩 2 次。原則上為候選品質及最終整合各保留最多 1 次，需另行核准。平台可用量單獨計。維持最多三輪、第三輪 Conditional、最後兩小時結案預留。全專案累計工時無完整時間表，既有實測見各輪回執。
