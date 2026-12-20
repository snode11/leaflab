# 局部配方与区域目标离散度审计

## 证据边界

设计时已知主实验结果、联合交换结果和外部预审意见。两族的比较、抽样流、校正范围和解读规则由 `plan.json` 固定。所有方向和未决结果都须报告，不挑选格子，不按结果调参，不作等价性结论。复用行只在本研究内重新校正，原冻结族的判决保持不变。

| 训练依据 | 本机可核验内容 | 训练前的服务器核验 |
| --- | --- | --- |
| `target_audit/sources.json` 和原生 R 的开发归档 | 配方、60 轮原始与重校准验证指标、选轮、逐种子初始化与顺序 | 封存开发清单、图像、预训练权重、教师缓存、目标与梯度校准文件 |
| G、Gcal、D00、V00、M | 50 份完成记录的配置、输入摘要、初始化、逐轮顺序和最早最大值选轮 | 原始 donor 与 W3 均值表必须吻合登记摘要 |
| Rc00、Mc | `nine/frozen.json` 和 `target_audit/frozen.json` 绑定选轮、权重标识与预期配方 | 在 `outputs/ravd/{nine,target_audit}/runs/` 核验 20 份完成记录与选中权重 |

W3 的 M 使用 G 全局目标、60 轮与重校准选轮，两套数据各五个种子均复用。M 与 Mc 使用相同的 W3 表。核验从训练集正式头 logits 和归档分折温度重建 W3 的完整 NPZ，按训练输入摘要逐位确认。仅文件名相同的均值表不能作为输入。V00 用于固定错位映射核对，不增加检验项。

## 训练与检验

CUB、Aircraft 各使用种子 101、211、307、401、503，按数据集和实际种子配对。学生为 352 像素的 MobileNetV3-Large，教师为冻结的 DINOv2-B/14，全局视图取中心裁剪。采用 `modern_ft` 训练 60 轮，选择重校准验证宏召回率最早达到最大值的一轮。每个数据集先复现一次原生 R 的种子 101，全部 60 轮的原始和重校准验证指标、数据顺序与选轮均须逐位一致。两个锚点都通过才调度正式训练，锚点不参加推断或分析。

| 检验族 | 新臂 | 每数据集对比 | 跨数据集 BH 项数 |
| --- | --- | --- | ---: |
| neighborhood | Rt080、Rt090、Rt111、Rt125、Rl067、Rl080、Rl125、Rl150 | 每臂分别减 Gcal、Rc00 | 32 |
| dispersion | Mh、Mch、DV | Mh−M、Mch−Mc、Mch−Gcal、Mh−G、D00−DV、DV−Mh、DV−G | 14 |

### 局部配方

八个臂均保留 Rc00 的 `formal_cal` 全局目标和对齐九格，只改变一个量。Rt 按表中顺序将每折原生局部温度乘以 0.8、0.9、1/0.9、1/0.8，从同一正式头 logits 重新计算温度为 4 的蒸馏目标。Rl 保留原生目标表，按顺序把原生 `coef_a` 乘以 2/3、0.8、1.25、1.5。臂名只作标识，计算使用未取整的倍数。各臂均不重拟合梯度比。

Aircraft 的八项扰动臂减 Gcal 全部为正且各自 BH q ≤ 0.05，才可称为“在所测邻域内稳定”。否则报告获支持的格数及失去支持的轴与方向。CUB 的原生 Rc00−Gcal 未决，任何扰动格都不能用来宣称 CUB 有净增益。

### 离散度

- Mh 使用 G 原始全局目标，Mch 使用 Gcal 的 `formal_cal`。每个类和接收折使用 W3 跨折均值 m，以同类其余训练折所有图像九格的原生目标熵均值为目标。在 float64 下二分求解 τ_match ∈ (0,1]，令 softmax(log m / τ_match) 的熵与目标相差不超过 1e-10。若目标不小于 H(m)，取 1 并记录。匹配分布保留 float64，广播到九格。
- DV 使用 G 原始全局目标，先用 `single_targets.select_donors` 取同类异折 donor，再以接收图 ID 和 `perms.SALT_VFIXED` 生成 V 的九循环。变换在原图坐标下完成，随后框和目标同步翻转。三臂使用原生 λ。
- Mh−M 测量固定名义 λ 下的锐度效应，无法分离有效梯度幅度的变化。只有 D00−DV 可解读为类层面位置信息。DV−Mh 衡量去除位置对齐并匹配平均熵时的跨格与实例多样性效应。平均熵按候选池匹配，单个 donor 的熵仍有差异。不得声称 Mh 消除了所有离散度混杂。

### 诊断与统计

`precheck.json` 按数据集保存 Mh、Mch 共用的逐类逐折 τ_match、边界标记及最大绝对误差。其余臂不拟合 τ_match。每个数据集、种子在 Rt080 任务中用初始化学生副本共享一次无更新前向遍历，保留训练模式、首轮完整小批次顺序和同步翻转。按补充表 S12 的九格平均 T² KL 记录区域损失及其乘 λ 的值，G 与 Gcal 无区域项。初始化诊断与实际训练第 1 轮、选中轮的均值分开保存。副本不更新训练学生的参数、BN 或随机流。

统计以宏召回率百分点差为单位。根种子 20270420 按 CUB、Aircraft 顺序派生抽样流，共享 20,000 次配对种子及类内图像有放回重抽样。整数网格计入边界平局，双侧 p 使用 `(1 + count(|draw − point| ≥ |point|)) / 20001`。报告线性百分位 95% 与 90% 区间，每族跨两数据集做 BH 校正，另报 BY 与 Holm。BH q ≤ 0.05 时按点估计符号判方向，其余为 `unresolved`。缺臂、缺种子或非有限值均停止。

## 本地注册核验与预演

在仓库根目录使用项目虚拟环境。注册核验只读取开发归档及已冻结的选择信息。教师与原生表分别来自 `outputs/ravd/returns/20261203_教师缓存_GPU/teacher/` 和 `outputs/ravd/returns/20261209_E4区域目标表/`。

```sh
.venv/bin/python -m experiments.ravd.local_audit.plan --check
.venv/bin/python -m pytest -q tests/ravd/test_local_audit.py
bash tools/run_local_audit.sh plan
```

核验要求温度倍数 1.0 逐位重现原生区域表，W3 表摘要一致，Mh/Mch 最大熵误差 ≤ 1e-8，DV 的 donor 行与接收图循环逐位一致。预演在 `outputs/ravd/local_audit/` 下生成 `configs/`、`anchors.json`、`paired.json`，共 2 个锚点及 110 个正式任务，另复用 70 个模型。预演不启动训练，也不打开官方数据。

## 服务器运行与选择冻结

仅在另获授权、代码和注册文件已发布且与上游一致时执行。目标机器须重新生成含绝对路径的队列，可用 `PYTHON` 指定解释器。脚本使用现有 `tools.gpu_pool`、L40 共享锁目录 `/home/ET/chenhan/fyp-ravd/locks` 和获准的 GPU 编号。输入核验失败或锚点漂移即停止。续跑使用相同命令。

```sh
bash tools/run_local_audit.sh plan
GPUS=0,1,2,3 bash tools/run_local_audit.sh train
```

训练核验成功后将工作目录的 `frozen.json` 原样复制到 `experiments/ravd/local_audit/frozen.json`，以训练提交为直接父提交，单独提交并发布该文件。执行 `bash tools/run_local_audit.sh verify` 复核完整训练记录与选中权重。验证回执与已发布提交必须一致。

## 官方评估与复算

仅在选择冻结、验证通过且另获官方评估授权后运行。推断沿用 `outputs/ravd/nine/official.json` 的图像顺序和标签核验，使用一张获准且空闲的锁定 L40。已有推断必须有相符的回执。独立导出可用 `export`，结果写入工作目录的 `audit_outcomes.json`。

```sh
GPU=0 bash tools/run_local_audit.sh infer
bash tools/run_local_audit.sh analyze
```

复算要求工作目录的 `references.json` 以全部 70 个归档运行名为键。每项沿用 nine 的 `file`、`view`、`epoch`、`mr_pct`，分别指向选中预测、重校准视图 `recal`、冻结轮次和归档宏召回率百分值。逐项核对运行名、选轮、召回率、图像 ID、顺序和标签。复算输出 `analysis.json`，覆盖两族所有对比和 Aircraft 的八格支持情况。
