# 內部評分可靠性（Internal Evaluation Reliability）

## 現行共同 Holdout 與外部比較

![共同 Holdout RSNA-style AP 與 Public／Private 散點](../results/external/holdout-external-pairs.svg)

依[權威 CSV](../results/external/current_scores.csv)納入 14 個有共同 Holdout 與外部分數的記錄。排除兩版 E0、D3 與等價別名。A、B、F2、P1、T1、T2 用色標示；點位以原始分數繪製。A 與 T2 的 Holdout 和 Private 順序相反。樣本與模型共享、評估用途不同，方向差異僅供描述。**Official Metric Parity: INCONCLUSIVE**。

## 歷史快照｜納入 Learned Quality 0.05

共 11 個具相同 2,669 張 Holdout 及外部分數的方法。維持排除 E0、等價別名及不同評分協議的規則。Spearman 同分取平均名次。方向一致率以 E1 為基準，排除任一端持平的比較。

| 對照 | Pearson | Spearman | 排除 E1 後 Pearson／Spearman | 相對 E1 方向一致 |
|---|---:|---:|---:|---:|
| Public | −0.132 | −0.158 | −0.124／−0.138 | 2／6 |
| Private | +0.685 | +0.636 | +0.692／+0.661 | 7／10 |

Learned Quality 的 Holdout 與 Private 高於 E1，Public 低於 E1。Public 下降原因未知。E1 外部分數為研究者歷史回報。方法共享模型與資料，Holdout 及外部測試集已重複觀察。相關性僅為描述統計，Official Metric Parity 維持 INCONCLUSIVE。賽後截圖確認分數，伺服器端上傳位元仍未核實。 [更新值](../results/external/current_analysis.json) · [散點圖](../results/external/current_internal_external.svg)

## 歷史快照｜納入 Soft-NMS A、B

本版新增兩個凍結候選，納入 10 個有共同 Holdout 的方法。沿用原 Pearson、Spearman 平均名次，以及相對 E1 且排除持平的改善方向。E0 與方法別名排除。E1 外部分數是研究者歷史回報。

| 對照 | Pearson | Spearman | 排除 E1 後 Pearson／Spearman | 相較 E1 方向一致 |
|---|---:|---:|---:|---:|
| Public | 0.019 | 0.006 | 0.023／0.035 | 2／5 |
| Private | 0.639 | 0.515 | 0.650／0.533 | 6／9 |

A 的 Holdout AP 升、Private 降。B 的 Holdout AP、Private 升，Public 降。E1、R1、A、B 在七項共同 Holdout 軸都位於前緣。Public 與 Private 各按單軸維持獨立。方法共享模型與樣本，Holdout 與 Hidden Test 均已重複觀察，統計僅限描述，Official Metric Parity 仍為 INCONCLUSIVE。 [10 組方法的固定版本圖表與數據](https://github.com/a9411011101-crypto/RSNA-Pneumonia-Detection/tree/2ee247e18bf390c9a0528810401ed4bad8958d1c/results/external)

## 歷史快照｜原八組對照

共同 Holdout 的 RSNA-style AP 支持固定切分上的誤差診斷、候選篩選與凍結比較。這八組的排名與 Kaggle 對應有限，尤其 Private。內部評分仍適合量化哪類錯誤改變、在 Calibration 選擇策略、在凍結 Holdout 檢驗假設；外部表現應以實際提交另行查核。

## 納入規則

納入同一 2,669 張共同 Holdout 且有 Public／Private 分數的 E1、E2、E4-R、E4-H、E5-F1／F2／F3、E7-R1。用既有完整精度 AP 與截圖／回報原精度計算。E1 Kaggle 分數為歷史研究者回報，E4 共同 Holdout 是已核對切分的 Colab 彙總。E0 兩版缺共同 Holdout，E3／S2／E5-D0／D1 與 E1 相同而排除重複計數。S1、S3 是診斷，E5-B 是分類 ROC-AUC，E6 與 E7 後續輪無正式值。Full Validation 與 YOLO 原生 mAP 不納入。 [跨模型比較表](../results/external/external_evaluation_summary.csv) · [E7 Holdout](../results/E7/round1/confirmation.json) · [E7 Kaggle 回執](../results/E7/round1/external-acceptance.json)

## 分差、排名與改善方向

下表為 Holdout AP 減 Kaggle 分數的絕對分差。資料與評分條件不同，分差本身無法衡量評分器誤差。

| 方法 | Holdout − Public | Holdout − Private |
| --- | ---: | ---: |
| E1 | 0.112621 | 0.069011 |
| E2 | 0.103184 | 0.067394 |
| E4-R | 0.108357 | 0.037317 |
| E4-H | 0.119944 | 0.053774 |
| E5-F1 | 0.111963 | 0.068733 |
| E5-F2 | 0.092917 | 0.061247 |
| E5-F3 | 0.112513 | 0.068673 |
| E7-R1 | 0.125460 | 0.074530 |

| 共同 Holdout 對照 | Pearson r | Spearman ρ | 排除歷史回報 E1 後 r／ρ |
| --- | ---: | ---: | ---: |
| Kaggle Public | 0.654 | 0.304 | 0.648／0.371 |
| Kaggle Private | 0.174 | 0.071 | 0.205／0.036 |

Pearson 使用原始分數。Spearman 對同分取平均名次，再對名次計 Pearson。E7-R1 居內部與 Private 首位，E5-F2 居 Public 首位、Holdout 第六。E4-H 的 Holdout 低於 E1、Private 高於 E1，顯示名次改變。以 E1 為基準，Private 改善方向與內部一致 **4／7**；Public 去除三個持平案例後一致 **2／4**。E4-H 相較 E4-R 在三欄都改善。E7-R1 的內部 AP 提升 0.012839（6.69%），Private 提升 0.00732（5.95%），Public 持平。其框級 Precision 與去重效益由內部標註支持，Kaggle 分數不提供逐框原因。 [E7-R1 驗收](../results/E7/round1/external-acceptance.md)

## 解讀限制

- 八個方法共享模型、候選框及資料，包含數個 E1 衍生策略。相關係數是此比較集合的描述量，未作獨立樣本的推論、顯著性檢定或因果歸因。
- Holdout 與 Hidden Test 的影像分布、標註程序與病灶框分布可能不同。已有主辦團隊論文支持資料與標註差異，現有提交無 Test GT，預測分布與分差無法確認特定差異的效應。 [既有證據](leaderboard-audit.md) · [預測分布](../results/external/README.md)
- 共同 Holdout 曾多次使用，Kaggle Hidden Test 已參與後續方向選擇，兩者皆有選擇偏差。正式對照仍需只在 Calibration 選擇、先凍結再評估 Holdout，保存負向結果及配對不確定性。
- **Official Metric Parity 維持 INCONCLUSIVE**。同資料與同預測的本機交叉驗證通過。不同資料集上的分差及排名無法證明與 Kaggle 官方評分器等價。 [評分稽核](leaderboard-audit.md)
