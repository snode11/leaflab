# 测试目录

| 目录 | 覆盖范围 |
| --- | --- |
| [ravd/](ravd/) | 数据与划分、教师与目标、学生训练、标定、评测、统计、冻结和专项研究。合成样本见 [_support.py](ravd/_support.py)。 |
| [analysis/](analysis/) | [fixtures.py](analysis/fixtures.py) 提供小型登记矩阵和模拟学生输出。 |
| [repo/](repo/) | [存储保护](repo/test_storage_guard.py)、[GPU 调度](repo/test_gpu_pool.py)、数据校验、文档生成与证据复算（共用加载与篡改检查见 [_evidence.py](repo/_evidence.py)）。部分测试需本地回传文件或私有 `paper/` 目录。 |

## 按改动选择检查

| 改动范围 | 在仓库根目录运行 |
| --- | --- |
| 仅论文文字或 `refs.bib` | 只运行 `.venv/bin/python tools/paper_check.py --strict`，无需 pytest。检查通过后需要同步 PDF 时，在同一条命令中加上 `--sync`。 |
| `tools/paper_check.py` | `.venv/bin/python -m pytest tests/repo/test_paper_check.py` |
| 表格或图的生成程序 | `.venv/bin/python -m pytest tests/repo/test_paper_analysis_tables.py tests/repo/test_local_audit_evidence.py` |
| 某项研究的证据脚本或 JSON | 用 pytest 运行该研究对应的 `tests/repo/test_*_evidence.py` 文件。 |
| 大范围改动或发布前 | 使用下方带 `-n 5 --dist=loadgroup` 的命令[运行全部测试](#运行全部测试)。 |

## 运行全部测试

在仓库根目录使用已配置的环境。18 核、24 GB 内存的本机可使用 5 个 pytest worker。并行依赖版本见 [requirements-dev.txt](../requirements-dev.txt)。

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests -q -p no:cacheprovider -n 5 --dist=loadgroup
```

`loadgroup` 模式优先分发两项耗时较长的审计测试，并将按 `xdist_group` 分组的证据复算固定在同一 worker。审计测试只在各自的临时目录中复用相同输入的 bootstrap 结果。部分训练测试还会启动子进程。

省略 `-n 5 --dist=loadgroup` 即按默认顺序串行运行，无需安装 pytest-xdist。环境要求见[项目说明](../README.md#环境与测试)。
