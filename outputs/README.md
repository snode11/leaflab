# 实验输出

Git 默认忽略 `outputs/` 下的工作文件，仓库只跟踪部分登记、报告和回传记录。

- [ravd/frozen/](ravd/frozen/) 和 [ravd/prereg_analysis_v1/](ravd/prereg_analysis_v1/) 存放登记与预期记录。
- [ravd/returns/](ravd/returns/) 存放本地回传。部分配置、检查结果和报告已纳入 Git，完整训练产物需另行提供。
- `ravd/analysis/`、`ravd/notes/` 是本地分析与笔记目录。训练结果的实际位置由作业配置的 `output_dir` 和 `run_name` 决定。
