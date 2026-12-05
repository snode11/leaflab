# RAVD 单图确认矩阵的分析

从仓库根目录运行。输入为作业生成器的 WORK 目录、预注册 JSON 和服务器上的 run 目录。默认产物目录是 `$WORK/analysis/ravd_step3`，各子命令均可用 `--out-dir` 指定同一输出目录。

## 完成状态与验证决策

```bash
args=(--work "$WORK" --preregistration "$PREREG")
python -m analysis.ravd_step3 collect "${args[@]}"
python -m analysis.ravd_step3 stop-rule "${args[@]}"
```

`collect.json` 列出每个已完成 run 的目录、选轮和训练墙钟，以及缺失、失败、未结束和未登记的作业。矩阵有问题时命令返回非零状态。统计、预测与报告命令会重新审计矩阵。审计按预注册作业匹配配置，核对运行记录、连续轮次、最早的最优验证轮和选中产物。墙钟组的额外限时必须等于匹配主方法 run 的训练加验证耗时。

实际 run 位于 `<runs>/step3_<group>/<run_name>/`。例如标准主学生的目录名由数据集、教师、学生、候选名称和种子组成。强配方与墙钟作业有各自的组和名称标记。训练写入 `config.json`、`history.json`、`run_record.json`、`selected.pt`、`last.pt` 和 `val_predictions_selected.npz`。队列的终态在相应组的 `_queue/<queue_name>/jobs.json`。

矩阵运行期间即可单独审计补跑。省略 `--retry-ledger` 时，尝试记录全部取自原生队列。可重复传入该参数，合并多个以 `run_name` 为键、含 `previous_attempts` 的帐本。

```bash
python -m analysis.ravd_step3 retries "${args[@]}" \
    --retry-ledger "$WORK/capacity/oom_retries.json" --out-dir "$WORK/analysis/ravd_step3"
```

- `retries.json` 的 `result.jobs` 按预注册作业列出尝试、失败、补跑次数及最近可确认的队列状态。每次尝试保留来源文件与一基序号、种子、配置摘要、失败原因与分类、旧目录和日志路径。只有历史帐本时，当前队列状态为 `unknown`。只有待派发状态时，本轮新增尝试数为零。
- 合并时先核对带时区的开始时间和完整日志路径，也可用唯一的旧目录对齐。已知时间或日志路径冲突的记录分别列出并计数。补跑数为尝试数减一，最低为零，包含早期原生重试。判定某次失败后发生了补跑，需要同一来源的记录顺序或可比较的开始时间作为依据。
- 失败原因依次取逐次对齐的帐本原因、队列记录和日志末尾约 64 KiB 内最后一条可识别的异常。指定显卡错误归为 `device`，其余明确原因归为 `other`，证据不足或同优先级的原因分类冲突时归为 `unknown`。原生 `nan`、`interrupted` 状态本身也提供了原因。
- 配置比对保留原生启动摘要，并核对属于该次尝试的已保存配置和训练记录。墙钟组按预注册字段比较，运行时加入的实测限时单独处理。缺少可比证据时，种子或摘要检查记为 `not_checked`。只能在审计时读取、缺少启动摘要佐证的配置单列在 `unpinned_config_files`。
- 相对证据路径从 `WORK` 解析。在本机可访问的工作目录、登记或已发现的 run 根目录下，缺失的目录或日志记为 `missing`。根目录在本机不可访问时记为 `not_checked`。位于已知根目录之外的缺失路径，根据直接父目录是否存在区分这两种情况。
- `result.summary` 给出各分类的失败尝试数、各矩阵组的作业与尝试计数，以及按作业统计的补跑次数分布。`result.issues` 和 `retries.md` 列出超过两次补跑、在 `other` 或 `unknown` 失败后补跑、补跑种子或摘要漂移，以及本机应能找到却缺失的证据。两份产物写出后，有问题返回 1，无问题返回 0。次数超限的作业保留原有训练状态和结果。

`stop-rule.json` 给出两个主数据集每个确认种子的配对验证宏召回差。任一平均差小于或等于零，决策为 `stop`，可以直接生成停止报告。两个平均差均为正时，决策为 `proceed`。

```bash
python -m analysis.ravd_step3 h3 "${args[@]}" --split val
python -m analysis.ravd_step3 mechanism "${args[@]}" --split val --device cuda:0
python -m analysis.ravd_step3 report "${args[@]}" --split val
```

## 官方测试与汇总

测试预测由 `generate-test` 单独生成。每个测试入口都核对 v3 预注册、代码快照、同一预注册对应的冻结配置及其 TEST_UNLOCK，并从验证预测复算停止规则。测试仅接受登记的 `selected.pt` 和冻结清单中顺序一致的测试图。若冻结的数据清单只登记了开发图，当前记录无法产生官方测试结果。

```bash
auth=(--frozen "$FROZEN" --unlock "$TEST_UNLOCK")
catalogs=(--test-manifest "cub=$CUB_FULL_MANIFEST" --test-manifest "aircraft=$AIRCRAFT_FULL_MANIFEST")
python -m analysis.ravd_step3 generate-test "${args[@]}" "${auth[@]}" "${catalogs[@]}" --device cuda:0
python -m analysis.ravd_step3 confirm "${args[@]}" "${auth[@]}" "${catalogs[@]}"
python -m analysis.ravd_step3 h3 "${args[@]}" "${auth[@]}" "${catalogs[@]}" --split test
python -m analysis.ravd_step3 mechanism "${args[@]}" "${auth[@]}" "${catalogs[@]}" --split test \
    --device cuda:0 --hub-dir "$DINO_HUB" --teacher-weights "$DINO_WEIGHTS"
python -m analysis.ravd_step3 report "${args[@]}" "${auth[@]}" --split test
```

如果 run 的训练清单就是冻结的完整清单，可省略相应的 `--test-manifest`。开发图和测试图分别存放时，给 `generate-test` 和测试版 `mechanism` 传入 `--test-image-root 数据集=目录`。CUB 部位标注目录可用 `--cub-root` 指定。教师管线提供训练与验证缓存，测试机制分析从本地 DINOv2 源码和与拟合报告匹配的编码器权重计算测试视角特征。

`generate-test` 与 `mechanism` 的 `--num-workers` 均默认为 `4`，分别控制生成测试预测和提取测试集教师特征时加载图像的进程数。设为 `0` 时由主进程加载。`mechanism` 的 `--batch-size` 默认为 `16`，控制学生遮挡推理的每批视图数，也用于测试集教师特征提取。

`generate-test` 默认评估冻结记录允许的全部选中检查点，可用重复的 `--run` 限定作业。它将 `test_predictions_selected.npz` 和 `test_metrics_selected.json` 写回对应的 run，重试会校验已有文件。用原生评估器产生的同名预测须带有匹配的冻结记录、检查点和指标回执。

`confirm.json` 与 `confirm.md` 给出确认性比较。预注册中的 `primary_family` 对应 H1，`secondary_family` 对应 H2。冻结格式只登记这两个命名家族。统计函数的 `secondary` 参数承载方案指定的 EfficientNet-B0 对比，以及主方法采用直接区域排序时的边排序、同条带直接排序对比。这些对比取自登记作业，区间不作家族调整。EfficientNet-B0 的方向判断单列。H3 在每个数据集的一组共同抽样中计算两种教师的增量、逐次相减的差中差，以及弱教师的熵门控减预算匹配均匀项。

`report-test.md` 包含验证停止决策、正式确认表和已生成的 H3、机制表，各表标明数据划分。H3 和机制证据均可使用验证集产物，存在测试版时一并汇总。`report-val.md` 仅使用验证集产物。来源列链接到机器可读结果，JSON 列出具体的预测、清单和检查点。

`report` 也接受可按数据集重复传入的 `--test-manifest 数据集=路径`，用于指定已登记的完整测试清单，默认为空列表 `[]`。`report` 检查映射格式、数据集名是否已登记及其唯一性，报告中的测试结果直接取自已有分析产物。

## 机制指标的计算口径

- 遮挡在校正方向的原图上进行。相邻裁剪的独有条带使用同图各通道均值填充，再按学生分辨率缩放。学生真类相对同一教师混淆类的间隔降幅除以条带面积比例。教师顺序来自正式头两端的间隔差，混淆类由折头在整图上的校准分布均值提名。无有效条带的图不计入符合率。任一侧顺序平局记半分。
- 主方法、固定错配训练的学生、整图基线 G 均与真实教师顺序及固定错配顺序比较。错配顺序沿用训练的同方向六边置换。报告同时给出原边与错配来源边都有效时的配对结果。`occlusion-<dataset>-<split>.npz` 保存逐图、逐模型的教师顺序、面积归一化降幅、有效边与运行名称。
- 近邻在训练图的十视角折外 logits 上锁定。沿用 `neighbor_confusion.lock_pairs` 的筛选和并列规则，双向累计至少两次后按总数降序取前 50 对，并列按类序。原函数绑定验证集正式头，原 `compare_runs` 使用验证预测路径和固定模型非分层区间。新包的两个适配函数在折外输入和获准的持出预测上计算相应计数，保留 A→B 与 B→A 的方向。区间使用预注册的类内照片抽样和配对种子抽样，同时给出固定模型区间。
- CUB 沿用 `part_diagnostics` 的半开裁剪框、可见部位标注与方向排除规则。鸟框覆盖率低于 5% 且无可见部位的裁剪归为纯背景。低分界值为全部训练折外局部真类分数的第 20 百分位，持出图用正式头和折温度均值打分。子组内每条边只要有一个端点符合条件就计一次，先按图平均，再按种子平均。不同子组可以包含同一条边，空组显示为缺值。

## 论文 LaTeX 表格

`latex` 模块把上述 JSON 产物排成 IJCAI 论文的表格，写入 `paper/ijcai2027/tables/`。生成的 `.tex` 文件不纳入版本库，由论文侧用 `\input{tables/step3_<名称>}` 引用。

```bash
python -m analysis.ravd_step3.latex --products "$WORK/analysis/ravd_step3" --preregistration "$PREREG" \
    --split test --out-dir paper/ijcai2027/tables
```

- `--products` 为分析子命令的输出目录，`--preregistration` 为同一份 v3 预注册。各产物的 `preregistration_digest` 必须等于该文件的 SHA-256，`kind` 与划分必须匹配。所有测试产物须带同一个 `frozen_digest`，验证产物不带。不符时命令报错并返回 1。
- `--split` 选择 `h3-<split>.json` 和 `mechanism-<split>.json`，默认 `val`。主表固定读取 `stop-rule.json`（验证集）和 `confirm.json`（测试集）。
- `--relative-to` 下的来源路径写成相对路径，默认是当前目录。其余写成绝对路径。
- `--table` 可重复，只写指定的表：`main`、`mechanism`、`weak_teacher`、`strong`、`wall_clock`。

| 文件 | 标签 | 数据来源 |
| --- | --- | --- |
| `step3_main.tex` | `tab:step3-main` | `confirm.json` 的 H1、H2 与次要对比，含两种方法的测试宏召回；H1 行的验证差取自 `stop-rule.json`。行与 $C^*$ 名称取自预注册 |
| `step3_mechanism.tex` | `tab:step3-occlusion`、`tab:step3-neighbors`、`tab:step3-parts` | `mechanism-<split>.json` 的遮挡符合率、近邻误判差和 CUB 部位子组；原始 `occlusion-<数据集>-<split>.npz` 列入来源 |
| `step3_weak_teacher.tex` | `tab:step3-weak-teacher` | `h3-<split>.json` 的差中差与熵门控减预算匹配均匀项 |
| `step3_strong.tex` | `tab:step3-strong` | 行取自预注册中 `recipe` 为 `strong` 的作业；分析模块没有强配方组的产物，数值格为 `\pending{}` |
| `step3_wall_clock.tex` | `tab:step3-wall-clock` | 行取自预注册的墙钟作业；限时列为 `collect.json` 中同数据集、学生、种子主方法 run 的 `training_wall_seconds` 均值；分析模块没有墙钟组精度的产物，精度列为 `\pending{}` |

产物缺失时，表格按预注册排出全部行，缺失的格子写 `\pending{}`。表题写 `\pending{caption}`，由作者撰写。每张表末尾的脚注列出数值来源文件、尚缺的产物和列的含义。空子组显示为 `--`。`\pending` 宏由 `paper/ijcai2027/main.tex` 定义。
