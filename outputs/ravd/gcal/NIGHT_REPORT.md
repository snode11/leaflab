# Gcal 夜間報告

**已啟動。** 10 個正式 run 已納入背景佇列，首批 4 個程序存活且各自的 log 已記錄第 1 個 epoch（277 steps），其餘 6 個排隊。核對時間為台北時間 2026-12-14 00:12:49。未執行階段 B，未讀取測試結果。

## 分支與路徑

- `snode11/leaflab-ijcai27` 的 `gcal-followup` 分支起點為 `b10fc72f27d02fd3939b61a5dd89138bde99d7b8`。PLAN 提交 `7b93ac7136ed8b130693272e38877dce84670fe8` 已在訓練前推送並核對。
- 本機倉庫為 `/Users/eason/Desktop/学习/FYP/leaflab-ijcai27`。以下遠端路徑均相對於 chern 的 `/home/ET/chenhan/fyp-ravd/`。
- 執行倉庫為 `run/gcal_7b93ac7/source/`，即時狀態在其下的 `outputs/ravd/gcal/queue_status.json`。本機僅保留啟動快照。
- STAGE1_RECORD 為 `run/analysis_v1_full_20261209/frozen_analysis_v1.json`。D1 採用 `preregistration.record.jobs`，20 份原生設定的 config_sha256 全部吻合。
- NATIVE_RUN_ROOT 的 G 為 `run/single-image-e4-mech/work/runs/`，R 為 `runs/diag/diag_R4/`。
- 教師目錄為 `runs/teacher/aircraft/` 和 `runs/teacher/cub/`。DATA_ROOT 分別為 `data/provisional/aircraft/` 和 `data/cub/`。
- MANIFEST 位於 `manifests/ebfd30010f18c4e9f78bbf6b07ce8174ad32dafb/` 下的 `provisional/aircraft.json` 和 `cub.json`。

## 預檢與 smoke

兩組全部通過，各 12 個教師檔案雜湊吻合。10 份 Gc 設定只差 run_name 和 method_params.global_target。原生目標、逐折縮放與其餘資料均通過位元比對，logits 有限，softmax 列和誤差均小於 1e-6。下表為 train 的平均熵（nats）。

| 資料集 | 五折 τ | raw 熵 | cal 熵 | top-1 不變 |
|---|---|---:|---:|---:|
| Aircraft | 1.478988987, 1.536364764, 1.442853820, 1.514839165, 1.526809896 | 0.042161825 | 0.304932914 | 3334/3334 |
| CUB | 0.799157560, 0.792501665, 0.829180178, 0.826031920, 0.827926170 | 0.380501204 | 0.170177544 | 4994/4994 |

Aircraft s101 smoke 第 1 個 epoch 的總 loss 為 4.596942226，耗時 38.469287 秒。首次 60 秒輪詢即確認，已停止程序、保存 history 並刪除自建的 `_smoke/`。

## 正式佇列

4 張 NVIDIA L40，啟動前 GPU 0–3 分別空餘 44,863、42,701、42,701、42,701 MiB。佇列 PID 為 550572，經 nohup 和 setsid 脫離終端。每卡同時 1 個，空出即接下一個，預計 3 批（4＋4＋2）。失敗或 NaN 記錄後跳過，不重試。

| run_name | GPU | PID | 狀態 |
|---|---:|---:|---|
| `gcal_val_recal_aircraft_dinov2_mnv3l_G_modern_cal_s101` | 0 | 550614 | running |
| `gcal_val_recal_aircraft_dinov2_mnv3l_G_modern_cal_s211` | 1 | 550615 | running |
| `gcal_val_recal_aircraft_dinov2_mnv3l_G_modern_cal_s307` | 2 | 550616 | running |
| `gcal_val_recal_aircraft_dinov2_mnv3l_G_modern_cal_s401` | 3 | 550617 | running |
| `gcal_val_recal_aircraft_dinov2_mnv3l_G_modern_cal_s503` | 待分配 | — | queued |
| `gcal_val_recal_cub_dinov2_mnv3l_G_modern_cal_s101` | 待分配 | — | queued |
| `gcal_val_recal_cub_dinov2_mnv3l_G_modern_cal_s211` | 待分配 | — | queued |
| `gcal_val_recal_cub_dinov2_mnv3l_G_modern_cal_s307` | 待分配 | — | queued |
| `gcal_val_recal_cub_dinov2_mnv3l_G_modern_cal_s401` | 待分配 | — | queued |
| `gcal_val_recal_cub_dinov2_mnv3l_G_modern_cal_s503` | 待分配 | — | queued |

## 測試與新增檔案

- 基準 `pytest tests/ravd -x -q` 得到 `972 passed in 204.00s (0:03:24)`。新增 `pytest tests/ravd/test_gcal_*.py -q` 得到 `5 passed in 0.93s`。
- 原始碼為 `experiments/ravd/gcal_{plan,development,evaluation,verify,launch}.py` 和 `tests/ravd/test_gcal_plan.py`。
- `outputs/ravd/gcal/` 下新增 `NIGHT_REPORT.md`、`baseline_pytest.txt`、`gcal_pytest.txt`、`configs/<run_name>.json`（上表 10 份）、`precheck.json`、`smoke_history.json`、`queue_status.json` 和 `launch_check.json`。
- chern 另有 `smoke.pid`、`smoke.log`、`smoke_worker.log`、`queue.pid`、`queue.log`、`logs/<run_name>.log` 和 `runs/<run_name>/` 下的設定、history、checkpoint 及驗證預測。部署包為 `run/gcal_7b93ac7/prereg.bundle`。

## 預設決定與偏離

- D2 原生 G 的 history 和 selected.pt 齊全。10 個原生 R 目錄都缺 config.json、history.json、selected.pt，設定由 D1 取得。明天只重用授權的 R 預測。
- D3 全部使用與原生 G 相同的 L40。D5 預檢的 10 組 input_sha256 均與原生 G 相同。D4、D6、D7 的備援條件均未觸發。
- D8 本機原倉庫的 origin 指向其他專案，故獨立複製指定倉庫。原生 output_dir 指向舊 run 根目錄，訓練 CLI 無輸出覆寫參數，故由啟動器呼叫既有 `train.run_training(run_root=..., epoch_callback=...)`，隔離輸出並逐 epoch 寫 log。每個程序只看見所分配的實體卡，內部使用 cuda:0。未改訓練程式、既有證據或論文。
- `timing.json` 中 10 個原生 G 的 train_seconds 為 1,002.86–1,183.29 秒，僅計訓練部分，未用作整體耗時估計。

## 明天

另開對話依第 8 節執行階段 B。先確認 10 個 run 全為 completed，遇 failed 或 nan 即停報，不重跑。通過 audit 後才凍結、推送、進行一次性 Gc 測試推論、重用 G/R 預測、統計、交叉核對、製表與驗收。
