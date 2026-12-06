# Experiments

- [`ravd/`](ravd/) — Reliability-aware view-matched distillation (RAVD) research implementation, configs, teacher/student pipelines, evaluation, and diagnostics.

## v4 重放与区域 RET 确认作业

每个作业使用 DINOv2 教师、20 轮标准配方和种子 613、727、839、947、1051 之一。

| 组 | 数据集 | 学生 | 方法 | 作业数 |
|---|---|---|---|---:|
| main | CUB、Aircraft | MobileNetV3-Large 352、EfficientNet-B0 256 | `replay_region_ret`、`crop_replay`、`region_sdd` | 60 |
| mechanism | CUB、Aircraft | MobileNetV3-Large 352 | `replay_region_ret_vfixed`、`replay_region_ret_donor` | 20 |

`replay_region_ret` 使用 `control_region_ret` 的损失与分量名，`method_params.main` 为 `replay_region_rank`。重放与 RET 系数分别取本设定 `crop_replay.json` 和 `region_rank.json` 的标定比例乘以 0.25。`crop_replay` 与 `region_sdd` 从相同设定的 v3 冻结作业读取训练字段。

两个机制对照都使用接收图的整图 KD、真实裁剪重放和学生区域读出。`vfixed` 在 RET 项内按图像 ID 固定置换九个区域的教师 logits。`donor` 在 RET 项内读取同类、不同训练折的 donor 的整图与九个区域 logits。`control_targets_path` 指向 `ret_donor.npz`，其中 `donor_rows[i]` 是接收图第 `i` 行在正式教师表 `formal_view_logits.npz` 中对应的 donor 行号。

在仓库根目录运行以下命令。两个位置参数分别是 v3 的 step3 spec 和预注册 JSON。省略第二个参数时使用 spec 的 `preregistration` 路径。

```sh
python -m experiments.ravd.single_v4_jobs prepare step3_spec.json prereg_v3.json
python -m experiments.ravd.single_v4_jobs configs step3_spec.json prereg_v3.json
python -m experiments.ravd.single_v4_jobs matrix step3_spec.json prereg_v3.json
```

`prepare` 列出缺失的目标表、donor 表与标定文件及其生成命令，共用文件只列一次。有缺项时返回 1，齐全时返回 0。donor 表的生成命令也可单独运行。

```sh
python -m experiments.ravd.single_targets ret_donor \
  --manifest "$MANIFEST" --teacher-dir "$TEACHER_DIR" --out "$TARGETS/ret_donor.npz"
```

`configs` 将 80 份配置和按组列出配置路径的 `step4_job_configs.json` 写到 `<spec.work>/step4/`，可用 `--work` 指定其他目录。`matrix` 还在该目录写出三个队列。主表的重放队列、主表的单次前向队列和机制队列分别包含 40、20、20 个作业，可由 `experiments.ravd.jobs` 读取。运行结果目录为 `<spec.runs>/step4_main/` 和 `<spec.runs>/step4_mechanism/`。

生成器在写入前检查 `spec.runs` 和 v3 预注册中的所有 `run_roots`。已有 v4 种子的训练历史、预测或测试文件时会报出路径。结果的种子由运行配置或目录名末尾的 `_s<seed>` 识别。已有配置或队列只有内容一致时才能复用。两个验证门槛选项使用同一份作业清单，门槛取值由 v4 冻结 spec 指定。
