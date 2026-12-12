# E6｜正式 E1 TTA 探索性驗證

**CSV 技術驗收通過，研究決策不建議使用第 6 次 Kaggle 額度。** T2 增加 Recall 與 Small Recall，但兩切分均低於 A 的 AP、且有更多背景誤報。維持既有 Research Value 與 A 的 Balanced Best。原門檻、公式與選擇規則保留。

| 切分 | 臂 | AP | Precision／Recall／F1 | Small Recall | 背景 FP |
| --- | --- | ---: | --- | ---: | ---: |
| calibration | A | 0.194293 | 35.54%／49.95%／0.4153 | 19.88% | 414 |
| calibration | T1 | 0.182003 | 31.31%／54.55%／0.3979 | 23.15% | 579 |
| calibration | T2 | 0.173769 | 28.75%／57.68%／0.3837 | 25.52% | 720 |
| held_out | A | 0.210057 | 36.97%／52.92%／0.4353 | 23.31% | 411 |
| held_out | T1 | 0.204214 | 33.47%／59.30%／0.4279 | 30.41% | 562 |
| held_out | T2 | 0.196126 | 30.60%／63.02%／0.4119 | 34.80% | 696 |

![共同 Holdout 的 A／T1／T2 診斷與 AP 配對區間](tta-holdout-evidence.svg)

圖使用 [共同 Holdout 結果](tta-external-results.json) 及[同切分的病灶增失](background-ap-diagnostic.json)。T1 位移與 T2 一致性都有獨立對照；T2 相對 T1 的 AP 區間跨 0。原[雙切分 AP 與背景 FP 圖](tta-external-tradeoff.svg)保留，用於區分 Calibration 與 Holdout。

T2 相較 A 的 Calibration ΔAP −0.020524（95% CI [−0.031069, −0.009926]），Holdout ΔAP −0.013930（95% CI [−0.025510, −0.002284]）。Holdout T2 相較 T1 ΔAP −0.008088，95% CI [−0.016395, +0.000011]。T1 本身已比 A 增加召回，T2 額外增加的召回伴隨更多背景 FP。兩個切分各 20,000 次配對分層重抽樣，seed 42。八個 IoU AP、分尺寸與各類 FP 見 JSON。歷史 Holdout 與 Hidden Test 都曾重複使用。

逐批驗收 167／167／188 批、共 8,337 張。正式 A 在兩切分重現；Test 原 E1、A CSV 均逐位元重現。Test Sample 順序由官方 E1 封存 Manifest、flip ordered-ID SHA、歷史 E1 CSV byte parity 三者核對，本機此次沒有另外取得 Sample CSV 原件。3,000 唯一 ID、2,207 框、1,999 空列，格式及座標驗證通過。獨立 CPU 程序重讀 Test 並重建 CSV，逐位元一致。

CSV SHA-256 `6db5ec54a074508eb19fe91cb96dd09e1413be1f0389c8c3ea58ee3cb276973c`，Freeze SHA-256 `a312e4dab5b6171935fbd643bf945732431fb96a64ae814482dafbe821ba5acd`。核心運算 52.61 秒，整體監控 56.4 秒，Test 獨立重現 3.74 秒。CSV 與逐圖日誌均留在私有收件。

P1 本機 CSV 與匯出回執、v1.4 封裝內 Freeze SHA 一致。P1 Public 0.05555、Private 0.13961 仍為研究者回報，缺官方截圖與伺服器端上傳位元。P1 早於兩份 CSV 完成驗收即提交，台帳記為第 5 次，尚餘 3 次。未以 P1 分數修改 TTA。 [P1 回執與證據層級](p1-external-score.json) · [正式結果 JSON](tta-external-results.json)

## Visualization Acceptance

| 檢查 | 判定 | 證據 |
| --- | --- | --- |
| 內容、數值、繁中與莫蘭迪 | PASS | 正式 AP 與背景 FP 來源一致，歷史結果保留 |
| 生成與本機渲染 | PASS | 由 JSON 生成，Edge 800×420 實際查看，兩切分與標籤清楚 |
| Markdown 路徑與遠端畫面 | PARTIAL | 本機嵌入路徑通過，GitHub 實際畫面未驗 |
| 監控及隱私 | PASS | 私有串流日誌、真實影像與重抽樣計數；僅公開彙總 |
