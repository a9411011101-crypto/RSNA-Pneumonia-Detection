# E6 LPQ-01｜局部像素品質結果

**探索性門檻未通過，停止推進獨立驗證。** 以既有四級政策記錄為 **Research Value**，保留重複誤報與 Small 的局部取捨。原池、同分數與同介入量下，局部像素臂未證明比 confidence 更能救援低信心病灶。這是代理 detector 的歷史 Quality Dev，比較結果不具正式轉移或獨立泛化含義。[事前規格](lpq-tfm-preparation.md) · [完整匿名數值](lpq01-results.json)

## 正式收件與證據

| 項目 | 判定 |
|---|---|
| ZIP 與獨立 SHA | **PASS**。獨立 sidecar 與重算 SHA-256 `193b557e1cdfa52a2c0ec1d72c2237bbc8229509b73d981fff2fa0a4e68600be` 相符。43 個唯一成員、CRC、內部清單與各成員 SHA 通過。 |
| 資料與設定 | **PASS（封存綁定）**。正式 real=true、smoke_only=false。Quality Fit 3,202 張／101 分片，Dev 1,067 張／34 分片。原代理 JSONL 與 Manifest SHA、兩組互斥、分片影像順序、設定綁定及逐圖來源 digest 格式通過；未重讀私有原圖或裁切快取。 |
| 模型與 full run | **PASS（已保存狀態）**。隔離 Smoke PASS 與正式 epoch-3 權重分別存在。核對三層 CNN 的 tensor 形狀與有限權重、Adam LR .001、225 個 optimizer 步及 scheduler 第 3 輪。設定為 64² 單通道、上下文 1.5、BCE、batch 64、seed 42、3 epochs。Smoke 權重未出現在正式 checkpoint 路徑，封存與日誌支持正式執行，未獨立重推 logits。 |
| 訓練曲線／交付 | **PARTIAL**。兩份日誌可見 epoch-1 已保存與 fit 完成，但無逐 batch／epoch loss、Fit 預測或逐輪 Dev 指標，亦未附 epoch 1／2 checkpoint 或 bootstrap RNG checkpoint。可查 3 輪最終狀態，無法重建學習曲線、Fit／Dev 差距、精確 runtime 版本或逐步驗收每個 epoch。這是本次收件證據範圍，Notebook 保持原版。 |
| 評估 | **PASS（固定預測重配）**。34 份 Dev 預測完整吻合事前候選池，核對所有 466 個 rank，使用既有代理 A、匹配及共用評分器重現原摘要。AP CI 沿用原 bootstrap 回執，另按相同患者分層規格從已固定臂計算原要求的低信心 donor TP 區間。無擬合、閾值更動或新增臂。 |

## 等介入比較

| 歷史 Quality Dev 1,067 張 | 原代理 A | Confidence | 局部像素 CNN |
|---|---:|---:|---:|
| 介入影像／新增框 | 0 | 222 | 222 |
| 全圖 RSNA-style AP | 0.152994 | 0.155807 | 0.155391 |
| TP／FP／FN | 99／111／290 | 142／290／247 | 139／293／250 |
| Precision／Recall／F1 | 47.14%／25.45%／0.33055 | 32.87%／36.50%／0.34592 | 32.18%／35.73%／0.33861 |
| Small／Medium／Large Recall | 2.07%／17.65%／60.00% | 6.21%／34.45%／73.60% | 6.90%／33.61%／71.20% |
| 高 IoU 命中 | 76 | 101 | 101 |
| Background／Duplicate／Localization FP | 41／15／50 | 118／51／110 | 118／43／123 |
| 有框零分背景影像（新增） | 30（0） | 80（50） | 80（50） |
| 低信心 donor TP | — | 43 | 40 |
| 新命中 Small／Medium／Large（相對 A） | — | 6／20／17 | 7／19／14 |

兩臂在相同影像各加一框、用相同新增分數，CNN 改選 82 張。相對 confidence，低信心 donor TP 差 **−3**，20,000 次影像分層 paired 95% CI **[−10, +4]**。Small 淨增一個、整體減三個。重複 FP 少 8 個，定位 FP 多 13 個，背景 FP 不變。兩臂相對 A 均未流失原命中；新入分母背景比較相對 confidence 為持平，相對 A 則均新增 50 張。

CNN 的 AP 差相對 confidence **−0.000417**，95% CI **[−0.011309, +0.010094]**；相對 A **+0.002397**，95% CI **[−0.024000, +0.029325]**。八個 IoU AP 見 JSON。相對 confidence，CNN 於 .40、.60–.75 改善，.45–.55 下降，未形成整體 AP 改善。

![等介入比較](lpq01-comparison.svg)

## 原門檻與研究意義

- **低信心救援閘門未通過**：TP 增益區間下界低於零，點估計亦為負。
- **背景閘門**：相同介入量對照下新增零分影像持平。相對原 A 兩臂皆增加 50 張，不能視為背景控制改善。
- **召回風險與 AP**：相對 confidence，Overall −0.77 pp、Small +0.69 pp，在原召回護欄內；全圖 AP 點估計下滑，未達對照下不下滑的成功條件。

CNN 確實改變選擇行為。對 466 框／60 個正例的一對一競爭標籤計算的診斷 Candidate AP 為 **0.139861**，低於原 confidence **0.179899**。此標籤依凍結的候選分配規則，與全圖 RSNA AP 是不同度量。既有臂缺少同條件的「信心＋幾何」直接對照，不能將變動歸因為像素提供超越幾何的增量。Fit／Dev 差距與過擬合 **INCONCLUSIVE**。歷史 Quality Dev 曾參與先前決策；正式 E1／TTA 候選分布與獨立開發泛化仍未驗。

**下一步建議**：保留結果及局部取捨，不以此臂申請正式獨立驗證。只有取得新訊號及合法獨立來源，才另案評估；本輪未重訓或啟動其他實驗。

Colab 日誌記錄 Preflight 1,262.9 秒、Smoke 3.2 秒、Fit 11.6 秒、Dev 推論／評估 6.7 秒。最後匯出存在 ZIP，但所有日誌未見完成計時。本機驗收核心運算約 1.19 秒，不含 Python 套件啟動。**Visualization Acceptance：PARTIAL**。公開 SVG 使用去識別彙總，核對結構與數字，瀏覽器渲染尚未驗證。
