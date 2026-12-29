# CUB 裁切塊輸入下的類別平均對照

檢驗學生在直接接收九個裁切塊輸入（`crop_replay`）時，對齊的區域目標能否同時勝過校準後的全局蒸餾與同類其他折的類別平均目標。設計時已看過所有既有測試結果，包括未校準 `crop_replay` 在 CUB 上的結果；所有方向均須如實報告，既有檢驗族與判決保持不變。

## 設計與輸入

資料集固定為 CUB，教師為凍結 DINOv2-B/14（中心裁剪全局視圖），種子為 101、211、307、401、503。`plan.json` 登記實驗規則、統計檢驗與判定門檻；`references.json` 綁定歸檔身份、配對記錄與參照結果。從倉庫根目錄核對本機登記：

```bash
.venv/bin/python -m experiments.ravd.replay_class_mean.plan --check
```

新訓練共 20 次（兩臂 × 兩個學生 × 五個種子），從同種子的歸檔 `crop_replay` 配置派生，只變更運行身份、`formal_cal` 全局目標、`RepM` 的類別平均目標及 `replay_class_mean_arm` 登記欄位：

| 臂 | 方法 | 全局目標 | 九個裁切塊目標 |
| --- | --- | --- | --- |
| RepR | `crop_replay` | `formal_cal` | 同圖九個對應位置的區域目標 |
| RepM | `crop_replay` | `formal_cal` | 同類、其他折的類別平均廣播至九個位置（`replay_target=class_mean`） |

| 項目 | Swin-T | MNv3-L |
| --- | --- | --- |
| 歸檔配置 | `w8_cub_dinov2_swint_crop_replay_s*` | `bnfix_val_recal_cub_dinov2_mnv3l_crop_replay_s*` |
| 輸入解析度 | 224 | 352 |
| `coef_a` | 1.3766740250254823 | 0.4243114729451185 |
| 選輪與推論狀態 | `raw`，不做 BN 重校準 | `recal` |
| `crop_bn_mode` | `frozen` | `frozen` |

兩個學生均採用 `modern_ft` 訓練 60 輪，取驗證宏召回率首次達到最大值的輪次。`RepR` 與 `RepM` 共用原生 `crop_replay` 標定檔的 `coef_a`，不重新擬合，也不使用 `region_uniform` 的係數。類別平均表沿用 `swint_class_mean/plan.json` 中 CUB 的 `control_targets_path`，不另建新表。

參照臂共 30 次結果直接複用歸檔，不重訓：
- Swin-T：`experiments/ravd/swint_class_mean` 的 `Gc`、`Rc`、`Mc`。
- MNv3-L：`gcal` 的 `Gcal`（作為 `Gc`）、`nine` 的 `Rcal`（作為 `Rc`）、`target_audit` 的 `Mc`。

## 伺服器執行

在已同步上游的乾淨 `main` 工作樹執行，工作目錄為 `outputs/ravd/replay_class_mean/`。使用 NVIDIA L40、`tools.gpu_pool`、`cars_calibrated.pool.CarsPool` 的非有限值重試規則，以及 `/home/ET/chenhan/fyp-ravd/locks` 共用鎖。單卡檢查與推論使用 `GPU`，訓練佇列使用 `GPUS`。Swin-T 排在 MNv3-L 前面，位於同一佇列且中間不設等待點。

```bash
set -euo pipefail
export GPUS=0,1,2,3 GPU=0
run=tools/run_replay_class_mean.sh
bash "$run" prepare
bash "$run" check
bash "$run" train
bash "$run" freeze
```

- `prepare`：核對歸檔配置、記錄、歷史、檢查點、原生標定檔、目標表、五折與溫度，一次列出全部缺漏，通過後寫出 `precheck.json`、`anchor_configs/`、`configs/`、`anchors.json` 與 `paired.json`。
- `check`：重放兩個學生的歸檔 `crop_replay` 種子 101 檢查點（答對張數完全相同，宏召回率絕對誤差小於 `1e-10` 個百分點），並以歸檔配置各重跑第 1 輪，與歸檔歷史第 1 輪比對初始化、樣本順序、步數、學習率、訓練損失及驗證指標（歸檔未記錄的欄位說明後略過）。
- `train`：執行 20 次配對訓練，完成後核對同一學生、同一種子的 `RepR`、`RepM`、`Gc` 初始化與樣本順序一致，且 `RepR` 與 `RepM` 只有區域目標不同。OOM 或中斷以原配置重跑；非有限值最多原樣重跑一次，再發生則完成其餘任務並在凍結前停止。
- `freeze`：20 次全部完成並通過核驗後一起寫出 `outputs/ravd/replay_class_mean/frozen.json`。凍結提交發布前不得對任何新模型執行測試集推論，也不得先看單一學生的測試結果。

發布單一凍結檔案後執行核驗、推論與匯出：

```bash
work=outputs/ravd/replay_class_mean
frozen=experiments/ravd/replay_class_mean/frozen.json
test ! -e "$frozen"
cp "$work/frozen.json" "$frozen"
git add -- "$frozen"
git commit --only -m "Freeze CUB crop-replay class-mean development selections" -- "$frozen"
git push "$(git config branch.main.remote)" HEAD:main
bash "$run" verify
bash "$run" infer
```

`infer` 已包含 `export`（也可單獨執行 `bash "$run" export`），輸出不含機器路徑與影像編號的 `outcomes.json`。將 `outcomes.json` 放回本機 `outputs/ravd/replay_class_mean/outcomes.json` 後執行離線統計分析：

```bash
bash tools/run_replay_class_mean.sh analyze
```

## 統計與限制

- 指標為官方 CUB 測試集宏召回率差值（百分點）。根種子 `20270815` 直接傳入 `single_stats.resample_counts`，配對種子與類內圖像同時有放回重抽 20,000 次，兩個學生、所有臂與兩個檢驗族共用同一組抽樣。p 值及線性百分位 95%、90% 區間沿用 `cars_calibrated` 的整數 LCM 網格實作。
- 主要族（6 項，每學生 3 項）：`RepR − Gc`、`RepR − RepM`、`RepM − Gc`。次要族（4 項，每學生 2 項）：`RepR − Rc`、`(RepR − RepM) − (Rc − Mc)`。兩族各自做 BH 校正（門檻 `q ≤ 0.05`），另報 BY 與 Holm。
- 每個學生分開判定：`RepR − Gc` 與 `RepR − RepM` 皆為正時，該學生在裁切塊輸入下同時通過兩個檢驗，現有主張須限於單次整圖輸入；只有交互項 `(RepR − RepM) − (Rc − Mc)` 也為正時，才能說裁切塊輸入放大了對齊目標相對類別平均的優勢；`RepM − Gc` 為正且 `RepR − RepM` 未達正向門檻時，類別平均在裁切塊輸入下也能帶來增益（若 `RepR − RepM` 未解析，只能說未分出差異，不能說等價）；其餘組合照實報告。
- 限制：`RepR − Gc` 同時包含新增九個裁切塊輸入的影響；只有 `RepR − RepM` 在相同裁切塊輸入下比較目標內容。離線分析所需的 30 組參照位串讀取自本機 `paper/ijcai2027/evidence/` 並逐一核對標籤順序與既有報告宏召回率。
