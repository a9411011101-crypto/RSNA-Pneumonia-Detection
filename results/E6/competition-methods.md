# E6｜候選框 Confidence 瓶頸與競賽方法

固定 Calibration 的 337 個 Small GT 中，67 已命中，232 有合格定位框但入場信心不足，29 定位不足，6 卡在衰減後門檻，3 無封存候選。232 個是既有候選覆蓋機會，實際救援仍受候選競爭、背景 FP 與跨 IoU 配對影響。分類信心低可以和良好定位並存。形狀錯誤、NMS 誤抑制、跨變換不穩及標註差異要分開檢驗。 [原診斷](../E7/round2/e1-transfer-complement.md)

| 方法 | 原始機制與解決問題 | 本專案證據、可重用資源和成本 |
|---|---|---|
| 第 1 名 Ian Pan 等 | 作者公開分類器與異質 detector 流程，包含 RetinaNet、Deformable R-FCN 與 relation network，並明載按第一階段資料訓練。候選生成、影像決策與融合使用不同模組 | 本專案 E5 已測全圖輔助，對特定增量框群分離有限。保留候選生成與驗證分工，ROI 提供新的局部像素。完整異質方案有額外訓練／部署成本，Stage 1 方法不直接移植。 [作者程式](https://github.com/i-pan/kaggle-rsna18) · [RSNA 名次](https://www.rsna.org/media/press/i/2059) |
| 第 2 名 Dmytro Poplavskiy | 改造 RetinaNet、以細尺度 P2 小錨點處理較小框，跨 fold 輸出在入場與 NMS 前整合，按跨模型分布調整框尺寸 | E6 的 E2／E4-H 是 NMS 後封存，並集／WBF 失敗不能推論 P2 或 pre-NMS。若 ROI 驗證顯示候選覆蓋受限，再審高解析度 head。需另核准訓練與部署成本。 [作者說明](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/writeups/dmytro-poplavskiy-ods-ai-2nd-place-solution) · [論文](https://openaccess.thecvf.com/content_CVPRW_2020/papers/w22/Gabruseva_Deep_Learning_for_Automatic_Pneumonia_Detection_CVPRW_2020_paper.pdf) |
| 第 3 名 Phillip Cheng | 兩種 ResNet RetinaNet 的重疊框坐標加權，全域收框的收益由作者在 Stage 1 觀察。按投照別改門檻未帶來改善 | S2 未支持本專案全域縮框，E7 WBF 亦有反證。可保留標註差異解釋，有新框級定位證據才考慮選擇性修正。 [原討論](https://www.kaggle.com/c/rsna-pneumonia-detection-challenge/discussion/70632) · [作者程式](https://github.com/pmcheng/rsna-pneumonia) |
| 第 4 名 16bit.ai／layer6 | 使用較低入場分數與多 detector 交集，再以加權框及 DenseNet 驗證。也試過只在高信心框出現後放寬第二病灶，未納入最後 ensemble | E2 與 E1 的既有同圖重疊也支持大量背景誤報。ROI 或 TTA 是較獨立的驗證信號，完整 ensemble 代價及 Small 漏檢風險高。 [原技術文件](https://www.cs.toronto.edu/~guangweiyu/pdfs/rsna2018.pdf) |
| 第 18 名 OsciiArt | SENet／SE-ResNeXt＋DeepLabV3+ 以框內接橢圓作弱 mask，遮罩生成框並以峰值給分，用翻轉及多折集成。作者回報全圖分類選框與 LGBM 未帶來所求增益 | E5 的相似假設已有局部負面證據，未驗遮罩或翻轉一致性。分割提供獨立空間訊號但需額外訓練。TTA 可以先驗原圖、翻轉逆映射的一致性，避免直接並集。 [作者說明](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/writeups/osciiart-18th-solution-senet-deeplabv3) |
| IoU-Net | 額外預測候選與匹配 GT 的定位 IoU，用來輔助 NMS 與修正 | E7 尚無獨立 IoU 頭。可先用 ROI cache 檢驗高 IoU 分離。若支持，多門檻 quality head 初估 25–55 分鐘，實際改幾何另案。 [原論文](https://arxiv.org/abs/1807.11590) |
| GFL | 在分類表示帶入定位品質，以分佈表示 box 回歸 | YOLOv8 已有定位感知分派和 DFL，未驗本專案完全改用 GFL 的增量。先測可取得的 ROI 訊號，重訓及 head 更換成本另評估。 [原論文](https://arxiv.org/abs/2006.04388) |
| VarifocalNet | 用 IACS 表達物件存在與定位品質，Varifocal Loss、星形特徵與 refinement 改善候選排序 | Learned Quality 的二元 TP 配標成果無法回答高 IoU 排序。先用相同候選和經驗證的 ROI，檢驗品質標註的增量再考慮新頭。 [原論文](https://arxiv.org/abs/2008.13367) |

部分 Kaggle 直接頁面回傳空白，以上以作者公開寫作的索引、正式論文或程式交叉核對。指定 VarifocalNet CVF PDF 無法直接開啟，使用作者 arXiv 版本。官方 Evaluation 頁本次未取得可讀規則全文，本專案 Official Metric Parity 仍 **INCONCLUSIVE**。歷史排行榜與 COCO 結果不作本專案增益預測，未重用外部競賽權重。 [Kaggle 評分來源](https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/overview/evaluation) · [既有稽核](../../docs/leaderboard-audit.md)

## 專案 YOLOv8 的實際品質學習

E1 的 E0 SSD 基線配置釘定 Ultralytics **8.3.40**。對應的 v8DetectionLoss 使用 Task-Aligned Assignment，依分類分數與重疊選擇正樣本及產生軟分類目標，分類損失採 BCEWithLogits。框損失採 CIoU，並使用 DFL 學習框邊距分佈。分類分數已有間接定位監督。現有封存仍缺獨立的候選實際 IoU 預估，無法保證分數順序與各門檻定位品質一致。ROI 多 IoU 比較的問題是能否在現有機制上取得額外訊號。 [正式設定](../../configs/E0.json) · [版控損失原碼](https://github.com/ultralytics/ultralytics/blob/v8.3.40/ultralytics/utils/loss.py) · [版控 TAL 原碼](https://github.com/ultralytics/ultralytics/blob/v8.3.40/ultralytics/utils/tal.py)

本專案 RSNA-style AP 按影像與八個 IoU 門檻配對，分母與 COCO 的全域排名及召回整合不同。只對 confidence 作單調變換且保持輸出集合及同圖配對時，RSNA-style 分數不變。應追蹤入場、終值、配對順序、NMS 和 TP/FP/FN 的變化。資料域與標註差異另驗，不從 confidence 單獨推論。

## Pilot 後最多三個方向

1. **ROI 選擇性救援**。若新增低信心 TP 在固定背景預算下仍可辨識，提案單模型 Transfer，重配對查 A 原有 TP、Small 與 Duplicate 是否受損。 [預登記](roi-pilot-runbook.md)
2. **多 IoU ROI 排序**。若局部像素對高 IoU 有辨識力，另案比較同候選的原分數、非 ROI 品質頭、ROI 品質頭。若只能區分有無病灶，先保留分類結果。LR 表達不足時才提出一個 LightGBM、MLP 或輕量 ROI CNN 對照。
3. **獨立 TTA 穩定性**。保留原圖／水平翻轉的最小一致性驗證，做座標逆映射、位移、分數變化、跨變換支持，對背景與真命中一起評估。估準備與測試 30–60 分鐘另加一次 T4 前向，尚未實測。背景框也可能穩定。ROI 的成敗不決定 TTA 是否有效。若 ROI、定位品質或 TTA 有實證，才有理由另審 E2／E4-H 的獨有框或條件式雙模型。
