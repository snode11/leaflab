# RAVD Research

本仓库包含可靠性感知视角匹配蒸馏（RAVD）研究代码与实验记录。论文源码与内部研究文档在独立私有仓库中维护。

## 目录结构

| 路径 | 说明 |
| --- | --- |
| [`experiments/ravd/`](experiments/ravd/) | RAVD 核心研究代码（配置、数据集与划分、教师/学生管线、损失、评测与诊断）。 |
| [`tests/ravd/`](tests/ravd/) | RAVD 自动化测试套件。 |
| `docs/`（私有仓库 `leaflab-docs`） | 研究计划、执行方案、冻结配置 v0、理论推导与规范指南（本地置于 `docs/`，由独立私有库管理）。 |
| [`outputs/ravd/`](outputs/ravd/) | RAVD 输出目录；`frozen/` 存放受跟踪的预登记记录，`returns/` 为被忽略的本地服务器结果。 |
| `paper/`（私有仓库 `leaflab-paper`） | 论文 LaTeX 源码、图表与稿件（本地置于 `paper/`，由独立私有库管理）。 |
| [`tools/storage_guard.py`](tools/storage_guard.py) | 仓库大文件与磁盘空间防护脚本（配合 `.githooks/pre-commit` 使用）。 |
| [`tools/gpu_pool.py`](tools/gpu_pool.py) | 面向共享 4× L40 多卡服务器的统一 LPT 调度池（单池排程、共享卡感知选卡、显存虚拟预扣与错峰启动、自适应 `num_workers`）。 |

## 本地测试

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/ravd -q -p no:cacheprovider
```

运行全部仓库测试（含 `tests/repo/test_storage_guard.py`）：

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests -q -p no:cacheprovider
```

旧 LeafLab app、旧实验和结果见 git 标签 leaflab-final。
