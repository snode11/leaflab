# 统一多卡 GPU 池调度器（`tools/gpu_pool.py`）

用于替代在 4 张共享 NVIDIA L40 上并行启动多个固定 `per_gpu` 队列的做法，直接读取现有的 `ravd_job_queue_v1` 队列文件（或作业配置清单），不改动 `experiments/ravd/` 与 `analysis/ravd_v4/`（保持 `freeze.py` / `freeze_v4.py` 代码快照校验通过）。

## 核心机制

1. **单池 LPT 排程（长作业先上、短作业填缝）**：将多份队列合并为一个作业池，按数据集规模、工作负载类别（`replay_full` / `online_rrc` / `replay_std` / `single_*`）与轮数估算耗时，重作业优先，轻/短作业用于尾波填缝，减少末尾半空卡空转。
2. **动态总并发与共享卡感知选卡**：取消按子队列写死的 `per_gpu`，基于 `nvidia-smi` 实时探测每张卡的外部计算进程与可用显存：
   - 无外部进程的空卡优先承接重作业（默认权重上限 `4.0`）；
   - 有外部进程的共享卡优先拼车运行轻作业（默认权重上限 `4.5`，单卡总进程上限 `6`），轻作业耗尽且显存充裕时再回退放重作业，绝不触碰或干扰外部进程。
3. **显存虚拟预扣、错峰启动与 OOM 自适应回退**：新作业在启动预热期（默认 30 秒）内按 `峰值 × 1.15` 虚拟预扣显存（并保留至少 `2048 MiB` 安全边际），同卡连续启动错峰 `12` 秒；运行中从 `nvidia-smi` 与 `run_record.json` 学习真实峰值显存；检测到 OOM 时自动抬升该类作业峰值估计 `× 1.25` 并对该卡冷却 `30` 秒后重试（默认至多 2 次 OOM 重试、1 次普通崩溃重试、NaN 永不重试且同方法 2 次 NaN 暂停）。
4. **自适应 DataLoader `num_workers`**：按总并发数与 CPU worker 预算（128 线程主机默认 `96`，单作业范围 `[2, 4]`）动态缩放，避免 30+ 进程并发时超过主机线程数。
5. **逐卡 `flock` 协同（可选）**：通过 `--gpu-lock-dir` 与同账号其他项目共用 `gpu<id>.lock`，某卡被占用时自动跳过并在释放后接入。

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
  --gpu-lock-dir /home/ET/chenhan/orderdp-tpami/results/cifar100-r50-e200-seed17/allocation
```

### 3. 查看运行状态

```bash
python -m tools.gpu_pool status --state-dir /path/to/pool_state
```
