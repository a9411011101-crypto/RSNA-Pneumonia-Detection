# TFM-01｜固定中心中點診斷

**Research Value，依凍結條件停止。** 2,668 張 Calibration 上，D3 對 D0 AP **+0.0012843**，20,000 次分層 paired bootstrap 95% CI **[+0.000496, +0.002115]**。高 IoU 命中維持 377，且已有的 74 個 TTA 新命中只保留 72 個。未滿足向下一階段推進所需的高 IoU 淨增與 TTA 新命中保留。無其他權重、變換或門檻比較。[事前契約](tfm01-protocol.md) · [完整匿名計數](tfm01-calibration.json)

| 指標 | D0 正式 TTA | D1 高 confidence 選框 | D3 固定中點 |
|---|---:|---:|---:|
| AP | 0.173769 | 0.173382 | 0.175053 |
| Overall Recall | 57.68% | 57.26% | 57.78% |
| Small Recall | 25.52% | 24.93% | 26.11% |
| 高 IoU 命中（>0.65） | 377 | 368 | 377 |
| 背景／重複／定位 FP | 720／180／375 | 720／183／376 | 720／179／375 |
| D0 新 TTA 命中保留 | 74 | 71 | 72 |

D3 改動 1,911 個已配對框的中心，保留框身分、原信心、大小及數量。相對 D0，IoU .50 診斷新增 Small 2、Medium 1，失去 Medium 2，Large 無增失。D3−D1 AP +0.001670，95% CI [＋0.000169, ＋0.003211]，個別 97.5% CI [−0.000079, ＋0.003420]，機制對照不適合作為正式優越聲明。背景不變與輸出集合固定相符，收益來源限定位及配對變動。

![D3 Calibration、配對區間、GT Oracle 與中點幾何示意](tfm01-position-evidence.svg)

圖中的中點是**合成演算法示意**。E3 Calibration 的 D3 數值及 CI 來自本頁[結果 JSON](tfm01-calibration.json)，Oracle 來自[同切分定位診斷](tta-localization.json)。兩個差分共用 T2 基準，各自解讀。另保留[八門檻 AP 曲線](tfm01-ap.svg)，同一 AP 平均值下可檢查定位門檻的差異。

來源為原 E3 Calibration 與正式翻轉 intake，重驗原雜湊與翻轉批次。D0 的 AP／TP／FP／FN 及 D1 AP 精確重現。成功運行工具內 13.11 秒、監控壁鐘 16.2 秒；第一次 Windows 終端因 UTF-8 輸出轉碼中斷，以 UTF-8 重試。Visualization Acceptance **PARTIAL**：SVG 座標及來源數值已程式核對，真實瀏覽器畫面未驗。
