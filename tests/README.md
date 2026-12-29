# 测试目录

| 目录 | 覆盖范围 |
| --- | --- |
| [ravd/](ravd/) | 数据与划分、教师与目标、学生训练、标定、评测、统计、冻结和专项研究。合成样本见 [_support.py](ravd/_support.py)。 |
| [analysis/](analysis/) | [fixtures.py](analysis/fixtures.py) 提供小型登记矩阵和模拟学生输出。 |
| [repo/](repo/) | [存储保护](repo/test_storage_guard.py)、[GPU 调度](repo/test_gpu_pool.py)、数据校验、文档生成与证据复算。部分测试需本地回传文件或私有 `paper/` 目录。 |

## 运行全部测试

在仓库根目录使用已配置的环境。18 核、24 GB 内存的本机可使用 5 个 pytest worker。并行依赖版本见 [requirements-dev.txt](../requirements-dev.txt)。

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests -q -p no:cacheprovider -n 5 --dist=loadgroup
```

`loadgroup` 模式优先分发两项耗时较长的审计测试。每项只在自己的临时目录中复用相同输入的 bootstrap 结果。部分训练测试还会启动子进程。

省略 `-n 5 --dist=loadgroup` 即按默认顺序串行运行，无需安装 pytest-xdist。环境要求见[项目说明](../README.md#环境与测试)。
