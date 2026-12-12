# E6｜最後一輪探索待核准協議

**執行後狀態。** 兩軌正式 Intake 均已完成，未通過以下原定門檻。依政策停止新模型開發，保留最佳方案及兩次自主提交額度。[FE-SHIFT 結果](fe-shift-results.md) · [FE-SMALL 結果](fe-small-results.md)

LPQ-01、TFM-01 保留 Research Value。Private Best TTA 0.14064，距 0.15000 為 0.00936，自主額度餘兩次。FE-SHIFT／FE-SMALL 為最後兩軌，正式 GPU 授權分開。兩軌皆失敗即依研究者決策結束模型開發。任一軌通過只進入候選凍結、獨立驗證與另行核准外評，禁止另開搜尋。

## FE-SHIFT｜固定 E1 單一平移視角

既有翻轉帶來外部改善，但一致性重排在內部伴隨背景代價。TFM-01 的中點修正沒有高 IoU 淨增。平移檢驗相同模型的取樣相位與位置敏感性。固定原生 512 PNG **向右 8 像素**（1.5625%，相當於 1024 座標右移 16 px），以最左列邊界複製填左側，不循環、不插值。8 小於最大特徵步距且非 16／32 的倍數；方向只按水平單軸規則固定，非根據 GT 或外部分數挑選。結果限於此方向與幅度。有效區間為平移影像的 x∈[8,512]，逆映射先減 8，再乘 2；拒絕接觸填補區外或超框的候選。原圖右緣被裁掉，該區由原視角保留。

只讀正式 Calibration 2,668 張、既有 D0（A+T2）翻轉批次與 E1 權重。比較 S0 Original+A、S1 Original+Flip 固定 T2、S2 S1 加固定 Shift 救援。S2 只在 S1 已有框的影像，從原始信心 (0.05,0.10] 且與 S1 最大 IoU <0.20 的原框，選可與逆映射 Shift 框 IoU ≥0.50 一對一配對的候選。固定貪婪排序為 IoU 降序、原候選 rank、Shift rank，最多新增一框；新增框保留原信心、原座標及原類別，不修改 S1。不符合者原樣保留。既有 .20／.50 只用作預先固定的去重／一致性契約。另報 Shift 封存的 GT 覆蓋與 S1 未覆蓋數，僅為診斷上限。比較不以 GT 選框。

先核對 S0／S1 AP 與來源。以 S2−S1 為唯一主要比較，報八 IoU、GT 增失、尺寸 Recall、高 IoU、背景新入分母及三類 FP。使用影像分層 paired bootstrap 20,000、seed 42。提案成功閘門須同時達 ΔAP ≥+0.005、95% CI 下界 >0、Small ≥+3 pp、高 IoU 命中不降、Overall ≥−1 pp、Medium／Large 各 ≥−5 pp、背景 FP ≤+5%、零分背景影像不增；並另按既有四級政策判斷是否可申請凍結。來源或 Smoke 不符、無介入、任何閘門失敗即停止。只測一個 Shift，不追加方向或幅度。預估 T4 15–45 分、CPU 10–25 分，依實測調整排程；SSD 需容納固定 PNG cache 以及 2,668 張來源，Drive 預留 0.5 GiB 給新增封存及收據。

## FE-SMALL｜等更新量小病灶導向取樣

既有 Small 診斷的主因是定位合格框入場分數不足（232／337）。R768 單視角影響低／高 IoU 不一，盲升解析度欠證據；增強、損失權重與特徵層都會改變其他機制。唯一改動為 **Train-only 小病灶影像曝光比例**。從已驗代理的 detector-fit 15,370 張取 SHA-256 字串排序首 1,708 作新 Dev，餘 13,662 作 fit。排序帶固定字首與 seed。排除歷史 detector-dev、Quality Fit／Dev，且與整個原正式 Validation 互斥。這是對新兩臂獨立的 Train-only 選模資料，已反覆用於歷史模型的原 Train 身分不等於全新自然人驗證。Small 一律使用既有 1024 座標 GT 面積切點。

兩臂皆從相同官方 COCO YOLOv8n 初始化 SHA、相同監督與優化參數，512px、FP32、batch 16、seed 42、5 epochs。Uniform 對照每張一次；Small 臂按固定雜湊排序，以含 Small 的部分影像多曝光一次，置換等數不含 Small 的 fit 影像，置換數為 floor(Small-fit 影像數／4)。維持原 fit 名單、總曝光數、總更新預算和所有增強，逐 epoch 只由標準 loader shuffle。相同曝光 ID 可用獨立軟連結名稱實作；訓練前以實際 loader 檢查名單。兩臂各自依固定 Dev native mAP50–95 最高、同分最早選 checkpoint，再以同一正式 NMS／A 操作點評估。舊 E1 曾使用原 Train，且不是同一更新預算，故不能當因果對照或用來初始化。共兩次正式 detector 訓練。

以 Small 臂−Uniform 為唯一主要比較。提案成功閘門：Small Recall ≥+3 pp 且影像級 paired 95% CI 下界 >0；Overall Recall ≥−1 pp，Medium／Large ≥−5 pp，全圖 AP ≥−0.002 且 AP CI 下界 ≥−0.002，背景 FP 增幅 ≤5%，高 IoU 命中不降。報全尺寸、各 IoU、背景／重複／定位 FP、新增／遺失 GT。患者級依背景／陽性分層配對，20,000 次 seed 42。資料不符、任一組少於 100 個 Small GT、超固定每臂 90 GPU 分鐘護欄、或任何閘門失敗即停止。不補跑其他種子或增強。規劃兩臂合計 T4 90–180 分，歷史短程代理較快但不視作新兩臂實測；SSD 約 15–30 GiB，Drive 兩臂 checkpoint／候選與收據預留 2–5 GiB。

## 工程與驗收狀態

固定版本 Notebook 分別為 [Shift](../../notebooks/RSNA_E6_FE_SHIFT.ipynb) 與 [Small](../../notebooks/RSNA_E6_FE_SMALL.ipynb)。預設準備模式。正式 GPU 必須另經使用者核准，且先通過隔離 Smoke。既有 Resolution v1.4 工具 ZIP 僅供已版本化的共用函式，完整新流程在各 Notebook。資料與持久化位置是私有 Drive 固定子路徑。進度、候選批次與逐輪回執依各 Cell 說明。實際 Colab、CUDA 續跑、視覺渲染及 Drive 讀寫待核准後的 Smoke 驗證。

共用函式包為 `rsna-e6-final-exploration-tools-v1.zip`。它沿用已驗的 Resolution v1.4 程式與 Freeze，另加入既有正式來源回執及設定。SHA-256 為 `eecede8f17445685205464e633d72bffe6f27086715a17b717b369014bc95557`。Drive 預設 `E6/tools/`，缺檔可依 Notebook 提示上傳，成功驗 SHA 才寫入。兩份 Notebook 都不依賴 Git Clone。

本機核對原 Train CSV SHA，重建歷史四角色逐位元一致，FE-SMALL 固定再切分為 fit 13,662／Dev 1,708，Dev 有肺不透明 394、正常 551、非肺炎異常 763 張；尚須原 GT 確認各組至少 100 個 Small。FE-SHIFT 的固定 E3、翻轉 intake 及 E1 checkpoint 指紋沿用正式來源，首次 Colab 要重驗原視角封存對齊。先完成兩份 Notebook 的來源 Cell，另經核准後才執行各軌 Smoke；需見到真實進度、候選框來源與完整回執，並驗證 Runtime 重置後不重做已保存的正式批次／epoch。

| 驗收 | 狀態 |
|---|---|
| Research／Data Integrity | **PARTIAL**。協議、固定分割、邊界／映射、相同曝光預算與來源契約已做本機檢查，原始 Drive 來源與實際 GPU loader 待驗。 |
| Data Discovery & I/O | **PARTIAL**。固定來源、SHA 工具上傳與無全域搜尋；Colab ZIP／PNG 吞吐未量測。SSD 來源 staging 在重置後可由同一已驗快取重建。 |
| Execution／Notebook | **PARTIAL**。三項合成回歸覆蓋逐格準備模式、平移邊界、等曝光、鎖定、原子回執拒絕毀損、ZIP SHA。真實 CUDA、逐輪 loss、配對與 ETA 待 Smoke。Notebook 提供階段計時、持久化環境診斷快照及訓練器原生進度；完整 Colab 輸出捕捉仍待現場核對。 |
| Persistent Resume | **PARTIAL**。本機分片契約與毀損拒絕通過。正式 Shift 每 16 張保存，Small 的推論每 16 張、訓練每 epoch、bootstrap 每 500 次保存。CUDA／Ultralytics 跨 Runtime 恢復語意及重置後訓練的可重現程度待驗，無位元等價聲明。 |
| Visualization／Delivery | **PARTIAL**。兩份 Notebook 有按正式產物生成的莫蘭迪圖表，尚無正式數值與渲染。共用工具 ZIP、成員 SHA、CRC 及隔離引入／Freeze 核對通過。 |
