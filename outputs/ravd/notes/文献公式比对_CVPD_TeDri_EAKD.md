# 重放、区域相对 KL 与相邻边排序的文献核对

研究组参考笔记，核对日期为 2026-12-06。**与 v4 两个附加项直接对应的出处是 FKD 和本项目较早的 Flowers 102 毕业论文。** CVPD 与删除读出的边排序都考察削弱局部信息后的预测，二者的排序对象和损失不同。ER-KD / EA-KD 是弱教师熵门控的直接先例。TeDri 只核实到摘要，其区域损失是否重叠仍待定。[FKD §3.1][fkd] · [Flowers 论文 §3.2][flowers-method] · [CVPD §4][cvpd-method] · [ER-KD §3][er] · [EA-KD §3][ea] · [TeDri 摘要][tedri]

## 0　总览对照表

| 方法 / 文献 | 监督单元 | 教师信号 | 学生读出 | 核心损失形式 | 与本方案 v4 / 边排序的关系 | 核对范围 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **本方案 v4** (`replay_region_ret`) | 整图 + 固定 $3\times 3$ 裁剪 | 中心裁剪 $t^g$、校准局部 $q_j$、原始差 $t_j-t_0$ | 单图 $h(g)$ + 重编码 $s_j^{\rm crop}$ + 特征池化 $h(f_j)$ | $G + a L_{\rm replay} + b L_{\rm RET}^{\rm reg}$ | 基准对照对象（单图推理 $h(g)$） | 仓库代码 |
| **本方案边排序** (`region_rank` / `edge_rank`) | $3\times 3$ 网格 12 条相邻边 $(j,k)$ | 正式局部间隔 $m(t_j)-m(t_k)$ 定方向 $b_{jk}$（OOF 提名 $c$） | 区域间隔差或独有条带特征均值替换删除差 | $\mathrm{BCEWithLogits}(u_{jk}, b_{jk})$ | 精确零 RET KL 可推出 `region_rank` 顺序，反之不成立 | 仓库代码 |
| **CVPD** (BMVC 2026) | MLLM 筛出的反事实盲区框 $R$ | 同一 $R$ 的裁剪 $\pi_+$ 与模糊 $\pi_-$（EMA 自教师） | 整图策略 $\pi_s$（token 级） | $D_{\rm JS}(\pi_+\|\pi_s) + \lambda_{\rm rank}\max(0, m + D_{\rm JS}^+ - D_{\rm JS}^-) + \beta_t D_{\rm KL}$ | 比较对象与损失均不同（JS 距离铰链 vs 类别间隔 BCE / logit 差 KL） | BMVC 全文 + arXiv HTML |
| **TeDri** (IEEE TKDE 2026) | 离线保存的随机裁剪区域 | 离线区域教师指导与置信度 | 学生区域与全局表示（细节未见） | 摘要述及 Teacher-driven MixUp、区域对比学习、区域互学空间约束 | 离线重放思路部分重叠；**损失等价性未定**（缺全文公式） | 仅摘要（IEEE 付费墙） |
| **ER-KD / EA-KD** (arXiv 2023 / ICCV 2025) | 样本级整图 $n$ | 温度软分布与教师熵 $H_n^{\mathcal T}$（EA 加学生熵 $H_n^{\mathcal S}$） | 样本级学生软分布 | $\sum_n w_n L_{{\rm KD},n}$，$w_n$ 随教师熵**递增** | 仅共享“逐项权重 × KD”结构；本方案弱教师门控随熵**递减**且含真类项 | arXiv v1/v3 + ICCV 定稿 |
| **Flowers 方法 C** (本地论文 2026) | 全景 + 固定 $3\times 3$ 局部（10 视图） | $t_j$ 与 $t_j-t_0$ | 独立编码 10 视图 $s_j$，测试亦多视图融合 | $G_{\rm Flowers} + 0.25 V + 0.10 R$ | **RET 相对 KL 算子直接出处**；v4 将相对项学生读出改为单图特征池化 $h(f_j)$ | 仓库本地全文 |
| **FKD** (ECCV 2022) | 离线随机裁剪 $M$ 区域与变换参数 | 缓存裁剪软标签 $\boldsymbol P_i$ | 学生按同参数重编码 $\boldsymbol S_\theta(\boldsymbol R_i)$ | $-\sum_i \boldsymbol P_i \log \boldsymbol S_\theta(\boldsymbol R_i)$ | **重放协议直接出处**；同目标/温度/归约下与 $L_{\rm replay}$ 梯度等价 | Springer / ECVA 全文 |
| **FerKD** (ICCV 2023) | 离线随机裁剪（按置信度分 3 段） | 丢弃极低/极高置信裁剪，中低段改平滑真类，余留软标签 | 学生重编码保留的裁剪 | 分段软交叉熵（+ SelfMix，未纳入本仓库） | 仅适配分段与标签改写；归约、平滑分配与打分口径在原文未唯一封闭 | CVF 定稿 + arXiv HTML |

## 1　本仓库实际比较什么

以下按一张图写，训练时再对图取均值。令 $\sigma_T(z)=\operatorname{softmax}(z/T)$，$T=4$。$t^g$ 是正式教师对标准中心裁剪的 logits，$t_0$ 是对完整画面的 logits，$t_j$ 是对第 $j$ 个真实裁剪的 logits。九个 $R_j$ 是按行排列的 $3\times3$ 个重叠半宽半高窗口。学生从整图特征图 $F$ 得到全局均值 $g$、区域面积加权均值 $f_j$，共用分类头 $h$。另记学生**重新编码裁剪像素**的输出为 $s^{\rm crop}_j$。推理只用 $h(g)$。[方案“教师信号与学生读出”][plan] · [裁剪输入与整图教师目标][training] · [区域池化和重放][region] · [单图学生][student]

**v4 的三项。** 记 $\alpha$ 为整图 KD 权重，$a,b$ 为冻结的附加系数，$\tau_i$ 是图 $i$ 使用的局部校准温度，记 $q_j=\sigma_{T\tau_i}(t_j)$。按 `replay_region_ret` 的实际调用展开如下。[整图目标][objectives] · [裁剪目标生成][targets] · [重放 KL][region] · [区域 RET][step3] · [相对 KL 的方向与归约][loss] · [三项相加][control]

$$
\begin{aligned}
G &=(1-\alpha)\operatorname{CE}(h(g),y)
       +\alpha T^2 D_{\rm KL}\!\left(\sigma_T(t^g)\,\|\,\sigma_T(h(g))\right),\\
L_{\rm replay}&=\frac{T^2}{9}\sum_{j=1}^9
          D_{\rm KL}\!\left(q_j\,\|\,\sigma_T(s^{\rm crop}_j)\right),\\
L_{\rm RET}^{\rm reg}&=\frac{T^2}{9}\sum_{j=1}^9
       D_{\rm KL}\!\left(\sigma_T(t_j-t_0)\,\|\,\sigma_T(h(f_j)-h(g))\right),\\
L_{\rm v4}&=G+aL_{\rm replay}+bL_{\rm RET}^{\rm reg}.
\end{aligned}
$$

重放使用校准的绝对目标 $q_j$。RET 使用正式头的**原始**局部与整图 logits，先作差，再以 $T$ 做 softmax。$t^g$ 只进入 $G$。$a,b$ 分别沿用重放与 `region_rank` 的标定比例乘 $0.25$；借用后者的系数不把排序损失带入 v4。[原始 logits 装载][raw] · [v4 配置继承][v4-jobs] · [方案“后续路线”][plan-v4] · [目标组装][control]

**相邻边的另一组目标。** 真类为 $y$，混淆类 $c=\arg\max_{\ell\ne y}t^{\rm OOF}_{0,\ell}$ 由折外整图头提名。对六条向右和六条向下的边，保留两侧独有部分均非空的集合 $E_i$。正式头定方向，平局保留。[方案“教师信号与学生读出”][plan] · [混淆类和边标签][edges] · [学生分数和有效边归约][rank]

$$
\begin{gathered}
m(z)=z_y-z_c,\qquad b_{jk}=\tfrac12\{1+\operatorname{sign}[m(t_j)-m(t_k)]\},\\
L_{\rm rank}=\frac{\sum_{(j,k)\in E_i}\operatorname{BCEWithLogits}(u_{jk},b_{jk})}
                       {\max(1,|E_i|)}.
\end{gathered}
$$

- `region_rank` 取 $u_{jk}=\kappa_{jk}[m(h(f_j))-m(h(f_k))]$，其中 $A=R_j\setminus R_k,\ B=R_k\setminus R_j,\ \kappa_{jk}=(|R_j|+|R_k|)/(|A|+|B|)$。`edge_rank` 取 $u_{jk}=d_A-d_B$，其中 $d_E=[m(h(g))-m(h(g_{\neg E}))]/a_E$；$a_E$ 是独有条带占全图的面积比例，$g_{\neg E}$ 由学生特征层用本图均值替换条带后池化得到。[`ranking_loss` 及 `deletion_responses`][rank]
- **顺序与分布的关系（由上式推导）。** 同一张图的 $t_j,t_k$ 同除以任一正数，$b_{jk}$ 不变。若该图每个区域的 RET KL 恰为零，则两侧差分 logits 至多相差一个全类别共享的常数。取 $m$ 会消去该常数，再对 $j,k$ 作差，得到 $m(h(f_j))-m(h(f_k))=m(t_j)-m(t_k)$。因此精确匹配能推出直接区域读出的顺序；仅知道边的顺序不能恢复完整差分分布，也不能推出特征删除分数满足同一等式。[相对 KL][loss] · [边标签][edges] · [两个学生读出][rank]

## 2　CVPD 排的是哪两个量

**书目。** Shravan Venkatraman、Omkar Thawakar、Ritesh Thawkar、Abdelrahman M Shaker、Rao Muhammad Anwer，*Perception Before Supervision: Self-Contained Visual Distillation from Counterfactual Blind Spots*，37th British Machine Vision Conference（BMVC），2026。DOI `10.5244/C.40.332`，arXiv:2608.09931v1。第四作者在 arXiv 署名 Abdelrahman Shaker，BibTeX 从会议页。正文核对 arXiv HTML 与会议 PDF §4。[BMVC 记录][cvpd-record] · [会议全文][cvpd-pdf] · [arXiv 版本记录][cvpd-abs]

**筛选原式。** 对无标注图 $I$，模型生成问题 $q$ 和探针答案 $a$。同一候选框 $R$ 产生整图、外扩后放大的裁剪、框内像素替换为高斯模糊的整图，分别给出 $p_{\rm full},p_{\rm crop},p_{\rm ghost}$。JS 在探针答案各 token 的 top-$K$ 下标并集上近似。入选须同时满足以下三式，随后按 $\mathrm{score}$ 选择。此处的 $q$ 是问题；式 (4) 的 $y_0$ 属于答案位置。[CVPD §3、§4.1 式 (2)–(5) 与算法 1][cvpd-method]

$$
\begin{gathered}
D_{\rm JS}(p_{\rm crop}\|p_{\rm full})\ge\tau_{\rm crop},\qquad
D_{\rm JS}(p_{\rm ghost}\|p_{\rm full})\le\tau_{\rm ghost},\qquad
H[p_{\rm crop}(y_0)]<H[p_{\rm full}(y_0)],\\
\mathrm{score}(R)=D_{\rm JS}(p_{\rm crop}\|p_{\rm full})
   -D_{\rm JS}(p_{\rm ghost}\|p_{\rm full})
   +H[p_{\rm full}(y_0)]-H[p_{\rm crop}(y_0)] .
\end{gathered}
$$

**训练原式。** $\pi_s$ 读整图；$\pi_+,\pi_-$ 分别读同一 $R$ 的裁剪与模糊图，共用停止梯度的 EMA 教师；$\pi_{\rm ref}$ 是关闭适配器的整图参考策略。在同一答案前缀上，§4.2 式 (6)–(7) 为下式，原文取固定铰链间隔 $m=0.1$、排序系数 $\lambda_{\rm rank}=0.5$。[CVPD §4.2 式 (6)–(7)、算法 1][cvpd-method]

$$
\begin{aligned}
\mathcal L_t={}&D_{\rm JS}(\pi_+\|\pi_s)
 +\lambda_{\rm rank}\max\{0,m+D_{\rm JS}(\pi_+\|\pi_s)-D_{\rm JS}(\pi_-\|\pi_s)\}\\
 &+\beta_tD_{\rm KL}(\pi_s\|\pi_{\rm ref}),\\
\mathcal L_{\rm CVPD}(\theta)={}&
\mathbb E_{(I,q,R,a)\sim\mathcal D_{\rm CVPD}}
       \left[|a|^{-1}\sum_{t=1}^{|a|}\mathcal L_t\right].
\end{aligned}
$$

- **与边排序不同。** 固定一个 $R$，CVPD 的铰链要求“整图学生到模糊教师的 JS”比“到裁剪教师的 JS”至少大 $m$。本方案固定一条 $(j,k)$，用两次**教师真实裁剪**的真类–混淆类间隔产生 $b_{jk}$，再用 BCE 训练区域间隔差或学生对两个独有条带的删除响应差。换用同一网格仍有两个不同的比较对象；CVPD 的 $m$ 也不对应函数 $m(z)$。像素模糊和特征均值替换只共享干预局部的思路。[CVPD §4.1–4.2、式 (6)][cvpd-method] · [本方案边标签][edges] · [排序读出][rank]
- **与 v4 不同。** $\pi_+$ 和 $q_j$ 都携带裁剪预测；CVPD 用它教整图学生的 token 分布，重放用 $q_j$ 教同一真实裁剪上的类别分布。CVPD 作差的是两个分布距离，区域 RET 在每个类别上作 logits 差后才计算 KL。其锚定项方向为学生到参考策略；$G$ 则含真标签 CE 和教师到学生的 KL。[CVPD §4.2 式 (6)–(7)][cvpd-method] · [重放][region] · [区域 RET][step3] · [整图损失][objectives]
- **引用与基线。** 在“局部反事实与对比排序”处引用。保留 `region_rank` 与 `edge_rank` 比较读出；为单标签分类实现 CVPD 还需另行定义问题、答案分布与负教师，现有边排序行不能充当 CVPD 复现。对区域数也应限于原文口径：§4.1 和算法 1 每图选过门框中的最高分者，§4.2 的训练池来源统计又提到多区域保留。实际池是否始终每图仅一框未能确定；式 (6) 的单个训练元组只涉及一个 $R$。[CVPD §4.1、§4.2、算法 1 与 §5 Training Data][cvpd-method] · [排序实现][rank]

## 3　TeDri 的空间约束能确认到哪一步

**书目。** Zherui Zhang、Changwei Wang、Rongtao Xu、Wenhao Xu、Xingtian Pei、Shibiao Xu、Wenbo Xu、Li Guo，*TeDri: Teacher-Driven Region Knowledge Distillation*，*IEEE Transactions on Knowledge and Data Engineering*，38(6)，3975–3990，2026 年 6 月，3 月 23 日在线发表。DOI `10.1109/TKDE.2026.3675551`。[IEEE 记录、All Authors 与摘要][tedri]

**全文未取得。** IEEE Xplore 显示当前无 PDF 访问权限。arXiv 以 TeDri 检索题名未返回结果；共同作者 Rongtao Xu 的主页也未找到该文全文链接。摘要没有给出核心损失公式、公式号或各项的系数，故此处只记录摘要明示的三个操作。[IEEE 摘要][tedri] · [arXiv 题名检索][tedri-search] · [共同作者主页][xu]

- **与重放部分重叠，损失等价性未定。** 摘要明示离线存区域信息和相应教师指导，区域来自随机裁剪。Teacher-driven MixUp 将混合系数 $\lambda$ 与教师指导的置信度绑定。可对应到“区域与监督配对保存”；摘要没有定义可逐项对应 $q_j$ 的概率分布、学生区域读出或重放 KL。这里的 $\lambda$ 控制 MixUp，本方案 $\lambda_{ij}$ 乘在区域 KL 上。[TeDri 摘要][tedri] · [本方案重放][region] · [门控 KL][gate-kl]
- **与 RET、边排序的公式关系无法判定。** 区域对比学习要求学生模仿教师划分区域的行为；区域互学在局部区域之间施加空间约束，要求内容解释一致。摘要未交代对比的两端、空间关系如何定义，也未给出 $t_j-t_0$、$m(z)$、相邻边 $b_{jk}$ 或 $G$ 的对应物。不能由“互学”二字推出相邻区域预测相等，也不能排除排序机制。[TeDri 摘要][tedri] · [本方案区域 RET][step3] · [排序读出][rank]
- **引用与基线。** 在“离线区域指导、区域之间的空间监督”处按摘要引用。没有原文算子，暂不设置冠名 TeDri 的数值基线；其空间损失与 RET 或 BCE 的等价性继续列为待核问题。[TeDri 摘要][tedri] · [方案“待核问题”][plan-open]

## 4　同一 arXiv 编号下的 ER-KD 与 EA-KD

**ER-KD 书目。** Chi-Ping Su、Ching-Hsun Tseng、Shin-Jye Lee，*Knowledge From the Dark Side: Entropy-Reweighted Knowledge Distillation for Balanced Knowledge Transfer*，arXiv 预印本，2023-11-22，arXiv:2311.13621v1。此版本按教师熵加权。[v1 记录][er-abs] · [v1 全文][er]

**EA-KD 书目。** Chi-Ping Su、Ching-Hsun Tseng、Bin Pu、Lei Zhao、Jiewen Yang、Zhuangzhuang Chen、Shin-Jye Lee，*EA-KD: Entropy-based Adaptive Knowledge Distillation*，IEEE/CVF International Conference on Computer Vision（ICCV），2025，731–740。DOI `10.1109/ICCV51701.2025.00076`，arXiv:2311.13621v3（2025-08-10）。会议版与 v3 的核心权重同式。[CVF 定稿记录][ea-record] · [IEEE DOI][ea-ieee] · [v3 记录][ea-abs]

**原式与版本差别。** 对样本 $n$，$p^{\mathcal T}_n(T),p^{\mathcal S}_n(T)$ 是师生温度分布。蒸馏温度 $T$ 与计算熵的 $T'$ 可不同。下列第一行见 v1 §3.1 式 (2)、会议版 §3.1 式 (3)，第二、三行见 v1 §3.2 式 (3)–(4)。[ER-KD 式 (2)–(4)][er] · [EA-KD 定稿 pp. 733–735][ea-pdf]

$$
\begin{aligned}
L_{{\rm KD},n}&=T^2D_{\rm KL}\!\left(p_n^{\mathcal T}(T)\,\|\,p_n^{\mathcal S}(T)\right),\\
H^{\mathcal T}_n&=-\sum_{i=1}^C p^{\mathcal T}_{n,i}(T')\log p^{\mathcal T}_{n,i}(T'),\\
L_{\rm ER\text{-}KD}&=N^{-1}\sum_{n=1}^N H_n^{\mathcal T}L_{{\rm KD},n}.
\end{aligned}
$$

EA-KD 对学生同样计算 $H_n^{\mathcal S}$，令 $H_{\rm ub}=\log C$。按定稿的归约保留式 (14) 的求和；该式没有写 v1 式 (4) 的 $1/N$，两篇都没有写除以权重之和。[EA-KD §3.2 式 (8)–(14)][ea] · [定稿 pp. 734–735][ea-pdf]

$$
\begin{aligned}
w_{{\rm base},n}&=H_n^{\mathcal T},\qquad
w_{{\rm interact},n}=H_n^{\mathcal T} H_n^{\mathcal S}/H_{\rm ub},\\
w_{{\rm EA},n}&=(w_{{\rm base},n}+w_{{\rm interact},n})/2
             =\tfrac12 H_n^{\mathcal T}(1+H_n^{\mathcal S}/H_{\rm ub}),\\
L_{\rm EA\text{-}KD}&=\sum_{n=1}^N w_{{\rm EA},n}L_{{\rm KD},n}.
\end{aligned}
$$

**本方案的对应项。** `region_entropy_gate` 把区域的绝对目标蒸馏到整图特征读出。下式中 $\tilde q_{ij}$ 来自折外局部头、按留一折局部温度校准并取蒸馏温度 1，$q_{ij}$ 则来自正式头。权重在训练前固定。`region_budget_uniform` 用这些门值的训练集均值替代每个门值，保持局部系数预算可比。[门值生成][gate] · [区域损失][gate-kl] · [预算系数][budget]

$$
\begin{aligned}
\lambda_{ij}
 &=\left(1-\frac{H(\tilde q_{ij})}{\log C}\right)
      \min\{1,e^{H(\tilde q_{ij})}\tilde q_{ij,y}\},\\
L_{{\rm gate},i}
 &=\frac{T^2}{9}\sum_j\lambda_{ij}
   D_{\rm KL}\!\left(q_{ij}\,\|\,\sigma_T(h(f_{ij}))\right).
\end{aligned}
$$

- **部分等价在“权重乘逐项 KD”这一层。** 若把原文样本 $n$ 改为图–区域 $(i,j)$、师生分布对应为 $q_{ij}$ 和 $\sigma_T(h(f_{ij}))$，则不加权的 KL 核相同。要使加权目标也一致，还须逐项权重及归约相同（若只比相对权重，可吸收同一正比例常数）。ER 直接用教师熵；EA 固定学生熵时也随教师熵增加。本方案的第一因子随熵下降，第二因子还看真类，不能把整个门写成单变量的反熵函数。例：教师为均匀分布时，本方案门为零，ER 权重为 $\log C$，EA 权重至少为 $\tfrac12\log C$。[ER 式 (3)–(4)][er] · [EA 式 (9)–(13)][ea] · [本方案门值][gate]
- **与 v4 主项及排序不同。** 原文权重作用在原蒸馏损失上，没有由式 (4) 或 (14) 产生的局部减整图目标或 $b_{jk}$。EA 的 $H_n^{\mathcal S}$ 随学生变化；仅凭原文权重式，无法确定实现是否对这条权重支路停止梯度。涉及梯度时需保留该不确定性。[ER 式 (4)][er] · [EA 式 (12)、(14)][ea] · [本方案三项组合][control]
- **引用与基线。** 讨论熵加权时同时引用两版，分别归属“教师熵”和“师生熵交互”。弱教师实验保留门控与预算匹配均匀项。若要声称这种门值优于已有熵权，需要在相同区域读出、温度和总预算下另作 ER/EA 区域适配比较；现有门控行只回答本方案的权重分配问题。[ER 式 (4)][er] · [EA 式 (9)–(14)][ea] · [方案 H3][plan-h3]

## 5　RET 溯源与 v4 的读出改动

**书目与出处。** Yichen Wu、Jin Tang、Virayatta Te，*Per-View Knowledge Distillation for Compact Fine-Grained Visual Recognition*，Beijing Normal-Hong Kong Baptist University 计算机科学系 Final Year Project-I Thesis，2026 年 11 月。项目推导明确将 Flowers 102 的相对项称作 *Relative Evidence Transfer*；毕业论文 §3.2 称它为方法 C 的 $R$。代码 `region_ret` 的注释给出迁移后的公式，并委托 `relative_kd` 计算。可核验出处是这份项目论文；未核实与之对应的独立期刊或会议论文、DOI、arXiv ID 或公开全文 URL。BibTeX 收录毕业论文，保留仓库内原件路径。[项目命名与推导][ret-origin] · [毕业论文封面][flowers-cover] · [本地全文][flowers-pdf] · [代码注释][step3]

**原式。** 原文用 $t_j,s_j$ 表示对应输入视图的教师、学生 logits，$j=0$ 为全景。下式中 $V$ 是十视图绝对监督，$R$ 是局部相对变化监督，$G_{\rm Flowers}$ 对应原文记号 $G$，此处加下标以辨别两个版本的整图项。[Flowers 论文 §3.2，方法 A–C、表 1][flowers-method]

$$
\begin{aligned}
d(u,v)&=T^2D_{\rm KL}\{\sigma(u/T)\,\|\,\sigma(v/T)\},\qquad T=4,\\
V&=\tfrac1{10}\sum_{j=0}^9d(t_j,s_j),\qquad
R=\tfrac19\sum_{j=1}^9 d(t_j-t_0,\,s_j-s_0),\\
L_C&=G_{\rm Flowers}+0.25V+0.10R.
\end{aligned}
$$

- **相同的是相对项的算子。** 固定同一组 $t_j,t_0,T$，将原式的 $s_j,s_0$ 代入为 $h(f_j),h(g)$，即得 §1 的 $L_{\rm RET}^{\rm reg}$，包括减法方向、教师到学生的 KL、$T^2$ 与九区域平均。公式从 logits 差构造新的类别分布；直接相减 $q_j-q_0$ 不能代入这一 KL。[Flowers §3.2 方法 C][flowers-method] · [`region_ret`][step3] · [`relative_targets/relative_kd`][loss]
- **部分等价的是原方法 C 和 v4。** 原论文 $s_j$ 来自独立编码的真实局部，$s_0$ 来自全景；测试也读十视图，经类别特异的池化融合。v4 相对项中的 $h(f_j)$ 来自整图一次编码，$s^{\rm crop}_j$ 只供另一项重放使用。只有两种学生的局部减全景差向量在各类别上相同（允许相差一个全类别常数）时，才能保证相对学生分布一致。原 $V$ 包括全景，原 $G$ 含融合分布与双分支 CE；v4 的重放只有九个局部，$G$ 监督单图输出。相对 KL 核相同不能推出整个训练或推理等价。[Flowers §3.1–3.2][flowers-method] · [单图学生][student] · [三项目标][control]
- **引用与基线。** “RET 式局部减整图 KL”准确，出处应指向项目先前方法 C。相关工作或方法沿革须点明本次改了学生读出。**双盲匿名注意：** `refs_candidates.bib` 中的 `wu2026perview` 包含作者姓名、学校、毕业论文题目与仓库路径，**严禁直接复制进 IJCAI-27 匿名投稿版 `paper/ijcai2027/refs.bib`**；匿名评审期间如需提及沿革，仅可按匿名格式或留待 camera-ready 补齐。按已有 v4 设计，`crop_replay` 对主方法的差只增加区域相对项；固定错配只置换该项的局部教师，跨图 donor 则共同替换该项的 $t_j,t_0$。这些比较保留重放，可检验正确配对提供的增量；旧 Flowers 多视图成绩不能充当同设置的单图基线。[原方法 C/D，§3.2–3.3][flowers-method] · [方案“后续路线”][plan-v4] · [v4 角色][v4] · [置换与 donor 实现][ret-controls]、[目标装载][raw]

## 6　FKD 与真实裁剪重放

**书目。** Zhiqiang Shen、Eric Xing，*A Fast Knowledge Distillation Framework for Visual Recognition*，European Conference on Computer Vision（ECCV），2022，LNCS 13684，673–690。DOI `10.1007/978-3-031-20053-3_39`，较早的预印本为 arXiv:2112.01528（2021）。作者按 Springer 章首页署名。[Springer 章首页及全文][fkd] · [ECVA 全文][fkd-pdf] · [arXiv 记录][fkd-abs]

**原式。** §3.1 的 Label Generation Phase 随机采 $M$ 个区域，$\mathcal F_i$ 含裁剪、翻转等已记录变换，$\boldsymbol R_i$ 是变换后的像素输入，$\boldsymbol T$ 是教师网络。Training Phase 按保存的参数重建区域并读取配对软标签；其未编号训练式如下。向量乘积表示跨类内积。[FKD §3.1，ECVA PDF p. 6、图 1][fkd-pdf]

$$
\boldsymbol P_i=\boldsymbol T(\boldsymbol R_i),\qquad
\mathcal L=-\sum_i\boldsymbol P_i\log\boldsymbol S_\theta(\boldsymbol R_i).
$$

- **重放协议相同，损失有条件等价。** $\boldsymbol R_i$ 对应学生实际读入的裁剪，$\boldsymbol P_i\leftrightarrow q_j$，$\boldsymbol S_\theta(\boldsymbol R_i)\leftrightarrow\sigma_T(s^{\rm crop}_j)$。若裁剪及变换、固定教师概率向量、学生概率参数化（含温度）逐项一致，则 $\mathrm{CE}(q,p)=H(q)+D_{\rm KL}(q\|p)$。匹配归约和 $T^2$ 系数后，重放辅助项相对学生的梯度相同，损失值相差固定教师熵。FKD 正文训练式没有显式 $T^2$ 或 $G$；本方案固定九窗并另加 $G$ 和区域 RET。[FKD §3.1][fkd] · [本方案裁剪目标][targets] · [重放损失][region] · [v4 组合][control]
- **引用与基线。** “FKD 式”适合修饰按相同裁剪重建输入、复用教师软标签。仓库 `crop_replay` 已给出同一 $G$、同一九窗的直接对照。论文不宜把原 FKD 的随机多裁剪、缓存压缩或加速结果计为本方案已复现的性能。FKD 的重放式没有第二个全景 logits 参与作差，也没有定义相邻边标签。[FKD §3.1、§3.3、§3.5][fkd] · [方案基线与对手][plan-v4]

## 7　FerKD 改变裁剪标签与参与训练的区域

**书目。** Zhiqiang Shen，*FerKD: Surgical Label Adaptation for Efficient Distillation*，IEEE/CVF International Conference on Computer Vision（ICCV），2023，1666–1675。DOI `10.1109/ICCV51070.2023.00160`，arXiv:2312.17473。[CVF 记录][fer-record] · [IEEE DOI][fer-ieee] · [arXiv 全文][fer]

**原式。** §3.2 令 $p_\theta(x)$ 为学生输出，$y_s$ 为教师软标签，$y_a$ 为适配标签，SCE 为软交叉熵。式 (3) 按裁剪选一个监督目标；式 (4) 用同一符号 $y_s$ 指代参与阈值比较的预测值。保留原式硬区上界的 $\theta_M$；紧随公式的正文将中阈值写为 $\mathcal T_M$。[FerKD §3.1–3.2 式 (2)–(4)，定稿 p. 1669][fer-pdf] · [可核对符号的 HTML][fer]

$$
\begin{aligned}
\mathcal L_{\rm FerKD}
 &=\frac1N\sum_x
   \mathcal L_{\texttt{adap}:\,\mathrm{h\ or\ s?}}\big(p_\theta(x),y_a(x)\big),\\
y_a&=
\begin{cases}
\mathrm{UR}:\ \text{discarded},&y_s<\mathcal T_L\ \text{or}\ y_s>\mathcal T_T,\\
\mathrm{HR}:\ 1.0-\varepsilon,&\mathcal T_L<y_s<\theta_M,\\
\mathrm{IR}:\ y_s,&\text{otherwise}.
\end{cases}
\end{aligned}
$$

- **分段部分等价。** §4.2 实际配方将 $[0,0.15)$ 和 $(0.95,1]$ 丢弃，$[0.15,0.30]$ 改用平滑真类目标，$(0.30,0.95]$ 保留软标签。这里有四个区间、三种动作。仓库 `ferkd_replay` 的端点与 §4.2 一致，式 (4) 的严格不等式却会把恰等于低阈值和中阈值的点划到 otherwise。原图 5 明写裁剪的最大类概率，§3.3 又用教师赋给正确类别的概率说明难度。令 $p_j^{\rm score}=\sigma_{\tau_{\rm score}}(t_j)$，仓库的 `max` 与 `true` 分别取 $\max_c p_{j,c}^{\rm score}$ 和 $p_{j,y}^{\rm score}$。当真类概率也是最大值时，两者相同；错分时可能跨段。原文不足以唯一确定生成所有标签时所用的评分口径。[FerKD 图 5、§3.3、§4.2 表 4 后的文字][fer] · [本地分段和打分][fer-impl] · [打分温度][fer-score]
- **损失部分等价。** 对保留软目标的区域，$y_a$ 对应 $q_j$，$p_\theta(x)$ 对应真实裁剪的学生输出；同目标、同温度并匹配尺度时，SCE 与 KL 的关系同 §6。对校准区，原式只写出真类的 $1-\varepsilon$。仓库明确取 $\varepsilon=0.2$、其余各类 $\varepsilon/(C-1)$，在单位温度匹配；对保留教师的区域用 $T^2$ KL。仓库按每图保留数取均值（全丢弃则局部项为零），九个裁剪先编码再应用分段。原式 (3)–(4) 本身不足以复原这套归约、平滑余量分配和温度。原文还讨论同图裁剪间的 SelfMix，当前适配只取分段与标签处理。[FerKD §3.2 式 (3)–(4)、§3.4 图 7–8][fer] · [本地常数及重放][fer-replay] · [平滑目标、温度和归约][fer-loss]
- **与 v4 的区别及基线。** v4 对九个真实裁剪统一使用 $q_j$，再对整图特征读出施加区域 RET。FerKD 在重放侧决定哪些裁剪贡献何种目标，原式不产生 $t_j-t_0$ 或 $b_{jk}$。已有 `ferkd_replay` 是回答“筛选/改标是否影响重放”的适配基线；应标明两种打分与相同缓存条件，并把 SelfMix 和原文的训练效率讨论留在原工作名下。[FerKD §3.2–3.4][fer] · [本方案 FerKD 实现][fer-replay] · [v4 目标][control]

## 8　对引用与主张的决定

v4 的归因比较保留 `crop_replay`，它与主方法共享 $G$ 及重放；固定错配和跨图 donor 再问区域 RET 对“位置”和“是否来自同图”有多敏感。相邻边排序与熵门控各有自己的比较对象，均不构成 v4 的第三种附加监督。本文不写“首次”，也不由这些文献的公式推出本方法的识别收益。没有 TeDri 的目标式，针对其空间约束的“相同/不同”均保持未判定。[方案“后续路线”与对手][plan-v4] · [v4 三项组合][control] · [TeDri 摘要][tedri]

若进一步主张收益特异地来自“减整图”，仅与重放比较还同时增加了一个区域监督项。可另设同一重放、区域池化、原始教师温度和损失系数的绝对区域 KL 对照，只把两侧差分输入换回 $t_j,h(f_j)$。这是针对该额外主张的比较建议；方案当前列出的 v4 对手及判据见“后续路线”。[相对项定义][step3] · [绝对区域 KL 读出][region] · [v4 对手与机制对照][plan-v4]

[plan]: ../../../docs/current/新研究方案.md#L28
[plan-v4]: ../../../docs/current/新研究方案.md#L144
[plan-h3]: ../../../docs/current/新研究方案.md#L238
[plan-open]: ../../../docs/current/新研究方案.md#L338
[targets]: ../../../experiments/ravd/single_targets.py#L71
[edges]: ../../../experiments/ravd/single_targets.py#L159
[gate]: ../../../experiments/ravd/single_targets.py#L273
[region]: ../../../experiments/ravd/single_region.py#L24
[rank]: ../../../experiments/ravd/single_ranking.py#L18
[student]: ../../../experiments/ravd/students.py#L160
[objectives]: ../../../experiments/ravd/objectives.py#L108
[loss]: ../../../experiments/ravd/losses.py#L114
[step3]: ../../../experiments/ravd/single_step3.py#L179
[gate-kl]: ../../../experiments/ravd/single_step3.py#L171
[ret-controls]: ../../../experiments/ravd/single_step3.py#L217
[training]: ../../../experiments/ravd/single_training.py#L319
[control]: ../../../experiments/ravd/single_training.py#L467
[raw]: ../../../experiments/ravd/single_training.py#L243
[budget]: ../../../experiments/ravd/single_training.py#L400
[v4]: ../../../experiments/ravd/single_v4.py#L3
[v4-jobs]: ../../../experiments/ravd/single_v4_jobs.py#L45
[fer-impl]: ../../../experiments/ravd/baselines.py#L90
[fer-score]: ../../../experiments/ravd/single_training.py#L140
[fer-replay]: ../../../experiments/ravd/single_step3.py#L94
[fer-loss]: ../../../experiments/ravd/baselines.py#L118
[ret-origin]: ../../../docs/current/RAVD相对项推导.md#L5
[flowers-cover]: ../../../paper/final/front-matter.tex#L9
[flowers-method]: ../../../paper/final/chapters/03-methodology.tex#L75
[flowers-pdf]: ../../../paper/final/LeafLab-Thesis.pdf
[cvpd-record]: https://www.bmva.org/bmvc/2026/proceedings/papers/paper_01400.html
[cvpd-abs]: https://arxiv.org/abs/2608.09931v1
[cvpd-method]: https://arxiv.org/html/2608.09931v1#S4
[cvpd-pdf]: https://www.bmva-archive.org.uk/bmvc/2026/assets/papers/01400.pdf
[tedri]: https://ieeexplore.ieee.org/document/11450070
[tedri-search]: https://arxiv.org/search/?query=TeDri&searchtype=title
[xu]: https://rongtao-xu.github.io/
[er-abs]: https://arxiv.org/abs/2311.13621v1
[er]: https://arxiv.org/html/2311.13621v1#S3
[ea-abs]: https://arxiv.org/abs/2311.13621v3
[ea]: https://arxiv.org/html/2311.13621v3#S3
[ea-record]: https://openaccess.thecvf.com/content/ICCV2025/html/Su_EA-KD_Entropy-based_Adaptive_Knowledge_Distillation_ICCV_2025_paper.html
[ea-ieee]: https://ieeexplore.ieee.org/document/11444297
[ea-pdf]: https://openaccess.thecvf.com/content/ICCV2025/papers/Su_EA-KD_Entropy-based_Adaptive_Knowledge_Distillation_ICCV_2025_paper.pdf
[fkd]: https://link.springer.com/chapter/10.1007/978-3-031-20053-3_39
[fkd-pdf]: https://www.ecva.net/papers/eccv_2022/papers_ECCV/papers/136840663.pdf
[fkd-abs]: https://arxiv.org/abs/2112.01528
[fer-record]: https://openaccess.thecvf.com/content/ICCV2023/html/Shen_FerKD_Surgical_Label_Adaptation_for_Efficient_Distillation_ICCV_2023_paper.html
[fer-ieee]: https://ieeexplore.ieee.org/document/10378623
[fer]: https://arxiv.org/html/2312.17473v1
[fer-pdf]: https://openaccess.thecvf.com/content/ICCV2023/papers/Shen_FerKD_Surgical_Label_Adaptation_for_Efficient_Distillation_ICCV_2023_paper.pdf
