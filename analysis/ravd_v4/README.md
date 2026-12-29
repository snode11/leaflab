# RAVD v4 确认矩阵分析

在仓库根目录用 Bash 运行，`python` 指向项目虚拟环境。下文 spec 和路径为示例。分析命令的 `WORK` 可指向作业工作目录或 run 根目录，`PREREG` 指向 v4 预注册 JSON。分析默认输出为 `$WORK/analysis/ravd_v4/`，各分析命令均可用 `--out-dir` 指定其他目录。

## 作业矩阵

每个作业使用 DINOv2 教师、20 轮标准配方和种子 613、727、839、947、1051 之一。

| 组 | 数据集 | 学生 | 方法 | 作业数 |
|---|---|---|---|---:|
| main | CUB、Aircraft | MobileNetV3-Large 352、EfficientNet-B0 256 | `replay_region_ret`、`crop_replay`、`region_sdd` | 60 |
| mechanism | CUB、Aircraft | MobileNetV3-Large 352 | `replay_region_ret_vfixed`、`replay_region_ret_donor` | 20 |

`replay_region_ret` 使用 `control_region_ret` 的损失与分量名，`method_params.main` 为 `replay_region_rank`。重放与 RET 系数分别取本设定 `crop_replay.json` 和 `region_rank.json` 的标定比例乘以 0.25。`crop_replay` 与 `region_sdd` 从相同设定的 v3 冻结作业读取训练字段。

两个机制对照都使用接收图的整图 KD、真实裁剪重放和学生区域读出。`vfixed` 在 RET 项内按图像 ID 固定置换九个区域的教师 logits。`donor` 在 RET 项内读取同类、不同训练折的 donor 的整图与九个区域 logits。`control_targets_path` 指向 `ret_donor.npz`，其中 `donor_rows[i]` 是接收图第 `i` 行在正式教师表 `formal_view_logits.npz` 中对应的 donor 行号。

## 输入与队列

生成命令的两个位置参数分别是 v3 的 step3 spec 和预注册 JSON。省略第二个参数时使用 spec 的 `preregistration` 路径。

```sh
python -m experiments.ravd.single_v4_jobs prepare step3_spec.json prereg_v3.json
python -m experiments.ravd.single_v4_jobs configs step3_spec.json prereg_v3.json
python -m experiments.ravd.single_v4_jobs matrix step3_spec.json prereg_v3.json
```

`prepare` 列出缺失的目标表、donor 表与标定文件及其生成命令，共用文件只列一次。有缺项时返回 1，齐全时返回 0。按提示补齐文件后再运行 `configs` 或 `matrix`。也可单独生成 donor 表，`MANIFEST`、`TEACHER_DIR`、`TARGETS` 分别指定开发清单、教师缓存目录与目标目录。

```sh
python -m experiments.ravd.single_targets ret_donor \
  --manifest "$MANIFEST" --teacher-dir "$TEACHER_DIR" --out "$TARGETS/ret_donor.npz"
```

`configs` 将 80 份配置和按组列出配置路径的 `step4_job_configs.json` 写到 `<spec.work>/step4/`，可用 `--work` 指定其他目录。`matrix` 还在该目录写出三个队列。`step4_main_replay.queue.json`、`step4_main_single.queue.json` 和 `step4_mechanism_replay.queue.json` 分别包含 40、20、20 个作业，可由 `experiments.ravd.jobs` 读取。运行结果目录为 `<spec.runs>/step4_main/` 和 `<spec.runs>/step4_mechanism/`。

生成器在写入前检查 `spec.runs` 和 v3 预注册中的所有 `run_roots`。发现 v4 种子的训练历史、预测或测试文件时会报出路径。结果的种子由运行配置或目录名末尾的 `_s<seed>` 识别。训练历史、预测或测试指标无法识别种子时也会报错。已有配置或队列只有内容一致时才能复用。两种验证门槛设置使用同一份作业清单。

## 训练前预注册

生成配置后，在启动 v4 训练前写预注册。以下为 `prereg_spec_v4.json` 示例。路径相对于 spec 所在目录，作业索引内的相对路径则相对于索引所在目录。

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

`validation_gate.enabled` 必填。门槛只作用于 MobileNetV3-Large 上主方法相对真实裁剪重放的 H1 比较。预注册同时记录主方法选择所依据的 v3 验证信息与 v3 预注册摘要。

`manifests` 提供两份含官方测试 ID 的完整清单。预注册读取清单元数据，将清单和有序测试 ID 的摘要写入 `datasets`。作业可以用生成的索引或配置路径数组提供。冻结工具从同一份 step3 spec 和 v3 预注册重新生成配置，逐项核对全部 80 项，再按 v3 作业格式保存训练字段和摘要。生成器的结果根目录和 v3 登记的根目录均会扫描，可用 `run_roots` 数组补充目录。已有 v4 种子的训练历史、预测，或任一种子的测试预测、测试指标，都会阻止预注册。

```sh
python -m experiments.ravd.freeze_v4 preregister --spec prereg_spec_v4.json --out prereg_v4.json
python -m experiments.ravd.freeze_v4 verify --preregistration prereg_v4.json
```

预注册核验通过后，用 [jobs.py](../../experiments/ravd/jobs.py) 的 `check` 和 `run` 分别检查和运行三个队列，`--queue` 指定队列文件。

## 训练审计与验证门槛

```bash
WORK=work/step4
PREREG=prereg_v4.json
args=(--work "$WORK" --preregistration "$PREREG")
python -m analysis.ravd_v4 collect "${args[@]}"
python -m analysis.ravd_v4 gate "${args[@]}"
python -m analysis.ravd_v4 report "${args[@]}" --split val
```

`collect.json` 的 `result` 给出主组 60 个、机制组 20 个作业的完成数，以及缺失、失败、未完成和未登记作业的目录与原因。输入目录为 `<runs>/step4_main/<run_name>/` 和 `<runs>/step4_mechanism/<run_name>/`。每个作业须有 `config.json`、`history.json`、`run_record.json`、`selected.pt` 和 `val_predictions_selected.npz`。审计核对登记配置、代码、队列终态（如有）、连续训练轮次及最早达到最高验证指标的选轮。矩阵有问题时，`collect` 写出清单并返回非零状态。

`gate.json` 的 `result.datasets` 列出 H1 两个数据集各个种子的配对验证宏召回差与平均差，单位为百分点。门槛启用时，两个平均差都严格大于零才给出 `proceed`，任一平均差等于或小于零均给出 `stop`。门槛关闭时仍记录全部差值，决策为 `proceed`。`gate` 的退出码表示计算是否成功，门槛决策读取 `result.decision`。

## 检查点冻结与测试解锁

用 `build` 登记允许测试的检查点。`unlock_spec_v4.json` 中每项对应同一个已审计作业的训练配置和 `selected.pt`。下例仅授权一个 CUB 作业。批量执行 `confirm` 和测试报告前，须在 `test_checkpoints` 中列全 H1、H2 和 `reported` 涉及的作业。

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
CONFIG=work/step4/cub_dinov2_mnv3l_replay_region_ret_x25_s613.json
SELECTED=runs/step4_main/cub_dinov2_mnv3l_replay_region_ret_x25_s613/selected.pt
python -m experiments.ravd.evaluate --split test --config "$CONFIG" --checkpoint "$SELECTED" \
  --work work/step4 --preregistration prereg_v4.json --frozen-config frozen_v4.json --unlock TEST_UNLOCK \
  --test-manifest manifests/cub-full.json
```

`build` 检查训练和分析代码，门槛启用时从验证预测重新计算放行条件。`TEST_UNLOCK` 保存冻结记录的摘要。每次测试评估都核对该摘要、内嵌预注册、完整矩阵及验证门槛，再读取获准作业的测试图片。训练使用开发清单时，`--test-manifest` 指定该作业数据集的完整清单。测试图片单独存放时可用 `--test-image-root` 指定目录。

## 获准的测试预测与确认

沿用训练审计中的 `args`。以下示例要求冻结记录覆盖全部登记比较。

```bash
FROZEN=frozen_v4.json
TEST_UNLOCK=TEST_UNLOCK
CUB_FULL_MANIFEST=manifests/cub-full.json
AIRCRAFT_FULL_MANIFEST=manifests/aircraft-full.json
auth=(--frozen "$FROZEN" --unlock "$TEST_UNLOCK")
catalogs=(--test-manifest "cub=$CUB_FULL_MANIFEST" --test-manifest "aircraft=$AIRCRAFT_FULL_MANIFEST")
python -m analysis.ravd_v4 generate-test "${args[@]}" "${auth[@]}" "${catalogs[@]}" --device cuda:0
python -m analysis.ravd_v4 confirm "${args[@]}" "${auth[@]}" "${catalogs[@]}"
python -m analysis.ravd_v4 report "${args[@]}" "${auth[@]}" "${catalogs[@]}" --split test
```

三个测试入口均通过 `experiments.ravd.freeze_v4` 核验同一预注册、冻结配置和解锁文件，再从验证预测复算门槛。训练清单就是冻结的完整清单时可省去对应的 `--test-manifest`。训练使用开发清单时，传入完整清单。测试图另有目录时，可向 `generate-test` 传入 `--test-image-root 数据集=目录`。

`generate-test` 默认评估冻结记录列出的全部选中检查点。可重复传入 `--run 运行名` 指定子集，或用 `--num-workers` 调整图像加载进程数。预测与回执分别写入各自 run 的 `test_predictions_selected.npz` 和 `test_metrics_selected.json`。重复运行会核对现有预测的回执、检查点与测试照片顺序。

## 阅读报告

`report-val.md` 和 `report-test.md` 分别汇总验证集与官方测试集。每份报告的同名 JSON 保留预测和清单路径、各类的逐种子翻转计数、区间及未舍入的配对结果。`confirm.json` 和 `confirm.md` 给出正式确认结果，只需 H1、H2 与 `reported` 比较涉及的测试预测。报告直接从当前已审计的输入计算。

主表和机制表按学生与方法列出平均宏召回、Top-1 和 NLL。验证报告覆盖完整矩阵，测试报告要求全部登记比较都有获准预测，其他方法只汇总获准的完整种子组。H1 使用预注册效应门槛和家族调整区间，两项均通过后才对 H2 作正式判断。`reported` 中与 `region_sdd` 的比较给出未调整区间，EfficientNet-B0 相对 `crop_replay` 的跨学生复核只判读方向。逐种子表中的“由对转错”按对照预测正确、主方法预测错误的原图计数。
