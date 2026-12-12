# E6｜最後兩次 Stage 2 探索性外部評估

本頁保存提交前驗收快照。兩案已賽後完成，分數與預算見 [最終結案](final-model-closure.md)。

研究者核准第 7 次 E1+A／T1、第 8 次 TTA／TFM-01 D3。兩案已共同凍結、待手動提交，自主預算仍為 **6／8 已用、2 次剩餘**。E6 新模型開發結束，FE-SMALL-30 延伸取消。T1 保留原對照角色、D3 維持 Research Value。既有門檻與 Private Best T2（0.14064）沿用原紀錄。 [提交台帳](../../docs/leaderboard-submission.md#提交治理與台帳) · [T2 結案](tta-external-closure.md) · [TFM-01](tfm01-results.md)

## 凍結與研究目的

- **#7 E6-E1-A-T1-stage2.csv** 固定分數 `0.95s + 0.025`，接 A 政策，保留原圖座標。與同源 T2 的外部對照可描述一致性打分所伴隨的差異。
- **#8 E6-TTA-TFM01-D3-stage2.csv** 固定沿用 T2 候選、配對、排序、分數及入場規則。對已配對且移動後完整留在影像內的框取兩視角中心等權中點，保留原寬高。未配對或越界沿用原框。與 T2 的外部比較用於觀察中心修正。

兩案一併固定於第一份提交之前。先前外部結果用於選定外部對照，未用於更改本輪固定公式與參數。Hidden Test 曾重複使用，外部成績只能作探索性觀察。 [聯合 Freeze](final-stage2-pair-freeze.json) · [CPU 匯出程式](export_final_pair.py)

## 驗收

Run ID `e6-final-stage2-pair-v1`。兩個來源 ZIP 的 SHA-256 與歷史回執一致，完整 ZIP CRC 通過。原圖及翻轉 Test 各 188 批，Manifest、批次成員雜湊、影像尺寸、固定 ID 與順序核對通過。既有 E1 與 T2 CSV 逐位元重播通過。兩份 CSV 通過 3,000 張唯一 ID、Sample Submission 順序、框座標與分數、空預測、固定序列化及策略約束驗證。獨立程序重跑得到逐位元相同的兩份 CSV、SHA-256 sidecar 及驗收摘要。

| 序號與本機私有匯出檔 | SHA-256 | 框數 | 有框影像 | 空預測 |
|---|---|---:|---:|---:|
| #7 `E6-E1-A-T1-stage2.csv` | `8966b34f4de739a79c067ced938b2024238ac4b9362378f814a0d5ea77c911d8` | 1,898 | 893 | 2,107 |
| #8 `E6-TTA-TFM01-D3-stage2.csv` | `9656bd579c70215b78c9ae28c87fc6a049fec3b9b521aad5e1cd5f3caa92b645` | 2,207 | 1,001 | 1,999 |
| #6 已提交 T2 | `6db5ec54a074508eb19fe91cb96dd09e1413be1f0389c8c3ea58ee3cb276973c` | 2,207 | 1,001 | 1,999 |

T1 相較 T2 少 309 框，1,002 張的預測字串與分數序列變動，312 張框數變動。原本為空的 1 張變為有框，另 109 張改為空。D3 有 995 張的序列化座標變動，每圖框數、空預測、分數及輸出順序維持一致。Hidden Test 無公開 GT，這些差異只描述輸出。

兩案彼此不同，與 14 個有紀錄的歷史唯一 SHA 均不相同。另對 13 個可取得、能核對歷史 SHA 的 CSV，比較按 ID 對齊後的分數與框座標，亦無等價輸出。E7-R1 本次以歷史 SHA 查重。E0 Historical 缺原始 CSV 與 SHA，查重為 **INCONCLUSIVE**；Kaggle 伺服器端實際收件位元亦無法獨立核實。這項歷史證據缺口不涉及兩案的來源與重播。 [機器可讀回執](final-stage2-pair-receipt.json)

私有輸出位於 `_inbox/E6/final-stage2-pair-v1/`。兩案各有 SHA-256 sidecar。請按 #7、#8 順序使用表列檔名，兩份使用同一 Freeze；第一份結果不影響第二份。Visualization Acceptance 為 **N/A**，此交付使用既有圖表及封存，新增內容為匯出回執與輸出差異表。

17 項本機增量測試通過，涵蓋 TFM-01、TTA、Stage 2 序列化與批次驗收。聯合 Freeze 的程式指紋統一換行後驗證，CSV 與來源封存仍依實際位元組計算 SHA-256。
