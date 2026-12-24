# Stanford Cars 校準全局目標對照

檢驗對齊的區域目標能否同時勝過校準後的全局蒸餾與同類其他折的均值。設計時已看過 Cars 上 MNv3-L 的未校準測試結果，以及 CUB、Aircraft 的全部結果。所有方向均須報告，既有檢驗族和判決保持不變。

## 登記與輸入

`plan.json` 登記規則和待伺服器核對事項。`references.json` 保存本機可核對的歸檔身份、重放參照及既有四組判決。從倉庫根目錄執行本機核對。

```bash
.venv/bin/python -m experiments.ravd.cars_calibrated.plan --check
```

核對來源包括 Stage 2 的 `frozen.json`、W8 Cars 開發摘要、區域損失訓練記錄、Cars 類均值錨點樣例、Swin-T 參照包和論文證據目錄的模型、標籤、對錯位串及報告。五份 Cars G 配置依 W8 配方重建並逐一核對凍結身份，伺服器仍須提供原檔。伺服器使用包內登記，無需論文倉庫。

兩個學生使用相同的 W8 Cars 開發清單、DINOv2-B/14 教師、折、區域表和類均值表。所有正式臂都使用 `formal_cal`，將正式頭的中心裁剪全局 logits 除以該圖所在折的保留溫度。訓練、標定與選輪只使用封存的開發資料。每個學生與種子組合共用初始化、樣本順序及按種子、輪次和圖像身份決定的水平翻轉。

| 臂 | 方法 | 區域目標 |
| --- | --- | --- |
| Gc | `A` | 無區域損失 |
| Rc | `region_uniform` | 同圖九個對齊位置 |
| Mc | `region_uniform_class_mean` | 同類其他折的均值廣播至九個位置，須有 `cars_calibrated_arm=Mc` |

種子為 101、211、307、401、503。兩個學生均採用 `modern_ft` 訓練 60 輪，取驗證宏召回率首次達到最大值的輪次。

- MNv3-L 使用 352 輸入。從同種子 W8 G、R、M 各自的配置派生，只變更運行身份、全局目標和 Mc 登記欄位。沿用歸檔區域係數。選輪與推論都使用 BN 重校準狀態。
- Swin-T 使用 224 輸入和 W8 ImageNet 初始權重，按原始狀態選輪，不做 BN 重校準。僅在伺服器用未校準 G、種子 17 和 `region_uniform` 的前八個完整批次標定一次。以全局與區域編碼器梯度範數的中位數之比乘 0.25。Rc、Mc 的全部種子共用同一個有限正值。

## 伺服器執行

在已同步上游的乾淨 main 工作樹中執行。工作目錄為 `outputs/ravd/cars_calibrated/`。正式訓練開始後須保持 `experiments/ravd` 下的 Python 檔不變。使用 NVIDIA L40、`tools.gpu_pool` 和 `/home/ET/chenhan/fyp-ravd/locks` 的共用鎖。單卡操作使用 `GPU`，佇列使用 `GPUS`。不得干預其他進程。

```bash
set -euo pipefail
export GPUS=0,1,2,3 GPU=0
run=tools/run_cars_calibrated.sh
bash "$run" prepare
bash "$run" check
bash "$run" train
bash "$run" freeze
```

- `prepare` 只使用 CPU。一次列出全部可識別的缺檔、身份和內容不一致。核對兩個資料集的清單和影像、教師與快取、權重、區域目標、原生標定及 16 個歸檔的配置、記錄、歷史和選中權重。Cars 的 `teacher_report.json`、`oof_heads.npz`、`oof_view_logits.npz` 須與訓練圖像順序、五折、交叉擬合索引和溫度一致。官方清單與影像只做重放輸入完整性核對。缺少清單時，無法枚舉清單內的個別影像。通過才寫入 `precheck.json`、`anchor_configs/` 和 `anchors.json`。
- `check` 先重放 Cars MNv3-L 與 CUB Swin-T 的原生 R 種子 101 歸檔檢查點。答對張數須與登記完全相同，宏召回率的絕對誤差須小於 1e-10 個百分點。兩者都通過才執行開發重跑。比對初始化、每輪順序、步數、學習率、完整驗證指標及選中輪次，MNv3-L 同時核對原始與重校準指標。輸出 `preflight/`、`replay.json` 和 `anchor_audit.json`。兩個重跑不進入正式推論或統計。
- `train` 核對開發重跑與重放回執，完成或核對 `cal/cars_swint_region_uniform_s17.json`，再產生 `configs/` 下的 30 份配置及 `paired.json`。只有配對、輸入、代碼、選輪、檢查點和全部佇列狀態通過才產生 `paired_audit.json`。
- `freeze` 重算開發核驗並寫出工作目錄的 `frozen.json`。只發布這一個檔案，父提交必須是準備時的提交。

```bash
work=outputs/ravd/cars_calibrated
frozen=experiments/ravd/cars_calibrated/frozen.json
test ! -e "$frozen"
cp "$work/frozen.json" "$frozen"
git add -- "$frozen"
git commit --only -m "Freeze Cars calibrated development selections" -- "$frozen"
git push "$(git config branch.main.remote)" HEAD:main
bash "$run" verify
bash "$run" infer
bash "$run" analyze
```

`verify` 核對上游、提交範圍、工作副本與重算內容，成功才寫 `verified.json`。`infer` 再次核驗凍結和回執，按官方順序對 8,041 張 Cars 影像推論，每個模型只載入凍結輪次的 `selected.pt`。預測寫入後才寫回執。缺回執時重算，已有回執但內容不符時停止。`infer` 包含匿名匯出，也可用 `export` 單獨核對已有預測並匯出。

中斷時從未通過的命令續跑。已完成的結果必須與登記和當前提交相符。OOM、崩潰或中斷只能以相同配置、相同種子重新執行，自動重試用盡後再次執行同一命令會重新排入這些任務。非有限值或發散僅可原樣重跑一次，再發生則保留失敗記錄並完成其餘任務，停止凍結和推論。核驗不符時先查原因，涉及資料或協議變動時停止。每次入口執行記錄在 `attempts/`，訓練嘗試、重跑和失敗詳見 `anchors/`、`paired/` 的 `pool_state.json`、`events.jsonl` 和日誌。

## 匿名結果與離線分析

`outcomes.json` 只包含有序類別標籤和 30 組學生、臂、種子、輪次、宏召回率（0 到 1）及逐圖對錯位串。將該檔放到本機同一工作目錄後，可用以下命令獨立重算 `analysis.json`，已有分析須與重算結果一致。

```bash
bash tools/run_cars_calibrated.sh analyze
```

回傳兩份結果、30 份正式配置、對應 `runs/` 的 `history.json` 與 `run_record.json`、標定檔、核驗回執、凍結記錄與各次嘗試記錄。檢查點、圖像和逐圖概率留在伺服器。

根種子 20270701 直接傳入 `single_stats.resample_counts`。配對種子與類內圖像同時有放回重抽 20,000 次，兩個學生共用抽樣。沿用 Swin-T 類均值分析的整數網格雙側 p 值，邊界平手計入尾部。報告各臂平均宏召回率、逐種子差值、勝負平數、均值及線性百分位 95% 與 90% 區間，差值以百分點計。

每個學生只做 Rc−Gc、Mc−Gc、Rc−Mc。六項合為獨立 BH 族，另報 BY 和 Holm。只有 Rc−Gc 與 Rc−Mc 都為正且兩者 BH q 均不超過 0.05，該組才同時通過。未達門檻記為「未能分辨」，不推論等價，不比較學生之間的差異。`simultaneous` 和 `passed` 合併報告六組判決與通過組數，既有四組使用 `nine_report.json`、`audit_report.json` 與 `swint_class_mean_report.json` 的既有判決。
