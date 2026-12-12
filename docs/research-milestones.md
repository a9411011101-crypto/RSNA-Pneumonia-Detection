# RSNA 肺炎偵測｜研究路線與實驗里程碑

Research Roadmap & Experimental Milestones

下圖保留歷史研究階段與當時最佳值。現行歷史最終 Private Best 為 D3 **0.14161**，自主提交 **8／8**。正式重訓與 Intake 已完成，紙本定稿與教師端存取待確認。 [最終交付](final-delivery-phase9.md) [最終結案](../results/E6/final-model-closure.md) · [Notebook](final-notebook.md)

六階段按研究邏輯分組，跨組箭頭表示證據如何影響下一個決策。Checkpoint 2 是已發布的 E0～E4 課堂報告里程碑；S1／S2 亦已歸檔於相同版本。未找到足以核定 Checkpoint 1 正式版本的紀錄。 [Checkpoint 2](https://github.com/a9411011101-crypto/RSNA-Pneumonia-Detection/releases/tag/v0.2.0-checkpoint2) · [實驗總表](experiment-matrix.md)

![A：研究演變與結案](figures/a-research-evolution.svg)

圖 A 保留方法分支、停止政策與歷史外部選擇。來源為[實驗總表](experiment-matrix.md)與[決策導覽](E3-E6-research-decision-review.md#現行決策導覽)；箭頭表示證據推進，平行節點不代表同日執行。

<details>
<summary>歷史六階段流程圖</summary>

```mermaid
flowchart TB
    subgraph P1["階段一｜基礎模型建立"]
      E0("E0 Historical／Rerun<br/>保留歷史分數與重現差異") --> E1("E1 延長訓練<br/>固定 YOLOv8n 基準")
      E1 --> E2("E2 比較模型容量<br/>YOLOv8s 未一致改善")
    end
    subgraph P2["階段二｜模型與偵測策略最佳化"]
      E3("E3 Confidence／NMS<br/>選回原操作點") --> E4("E4 Hard Negative Mining<br/>E4-H Private 0.12882")
      E4 --> CP2("Checkpoint 2｜已發布")
      CP2 --> E5("E5 分類輔助融合<br/>F2 Public 0.09126")
    end
    subgraph P3["階段三｜錯誤分析與研究問題定位"]
      S1("S1｜定位與低信心漏檢<br/>Small Recall 仍偏低") --> S2("S2｜全局縮框未勝原框")
      S2 --> S3("S3｜候選品質與 Oracle<br/>互補命中伴隨誤報風險")
    end
    subgraph P4["階段四｜證據導向改善與競賽突破"]
      R1("E7-R1 重疊抑制<br/>Holdout 0.204820｜Private 0.13029") --> F("E7-R2 融合／WBF｜No-Go<br/>互補命中未抵銷背景 FP")
      F --> N("重用 NMS 封存<br/>Linear／Gaussian Soft-NMS｜原 No-Go")
      N --> T("最後一次門檻修正<br/>0.050 通過原 Recall 限制")
      T --> G("回顧 280 筆決策<br/>四級制度與一次性探索例外")
      G --> H("雙候選 Freeze → Holdout<br/>CPU CSV → Kaggle Stage 2")
      H --> A("A｜Balanced Research Best<br/>Holdout 0.210057｜完整 Go<br/>Public 0.07936｜Private 0.12976")
      H --> B("B｜當時 Private Best 與探索 AP 最佳<br/>Holdout 0.225822｜Private 0.13407<br/>Public 0.05555｜歷史 No-Go<br/>Small Recall −3.04 pp")
    end
    subgraph P5["階段五｜候選框品質學習"]
      L("已完成｜Pilot、唯一 Freeze Holdout 與賽後驗證<br/>AP 0.212865｜Private 0.13177<br/>E5 互補診斷完成｜Research Value")
      C("Conditional｜ROI CNN")
      L -.-> C
    end
    subgraph P6["階段六｜最終整合與研究結案"]
      E6("E6 既有元件篩選完成<br/>Train-only ROI Pilot｜Research Value<br/>P1 探索提交｜Private 0.13961")
      CP3("Conditional｜Checkpoint 3")
      E6 --> TTA("TTA｜Research Value<br/>外部 Private Best 0.14064")
      TTA -.-> BG("待審｜背景誤判改善 · #7")
      BG -.-> CP3
    end
    E2 --> E3
    E5 --> S1
    S3 --> R1
    A -.-> L
    B -.-> L
    L -.-> E6
    classDef base fill:#e0e9f0,color:#243549,stroke:#718396;
    classDef error fill:#ece6f0,color:#392d44,stroke:#8d789b;
    classDef verified fill:#e1eee5,color:#213d30,stroke:#618270;
    classDef decision fill:#f3e9d7,color:#473419,stroke:#a58757;
    classDef future fill:#edefef,color:#343d44,stroke:#757e85,stroke-dasharray:5 4;
    class E0,E1,E2,E3,E4,E5 base;
    class S1,S2,S3,F,N error;
    class CP2,R1,A verified;
    class T,G,H,B decision;
    class L,C,E6,CP3 future;
```

</details>

實線表示已取得證據的研究路徑，虛線表示待核准或待來源驗收。最佳值使用各自協議。 [最新全表](../results/external/current_scores.csv) · [Soft-NMS 結案](../results/E7/round2/soft-nms-closure.md)

E6 TTA 後已完成背景與定位 CPU 診斷。 [假設演變及 Discussion](research-insights.md)
