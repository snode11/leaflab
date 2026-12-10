# 重放探索方案分析与作业脚本（S1–S4、E1–E4）

对应方案：[`docs/current/新研究方案.md`](../../docs/current/新研究方案.md)“重放探索 E1–E4”一节；判读规则随提交 `32b56cc` 在结果返回前写定。

本目录不在 v4 冻结分析快照（`freeze_v4._analysis_snapshot`）之内；所有脚本只读验证集或训练集教师缓存，绝不读取测试集，并拒绝写入 `step4_main`、`step4_mechanism`。

## 统一入口

```bash
python -m analysis.ravd_replay <s4|step0|jobs-a|check-reuse|eval-a|jobs-c|eval-c> [args...]
```

## 1. 第 0 步（不训练）

### 列出需要从服务器取回的 D1–D3 验证预测目录

```bash
python -m analysis.ravd_replay step0 --list-required            # 全部 90 个（供 S1–S3 + E1/E2 配对）
python -m analysis.ravd_replay step0 --list-required --step0-only  # 仅 S1–S3 所需 80 个
```

### S1–S3 配对补算（D1–D3 验证预测）

```bash
python -m analysis.ravd_replay step0 "$D1_D3_RUNS" --json s1_s3.json --markdown s1_s3.md
```

- 沿用 `single_diag_stats.py` 的抽样流（CUB、Aircraft 两条独立流；同数据集内跨教师共享图像与种子重抽索引），20,000 次 95% 百分位区间，不做多重校正。
- 翻转数单位为 `图像 × 种子次数`，并保留逐类、逐种子计数。

### S4 错配目标距离与窗口 IoU（训练集教师缓存）

```bash
python -m analysis.ravd_replay s4 s4_spec.json --json s4.json --markdown s4.md
```

- 在 E1 实际使用的单环置换 `perms.cycle_table(..., SALT_VFIXED)` 上报告 KL、JS（nat）、argmax 一致率、真类概率差，以及对照重复整图目标与九窗均值的同一组指标，并附 `views.grid_boxes` 的像素 IoU 表。

## 2. 版本 A（`releases/e40ca15`）：E1、基线复跑与 E2

服务器 `releases/e40ca15` 目录保持只读，不在其中放入或修改任何文件；配置由本地或外部工作树生成后交由 `releases/e40ca15` 执行训练，结果写入 `diag_R1`、`diag_R2`。

```bash
# 检查并输出 E2 缺失的 ViT crop_replay_hard 标定命令（CUB、Aircraft 各 1 次）
python -m analysis.ravd_replay jobs-a prepare spec_a.json

# 生成 E1（10）+ 种子 101 基线复跑（4）+ E2（10）配置与队列
# （生成 E2 前会显式核对 ViT 硬标签标定与 ViT crop_replay 标定的初始状态和 8 个批次一致）
python -m analysis.ravd_replay jobs-a queues spec_a.json

# 训练返回后执行第 5.3 节跨批次基线复用审计
python -m analysis.ravd_replay check-reuse \
  --d1-d3-runs "$D1_D3_RUNS" --new-runs "$NEW_RUNS" \
  --json reuse_audit.json --markdown reuse_audit.md

# 若复用审计任一条件不通过，生成 60 个同批重跑配对端点的配置与队列
python -m analysis.ravd_replay jobs-a fallback-queues spec_a.json

# E1 与 E2 统计分析与预先写定的判读规则
python -m analysis.ravd_replay eval-a \
  --d1-d3-runs "$D1_D3_RUNS" --new-runs "$NEW_RUNS" \
  --json e1_e2.json --markdown e1_e2.md
```

## 3. 版本 C（独立机制扩展分支）：E3 与 E4

E3（30 作业 + 2 标定，写 `diag_R3`）与 E4（40 作业 + 4 标定，写 `diag_R4`）在版本 C 上同批运行，不与 D1–D3 跨版本配对。

```bash
# 生成 G_modern_rrc 单轮冒烟测试配置（E4 提交全量前先在单张 L40 实测墙钟与显存）
python -m analysis.ravd_replay jobs-c smoke-rrc spec_c.json

# 检查 E3 / E4 缺失标定并输出命令
python -m analysis.ravd_replay jobs-c prepare spec_c.json

# 生成 E3 / E4 配置与队列
python -m analysis.ravd_replay jobs-c queues spec_c.json

# E3 / E4 统计分析
python -m analysis.ravd_replay eval-c "$VERSION_C_RUNS" --json e3_e4.json --markdown e3_e4.md
```

## Swin-T 机制对照

W8 在 CUB 和 Aircraft 的封存开发清单上使用 DINOv2-B/14 教师和 224×224 的 Swin-T 学生。五个训练种子均按原始验证集宏召回率选轮。每个数据集用种子 17 的八个完整批次分别标定 RegKL 和 crop replay，VFixed 和 Donor 复用该数据集的 RegKL 系数。

在训练主机的项目 Python 环境中运行以下命令。`--chern-defaults` 读取 E4 的教师缓存、crop 和 donor 表，以及 `weights/swin_t-704ceda3.pth` 下的 torchvision 官方 ImageNet-1K V1 权重。其他目录布局可通过 `--spec paths.json` 指定，路径相对于该 JSON 解析，所需字段见 `generate --help`。

```bash
w8=analysis.ravd_replay.w8_swint_jobs
work=outputs/ravd/w8_swint
python -m "$w8" calibration-commands --chern-defaults --cal-dir "$work/cal"
python -m "$w8" smoke --chern-defaults --cal-dir "$work/cal" --out "$work/smoke"
python -m "$w8" calibrate --chern-defaults --cal-dir "$work/cal"
python -m "$w8" generate --chern-defaults --cal-dir "$work/cal" --out "$work/configs" --runs-dir "$work/runs"
python tools/gpu_pool.py plan --queue "$work/configs/single.queue.json" --queue "$work/configs/replay.queue.json"
```

`smoke` 默认在 Aircraft 上用种子 101 执行 G_modern 和 crop replay 的第一个完整 epoch，沿用 60 轮余弦调度。它会计算缺少的 replay 标定。`smoke_aircraft_s101.json` 记录实际前向形状、损失、验证指标、单轮耗时及 CUDA 张量峰值分配字节数。使用 `--dataset cub` 可在 CUB 上执行同一检查。`tools/gpu_pool.py` 已为 `swin_t` 预置保守显存默认值（`replay_full`: 22,000 MiB，`single_full`: 8,000 MiB）；若 `smoke` 实测峰值高于默认值，启动调度池时用 `--memory-override` 覆盖即可。
