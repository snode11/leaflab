# RAVD v4 确认矩阵分析

在仓库根目录运行，`WORK` 可指向作业工作目录或 run 根目录，`PREREG` 指向 v4 预注册 JSON。默认输出为 `$WORK/analysis/ravd_v4/`，各命令均可用 `--out-dir` 指定其他目录。

## 训练审计与验证门槛

```bash
args=(--work "$WORK" --preregistration "$PREREG")
python -m analysis.ravd_v4 collect "${args[@]}"
python -m analysis.ravd_v4 gate "${args[@]}"
python -m analysis.ravd_v4 report "${args[@]}" --split val
```

`collect.json` 的 `result` 给出主组 60 个、机制组 20 个作业的完成数，以及缺失、失败、未完成和未登记作业的目录与原因。输入目录为 `<runs>/step4_main/<run_name>/` 和 `<runs>/step4_mechanism/<run_name>/`。每个作业须有 `config.json`、`history.json`、`run_record.json`、`selected.pt` 和 `val_predictions_selected.npz`。审计核对登记配置、代码、队列终态（如有）、连续训练轮次及最早达到最高验证指标的选轮。矩阵有问题时，`collect` 写出清单并返回非零状态。

`gate.json` 的 `result.datasets` 列出 H1 两个数据集各个种子的配对验证宏召回差与平均差，单位为百分点。门槛启用时，两个平均差都严格大于零才给出 `proceed`，任一平均差等于或小于零均给出 `stop`。门槛关闭时仍记录全部差值，决策为 `proceed`。`gate` 的退出码表示计算是否成功，门槛决策读取 `result.decision`。

## 获准的测试预测与确认

```bash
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

主表和机制表按学生与方法列出平均宏召回、Top-1 和 NLL。验证报告覆盖完整矩阵，测试报告要求全部登记比较都有获准预测，其他方法只汇总获准的完整种子组。H1 使用预注册效应门槛和家族调整区间，两项均通过后才对 H2 作正式判断。`reported` 中与 Aircraft 最强基线的比较给出未调整区间，跨学生复核只判读方向。逐种子表中的“由对转错”按对照预测正确、主方法预测错误的原图计数。
