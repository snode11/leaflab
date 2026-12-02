# Flowers 102 细粒度多视角知识蒸馏研究方案

**代码仓库：** https://github.com/snode11/leaflab （私有），分支 `ravd`。执行步骤见 [RAVD_EXECUTION_PLAN.md](RAVD_EXECUTION_PLAN.md)。

**投稿定位。** IJCNN（C）是主选，ICME（B）是冲刺。期刊以 CVIU（B）为冲刺，Neurocomputing（C）和 IVC（C）为备选。ICME 的方法稿需要在相同教师信息下胜过有竞争力的逐视角对手，尤其是 FerKD 式的裁剪置信度方法，并给出完整的精度与推理成本比较。IJCNN 可围绕一个得到独立验证的学习现象成稿。**12 月 10 日为两条路径的最终决定日**。之后只允许从 ICME 转回 IJCNN，不再反向升级（理由见“投稿日程与取舍”）。

**研究问题。** 学生推理时总是看一张全景和九个局部。在这些视角、教师输出和训练步数固定时，每个局部究竟需要自己对应的教师分布吗？按教师对原图类别的支持度重新分配蒸馏权重，能否比统一加权更有效？RAVD（Reliability-Aware View-aligned Distillation）是待检验的方法。低置信裁剪可能全是背景，也可能保留了辨认近邻类别所需的鸟翼或花瓣纹理，两种情形分别检验。

**实验顺序。** 先在 CUB 验证集、MobileNetV3-Small 和一套缓存上比较均匀逐视角监督、可信度加权和配对控制。随后在相同信息条件下比较逐视角 DKD 和逐视角 Logit Standardization（两者都做），以及 FerKD 式的同缓存适配（必做，它是 RAVD 最直接的先例）。CUB 的配置在 12 月 8 日锁定后，**立即并行启动** Aircraft 和 ResNet-18 学生，以及端到端效率测量。它们按“独立确认”一节预先登记为复现实验，不必等开发结果再决定，因为 CUB 核心组在 3 张 L40 上约 1 小时就能跑完，串行等待省不了算力，只会拖慢日程。正式结论来自事先锁定的测试。RET 相对项保留为独立消融。

## Flowers 已有证据

冻结教师为 DINOv2 ViT-B/14 加线性头。中心裁剪教师在 Flowers 验证集答对 1,016/1,020 张（99.61%）。学生有 1,114,194 个参数。下表单位为宏平均召回率的百分点。局部裁剪上教师能提供多少有效信息仍需实测。[教师验证结果](FLOWERS102_DINOV2_FINDINGS.md) · [冻结学生与测试方法](FLOWERS102_FINAL_TEST_METHODS.md)

| 已有实验 | 宏平均召回率的配对差 | 支持的结论 |
| --- | --- | --- |
| B 对 A | +4.3956 个百分点，98.75% 区间为 [+3.6805, +5.1030] | 给全景和九个局部分别加上对应教师监督，整套做法优于原配方。A 只把中心裁剪教师的输出蒸馏给融合预测。 |
| C 对 B | +0.4756 个百分点，区间为 [+0.1001, +0.8439] | 在相同逐视角监督上，再匹配教师从全图到局部的类别偏好变化，得到较小增量。 |
| C 对 D | +0.1764 个百分点，区间为 [−0.0692, +0.4194] | 只在相对项内打乱对应关系后，区间跨过零。正确配对对该项的独立贡献仍待验证。 |

各行来自同一批 6,149 张官方测试图、三个配对训练种子。点估计可由每个种子的 102 类混淆矩阵重算。区间重抽照片，条件限于这批已训练的模型。新的可信度权重没有出现在上述任何一组。Flowers 可保留为公开基准复测，新方法的确认性主张宜以事先锁定的 CUB 或 Aircraft 测试为依据。[冻结结果](../../outputs/preservation/flowers102_final_test_56274021_20261017/retained/test/run/canonical.json) · [训练目标与裁剪定义](FLOWERS102_VIEW_TRANSFER_METHODS.md) · [测试报告](FLOWERS102_FINAL_TEST_FINDINGS.md)

另一份现成的实验有助于决定给相对项投入多少资源。在已用于开发的 Flowers 验证集上，按另一套固定 5,100 步的配方训练后，加相对项与只做逐视角蒸馏的准确率相差 +0.0654 个百分点，探索性 95% 区间为 [−0.4575, +0.5882]。它使用不同训练配方和不同评估集，可作为把 RET 放到次要分析的依据。[逐种子计数与区间](../../outputs/final_demo/20261021/bridge-projection.json) · [实验说明](FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md)

## 数据、教师和推理结构

| 数据集 | 训练、验证和测试 | 在本研究中的用途 |
| --- | --- | --- |
| Oxford Flowers 102（102 类） | 官方训练 1,020 张、验证 1,020 张、测试 6,149 张。 | 复核 A–D、检查新实现和裁剪诊断。训练管线上 A–D 的五种子复跑单独列示，与冻结的三种子结果分表。已用于提出假设的测试集作为公开基准复测。[数据与分割](https://www.robots.ox.ac.uk/~vgg/data/flowers/102/) |
| CUB-200-2011（200 类） | 官方训练 5,994 张、测试 5,794 张。按固定种子从训练侧每类留 5 张验证，共 1,000 张，剩余 4,994 张用于训练。 | MobileNet 主开发和主要冻结测试。保存各组共用的图像 ID 清单。框和可见部位用于独立分析，使用标注赋权的模型单列。[数据与标注](https://data.caltech.edu/records/65de6-vp158) · [技术报告](https://authors.library.caltech.edu/records/cvm3y-5hh21/files/CUB_200_2011.pdf?download=1) |
| FGVC-Aircraft（100 个机型 variant） | 官方训练 3,334 张、验证 3,333 张、测试 3,333 张。 | 检验在 CUB 固定的配方能否跨数据集复用。在 Aircraft 训练本任务的线性头和学生，沿用冻结的权重规则及超参。若使用官方验证集，只执行预先统一的选轮规则。[数据与划分](https://www.robots.ox.ac.uk/~vgg/data/fgvc-aircraft/) |

每个数据集用自己的训练侧标签拟合教师头。记录预训练权重来源、数据版本、类别顺序和可能的预训练重叠。开发清单仅登记训练和验证图像，核对其实际数量和每类数量。先在各官方开发分区内部检查重复图。CUB 在官方训练区内按重复组留出验证图，其余训练图中的同组样本共用折号。官方测试图像和标签保持封存。测试解锁后再做跨集合去重，单报已知重叠的敏感性结果，并保留原开发清单和官方指标。

**学生与视角。** 第一套组合为 DINOv2-B/14 → MobileNetV3-Small，第二套共用教师、裁剪和融合头，学生骨干换为 ResNet-18。每张原图在 EXIF 方向校正后保留全景，九个局部的宽高各为原图一半，网格起点取各轴的 0、1/4、1/2。每个矩形独立缩放，学生 224×224、教师 448×448。学生分别输出全景和各局部 logits，按类别注意力汇总局部，最终预测是全景分布和聚合局部分布的算术平均。训练期的所有对照共用相同推理结构，等算力单视角模型另列。[结构与预处理](FLOWERS102_VIEW_TRANSFER_METHODS.md)

**训练侧缓存。** 先从归档核对中心裁剪全局目标、各图十视角的 CLS 特征和 logits、裁剪坐标以及错配安排。Flowers 的原提取记录已包含逐裁剪特征，缺什么再重建什么。每条缓存用数据划分、原图 ID、类序、视角索引、像素来源、坐标、教师和头的摘要标识。CUB 和 Aircraft 分别在各自的训练图上建缓存。开发标注和测试数据分别存取。教师的全图与局部预测质量分别报告。[缓存定义](FLOWERS102_VIEW_TRANSFER_METHODS.md)

## 训练目标和可信度权重

用 $j=0$ 表示全景，$j=1,\ldots,9$ 表示局部。对图 $i$，教师和学生的视角 logits 为 $t_{ij},s_{ij}$。记 $q_{ij}=\mathrm{softmax}(t_{ij}/T)$、$p_{ij}=\mathrm{softmax}(s_{ij}/T)$。基础损失 $G$ 包含全景与聚合局部的标签交叉熵，以及从中心裁剪教师到学生融合预测的全局蒸馏。冻结配方取 $T=4$、$G=0.75H+0.25K_{\rm global}$。九个局部共用细节分类器，各自输出一组 logits。A 使用 $G$，B 使用 $G+aV$，其中

$$
V_i=\frac{T^2}{10}\sum_{j=0}^{9}\mathrm{KL}(q_{ij}\Vert p_{ij}).
$$

历史 Flowers 配方中的 $a=0.25$，相对项系数 $b=0.10$，均在训练前固定。新对比在开发集上给予待比较方法相同的调参机会。B 对 A 同时增加全景及局部的直接蒸馏和对应的教师信息。[冻结目标与系数](FLOWERS102_VIEW_TRANSFER_METHODS.md)

### RAVD

按类别分层并按原图或已知重复组做五折交叉拟合。每折的线性头只在其他四折的训练图上拟合，按与正式教师一致的全局特征和拟合规则训练，再给本折的九个裁剪评分。折外得分 $r_{ij}=\mathrm{softmax}(\tilde t_{ij}/\tau_k)[y_i]$ 是该分类头对**整图标签**的支持度。蒸馏目标 $q_{ij}$ 始终取自使用全部训练数据拟合的正式教师头。

**先做温度校准。** 正式头的正则化系数只有 $\lambda=10^{-6}$，几乎没有约束，logits 尺度很大。若直接取 $\tau=1$，$r$ 很可能几乎全部接近 0 或 1，权重呈两极分布，$\gamma$ 的三个取值几乎没有区别。因此每个折外头 $k$ 先在自己的留出折上，用全局视角拟合一个标量温度 $\tau_k$（最小化 NLL），然后再给该折的裁剪评分。温度只用训练侧数据拟合。

**折外头比正式头弱。** 例如 Flowers 上折外头每类只用 8 张训练，正式头用 10 张，所以 $r$ 衡量的是一个较弱模型的可信度。诊断中报告各折外头与正式头在验证集上的准确率差。差距较大时，在讨论中说明评分与目标来自能力不同的模型。

**评分还混入了几何畸变。** 正式头在中心裁剪的全局特征上拟合，而局部裁剪是直接缩放成正方形的，宽高比会变形。低分可能来自背景，也可能来自这种变形。位置权重与覆盖率权重两个对照用来区分这两种原因。采集留出图的局部预测和部位证据后，才能判断该评分对局部监督价值的解释力。

$$
w_{ij}=\frac{r_{ij}^{\gamma}}{\operatorname{mean}_{i',\,j'\geq1}r_{i'j'}^{\gamma}},\qquad
V_i^w=\frac{T^2}{10}\left[\mathrm{KL}(q_{i0}\Vert p_{i0})+
\sum_{j=1}^{9}w_{ij}\mathrm{KL}(q_{ij}\Vert p_{ij})\right].
$$

分母只遍历当前训练集的九个局部。权重固定并停止梯度，全景系数保持为 1。局部权重均值为 1，匹配的是**损失系数之和**。对局部学生 logits 的直接梯度为 $(T/10)w_{ij}(p_{ij}-q_{ij})$，实际损失和共享参数的梯度依赖当前分布和梯度方向。权重在推理时无需计算。

### 同十视角的受控比较

| 组别 | 只改变的部分 | 对应的研究问题 |
| --- | --- | --- |
| L、A、B | L 只用整图标签预测损失 $H$。A 用 $G$。B 加对应视角的 $aV$。 | 标签基线、整套逐视角监督的收益。 |
| Vmean | 从 B 出发，全景不动。九个局部都收到同图九个教师**概率分布在固定温度下的均值**。 | 同样九个直接损失下，共享分布能否达到正确对应的表现？均值化也会改变熵。 |
| Vfixed | 从 B 出发，只置换九个局部教师目标。每张图的无固定点九循环在训练前生成，贯穿所有轮次。 | 同一批目标分给正确位置，相对稳定的错误位置有多少增量？ |
| B_w（RAVD） | B 的 $V$ 换为 $V^w$。 | **B_w − B** 单独检验可信度加权的增量。 |
| Wraw | 采用正式教师头的真类概率作为评分，温度校准、指数、归一化、蒸馏目标及其他条件和 B_w 一致。 | 交叉拟合本身是否带来额外价值？正式头在自己的训练图上很可能饱和，Wraw 会接近 B。先计算 Wraw 权重的变异系数，接近 0 时不训练这一组，直接报告诊断结果。 |
| Wm | 同一张图的九个局部都取该图九个 $w_{ij}$ 的平均值。 | **B_w − Wm** 检验图内分配，Wm 对 B 检验图间分配。 |
| Ws | 保留每张图九个权重的完整集合，按每图固定的九循环只置换权重，教师目标仍正确对应。 | 权重与实际裁剪是否需要配合？ |
| Vepoch | 与 Vfixed 相同，但每轮更换错配。 | 检查跨轮变化的敏感度，同时记录重叠程度、位置、目标距离和各目标的暴露次数。 |
| 位置权重与覆盖率权重 | 固定网格位置权重由训练集估计。CUB 的有标注参照使用鸟框与裁剪的交集面积除以裁剪面积，并匹配局部权重均值。 | 区分中心位置先验、前景覆盖和模型得分。鸟框内部仍可能含背景，覆盖率只能作参照。 |

B、Vmean 和 Vfixed 先回答局部目标的问题。B、B_w、Wraw、Wm 和固定 Ws 先回答权重的问题，两套实验共用 B。额外广播整图分布可以检验局部集合本身提供的信息。置换使用独立随机流，与学生初始化、数据顺序分开。对均匀无固定点置换，位置 $j$ 收到的期望是 $(9\bar q_i-q_{ij})/8$，其中 $\bar q_i$ 为九个局部概率的均值。有限次带几何约束的置换按实际暴露频次解释。[原始错配定义](FLOWERS102_VIEW_TRANSFER_METHODS.md)

## 文献基线与公平调参

逐视角 DKD 和逐视角 Logit Standardization（LS）**两者都做**，尽早进入 CUB 开发对比。两者都只替换配对损失，实现成本低；只有一个同信息强基线时，主表会显得单薄。保留同一 $G$、共同的全景与九个局部目标、学生读出、样本顺序、更新次数和调参预算，替换 $V$ 中的配对损失。DKD 使用图像标签时，明确各局部如何取该标签。各方法专有的温度、标准化和系数按对应定义实现并公开。单全局目标版可作历史参考。**FerKD 式适配为必做项。** FerKD 与 FKD 同一作者，离线缓存裁剪上的教师预测，并按教师置信度处理背景裁剪，审稿人会直接把 RAVD 看成“FerKD 的连续权重版”。RAVD 相对它可以检验的区别只有三点：连续权重而不是筛选或修正标签，交叉拟合的评分，推理时多视角的学生。所以 FerKD 式的筛选与标签校准必须在同一缓存上实现并进入主要比较，见“独立确认与论文主张”。SDD 式裁剪加权同样实现为受控适配。两者都报告有效局部损失数、标签处理和系数之和。完整前向成本按同十视角计。[DKD](https://arxiv.org/abs/2203.08679) · [Logit Standardization](https://arxiv.org/abs/2403.01427)

| 工作 | 原文解决的问题 | 可借鉴的设计 |
| --- | --- | --- |
| **FerKD**，ICCV 2023 | 离线缓存裁剪的教师预测，按教师置信度筛选样本或调整软目标，专门讨论背景裁剪，也考虑舍弃过于容易的裁剪。 | 在受控适配中，两者使用相同的十视角缓存、学生、优化步数。分别记录哪些裁剪参与损失、哪些标签被修正，以及连续加权是否比筛选或修正更有效。[论文](https://openaccess.thecvf.com/content/ICCV2023/html/Shen_FerKD_Surgical_Label_Adaptation_for_Efficient_Distillation_ICCV_2023_paper.html) · [作者代码](https://github.com/szq0214/FKD/tree/main/FerKD) |
| **TeDri: Teacher-Driven Region Knowledge Distillation**，IEEE TKDE 2026 | 出版社摘要明确写到离线存储区域信息和教师指导，将置信度用于 MixUp，并结合区域对比学习与带空间约束的区域间学习。 | “离线缓存区域教师信息并按置信度区别处理”已有非常近的工作。RAVD 把权重乘在固定目标的局部 KL 上。TeDri 的 MixUp 系数与局部损失权重作用位置不同。目前能直接核对的是出版社摘要和参考文献，具体公式及等价性仍待核查。**12 月 6 日前必须拿到全文**（通过学校图书馆或联系作者）。如果它也把置信度直接乘在区域蒸馏损失上，RAVD 的新意需要再收窄到交叉拟合与多视角学生，越早知道越好。[IEEE 出版页](https://www.computer.org/csdl/journal/tk/2026/06/11450070/2f5Sa2lA0U0) |
| **Scaled Decoupled Distillation（SDD）**，CVPR 2024 | 对空间特征图做多尺度池化以产生局部预测，区分一致和互补区域。作者的 KD 实现用真实类别判断全局和局部各自答对没有，对恰好一个答对的情况提高权重。 | 一个教师难以认出的局部仍可能含有细节。可在相同裁剪上比较 RAVD 与这一互补性规则。原版需要空间读出，独立跑各个裁剪再用 CLS 分类头属于适配。若全局和局部都答错，代码将两者归为同一种正确性状态，即使预测类别彼此不同。[CVPR 论文记录](https://openaccess.thecvf.com/content/CVPR2024/html/Wei_Scaled_Decoupled_Distillation_CVPR_2024_paper.html) · [作者代码](https://github.com/shicaiwei123/SDD-CVPR2024/blob/43814caa98a559f4ab8d0a3c343b4cd31977d83f/mdistiller/distillers/KD.py#L42-L92) |
| **Knowledge Distillation: A Good Teacher Is Patient and Consistent**，CVPR 2022 | 在 Flowers 102 等数据上直接比较师生看到相同或不同输入增强时的蒸馏效果。 | 据此界定 B 的贡献。可以追问学生固定看十个视角时，把同一批软目标分给正确位置，还能多带来多少收益。[论文](https://openaccess.thecvf.com/content/CVPR2022/html/Beyer_Knowledge_Distillation_A_Good_Teacher_Is_Patient_and_Consistent_CVPR_2022_paper.html) |
| **Fast Knowledge Distillation（FKD）** | 缓存不同裁剪的软标签及坐标、翻转等增强参数，使学生训练时可以重建相同输入。 | 借鉴其缓存协议，把所有直接对手使用的裁剪坐标和教师输出锁在同一份记录上。缓存与视角对齐本身已有明确先例。[论文](https://arxiv.org/abs/2112.01528) |
| **Learning to Navigate for Fine-grained Classification（NTS-Net）**，ECCV 2018 | 利用局部区域对真实类别的预测来指导信息量排序，并融合多个区域作细粒度识别。 | 解释为何原图类别概率可能有用，也提醒读者这一想法已有视觉识别先例。它适合对照区域选择与推理成本，训练目标和推理结构均不同于离线蒸馏。[论文](https://arxiv.org/abs/1809.00287) |
| **Knowledge Distillation with Refined Logits（RLD）**，ICCV 2025 | 通过样本置信度和带掩码的类别关系处理教师预测错误时仍可利用的信息。 | 额外的近期通用基线可用同一批 logits 实现逐裁剪适配。它能检验教师对原图标签判断错误时，保留相近类别之间的关系是否有用。[会议论文](https://openaccess.thecvf.com/content/ICCV2025/html/Sun_Knowledge_Distillation_with_Refined_Logits_ICCV_2025_paper.html) |
| **Prompt-Aware Neighborhood Distillation（PAND）**，2026 作者预印本 | 从视觉语言教师和可学习文本提示中提取邻域关系，用于轻量细粒度识别。 | 可借鉴细粒度任务与近邻类别分析。原版可用的文本信息超出纯视觉 DINOv2 缓存，原结果与同教师改编应分别标明。[作者原文](https://arxiv.org/html/2602.07768) · [作者列出的代码库](https://github.com/LLLVTA/PAND) |

WSLD 使用教师和学生对真类的损失动态计算样本权重。Wm 在本研究中定义为静态的“图像级均值权重”，用于检验单图内部是否要区别对待各个裁剪。[WSLD 原文](https://arxiv.org/abs/2102.00650)

MLKD 的实例、批次和类别关系可作额外逐视角对照，须说明批次组织与原实现的差别。GLD 和自监督 CMD、Global-Local Self-Distillation 用于界定已有的局部—全局知识传递。CKD 正式版用差向量均方误差，CCD 在文本扰动下匹配差分分布，两者限定了 RET 的数学新意。DAIT、PAND 使用视觉语言教师或文本信息，单列其训练信息。具备充分预算并需要检验互补性时，可将开发集选定的逐视角基线与 RAVD 组合，固定其余损失。[MLKD](https://openaccess.thecvf.com/content/CVPR2023/html/Jin_Multi-Level_Logit_Distillation_CVPR_2023_paper.html) · [GLD](https://openaccess.thecvf.com/content/ICCV2021/papers/Kim_Distilling_Global_and_Local_Logits_With_Densely_Connected_Relations_ICCV_2021_paper.pdf) · [CMD](https://doi.org/10.1109/TIP.2025.3567834) · [Global-Local Self-Distillation](https://arxiv.org/abs/2207.14676) · [CKD](https://openaccess.thecvf.com/content/WACV2025/papers/Xu_Comparative_Knowledge_Distillation_WACV_2025_paper.pdf) · [CCD](https://doi.org/10.4218/etrij.2026-0159) · [DAIT](https://arxiv.org/abs/2603.15166)

**开发预算。** CUB 的一个学生先按锁定的基础设置运行核心对照。正式选择各方法主系数时，每个方法最多四个预先列明的配置，每个配置用 17、29、43 三个配对种子，按 CUB 验证宏平均召回率的三种子均值选择。

**验证集的噪声。** CUB 验证集每类只有 5 张，共 1,000 张。单个类别的召回率只能按 20% 一档变化，宏平均召回率差 0.5 pp 大约只相当于 5 张图。这 1,000 张图同时被用来选训练轮次、选配置和做方法门槛。为了不再减少训练数据，验证集规模保持不变（训练集保持 4,994 张），但做三项补充：
- 方法门槛和配置选择同时看验证集 NLL 和逐图配对翻转数（一方正确、另一方错误的图数），不只看宏平均召回率；
- 第一批核心组跑完后，用逐图配对翻转估算验证集上配对差的标准误，写进开发记录，作为判断开发差值是否可信的参照；
- 选择时如果几种配置的三种子均值差距小于这个标准误，按预先写定的顺序取更简单的配置（例如 $\gamma=1$ 优先于 $\gamma=2$），不在噪声里挑最高的。相同初始化、数据顺序、选轮规则和更新预算贯穿所有配对组。分开列出共同的 B 系数 $a$、额外相对项系数 $b$ 及方法特有超参。相同配置只计、只跑一次。主系数的搜索范围、并列取舍、是否跨学生沿用，都写入测试前冻结的配置。

RAVD 沿用开发集选定的 $a$。真类概率用 $\gamma\in\{0.5,1,2\}$，第四种配置为 $\gamma=1$ 的局部—全景一致性评分 $\exp[-\mathrm{JS}(\tilde q_{ij},\tilde q_{i0})]$，其中 $\tilde q$ 来自同一折外头并在预定温度下取 softmax。采用自然对数时该评分落在 $[1/2,1]$，在 $\gamma=1$ 下归一化后的权重大约只在 0.67–1.33 之间，比真类概率给出的权重平缓得多。若直接以 $\gamma=1$ 比较，“不用标签更差”的结论可能只是因为它加权更轻。因此一致性评分的 $\gamma$ 不固定为 1，而是在训练集上按变异系数匹配求出：使其局部权重的变异系数与选定的真类概率配置相同。这一规则在训练前固定，不额外占用调参名额。分别报告真类概率和一致性结果，主张“折外真类评分有效”时单列对应配置的 B_w、Wraw、Wm、Ws。如果最佳配置为一致性规则，各匹配对照改用相同评分，结果表述为局部与全景预测一致性的效果。

**标签与强度的诊断。** 使用同一折外头和温度，分别按真类概率、最大类概率为同一张图的九个裁剪排序，再按排序分配同一组预先固定的九个权重值（取值从训练集上选定配置的平均排序权重得到，对每张图都相同，与该图的真类分数无关）。这样两组只有图内排序不同，权重的强度和分散程度完全一样。最大类概率仍来自有监督教师。这项诊断只回答图内排序对标签的依赖。它需要训练两组学生（每组三个种子，CUB × MobileNet），计入作业清单，但属于第二层实验（见“算力、效率和实验范围”）。

## 训练前诊断与视觉依据

1. **缓存和评分。** 检查各头的训练 ID 与评分折互斥，正式目标缓存、折外评分缓存及训练图的映射一一对应。对照正式头与折外头在训练裁剪上的真类概率分布，并在验证图计算原教师的裁剪级识别表现。校准前后各画一次 $r$ 的分布，报告每个折外头的温度 $\tau_k$，以及折外头与正式头在验证集上的准确率差。计算 Wraw 与 B_w 权重的变异系数，以此决定是否训练 Wraw。
2. **图内与图间变异。** 分别统计每图九个权重的变异系数、图间平均权重的分布、各网格位置的分布，以及 B_w 相对 Wm、Ws、B 实际造成的权重扰动。在图内近乎常数时 B_w 接近 Wm，图间均值的差异仍可影响训练。先用这些训练侧量写下关于 Flowers 与 CUB 的预期，再打开确认集。
3. **错配强度。** 统计正确与错配的裁剪 IoU、目标 KL 或 JS 距离、位置转移和曝光次数。对于 RET，另统计每图各相对目标到图内均值的平均 KL。九宫格中的九循环最多有七对完全不重叠。若错配仍带来几乎相同的目标分布，本设计区分位置作用的能力有限。
4. **前景与部位。** Flowers 先核对分割掩膜质量。CUB 的框和 15 个部位坐标及可见性可用于把低分局部分成纯背景、含可见部位等组。评分阈值、框覆盖率定义和匹配规则在看测试结果前确定。报告图内秩相关、按图汇总和可匹配图数，避免把九个裁剪当成九张独立照片。仅凭覆盖率相关，能说明得分随可见内容变化。
5. **配对遮挡。** 优先在同一张可匹配的 CUB 图上，分别遮住可见部位和相近位置的对照区域，统一遮挡面积、形状及填充值。比较 B 与 B_w 的真类分数变化，区分背景和有翼、头部等细节的低分局部。若进一步主张训练降权作用于哪类局部，可在固定裁剪数与系数和的情况下只对其中一类降权，重新训练并比较识别表现。[FerKD 原文](https://arxiv.org/abs/2312.17473) · [SDD 原文](https://arxiv.org/html/2403.13512) · [CUB 部位标注](https://authors.library.caltech.edu/records/cvm3y-5hh21/files/CUB_200_2011.pdf?download=1)

## RET 消融和数学边界

把全景到局部的变化记为 $r^T_{ij}=\mathrm{softmax}((t_{ij}-t_{i0})/T)$、$r^S_{ij}=\mathrm{softmax}((s_{ij}-s_{i0})/T)$。它们描述类别偏好怎样变化，与给 RAVD 赋权的真类概率是不同的量。RET 的目标为 $R_i=(T^2/9)\sum_{j=1}^9\mathrm{KL}(r^T_{ij}\Vert r^S_{ij})$。

| 组别 | 训练目标与用途 |
| --- | --- |
| B、B_w、C、C_w | 构成“有无权重 × 有无 RET”的 2×2 消融。C 为 $G+aV+bR$。C_w 对 $V$ 及 $R$ 的九个局部项使用同一套固定权重。B_w 对 B 始终是加权组件的直接比较。 |
| D | 保持 B 的 $V$ 正确对应，只在 C 的 $R$ 中同图错配。复跑历史 D 时使用按图和训练轮次确定的九循环。 |
| M | C 的 $R$ 内，每个局部都用该图九个相对教师分布的算术平均。对 B 的 Vmean 则改动普通逐视角项，二者应单列。 |
| Mτ | 在 M 内调整均值目标的温度，使其熵接近该图九个相对分布的平均熵。它同时改变共享目标和全景直接梯度，列为补充诊断。 |

在同一组学生 logits 上，对于**未加权**的 C、D、M，九个教师相对分布的总和相同，所以三者相对项的全景直接梯度相同。记 $\bar r^T_i=\tfrac19\sum_jr^T_{ij}$，则 $\partial(R_C-R_M)/\partial s_{ij}=-(T/9)(r^T_{ij}-\bar r^T_i)$。若九个相对目标相同，则三种监督在该图上相同。带权相对项需要重新检查加权目标之和，不能将该恒等式直接用于 C_w 或整个训练轨迹。[正式方法](FLOWERS102_VIEW_TRANSFER_METHODS.md) · [相对项完整推导与数值例子](../../../FLOWERS102_DISTILLATION_RESEARCH_PLAN_v1_20261201.md)

Mτ 在训练缓存上预查可达性。对严格正的均值分布，若最大概率有 $m$ 类并列，降温后熵的下极限是 $\log m$。完全均匀的目标不随温度改变。预定温度范围、数值容差和回退到 M 的规则，分开记录不可达、超出范围及数值求解失败，并报告残差。

**最终候选。** B_w 是默认加权候选。若比较带 RET 的 C_w，则在 Flowers 和 CUB 验证集各自至少 2/3 配对种子超过 B_w 时选 C_w，否则选 B_w。该选择在测试前完成，两个版本都报告，并用 B_w 对 B 单独归因加权收益。若优先写位置或共享目标的分析稿，在看测试结果前单独锁定该稿的主对比。

**期刊变体。** 目标修正可用 $u_{ij}=\lambda_{ij}q_{ij}+(1-\lambda_{ij})q_{i0}$，混合系数事先定义在 $[0,1]$ 内，例如使用原始真类概率并保持损失系数固定。全库归一后的 $w_{ij}$ 可能大于 1，直接代入不能保证 $u_{ij}$ 为概率分布。只有 C 相对 M 的预设对比支持局部差异时，再考虑相对目标的图级插值 $\bar r^T_i+\alpha_i(r^T_{ij}-\bar r^T_i)$，取 $\alpha_i\in[0,1]$。

## 独立确认与论文主张

**评价单位。** 主指标是宏平均召回率（百分点，pp），另报 top-1 准确率、NLL、逐种子配对差、均值和样本标准差。每幅原图的九个裁剪只贡献一个最终分类结果。正式比较沿用配对种子 17、29、43、61、83。前三个与开发阶段重合，推断时明确这一点。新测试图只在方法、候选、基线、配置、种子、测试样本清单和统计代码锁定后统一评估。

| CUB × MobileNet 的主要比较 | 能支持的陈述 |
| --- | --- |
| B_w − B | 相同目标、相同学生和相同视角条件下，可信度重加权的整体增量。 |
| B_w − Wraw | 交叉拟合评分相对正式头评分的增量。这是 RAVD 相对 FerKD 最主要的技术区别，所以列为主要比较。若训练侧诊断显示 Wraw 的权重变异系数接近 0（见“训练前诊断”第 1 条），Wraw 不训练，本项在测试前移出家族，改为报告该诊断。 |
| B_w − Wm | 在保留图像级平均权重后，对图内不同裁剪区别赋权的增量。 |
| B − Vfixed | 在指定的固定无自配错配强度下，正确对应的增量。Vmean 帮助判断图内共享目标是否已经足够。 |
| 测试前固定的最终候选 − FerKD 式同缓存适配 | 相对最直接先例的竞争力。新意主张以这一项为准。 |
| 测试前固定的最终候选 − 验证集选定的最强同信息文献基线 | 整套方法相对逐视角 DKD、LS、SDD 式等强基线的竞争力。如果最强基线就是 FerKD 式适配，本项与上一项合并。将候选基线一并列入表中，避免只报胜出的对手。 |

**统计规则。** 以上 4–6 项构成一个主要优效比较家族，以预先固定的检验做 Holm 校正，报告校正后的检验结果和与该程序一致的区间。家族的最终组成（Wraw 是否保留、两项基线比较是否合并）只依据训练侧诊断和验证集结果决定，在打开测试集前写入冻结配置。B_w 对 Ws、B 对 Vmean、C 对 B/D/M、2×2 交互另报为支持性分析。对未预注册的分析明确标注其探索性质。

**预先登记的复现实验。** Aircraft × MobileNet 和 CUB × ResNet-18 不进入主要家族，作为复现实验在打开相应测试集前登记成功条件：B_w − B 与“最终候选 − FerKD 式适配”的五种子均值同向，且未校正 95% 区间下界高于零，或至少四个种子为正。这样不会稀释主要家族的检验力，主表也能给出第二个数据集和第二个学生。复现失败如实报告，并相应收窄主张的适用范围。

不确定性同时报告固定训练种子时的图像区间，以及考虑训练变异的配对区间。重抽种子索引，并在类别内重抽照片或已知重复图簇。在一次重复中，所有方法和被抽中的所有种子共享**同一份照片索引**，以保留交叉结构。五个种子限制了种子层不确定性的估计精度。记录重抽样单位、次数、随机种子和缺失组处理。只用验证结果检查方案能否达到需要的精度。

沿用 0.5 pp 作为本项目预设的实际意义界限。对预注册的正式优效主张，五种子均值差至少 +0.5 pp、至少四个种子为正，且经校正的区间下界高于零。下界高于零而增量小于 0.5 pp 时报告小幅提升。等效需依事先规定的 TOST（双单侧检验），90% 区间整个落入 [−0.5, +0.5] pp。对多个正式等效主张另行规定家族校正。统计上的小幅提升与实际等效可同时出现，分别报告。宽区间跨零时结论未定。[冻结 Flowers 检验及其适用范围](FLOWERS102_FINAL_TEST_FINDINGS.md)

**结果解释。** B_w 在独立测试上优于 B 和相关近邻，支持加权方法的增量。B_w 对 Wm 和固定 Ws 的差值进一步回答图内分配与位置对应的作用。若 Wraw 或 Wm 与 B_w 达到预设等效范围，且相对 B 的表现有依据，可收窄为更简单的评分或图像级规则已经足够。若 B_w 对它们的区间很宽，仍应保留不确定性。B 与 Vfixed 等效只说明这类错配在此条件下实际影响较小。对“只需更多监督”或“背景导致跨数据集差异”的因果解释，还需共享目标对照或同数据集内的前景、部位干预。若加权无可确认收益但位置或共享目标出现清楚、可复现的边界，可按 IJCNN 分析稿推进。若各项都只有宽区间，则继续研究，避免用投稿档位替代证据判断。

**数据隔离。** Flowers 的复跑单列为公开基准。CUB 的验证集用于选方法，官方测试图检验冻结配方对未见图像的表现。Aircraft 如用作配方迁移证据，训练其任务头和学生时沿用已冻结规则。一旦使用 Aircraft 验证结果决定权重策略或候选，就按参与过开发的数据集解释。看过测试后提出的新想法需用新的独立数据或清楚标注为探索结果。

## 算力、效率和实验范围

**资源与工期。** 按 2–3 张 NVIDIA L40（每张 48 GB）和约 180 个串行 GPU 小时的规划量级核算资源。历史拟合的设备为 RTX 4090。Flowers 原配方为 20 轮、每轮 85 步、batch 12、FP32、关闭 TF32、确定性配置，12 次拟合的记录合计约 53.8 分钟（含训练、验证和写检查点，另计教师提取）。CUB、Aircraft、ResNet-18 和多作业并行在 L40 上的总用时待实测。[逐次拟合及计时口径](FLOWERS102_VIEW_TRANSFER_METHODS.md)

CUB 单学生固定配置的核心组为 B、Vmean、Vfixed、B_w、Wraw、Wm、固定 Ws，三个配对种子合计 **7 × 3 = 21 次学生拟合**。这部分复用同一个 B，未计教师头、调参或额外基线。每个需独立扫描的“数据集 × 学生 × 方法”，四个配置、三个种子最多 12 次拟合，已完成的相同配置扣重。列明核心对照、近邻调参、五种子确认、单视角效率模型、第二学生及可选分析的实际作业数。“标签与强度的诊断”中的两组排序实验也需要训练，同样计入清单。

**实验分层。** 现在列出的组约 28 个，ICME 六页（含参考文献）放不下，所以预先分两层，排期和取舍都按层进行：

| 层级 | 组别 | 去向 |
| --- | --- | --- |
| **第一层** | L、A、B、逐视角 DKD、逐视角 LS、FerKD 式适配、SDD 式适配、最终候选（B_w 或 C_w）、Wraw（诊断显示需要时）、Wm、Ws、Vfixed、两个等算力单视角学生 | ICME 正文主表和机制表；CUB × MobileNet 五种子确认；Aircraft × MobileNet 与 CUB × ResNet-18 复现 |
| **第二层** | Vmean、Vepoch、位置权重、覆盖率权重、两组排序诊断、C、C_w、D、M、Mτ、RLD、MLKD、PAND 改编、基线与 RAVD 的组合 | ICME 补充材料、IJCNN 分析稿或期刊扩展；第一层全部跑完、算力有余时再排 |

第一层的组优先占用 GPU；第二层只在第一层全部完成后排队。如果投 ICME，正文只引用第一层结果，第二层最多用一两句话加补充材料编号带过。正式排期以去重任务清单与代表性任务实测吞吐为依据，不把拟合数作为结果或固定配额。

用 Flowers、CUB 各一个代表配置标定单作业时长、吞吐和读盘。资源允许时对比同卡并发 1、2、4、6 项，以整段实测吞吐选择并发数。对每个数据集、学生和种子，尽量将配对组安排在同一张卡，核对驱动、PyTorch、cuDNN、初始化与数据顺序，同配置跨卡复跑检查数值一致性。多机使用本地缓存副本并核对摘要。按所选并发度的**实测总吞吐**估算各档作业墙钟，另外计入缓存准备、测试、重跑和独占设备测量。设备不足时按上面的分层取舍：先保住第一层，第二层按 Vepoch、Mτ、IoU 剂量、广泛模型组合、次要基线的顺序后排。

**精度与推理成本。** 对十视角学生报告每张原图总 MACs、参数量和 batch 1 的前向及端到端延迟。端到端包含解码、裁剪、传输、十视角编码和融合。独占 L40，统一精度、预热、重复次数和同步方式，同时测 CPU 单线程。另给教师特征和目标缓存、五折头拟合、学生训练及存储成本。权重计算仅在训练时发生，十视角推理成本仍需实测。

单视角对手从 MobileNetV3-Large、EfficientNet-B0 等可匹配模型中选，按实测 MACs 调整分辨率，并报告精确成本和延迟。沿用相同标签与可比蒸馏/调参预算，尽量获得两个贴近十视角开销的对手。用宏平均召回率对单图 MACs 和延迟作图。只有在实测覆盖的硬件和成本范围内陈述效率优势。[已有全流程计时](FLOWERS102_VIEW_TRANSFER_METHODS.md)

## 投稿日程与取舍

下表是从 **2026 年 12 月 1 日** 起的日历安排。ICME 内部交稿目标为 12 月 29 日，间隔 **28 天**。官方截稿 12 月 30 日，间隔 **29 天**。IJCNN 正稿截稿为 **2027 年 1 月 31 日**，间隔 **61 天**。ICME 结果在 **2027 年 3 月 24 日**公布。ICME 禁止审理期间同时投递实质重叠的稿件，同一稿件应在投 ICME 前选定路径。[ICME 日期](https://2027.ieeeicme.org/about/important-dates) · [ICME 投稿规定](https://2027.ieeeicme.org/authors/initial-author-instructions) · [IJCNN 征稿及日期](https://ijcnn.org/2027/authors/call-for-papers)

| 计划日期 | 安排与决策依据 |
| --- | --- |
| 12 月 1–6 日 | 准备 Flowers/CUB/Aircraft 划分、教师缓存、折外头（含温度校准）和裁剪诊断。实现第一层的全部组，验证置换和近邻损失读数，标定吞吐，固定开发比较与预算。取得 TeDri 全文。**同时开始写**引言、相关工作和方法三节，它们不依赖实验结果。 |
| 12 月 7–8 日 | 在 CUB 验证集以单学生、三个配对种子做核心初筛，优先比较 B_w − B，再看 Wraw、Wm、固定 Ws 与 B/Vfixed。逐视角 DKD、LS、FerKD 式和 SDD 式的验证集调参与核心组同时排队。沿用平均增量至少 +0.5 pp、至少两个种子为正，作为继续投入加权方向的开发参考，同时参考 NLL、配对翻转数和估算的标准误。12 月 8 日锁定 CUB 配置。 |
| 12 月 8–10 日 | 配置锁定后立即并行启动：CUB × MobileNet 五种子确认、Aircraft × MobileNet 与 CUB × ResNet-18 复现、等算力单视角学生、端到端效率测量。**12 月 10 日做出最终决定**：ICME 或 IJCNN。依据是验证集上最终候选对 FerKD 式适配和最强同信息基线是否达到开发门槛，以及效率对比是否站得住。 |
| 12 月 11–16 日 | 锁定候选、超参、对照、统计代码和测试样本清单后，统一评估 CUB 和 Aircraft 的第一层测试结果。第二层按剩余算力排队。ICME 路径在 12 月 16 日前完成实验部分初稿。 |
| 12 月 17–26 日 | 用冻结结果完成对照表、成本图、视觉诊断和全文。ICME 路径以 12 月 20 日为全文初稿目标，留出内部审阅时间。若新方法优势不足，但机制有精确且独立的支持，按 IJCNN 分析稿组织。 |
| 12 月 27–30 日 | ICME 路径在 12 月 27 日冻结数字、12 月 29 日完成内部交稿，12 月 30 日为官方截稿。仅在独立证据、近邻和精度—成本比较支撑稿件时提交。 |
| 2027 年 1 月至 1 月 31 日 | IJCNN 路径用于加强可复现的学习现象、配对控制和第二设置，按锁定的比较准备正稿。需用新数据确认的主张保留独立检验，官方正稿截稿为 1 月 31 日。 |

**为什么决定日定在 12 月 10 日。** 一篇六页的 ICME 稿件，从初稿到打磨大约需要两周。晚于 12 月 10 日才决定，测试结果出来后留给初稿的只剩三四天。12 月 10 日之后，路径只允许单向调整：ICME 路径在 12 月 29 日内部交稿前，如果冻结结果撑不起方法稿，可以放弃 ICME、转回 IJCNN。但 IJCNN 路径不再升级为 ICME。两条路径共用 12 月 1 日起写的引言、相关工作和方法三节，所以转回 IJCNN 不会浪费写作时间。

| 目标 | 审稿人最可能想读到什么 | 哪些结果会改变选择 |
| --- | --- | --- |
| **IJCNN（C），主选** | 一个能复现的神经网络学习现象。先用 Flowers 展示已知的整套逐视角监督收益，再在锁定的外部测试上，用共享目标、固定错配或图内权重对照回答一个问题。 | RAVD 增益较小时，若能可靠界定正确对应、图像级权重或局部专属信息在何种条件下有价值，仍可形成分析型稿件。几组差值都不确定时，宜继续收集能区分解释的证据。[官方征稿](https://ijcnn.org/2027/authors/call-for-papers) |
| **ICME（B），冲刺** | 同等教师信息、同等学生推理成本下，RAVD 在细粒度任务上有外部收益。用一种可信度近邻的公平适配、一个位置分配控制和端到端效率图讲清这项结果。 | 若收益主要来自从一次全局软目标改为十个目标，或一个相当算力的单视角模型已经达到同样表现，应收窄方法或效率主张。官方限六页，包含参考文献，主文要给关键对照留出空间。[作者指南](https://2027.ieeeicme.org/authors/initial-author-instructions) |
| **CVIU（B），期刊冲刺** | 对视觉证据的解释。可在同一张 CUB 图里，区分纯背景、可见但难识别的部位、容易识别的部位，再用等面积遮挡或背景对照检验分类反应。 | 框覆盖率与得分的相关性可用于描述。若要声称学生学到了鉴别部位，还需独立标注或干预。第二种学生、另一数据集和失败案例有助判断这种关系能推广多远。[期刊作者指南](https://www.sciencedirect.com/journal/computer-vision-and-image-understanding/publish/guide-for-authors) |
| **Neurocomputing（C），期刊备选** | 解释加权怎样影响学习。比较原头和交叉拟合头、图像级和裁剪级加权，展示配对差和训练曲线。 | 若简单的原头或图像级加权已经达到预设等效界限，论文可围绕简化规则及其适用条件展开。方法通用性需要覆盖相应的教师或学生变化。[期刊范围](https://www.sciencedirect.com/journal/neurocomputing/about/aims-and-scope) |
| **IVC（C），期刊备选** | 可复现的视觉识别评估。关注目标占比、裁剪几何、视角数量、背景失败案例，以及单图精度和完整推理延迟的取舍。 | 如果位置先验解释了大部分增益，实测哪些图像、裁剪尺度和成本区间仍然受益。固定裁剪与轻量单视角模型的比较尤其有说服力。[期刊范围](https://www.sciencedirect.com/journal/image-and-vision-computing/about/aims-and-scope) |

**论文呈现。** ICME 全文含参考文献最多六页。主对比表放同信息强基线、B、B_w 与锁定候选，同时报宏平均召回率和 top-1。第二张表聚焦所声称的机制，标出逐种子差和不确定性。主要图展示精度对单图成本，以及 CUB 低置信的背景与可见部位。RET 2×2、识别错误、其他学生和额外基线按与核心主张的关系取舍。[ICME 作者指南](https://2027.ieeeicme.org/authors/initial-author-instructions)

**期刊扩展。** CVIU 可用部位干预、不同教师家族与视觉失败情形验证机制。Neurocomputing 可增加学习曲线、权重与训练梯度诊断、教师质量及交叉拟合消融。IVC 可扩展不同视角数、尺度、背景与真实设备成本。CUB 每类 10 张训练、5 张验证的少标注条件、第三套师生组合、ReviewKD 或 CRD 特征基线按具体问题选用。会议论文扩展至期刊时，应核对目标期刊当时的政策，说明新增研究问题、数据和证据。

## 附录　相对项梯度与裁剪几何复算

<details>
<summary>复算梯度恒等式和九宫格错配上限（Python / NumPy）</summary>

三个误差依次对应损失方向导数、全景直接梯度和局部梯度差恒等式。几何计算以原图宽、高的四分之一为坐标单位。

```python
from collections import Counter
from itertools import combinations, permutations
import numpy as np

temperature, views, classes = 4.0, 9, 102
rng = np.random.default_rng(20261201)

def relative(logits):
    difference = (logits[1:] - logits[0]) / temperature
    weights = np.exp(difference - difference.max(axis=1, keepdims=True))
    return weights / weights.sum(axis=1, keepdims=True)

def evaluate(student, target):
    predicted = relative(student)
    loss = temperature**2 * (target * np.log(target / predicted)).sum() / views
    detail = temperature / views * (predicted - target)
    return loss, np.vstack((-detail.sum(axis=0), detail))

errors = np.zeros(3)
for _ in range(32):
    teacher, student, direction = rng.normal(size=(3, views + 1, classes))
    correct = relative(teacher)
    shared = np.broadcast_to(correct.mean(axis=0), correct.shape)
    cycle = rng.permutation(views)
    mapping = np.empty(views, dtype=int)
    mapping[cycle] = np.roll(cycle, -1)
    correct_grad = evaluate(student, correct)[1]
    for target in (correct, correct[mapping], shared):
        grad = evaluate(student, target)[1]
        step = 1e-5
        right = evaluate(student + step * direction, target)[0]
        left = evaluate(student - step * direction, target)[0]
        observed = (right - left) / (2 * step)
        errors[0] = max(errors[0], abs(observed - (grad * direction).sum()))
        errors[1] = max(errors[1], np.max(abs(grad[0] - correct_grad[0])))
    shared_grad = evaluate(student, shared)[1]
    residual = (correct_grad - shared_grad)[1:] + temperature / views * (correct - shared)
    errors[2] = max(errors[2], np.max(abs(residual)))
    assert np.allclose(evaluate(student, 0.37 * correct + 0.63 * shared)[1],
                       0.37 * correct_grad + 0.63 * shared_grad)
    delta = correct_grad - shared_grad
    assert np.allclose(np.ones(views + 1) @ delta, 0)
    assert np.linalg.norm(np.arange(views + 1) @ delta) > 1e-6
    assert np.allclose(relative(teacher + np.linspace(-0.5, 0.5, classes)), correct)
    assert np.allclose(relative(teacher + np.arange(views + 1)[:, None]), correct)
assert np.all(errors < [1e-8, 1e-12, 1e-12])
print("max errors:", errors)

origins = [(x, y) for y in range(3) for x in range(3)]
def iou(a, b):
    x, y = origins[a]
    u, v = origins[b]
    intersection = max(0, 2 - abs(x - u)) * max(0, 2 - abs(y - v))
    return intersection / (8 - intersection)

print("pair IoU counts:", Counter(iou(a, b) for a, b in combinations(range(views), 2)))
most_disjoint = 0
for rest in permutations(range(1, views)):
    cycle = (0,) + rest
    count = sum(iou(a, b) == 0 for a, b in zip(cycle, cycle[1:] + cycle[:1]))
    most_disjoint = max(most_disjoint, count)
assert most_disjoint == 7
print("maximum disjoint pairs per cycle:", most_disjoint)
```

</details>
