# E6｜原 ROI 補件診斷與 TTA 工具交付

## v1.1｜原視角 Smoke 修復

Colab 已回報 v1 的 T0、來源與快取通過，但原視角 Smoke 未通過。E7 的 `generate → prediction_evidence → infer` 按原 quality-dev Manifest 順序，以每次 16 張呼叫同一 predictor。原樣轉回 1024 XYWH，保留 detector 輸出順序、浮點 confidence 與 FP32（`half=False`）。v1 將前 32 張一次傳入，本版恢復為 **0–15、16–31 兩次呼叫**。這是已確認的合約差異，實際不一致原因仍待 T4 重測。單張框的嚴格順序與 `rtol=0, atol=1e-5` 均維持。

使用新版 ZIP 與 Notebook，保留同一 Colab Runtime。第二格沿用 `/content/e6-tta-ssd`，輸出改用 `E6/tta/e6-tta-pilot-v1.1`。細節看執行日誌及 `identity-smoke-diagnostics.json`。報告逐張列 ID、框數、原順序下最大 confidence／XYWH 誤差與診斷配對的 IoU／順序變化；幾何配對只用來診斷。Notebook 補釘 Ultralytics 8.3.40，並輸出原／現有 runtime。第二格預設 `smoke_only=True`。通過後可設 `False` 重跑，已驗收的 Smoke 回執可重用。若仍失敗，保留 JSON 與原始 traceback 供審核，原 v1 目錄與回執繼續保留。

## ROI 唯讀診斷

原 ZIP 65,017,067 bytes，SHA-256 `2307db84567d521f9914648692ef3f7be9d293a11ea813d29cb0833168768ed4`，與 sidecar 相符。977 個原件及 479 批的雜湊、索引、FP32 陣列形狀與順序通過。重建索引允許跨環境浮點特徵微差，候選身分、座標及標籤以原件逐筆核對。使用原係數與 Scaler，三臂重現既有 dev AP 和正式偵測彙總。逐框輸出包含精確 PR／ROC、正負分位數、特徵與轉移資料，留在本機私有收件區。

| 臂 | Fit AP／ROC-AUC | Dev AP／ROC-AUC |
| --- | --- | --- |
| A | 0.432977／0.822439 | 0.290047／0.890726 |
| B | 0.565895／0.869294 | 0.138870／0.854108 |
| C | 0.362028／0.767906 | 0.037672／0.685104 |

![凍結 A/B/C 擬合資料及 dev 候選 AP](roi-frozen-fit-dev.svg)

B−A 從 fit 的 +0.132918 反轉到 dev 的 −0.151177。這支持樣本外排序不穩的診斷，也符合過度擬合或分布差異的假設。Fit 使用抽樣負例且是 in-sample，不能單獨辨別原因。B 的 dev ROI 標準化值中 840 個元素絕對值 >10，fit 為 201 個，樣本量不同。定位品質的實證仍是全候選高 IoU AP 下跌。逐 GT 的最佳幾何框診斷顯示，19 筆新增與 7 筆失去的 GT 均可對應到原有重疊框。兩組的最佳框 IoU 中位數為 0.760／0.784，B 減 A 品質分數的中位數為 +0.0197／−0.0093。這是固定座標下的分數選擇與配對效應線索，無法確定是哪種 ROI 影像資訊造成。低信心 5% 背景預算重現 A／B／C 的 4／10／4，原有 CI 跨 0。維持 Research Value 與原 E1 Transfer 門檻，現有證據不足以優先改良全域 ROI。

## Colab 操作

1. 開啟 [TTA Notebook](../../notebooks/RSNA_E6_TTA_Pilot.ipynb)，選 Tesla T4。第一格上傳 `rsna-e6-tta-pilot-v1.zip` 及同名 `.zip.sha256`，核對成員後安裝依賴。
2. 第二格掛載原 Drive 專案，核對 E7 來源、Epoch 5 checkpoint、T0 及原視角 Smoke，再做翻轉與固定三臂評估。原封存需要的檔案及成本見 [協議](tta-consistency-protocol.md)。暖快取 T4 約 2–8 分鐘，CPU 約 5–20 分鐘，冷快取另計；正式 GPU 尚未實測。
3. 中斷後用同一工具和 Drive Run 重跑。程式依輸入身分及各批 SHA 回執重用已驗批次。下載的 summary 為私有交付，完整日誌、flip archive 及逐框特徵留 Drive E6/tta/e6-tta-pilot-v1。優先回傳 summary、身分及日誌進行驗收。

## Visualization Acceptance

ROI 圖由私有診斷中的實際彙總生成，採用 A/B/C 既有配色。ROI 精確曲線及病例歸因保存在私有 JSON。TTA 沿用已渲染的 [設計圖與獨立驗收](tta-consistency-protocol.md#visualization-acceptance)。正式 TTA 結果圖與真實 Colab GPU 驗收均 Pending。兩次自主提交額度、既有 Freeze 與歷史正式成果維持。
