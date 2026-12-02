# RSNA-Pneumonia-Detection

正式繳交包含一份 Colab Notebook `RSNA_Final.ipynb` 和本 GitHub Repository 連結。GitHub 保存研究紀錄、設定、程式版本及可公開的結果。

## 研究進度

| 實驗 | 狀態 | 成果或後續工作 |
| --- | --- | --- |
| [E0](experiments/E0.md) | Completed | YOLO 驗證已完成，指標待匯入。Kaggle Late Submission Private **0.11762**、Public **0.05952** |
| [E1](experiments/E1.md) | Planned | 待定義假設與主要變因 |
| [E2](experiments/E2.md) | Planned | 待定義假設與主要變因 |
| [E3](experiments/E3.md) | Planned | 待定義假設與主要變因 |
| [E4](experiments/E4.md) | Planned | 待定義假設與主要變因 |
| [E5](experiments/E5.md) | Planned | 待定義假設與主要變因 |
| [E6](experiments/E6.md) | Planned | 待定義假設與主要變因 |

[ResNet18 分類器](results/resnet18/README.md)已完成，Validation AUC 為 **0.8852**。其實驗編號與原始產物待確認。

目前正在建立研究架構並登錄既有成果。下一步是備份 E0 Notebook，匯入可驗證的結果及設定，再定義 E1 的比較條件。

## 正式 Notebook 入口

[RSNA_Final.ipynb 規劃](docs/final-notebook.md)。所有實驗完成後才會在根目錄建立正式 Notebook，並在此提供 Colab 入口。

## 專案目錄

| 目錄 | 用途 |
| --- | --- |
| [src/](src/) | 共用程式 |
| [configs/](configs/) | E0～E6 設定草稿 |
| [experiments/](experiments/) | 個別實驗紀錄 |
| [results/](results/) | 已完成實驗的可公開指標與圖表 |
| [notebooks/archive/](notebooks/archive/) | 原始 Notebook 備份與匯入規範 |
| [docs/](docs/) | [實驗總表](docs/experiment-matrix.md)、[開發日誌](docs/development-log.md)、[資料流與重現流程](docs/reproducibility.md) |
| [tests/](tests/) | 測試程式 |

模型權重、原始影像及大型資料保存在 Google Drive。
