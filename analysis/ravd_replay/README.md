# 重放探索方案分析与作业脚本（S1–S4、E1–E4）

对应提案：[`outputs/ravd/proposals/变体方案_混合目标重放与子集重放.md`](../../outputs/ravd/proposals/变体方案_混合目标重放与子集重放.md)。

本目录不在 v4 冻结分析快照（`freeze_v4._analysis_snapshot`）之内；所有脚本只读验证集或训练集教师缓存，绝不读取测试集，并拒绝写入 `step4_main`、`step4_mechanism`。

## 统一入口

```bash
python -m analysis.ravd_replay <s4|step0|jobs-a|check-reuse|eval-a|jobs-c|eval-c|audit-c> [args...]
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

### 审计 E3、E4 回传包

```bash
python -m analysis.ravd_replay audit-c "$RETURN_DIR"

python -m analysis.ravd_replay audit-c "$RETURN_DIR" \
  --eval-c-json e3_e4.json \
  --d1-d3-md outputs/ravd/analysis/D1-D3验证集诊断报告.md \
  --json audit_c.json --markdown audit_c.md
```

`audit-c` 默认向标准输出写 JSON。`--json` 和 `--markdown` 可独立使用。JSON 的 `checks` 按检查项记录路径、状态与核验细节，`issues` 收集所有失败项。任何硬性检查失败都会令 `ok=false`，退出码为 1。未提供的可选材料标为 `skipped`。

| 回传证据 | 核验内容 |
|---|---|
| 根目录的 `SHA256SUMS`（可选） | 逐行核对列出的普通文件，包括日志等附属文件。越界路径、符号链接、重复条目、缺件和哈希不符均报错。 |
| `runs/diag_R3`、`runs/diag_R4` | 也接受直接位于包根的训练组。按作业名核对数据集、实验臂与五个种子的完整组合，分别应有 30、40 个目录。每组单独核对 `code_sha256`。 |
| 每个训练作业 | 从 `run_record.json` 核对完成状态和选轮，从 `history.json` 核对连续轮次，读取 `val_predictions_selected.npz` 核对样本 ID、标签与概率矩阵。配置取自作业的 `config.json`，也接受包内 `configs/<run_name>.json`，用运行记录的 `config_sha256` 核对。 |
| 作业配置 | E3 核对标准配方的 20 轮、区域池化和 352 / 176 部署网格。E4 核对 `modern_ft` 的 60 轮、可训练层、批次、学习率、权重衰减、余弦调度与 BN 模式。`G_modern_rrc` 的尺度、宽高比与 448 教师输入取自 `method_params.online_rrc`。 |
| `calibrations/`（可选） | 每个数据集应有一份 E3 的 176 标定，以及 E4 的 `region_uniform`、`crop_replay` 各一份（共 6 份新标定），并核对对应作业配置中的 `coef_a == 0.25 * ratio`、种子 17、八个完整批次、正比例，以及 E4 内部的五项配对一致。若回传包内附带或通过 `--reference-calibrations DIR` 提供了同数据集、标准配方的原生 `crop_replay` 参考标定，则一并核对 E3 的五项配对；未提供时该配对记为 `skipped`。 |
| `diag_R4_smoke/<run_name>/`（可选） | 识别 `jobs-c smoke-rrc` 命名的单轮作业。墙钟秒数取自 `run_record.json` 的 `total_seconds`，峰值显存字节数取自 `peak_memory_bytes`。 |

封存检查覆盖回传文件名、作业配置、运行记录、训练历史和验证样本 ID 中的测试集访问迹象，以及写入 `step4_main` 或 `step4_mechanism` 的迹象。已回传的队列与访问回执也参与核对。训练主机路径仅用于核对，包外未记录的 I/O 无法从回传包追溯。

`--eval-c-json` 读取 `eval-c` 生成的对比项，并核对报告中提供的训练组代码哈希。在 CUB 和 Aircraft 各自计算 `(deploy_grid − deploy_176) / (deploy_grid − region_uniform)` 与 `(deploy_176 − region_uniform) / (deploy_grid − region_uniform)`。占比保留符号，可小于 0 或大于 100%。总差为零时 JSON 写 `null`，Markdown 显示“未定义”。

`--d1-d3-md` 接受 D1–D3 诊断表或 `single_diag_stats` 生成的 `.json` 报告，也可用 `--d1-d3-json` 指定 JSON。与 `--eval-c-json` 同用时，并列展示 DINOv2 在标准配方和 `modern_ft` 下的宏召回均差（pp）、正种子数与 95% 区间。`G_modern` 和 `G_modern_rrc` 两行共用标准配方的 `crop_replay − G`。每个区间均来自对应配方内的配对分析。
