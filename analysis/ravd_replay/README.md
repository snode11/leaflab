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

## Stanford Cars 前瞻机制与 BN 泛化验证

Cars 的开发入口只使用官方训练图像。按 CUB 的哈希规则每类留 5 张验证，得到 7,164 张训练和 980 张验证图像。64-bit dHash 同组样本共同分配验证集或训练折。跨官方训练和测试的近重复审计留到测试解锁后。清单中的图像 ID 包含 split 目录，如 `cars_train/00001.jpg`。

从仓库根目录运行。镜像导入需要 `huggingface_hub` 与 `pyarrow`。两者只用于下载和读取 Parquet。默认镜像固定到提交 `9abf6cf7d6dfa7b95152a0d6e791ea9435b47a40`，开发模式只下载 `data/train-*.parquet`。导出保留编码字节和五位数字的官方文件名。镜像若提供内容哈希或缺少名称，则以固定分片和行序生成 `mirror_00001.jpg` 等唯一编号，字节相同的原始行也分别保留。该编号参与切分哈希，同一实验应使用同一来源和版本。

```bash
work=outputs/ravd/w8_cars
mkdir -p "$work"
python tools/prepare_stanford_cars.py --hf --root "$work/data"
python -m experiments.ravd.data.splits --dataset cars --root "$work/data" --out "$work/development.json"
```

本地输入可用 `--archive cars_train.tgz car_devkit.tgz` 替换 `--hf`，也可指定包含标准布局的 ZIP。TAR 开发导入使用独立训练包。导入目标为新目录，校验通过后才发布。已有目录直接运行 `python tools/prepare_stanford_cars.py --root "$work/data"` 可逐张 PIL 解码并核对图像集合、标注总数及类别覆盖。MAT 文件可在 `devkit/` 或数据根目录。训练侧 JSON 导出使用 `train_records.json`，含有序 `class_names` 以及由 `path`、从零开始的 `label`、`official_split` 构成的 `records`。单独提供的开发清单也可交给切分命令的 `--development-inventory`。测试解锁后的完整导入、校验和清单构建均需显式 `--include-test`，可使用包含两个分区的 `records.json`。完整校验要求 196 类、8,144 张训练及 8,041 张测试图逐张可解码。

在训练主机上将以下三个绝对路径设为本机 DINOv2 hub 源码目录、DINOv2-B/14 权重及 MobileNetV3-Large ImageNet 权重。其余路径相对于 spec 文件所在目录。

```bash
export DINO_HUB=/path/to/dinov2
export DINO_WEIGHTS=/path/to/dinov2_vitb14_pretrain.pth
export MNV3_WEIGHTS=/path/to/mobilenet_v3_large-8738ca79.pth
python - "$work/paths.json" <<'PY'
import json, os, sys
from pathlib import Path
paths = dict(image_root="data", manifest_path="development.json", teacher_dir="teacher",
             targets_dir="targets/cars", hub_dir=os.environ["DINO_HUB"],
             teacher_weights_path=os.environ["DINO_WEIGHTS"], pretrained_state_path=os.environ["MNV3_WEIGHTS"])
Path(sys.argv[1]).write_text(json.dumps({"cars": paths}, indent=2))
PY

w8=analysis.ravd_replay.w8_cars_jobs
python -m "$w8" prepare-targets --spec "$work/paths.json" --device cuda:0
python -m "$w8" calibration-commands --spec "$work/paths.json" --cal-dir "$work/cal"
python -m "$w8" calibrate --spec "$work/paths.json" --cal-dir "$work/cal" --device cuda:0
python -m "$w8" smoke --spec "$work/paths.json" --cal-dir "$work/cal" --out "$work/smoke"
python -m "$w8" generate --spec "$work/paths.json" --cal-dir "$work/cal" --out "$work/configs" --runs-dir "$work/runs"
python -m analysis.ravd_replay.region_target_decompose "$work/targets" --dataset cars \
  --coef-config "$work/configs/w8_cars_dinov2_mnv3l_region_uniform_vfixed_s101.json" --out "$work/decomposition.json"
python tools/gpu_pool.py plan --queue "$work/configs/single.queue.json" --queue "$work/configs/replay.queue.json"
python tools/gpu_pool.py run --queue "$work/configs/single.queue.json" --queue "$work/configs/replay.queue.json" \
  --state-dir "$work/pool"
```

`prepare-targets` 在封存清单上生成或核验整图及十视角教师缓存、五折 OOF 头和正式头。局部温度按训练侧 OOF 局部 NLL 最小值选取，平局取全局温度。三个目标表位于 `targets/cars/{crop,crop_donor,crop_class_mean}.npz`。分解 JSON 给出温度、位置 KL、位置 KL 的真类份额、VFixed 的 L1 距离、实际标定系数 `coef_a` 及两者乘积。

两项标定各使用种子 17 的八个完整批次。VFixed、Donor 与 ClassMean 共用 RegKL 标定，两个 replay 臂共用原生 crop replay 标定。单次前向队列有 30 项，重放队列有 10 项。所有臂每轮在 `history.json` 中记录原始 BN 验证指标 `val_metrics_raw` 和重标定指标 `val_metrics`。六个单次前向臂及冻结裁剪 BN 的 `crop_replay_recal` 按重标定宏召回率选轮，`crop_replay_bn` 用裁剪批统计量并按原始宏召回率选轮。冒烟沿用 60 轮配方，在种子 101 的首个完整 epoch 检查 `G_modern` 和 `crop_replay_bn`。
