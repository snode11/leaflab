# Swin-T 类均值与全局校准

设计时已看过所有既有测试结果。两个检验族独立登记，完整报告所有方向，不更改 `stage2_core` 的 95 项检验和判决，不追加种子或调参。

CUB 和 Aircraft 均使用种子 101、211、307、401、503。学生为 Swin-T，输入为 224 × 224，使用 `modern_ft` 训练 60 轮，取原始验证宏召回率首次达到最大值的轮次，不做 BN 重校准。

| 臂 | 来源和约束 |
| --- | --- |
| G、R | 复用 W8 的 `G_modern` 和 `region_uniform`，共 20 个参照 |
| M | 从同数据集同种子的 R 派生，使用 `region_uniform_class_mean`，把同类其他折的区域均值广播到九个位置 |
| Gc、Rc、Mc | 分别从 G、R、M 派生，全局目标为 `formal_cal`，仅 Mc 带 `swint_class_mean_arm=Mc` |
| anchor | 每个数据集复跑一次原生 R 的种子 101，仅核验开发过程，不参与测试推断 |

四个正式臂共 40 个任务。所有区域臂直接继承对应 R 的 `coef_a` 和标定文件，不重新拟合。类均值表的路径与摘要、原生区域表的摘要取自 `local_audit/sources.json` 中各数据集的 Mc。

## 命令与文件

从仓库根目录运行。工作目录为 `outputs/ravd/swint_class_mean/`。Python 子命令不启动训练，已有输出须与核验内容一致。

服务器使用 `tools/run_swint_class_mean.sh` 串联各步，中断后以相同命令续跑：

```bash
GPUS=0,1,2,3 GPU=0 bash tools/run_swint_class_mean.sh train
bash tools/run_swint_class_mean.sh verify
GPU=0 bash tools/run_swint_class_mean.sh infer
```

- `train` 依次执行 `prepare`、`replay`、锚点队列、`audit-anchors`、正式队列和 `freeze`。任一步未通过时不进入下一步。
- `replay` 在 `GPU` 指定的卡上重跑两个归档 R 的种子 101，在训练前核对推论路径，结果写入 `preflight/`，不涉及新模型。
- `POOL_ARGS` 向 `tools.gpu_pool` 传递并行与重试参数。
- 每次训练记录 `experiments/ravd` 下全部 Python 文件的摘要。正式训练开始后修改其中任何文件，已有结果将无法冻结。
- `verify` 在冻结提交发布后执行。
- `infer` 完成推论后导出 `outcomes.json`。

### 本机登记核对

```bash
python -m experiments.ravd.swint_class_mean.plan --check
```

使用 `outputs/ravd/returns/20261211_Stage2_测试集正式结果/frozen.json`、`paper/ijcai2027/evidence/models.csv` 和 `inputs/stage2_report.json` 中的 5a 身份重建登记，逐字节核对包内的 `references.json` 和 `plan.json`。不带 `--check` 时仅可创建尚不存在的登记文件。服务器使用包内登记，无需论文仓库。

### 服务器开发与冻结

```bash
python -m experiments.ravd.swint_class_mean.development prepare
python -m experiments.ravd.swint_class_mean.development audit-anchors
python -m experiments.ravd.swint_class_mean.development freeze
python -m experiments.ravd.swint_class_mean.development verify
```

- `prepare` 要求代码和登记已发布，核验归档配置、记录、历史、选中权重及输入。全部配置通过训练配置检查。区域臂使用 `check_calibrations` 核对 λ。Gc 仅有全局目标，该函数要求区域表，因此 Gc 核对归档 G 的配置、输入和校准后全局目标。输出 `configs/`、`anchors.json`、`paired.json` 和 `precheck.json`。两个队列采用 `ravd_job_queue_v1`，分别包含 2 和 40 个任务。
- `tools.gpu_pool` 先执行锚点队列，结果放在 `runs/<run_name>/`。`audit-anchors` 核对初始化、逐轮验证指标、数据顺序、学习率及选轮，写出 `anchor_audit.json`。通过后才执行正式队列。
- `freeze` 重新核验两个锚点，逐个核对全部正式任务与同种子 G、R 的配对关系，写出工作目录的 `frozen.json`，只含开发信息。
- 将该文件原样放到 `experiments/ravd/swint_class_mean/frozen.json`，由仅新增此文件的提交发布。父提交必须是预检查时的提交。`verify` 检查当前提交与上游一致、提交范围和工作目录的重算结果，写出 `verified.json`。

### 官方推论与匿名导出

```bash
python -m experiments.ravd.swint_class_mean.evaluation infer --gpu 0
python -m experiments.ravd.swint_class_mean.evaluation export
```

两条命令均要求已发布的冻结文件和匹配的验证回执。`infer` 使用共享 GPU 锁和单张 NVIDIA L40，从 `outputs/ravd/nine/official.json` 读取清单与图像目录，按官方测试顺序和配置分辨率推论。先重跑两个归档 R 的种子 101，答对张数必须相同，宏召回率百分数的绝对差必须小于 `1e-10`。两者都通过后才推论正式臂。

每个模型在 `inference/<run_name>/` 下保存 `test_predictions_selected.npz` 和 `run_record.json`。回执在预测之后写入，已有回执必须与预测匹配，缺少回执的预测会重新计算。`export` 只读取并核验结果，输出 `outcomes.json`。每个数据集包含有序标签、归档 R 重跑的对错位串，以及正式模型的臂、种子、轮次、宏召回率（0 到 1）和对错位串。文件不含图像标识、路径或概率。

### 本机离线分析

将 `outcomes.json` 放在本机同一工作目录。除登记核对所需文件外，还需论文证据目录的 `images.csv` 和 `correctness.csv`。

```bash
python -m experiments.ravd.swint_class_mean.evaluation analyze
```

分析前逐位核对重跑结果，检查标签顺序、20 个参照的答对张数与宏召回率，以及 40 个正式结果的完整性。输出 `analysis.json`，包含数据集随机种子、两族对比、披露和解读规则。

| 检验族 | 每个数据集的对比 | 跨数据集检验数 |
| --- | --- | --- |
| 原生全局目标 | M−G、M−R | 4 |
| 校准全局目标 | Rc−Gc、Mc−Gc、Rc−Mc | 6 |

根种子 20270612 按 CUB、Aircraft 顺序派生。每个数据集共用 20,000 次抽样，同时有放回重抽配对种子和类内图像。报告宏召回率差值（百分点）、逐种子差值、胜负平数、95% 与 90% 百分位区间。双侧 p 值在整数网格上计入边界平手。各族分别做 BH，另报 BY 和 Holm。仅当 BH 的 q ≤ 0.05 时按均值符号判定方向，其余记为 `unresolved`，不能据此声称等价。

只有 Aircraft 的 M−G 为正且通过门槛，才能把原生全局目标下的类均值增益推广到 Swin-T，否则该主张限于 MobileNetV3-L。M−G 不能排除全局校准因素。只有 Aircraft 的 Mc−Gc 为正且通过门槛，才支持校准后的增益也出现在 Swin-T。只有 CUB 的 M−R 为负且通过门槛，才支持逐图目标的优势也出现在 Swin-T。Rc−Mc 未达门槛时只能说未分出差异。
