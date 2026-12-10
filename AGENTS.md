# 專案協作規範

- 新增或改版所有長時間實驗工具時，必須依 [長時間工作監控驗收](docs/reporting-workflow.md#長時間工作監控驗收) 驗證真實階段／工作量、heartbeat、資源、私有串流日誌及 Resume。監控程序或子程序存活只代表存活，工作進度須由實際計數或回執證明。Notebook 下載使用 `colab_files` 避免全域名稱衝突。已完成 Run 使用原版工具與回執。

- 整理 E2～E6 前讀取 [報告持續更新規範](docs/reporting-workflow.md)。每組成果完成時，同步更新 [組員報告指南](docs/report-guide.md) 及規範列出的既有入口。 驗收時附上 [資料缺口與補件報告](docs/reporting-workflow.md#資料缺口與補件報告)。
- 每次完成實驗、診斷、模型比較、研究階段或重要決策，依 [視覺化索引](docs/visualization-index.md) 檢查適用圖表、同步 GitHub 入口與歷史比較。具研究價值的結果須有以正式來源重現的圖表，重要圖直接嵌入報告。採繁體中文、必要英文術語及一致的莫蘭迪色系，保留歷史圖與原研究定位。
- 每次實驗交付使用[固定回報表與獨立 Visualization Acceptance](docs/reporting-workflow.md#交付驗收規範)，附圖表連結、實際渲染證據及剩餘缺項。逐項標記 PASS／PARTIAL／FAIL／N/A。正式結果、Colab 或渲染待驗時如實揭露，且圖表缺數時標記 Pending。
- 只引用已核對的正式結果。回報值、Planned、Smoke 和未驗證項目須明確標記。未執行的測試不可標為通過。
- 沿用既有文件與程式。保留 E0／E1 歷史正式結果，每份新結果和圖表須有來源、設定及 Run ID。
- 私有醫學影像、個別資料、權重、Dataset ZIP 和憑證保留在私有儲存位置，提交前核對檔案清單。
- 更新後執行與變更相符的測試和相對連結檢查。Commit、Push 或 Merge 需有使用者明確要求。
- 清理私有收件前先驗證私有備份與可回復性，提交清理清單，等使用者第二次明確確認。 [私有收件清理驗收](docs/reporting-workflow.md#私有收件清理驗收)
