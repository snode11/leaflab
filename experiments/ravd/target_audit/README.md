# 区域目标替换、配方和抽样审计

## 证据边界

所有对比使用主实验种子 101、211、307、401、503，以数据集、分支和种子配对。设计时已知原生与联合交换结果。复用端点的重新校正只用于本研究，各项原始判决仍按原冻结族报告。

| 问题 | 可核对的归档 | 可以支持的结论与限制 |
| --- | --- | --- |
| 固定网格与替换 | 匿名包的 `models.csv`、`comparisons.json`、`inputs/stage1_report.json`、`inputs/stage2_report.json` | 主实验覆盖固定错位、固定 donor、跨折均值、标签平滑。W3 的 `outputs/ravd/w3_reg_baselines/` 存放配置与均值目标，正式判定读 Stage 2 报告。 |
| 外部方法 | `outputs/ravd/returns/20261209_E4机制对照结果/runs/`、Table S1、`models.csv` 的 `modern_ft_mnv3l_mech` 和 `tenview_*` | 主配方 RegSDD 只比较对齐监督。FerKD 的正式对照为短配方十视角学生，不能当作主配方替换。 |
| BN | `outputs/ravd/returns/20261208_E4_BN修正重跑/`、Table S1、`tab_bn_dynamics.tex` | CUB 与 Aircraft 的 Train-BN 同权重、同轮次比较隔离运行统计量。PreciseBN 和 Replay-BN 的训练过程也不同。 |
| 配方 | `outputs/ravd/returns/20261210_补充实验汇总/runs/w2_tau_swap/`、W2 的 RegKL/VFixed/Donor、`inputs/swap_*.json` | 归档只有联合更换。原生温度是分折拟合值，交换温度是固定值。不能用联合换配方估计单因素效应。 |
| 校准 | `outputs/ravd/gcal/`、`outputs/ravd/returns/nine/`、匿名包 `reproduce_gcal.py` 和 `reproduce_nine.py` | 归档可复算 Gcal 与 Rcal 的原生设置以及 G9。没有交换配方的对称校准。 |
| 分配不确定性 | `single_targets.select_donors`、`perms.cycle_table` | 原始图像级映射跨种子共享。现有配对区间不含重抽样方差，无法从单次映射恢复。 |

## 训练与检验

`plan.json` 固定所有比较、方向、权重定义、流和决策规则。`sources.json` 保存服务器端配置、输入标识与锚点，不属于匿名论文包。用 `.venv/bin/python -m experiments.ravd.target_audit.plan --check` 在有开发归档的本机核对。无须打开任何新增官方预测。

CUB 和 Aircraft 各有五个种子。每个种子复用 10 个模型，训练 18 个 MNv3-L 学生。共复用 100 个已选模型，新增 180 次正式训练和两次不参与分析的原生锚点复现，每次 60 轮。缺失、非有限值或锚点复现失败即阻止选轮冻结。

| 检验族 | 新训练分支 | 跨数据集 BH 项数 |
| --- | --- | ---: |
| RegSDD | SV、SD、SM、S9、Sc | 22 |
| 主配方 | R10、R01、Rc10、Rc01、Rc11 | 28 |
| 次级配方 | V10、V01、D10、D01 | 28 |
| 校准类别均值 | Mc | 4 |
| 分配 | Vr、Dr、Dm | 18 |

- 复用 G、Gcal、R00、V00、D00、Rc00、R11、V11、D11 和 S 的逐图结果。匿名包按模型编号、选中视图、种子和数据集核对，按类重算召回率。回传只接收新增分支，禁止覆盖归档行。
- S 使用原生 `region_sdd`。保留全局损失与原生分折局部温度，按 E4 校准回执中的梯度比乘原始倍数逐位核对系数。以接收图的全图教师预测和替换后的局部目标判断正确性，两者恰有一个正确时权重为 2，否则为 1。SV、SD、SM 分别使用错位、同类跨折 donor、跨折均值。S9 广播接收图的中心裁剪全局目标。Sc 对全局损失与权重判断都使用 `formal_cal` 中心裁剪预测。Sc 同时改变权重判断的视图，不能解释为单独的温度效应。
- Mc 用 W3 的 `region_uniform_class_mean` 目标、原生系数和 Gcal 全局目标。检验 Mc−Gcal 与 Rc00−Mc。
- 配方后缀第一位交换温度、第二位交换系数。00 为原生，10 仅换温度，01 仅换权重，11 两者皆换。Rc 的每格与同一 Gcal 配对。每个系数均由相应归档配置逐位继承并对其原始校准表核验。交互项为 11−10−01+00。高温方向在两个数据集相反。改变系数同时缩放整个区域梯度，不能单独识别 Jensen 项。
- Vr 以种子和图像 ID 生成九循环，Dr 在同类异折内按种子重新抽取。Dm 在相同候选池中按九格最大 KD 概率的平均值做最近邻匹配，平局沿用 Dr 顺序。报告每种映射的平均绝对置信度差。重抽样区间包含训练与映射的联合变异，无法单独识别映射方差。单个分数匹配不足以排除遮挡。

## 归档核验

本机通过 `plan --check` 重建映射并核对 87 份完成训练的配置、输入、初始化和数据顺序。另有 13 份需要服务器原始记录。Rc00 的 10 个模型由 nine 冻结文件绑定选轮与权重标识，预期配置从同种子原生 R 推导。CUB 种子 101 的三个 W2 分支使用正式修正后的选轮，原始失败记录仅提供配置、输入和初始化标识。禁止将失败记录用于正式评估。

训练前必须在 `outputs/ravd/nine/runs/` 和 `/home/ET/chenhan/fyp-ravd/run/stage2_cub_recovery_20261212/runs/` 找到对应完成记录。脚本核对 `config_sha256`、`input_sha256`、`initial_state_sha256`、选轮和逐轮数据顺序，并核验 Rc00 选中权重。原始梯度校准文件须与归档输入摘要一致，并由训练校验器重算系数。缺失或不一致时在调度前停止。

## GPU 环境与运行

在服务器的代码仓库根目录执行。需要已发布且与上游一致的代码和计划、项目 Python 环境、`sources.json` 指向的开发 manifest、训练与验证图像、教师缓存、预训练权重、目标表与梯度校准文件。使用已有 L40 共享锁目录 `/home/ET/chenhan/fyp-ravd/locks`。服务器 Python 位置可用 `PYTHON` 指定。脚本导出确定性环境变量并由 `tools.gpu_pool` 调度训练。只使用获准的 GPU 编号。

```sh
bash tools/run_target_audit.sh plan
GPUS=0,1,2,3 bash tools/run_target_audit.sh train
```

第一条仅在当前机器生成配置和预演队列。第二条独立完成输入核验、锁调度、锚点、配对训练、训练记录核验和本地选轮冻结。续跑使用相同命令。配置包含当前仓库的绝对输出路径，请在目标机器重新生成，勿复制本机生成的队列。锚点比较每轮原始与重校准验证指标、数据顺序和选轮。两次复现都通过才调度正式训练。训练命令不会打开官方数据。

## 选择冻结与官方评估

只在开发核验成功后，将 `outputs/ravd/target_audit/frozen.json` 原样复制到 `experiments/ravd/target_audit/frozen.json`，按仓库规范单独提交并发布这一份选择文件。其父提交必须是训练提交。未完成这一步或未获官方评估授权时停止。

```sh
bash tools/run_target_audit.sh verify
GPU=0 bash tools/run_target_audit.sh infer
```

核验会重读完整训练记录与选中权重。推断要求已有 `outputs/ravd/nine/official.json` 的 CUB、Aircraft manifest、images 和 seed-101 原生参考路径，用于检查图片与标签顺序。仅使用一张空闲且锁定的 L40。已有输出必须附有匹配的完整回执，缺失回执时停止。匿名回传文件为 `outputs/ravd/target_audit/audit_outcomes.json`。不要将原始路径、权重或图片打包。

## 匿名复算和排版

在论文与代码仓库已链接的本机，回传文件放到 `outputs/ravd/target_audit/` 后运行。目标文件必须不存在，已有结果仅使用检查命令。

```sh
source .venv/bin/activate
e=paper/ijcai2027/evidence
cp -n outputs/ravd/target_audit/audit_outcomes.json "$e/inputs/"
python "$e/reproduce_audit.py" --require-results
python "$e/reproduce_audit.py" --check --require-results
python "$e/generate_tables.py"
python tools/paper_analysis_tables.py
python tools/paper_analysis_figures.py
```

完整回传可生成新表、补充对照及正交配方图。依据全部检验结果解释效应，再按论文 README 做全链路检查和页数审查。当前没有新官方结果，不能把注册方向当成发现。
