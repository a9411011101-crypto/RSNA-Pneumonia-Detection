# E0 結果

## Historical E0

| 指標 | 實際結果 | 來源 |
| --- | --- | --- |
| YOLO 獨立驗證 | P 0.407907、R 0.396004、mAP50 0.367336、mAP50–95 0.144456 | 歷史 Colab Notebook |
| Kaggle Late Submission Private Score | 0.11762 | 專案作者提供 |
| Kaggle Late Submission Public Score | 0.05952 | 專案作者提供 |

摘要登錄日期為 2026-12-02。原始切分清單與 Kaggle 回執待查證。參見 [E0 紀錄](../../experiments/E0.md)。


## E0 Rerun SSD

| Precision | Recall | mAP50 | mAP50–95 | 驗證影像 | 標註框 |
| --- | --- | --- | --- | --- | --- |
| 0.407014 | 0.384055 | 0.348584 | 0.138118 | 5,337 | 1,898 |

來源為 `e0_rerun_ssd_v1` 封存 Notebook 第 10 格的獨立 Validation。第 9 格的逐 epoch 驗證與訓練收尾驗證另有不同取值。獨立驗證數值已與正式 SSD ZIP 的 E0_metrics.csv 核對。原始 CSV、權重及完成標記保存在私有 ZIP。

| 影像分組 | 影像數 | TP | FP | FN | 至少一個 FP 的影像 | 每張平均 FP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lung Opacity | 1203 | 910 | 1087 | 988 | 582 | 0.903574 |
| No Lung Opacity / Not Normal | 2364 | 0 | 804 | 0 | 477 | 0.340102 |
| Normal | 1770 | 0 | 4 | 0 | 4 | 0.002260 |

來源為第 11 格。Confidence 0.10，NMS IoU 0.70，配對 IoU 0.50。TP、FP、FN 統計以框為單位。異常但無肺部陰影是後續 Hard Negative Mining 的觀察對象。

### 正式輸出圖與來源

以下兩張彙總圖直接取自 `e0_rerun_ssd_v1-20261203T155157Z-1-001.zip` 內 `e0_rerun_ssd_v1/`，並與 `next_experiment.json` 的 SHA-256 核對。先前版本取自同一 Notebook 第 12、13 格的內嵌顯示輸出。正式 PNG 的解析度較高，兩種輸出的位元與 SHA-256 均不同。

| 圖表 | ZIP 內相對路徑 | 先前 → 正式（像素） | 正式 PNG SHA-256 | 先前內嵌 PNG SHA-256 |
| --- | --- | --- | --- | --- |
| [訓練曲線](rerun-training-curves.png) | `evaluation/E0_training_curves.png` | 1211 × 611 → 2180 × 1100 | `fe4f28c92381f2b7e4996939fc71e6d241cb45656aa9b7022a637b04f5ecfe90` | `6a0eb35a6336a43e1b4a6fe6a02e80402bc6ed6481b9b5afbb10b7f579c4afe6` |
| [各類平均誤判框](rerun-fp-per-image.png) | `evaluation/E0_FP_per_image.png` | 811 × 371 → 1460 × 668 | `23fe81f19538e777ef861f327b74b2945e2c13a598f84ed0eeafe35be0bb1309` | `764720bde9e5ef543ad3ea06c8c4ecd2e206a799cb745d961e25d285255dc599` |

### 最終權重與第 10 個 epoch 備份

| ZIP 內相對路徑 | 大小（bytes） | SHA-256 | 核對依據 |
| --- | ---: | --- | --- |
| `weights/last.pt` | 6,225,642 | `716e4f3f3e2cedc6b694f4b37e441ede7527e7220ebdee7959f564c7e73e03f2` | 由 ZIP 內容計算。完成標記只記錄 best.pt 的雜湊。 |
| `resume/epoch-010/last.pt` | 18,449,379 | `30482681a1b9a055eb06ec5a8f69e16f2003db326a64727a39ad7a0e32f45980` | 與同目錄 `saved.json` 的 last_sha256 相符。 |

兩份檔案位元不同，分別列為最終產物與第 10 個 epoch 的續跑備份。此處僅核對檔案雜湊，未載入模型、比較模型參數或判定損壞。權重保留在私有 ZIP 及 Drive。
