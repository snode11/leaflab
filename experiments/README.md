# 单图区域蒸馏实验

下列模块位于 [ravd/](ravd/)，命令从仓库根目录运行。环境和常用入口见[项目说明](../README.md)。

## 教师与目标

- [data/](ravd/data/) 生成数据清单、划分训练折并按清单顺序加载样本。[views.py](ravd/views.py) 定义整图预处理、教师中心裁剪和 3×3 网格。每个区域取原图宽、高的一半，相邻窗口重叠。
- [teacher_pipeline.py](ravd/teacher_pipeline.py) 调用 [teacher.py](ravd/teacher.py) 缓存冻结编码器特征，拟合折外头和正式线性头，导出训练 logits。
- [single_targets.py](ravd/single_targets.py) 构造区域分布、同类异图、类别均值及排序目标。[perms.py](ravd/perms.py) 按图像 ID 生成固定的九位置单环置换。

| 对照 | 教师信号 |
| --- | --- |
| 对齐 | 同图对应窗口的分布 |
| 错位 | 同图九个窗口的分布按固定置换重新分配 |
| 同类异图 | 从同类、不同训练折的另一张图取对应位置的分布 |
| 类别均值 | 汇总同类其他折图像的全部九个窗口，将均值广播到各位置 |
| 全局 | 仅使用全局蒸馏，或在九位置广播实验中把全局分布用作区域目标 |

## 学生与训练

- [students.py](ravd/students.py) 构建单图和多视角学生。[single_region.py](ravd/single_region.py) 从单图特征池化出区域读数，也实现真实裁剪重放损失。[single_training.py](ravd/single_training.py) 校验目标表，组合全局与辅助损失。
- [single_flip.py](ravd/single_flip.py) 同步水平翻转与区域输入，[single_rrc.py](ravd/single_rrc.py) 处理随机裁剪与在线教师，[bn_recal.py](ravd/bn_recal.py) 用开发集整图重算 BN 统计量。
- [train.py](ravd/train.py) 校验配置、训练并按验证指标选轮。[jobs.py](ravd/jobs.py) 读取本地队列，支持 `check`、`run` 和 `status`。重放与 BN 对照的作业入口见[重放分析](../analysis/ravd_replay/README.md)。

## 标定

- **目标温度**由 [single_targets.py](ravd/single_targets.py) 根据训练侧折外预测拟合。全局目标的温度与区域温度分别控制。
- **损失系数**由 [single_training.py](ravd/single_training.py) 的 `calibrate` 计算。以种子 17 的全局基线为起点，在相同的八个完整批次上分别计算主干梯度范数，取全局项中位数与辅助项中位数之比。各研究指定系数的缩放或复用方式。
- [calibration.py](ravd/calibration.py) 负责生成单卡标定队列和汇总回传记录。[weights.py](ravd/weights.py) 与 [weight_tables.py](ravd/weight_tables.py) 计算局部权重及配套对照表。

## 评测与统计

[evaluate.py](ravd/evaluate.py) 读取检查点并保存预测与指标。[stats.py](ravd/stats.py) 提供宏召回率、准确率、负对数似然和配对翻转计数。[single_stats.py](ravd/single_stats.py) 对齐预测，按类别重抽图像、配对重抽种子并计算区间。各研究的比较集合与多重检验规则由对应登记指定。[benchmark.py](ravd/benchmark.py) 测量单样本推理，[efficiency.py](ravd/efficiency.py) 统计参数量和乘加次数。

## 冻结与测试解锁

预注册固定作业、比较和代码摘要。训练按验证指标选轮，冻结记录绑定允许测试的检查点。测试入口校验冻结记录和解锁文件，设有验证门槛的矩阵还会复算放行条件。

| 协议 | 作业与冻结入口 | 分析与测试 |
| --- | --- | --- |
| 单图确认矩阵 | [single_step3_jobs.py](ravd/single_step3_jobs.py)、[freeze.py](ravd/freeze.py) | [矩阵审计与停止规则](../analysis/ravd_step3/README.md) |
| v4 重放与区域 RET | [single_v4_jobs.py](ravd/single_v4_jobs.py)、[freeze_v4.py](ravd/freeze_v4.py) | [配置、预注册、验证与解锁命令](../analysis/ravd_v4/README.md) |
| `analysis_v1` | [freeze_analysis.py](ravd/freeze_analysis.py) | [analysis_test.py](../analysis/ravd_replay/analysis_test.py) |

## 专项研究

各项研究使用自己的开发核验、冻结记录和评测入口。下表中的目录链接指向登记说明或冻结文件。

| 研究 | 比较内容 | 入口 |
| --- | --- | --- |
| [cars_calibrated](ravd/cars_calibrated/README.md) | Cars 上两个学生在相同全局标定下的全局、对齐与类别均值目标 | [开发](ravd/cars_calibrated/development.py) · [评测](ravd/cars_calibrated/evaluation.py) |
| [gcal](ravd/gcal/) | CUB、Aircraft 上对中心裁剪的全局教师目标做温度标定 | [方案](ravd/gcal_plan.py) · [开发](ravd/gcal_development.py) · [评测](ravd/gcal_evaluation.py) |
| [global_view](ravd/global_view/) | 将全局教师输入从中心裁剪换成完整画面，比较全局与区域蒸馏 | [方案](ravd/global_teacher_view.py) · [开发](ravd/global_view_development.py) · [评测](ravd/global_view_evaluation.py) |
| [local_audit](ravd/local_audit/README.md) | 分别扰动区域温度和权重，检查目标离散度与熵匹配 | [开发](ravd/local_audit/development.py) · [评测](ravd/local_audit/evaluation.py) |
| [nine](ravd/nine/) | 九位置广播全局目标，以及全局温度一致时的对齐区域对照 | [方案](ravd/nine_plan.py) · [开发](ravd/nine_development.py) · [评测](ravd/nine_evaluation.py) |
| [replay_class_mean](ravd/replay_class_mean/README.md) | CUB 上两个学生在真实裁剪块输入与标定全局目标下的对齐与类别均值对照 | [开发](ravd/replay_class_mean/development.py) · [评测](ravd/replay_class_mean/evaluation.py) |
| [swint_class_mean](ravd/swint_class_mean/README.md) | Swin-T 在原生与标定全局目标下的类别均值对照 | [开发](ravd/swint_class_mean/development.py) · [评测](ravd/swint_class_mean/evaluation.py) |
| [target_audit](ravd/target_audit/README.md) | 区域加权、目标替换、位置分配和温度与权重的交叉对照 | [开发](ravd/target_audit/development.py) · [评测](ravd/target_audit/evaluation.py) |
