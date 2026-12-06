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

## v4 预注册与测试解锁

完成 `single_v4_jobs configs` 后，在启动 v4 训练前写预注册。以下为 `prereg_spec_v4.json` 示例。路径相对于 spec 所在目录，作业索引内的相对路径则相对于索引所在目录。

```json
{
  "label": "v4",
  "step3_spec": "step3_spec.json",
  "job_configs": "work/step4/step4_job_configs.json",
  "manifests": {"cub": "manifests/cub-full.json", "aircraft": "manifests/aircraft-full.json"},
  "origin": {
    "v3_preregistration": "prereg_v3.json",
    "v3_stop_report": "analysis/ravd_step3/stop-rule.json",
    "exploratory_diagnostics": "diagnostics.md"
  },
  "validation_gate": {"enabled": true}
}
```

`validation_gate.enabled` 必填。填 `true` 时，CUB 和 Aircraft 上主方法相对真实裁剪重放的五种子平均验证宏召回差均须严格大于零。填 `false` 时，验证差值用于报告。主方法在看过 v3 验证成绩后选定，这一来源与 v3 预注册的摘要一起写入记录。

`manifests` 提供两份含官方测试 ID 的完整清单。预注册读取清单元数据，将清单和有序测试 ID 的摘要写入 `datasets`。作业可以用生成的索引或配置路径数组提供。冻结工具从同一份 step3 spec 和 v3 预注册重新生成配置，逐项核对全部 80 项，再按 v3 作业格式保存训练字段和摘要。生成器的结果根目录和 v3 登记的根目录均会扫描，可用 `run_roots` 数组补充目录。已有 v4 种子的训练历史、预测，或任一种子的测试预测、测试指标，都会阻止预注册。

```sh
python -m experiments.ravd.freeze_v4 preregister --spec prereg_spec_v4.json --out prereg_v4.json
python -m experiments.ravd.freeze_v4 verify --preregistration prereg_v4.json
python -m analysis.ravd_v4 collect --work work/step4 --preregistration prereg_v4.json
python -m analysis.ravd_v4 gate --work work/step4 --preregistration prereg_v4.json
```

训练结束后，用 `build` 登记允许测试的检查点。`unlock_spec_v4.json` 中每项对应同一个已审计作业的训练配置和 `selected.pt`。下例授权单个作业，正式 `confirm` 需列全 H1、H2 与 reported 涉及的作业。

```json
{
  "label": "v4",
  "preregistration": "prereg_v4.json",
  "work": "work/step4",
  "test_checkpoints": [{
    "config": "work/step4/cub_dinov2_mnv3l_replay_region_ret_x25_s613.json",
    "checkpoint": "runs/step4_main/cub_dinov2_mnv3l_replay_region_ret_x25_s613/selected.pt"
  }]
}
```

```sh
python -m experiments.ravd.freeze_v4 build --spec unlock_spec_v4.json --out frozen_v4.json
python -m experiments.ravd.freeze_v4 verify --frozen frozen_v4.json
python -m experiments.ravd.freeze_v4 unlock --frozen frozen_v4.json --out TEST_UNLOCK
python -m experiments.ravd.evaluate --split test --config "$CONFIG" --checkpoint "$SELECTED" \
  --work work/step4 --preregistration prereg_v4.json --frozen-config frozen_v4.json --unlock TEST_UNLOCK \
  --test-manifest manifests/cub-full.json
```

`build` 检查训练和分析代码，门槛启用时从验证预测重新计算放行条件。`TEST_UNLOCK` 保存冻结记录的摘要。每次测试评估都核对该摘要、内嵌预注册、完整矩阵及验证门槛，再读取获准作业的测试图片。训练使用开发清单时，`--test-manifest` 指定该作业数据集的完整清单。测试图片单独存放时可用 `--test-image-root` 指定目录。批量生成与正式确认命令见 [v4 分析用法](../analysis/ravd_v4/README.md)。
