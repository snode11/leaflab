# LeafLab · 单图区域知识蒸馏

项目在 CUB、FGVC-Aircraft 和 Stanford Cars 等数据集上研究单图区域知识蒸馏。学生对整张图做一次前向，在特征图的九个固定位置读出区域预测。实验保持位置不变，替换教师目标，比较同图对齐、同图错位、同类异图和类别均值。全局对照包括只做全局蒸馏，以及把同一个全局分布广播到九个位置。裁剪重放是单独的训练对照，需要额外的裁剪前向。

## 目录

| 路径 | 用途 |
| --- | --- |
| [experiments/ravd/](experiments/README.md) | 数据划分、教师缓存与目标、学生训练、标定、评测和各项研究入口 |
| [analysis/ravd_replay/](analysis/ravd_replay/README.md) | 重放、批归一化（BN）、学生骨干和数据集对照 |
| [analysis/ravd_step3/](analysis/ravd_step3/README.md) · [analysis/ravd_v4/](analysis/ravd_v4/README.md) | 两套确认矩阵的审计、验证门槛与获准测试 |
| [tools/](tools/) | 数据准备、[共享 GPU 调度](tools/gpu_pool.py)和[存储检查](tools/storage_guard.py) |
| [tests/](tests/README.md) · [outputs/](outputs/README.md) | 自动化测试、登记记录和本地结果 |

本地的 `docs/` 和 `paper/` 是指向独立私有仓库的可选软链接，公开仓库不包含这两个目录。

## 环境与测试

从仓库根目录运行，使用 Python 3.11 或更高版本。示例使用已配置的 `.venv/`。CUDA 12.1 训练依赖见 [requirements.txt](requirements.txt)，其中 PyTorch 和 torchvision 指定了 CUDA 构建。本地 CPU 环境需使用平台支持的构建。测试还需 pytest。[requirements-dev.txt](requirements-dev.txt) 只列出部分测试依赖，与训练清单的 Pillow 版本不同，不能直接合并安装。

```bash
.venv/bin/python -V
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests -q -p no:cacheprovider
```

只测实验代码时可将 `tests` 换成 `tests/ravd`。部分仓库级测试依赖私有目录或本地回传文件，详见[测试说明](tests/README.md)。

## 命令入口

在同一终端中先设置 CUDA 工作区。直接运行 [train.py](experiments/ravd/train.py) 时，CUDA 模式会检查这个值，缺失或不同都会报错。

```bash
export CUBLAS_WORKSPACE_CONFIG=:4096:8
```

按数据清单、教师缓存、区域目标、梯度标定、训练、评测的顺序查看参数。子命令可单独查看帮助。

```bash
.venv/bin/python -m experiments.ravd.data.splits --help
.venv/bin/python -m experiments.ravd.teacher_pipeline --help
.venv/bin/python -m experiments.ravd.single_targets crop --help
.venv/bin/python -m experiments.ravd.single_training --help
.venv/bin/python -m experiments.ravd.train --help
.venv/bin/python -m experiments.ravd.evaluate --help
.venv/bin/python -m experiments.ravd.jobs --help
.venv/bin/python tools/gpu_pool.py --help
```

单个作业由 `train` 的 `--config` 指定 JSON 配置。批量作业由 `jobs` 检查队列、运行和查询状态。共享多卡调度使用 `gpu_pool.py`。官方测试需按[对应研究的冻结与解锁规则](experiments/README.md)执行。

## 数据与结果

- 原图、预训练权重和教师缓存由运行环境提供。划分工具从 `--root` 读取数据，把清单写到 `--out`。教师管线根据 `--manifest` 和 `--image-root` 读取图像，缓存写到它自己的 `--out` 目录。
- 训练配置通过 `manifest_path`、`image_root`、`pretrained_state_path` 等字段指定输入。单个作业默认写到 `<output_dir>/<run_name>/`，包括配置、训练历史、选中检查点和验证预测。
- 本地回传通常放在 `outputs/ravd/returns/`。Git 只跟踪部分记录，克隆仓库无法获得完整数据或训练结果。
