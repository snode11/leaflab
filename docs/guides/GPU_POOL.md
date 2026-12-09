# 统一多卡 GPU 池调度器（`tools/gpu_pool.py`）

单一作业池调度器，读取一份或多份 `ravd_job_queue_v1` 队列（或作业配置清单），按卡动态设置负载上限并在多张共享 GPU（默认 4× NVIDIA L40）上调度训练任务。脚本位于 `tools/`，不修改 `experiments/ravd/` 与 `analysis/ravd_v4/`（保持 `freeze.py` / `freeze_v4.py` 代码快照校验通过）。

## 核心机制

1. **单池 LPT 排程（长作业先上、短作业填缝）**：将全部输入队列合并为一个作业池，按数据集规模、工作负载类别（`replay_full` / `online_rrc` / `replay_std` / `single_*` / `replay_176`）与轮数估算耗时，重作业优先，轻/短作业用于尾波与零散负载余量填缝。
2. **动态负载上限与共享卡感知选卡**：基于 `nvidia-smi` 实时探测每张卡的外部计算进程与可用显存（异常返回 `[N/A]` 的单卡会被跳过，不阻塞其余健康卡）：
   - 无外部进程的空卡优先承接重作业（默认负载权重上限 `4.0`）；
   - 有外部进程的共享卡优先拼车运行轻作业（默认负载权重上限 `4.5`，单卡总进程上限 `6`），轻作业耗尽且显存充裕时回退放重作业，绝不触碰或干扰外部进程；
   - 若某运行中作业在启动超过 `pid_visibility_warn_seconds`（默认 `30s`）后仍未在 `nvidia-smi` 中出现对应 PID（如容器 PID 命名空间隔离），会记录一次 `pid_not_visible_in_smi` 告警事件。
3. **全程显存虚拟预扣、错峰启动与 OOM 自适应回退**：
   - 每个运行中的作业在整个运行期间持续预扣 `max(0, ceil(estimate_peak_mib * reserve_factor) - observed_mib)`（默认 `reserve_factor=1.15`），并保留至少 `2048 MiB` 安全边际；
   - 同卡连续启动错峰 `12` 秒；运行中从 `nvidia-smi` 与 `run_record.json` 学习真实峰值显存；
   - 检测到 OOM 时对该卡冷却 `30` 秒并按 `oom_retries`（默认 `2` 次）重试；若作业启动后同卡外部显存增长不超过 `external_oom_growth_mib`（默认 `512 MiB`），则将该类作业峰值估计按 `oom_bump_factor`（默认 `1.25`）单次放大；若外部显存明显增长，则归因外部挤占，不放大本类作业峰值估计。
4. **自适应 DataLoader `num_workers`**：按总并发数与 CPU worker 预算（128 线程主机默认 `96`，单作业范围 `[2, 4]`）动态缩放，避免高并发时超出主机线程数。
5. **容错、续跑与软预算规则**：
   - **NaN 处理**：出现 `nan` 的作业不重试；同一方法累计 2 次 `nan` 后，仅暂停该方法尚未启动的等待作业（记为 `paused_nan`），已在运行的作业自然完成以保留诊断日志。
   - **GPU 小时预算（`--gpu-hour-budget`）**：软准入上限；达到预算后等待中的作业记为 `budget_stopped` 且不再启动新作业，已在运行的作业自然完成。
   - **异常退出续跑**：池摘要按 `run_name` 排序计算（与 `--queue` 传入顺序无关）；若调度器被强杀导致 `pool_state.json` 残留 `running` 记录，续跑时会检查 PID 存活与 `run_record.json`，对已退出进程自动对账为 `completed` / `nan` / `interrupted`，并在创建日志文件时自动跳过遗留日志编号。
   - **逐卡 `flock` 协同（可选）**：通过 `--gpu-lock-dir` 指向本项目专用锁目录 `/home/ET/chenhan/fyp-ravd/locks`（内含预先创建的 `gpu0.lock`–`gpu3.lock`），某卡被本项目其他调度器占用时自动跳过并在释放后接入；该目录不与其他项目共用。

## 常用命令（4× L40 服务器）

### 1. 预演合并后的 LPT 排程与显存预扣（不启动训练）

```bash
python -m tools.gpu_pool plan \
  --queue diag_R3_single.queue.json \
  --queue diag_R3_replay.queue.json \
  --queue diag_R4_single.queue.json \
  --queue diag_R4_replay.queue.json \
  --queue diag_R4_rrc.queue.json
```

### 2. 启动或断点续跑统一调度池

```bash
python -m tools.gpu_pool run \
  --queue diag_R3_single.queue.json \
  --queue diag_R3_replay.queue.json \
  --queue diag_R4_single.queue.json \
  --queue diag_R4_replay.queue.json \
  --queue diag_R4_rrc.queue.json \
  --state-dir /path/to/pool_state \
  --gpus 0,1,2,3 \
  --gpu-lock-dir /home/ET/chenhan/fyp-ravd/locks
```

### 3. 查看运行状态

```bash
python -m tools.gpu_pool status --state-dir /path/to/pool_state
```
