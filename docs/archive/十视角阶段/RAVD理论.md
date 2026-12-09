# RAVD 理论（论文方法一节的理论草稿）

**代码仓库：** https://github.com/snode11/leaflab （私有），分支 `main`。方法与实验设计见[研究方案](../../current/新研究方案.md)“十视角阶段：逐视角监督与可靠性加权”一节，冻结取值见 [冻结配置 v0](RAVD冻结配置v0.md)。

**这一节想说清三件事。** 第一，给每个裁剪的蒸馏损失乘一个权重，到底改变了学生学什么，什么时候根本不起作用。第二，权重用“折外头”打分和用“正式头”打分，差在哪里。第三，按“教师认不认整图标签”来加权，会顺带压低哪部分教师知识。

**这一节不说的事。** 理论不保证学生精度会提高，也不证明交叉拟合一定有益。精度结论只来自冻结测试。下面每条结论都写明它在什么条件下成立；凡是近似或风格化模型，都单独标出。

## 0. 记号

- 训练图 $i=1,\dots,n$，标签 $y_i$。视角 $j=0$ 是全景，$j=1,\dots,9$ 是九个局部裁剪。
- 教师特征：$\phi_i$ 是中心裁剪全局特征，线性头就在它上面训练；$x_{ij}$ 是第 $j$ 个裁剪的特征。
- 线性头 $\theta=(W,b)$。正式头和五个折外头都最小化“平均交叉熵 $+\ \frac\lambda2\lVert W\rVert^2$”，只惩罚 $W$（`teacher.fit_linear_head`）。正式头 $\theta_F$ 用全部训练图；第 $k$ 个折外头 $\theta_{-k}$ 不用第 $k$ 折。
- 评分：$s_\theta(x,y;\tau)=\log\operatorname{softmax}(z_\theta(x)/\tau)_y$，即这个头在温度 $\tau$ 下给真类的对数概率；$r=e^{s}$。RAVD 用折外头打分：$r_{ij}=\exp s_{\theta_{-k(i)}}(x_{ij},y_i;\tau_{k(i)})$。
- 权重：$w_{ij}=r_{ij}^\gamma/\operatorname{mean}(r^\gamma)$，分母是全部训练裁剪的平均，所以权重平均为 1。全景权重固定为 1。
- 学生：$p_{ij}=\operatorname{softmax}(s_{ij}/T)$；教师目标 $q_{ij}=\operatorname{softmax}(t_{ij}/T)$ 来自正式头。B 组对九个局部一视同仁，B_w 组乘 $w_{ij}$。

## 1. 加权到底改了什么

**命题 1（加权 = 换一个裁剪分布来蒸馏）.** 把全部训练裁剪看成一个池子，令 $\pi_\gamma(i,j)\propto r_{ij}^\gamma$。则加权后的局部蒸馏损失等于池子大小乘以“按 $\pi_\gamma$ 抽裁剪时的平均 KL”：
$$\sum_{i}\sum_{j\ge1}w_{ij}\,\mathrm{KL}(q_{ij}\Vert p_{ij})=9n\;\mathbb E_{(i,j)\sim\pi_\gamma}\big[\mathrm{KL}(q_{ij}\Vert p_{ij})\big].$$
$\gamma=0$ 就是 B；$\gamma$ 越大，越集中在高分裁剪上。所以 $\gamma$ 管“偏向高分裁剪的程度”，温度 $\tau$ 只负责让分数成为校准过的概率，两者分工不同。

*证明.* 权重平均为 1，故 $w_{ij}=9n\,\pi_\gamma(i,j)$。∎

**命题 2（权重什么时候不起作用）.** 设学生对一个裁剪能看到的信息是 $Z$（例如它的特征表示），并且对每个 $Z$ 可以自由给出一个类别分布。在 $(Z,Q,W)$ 的联合分布上（$Q$ 是正式头给的目标分布，$W>0$ 是权重），若 $0<\mathbb E[W\mid Z]<\infty$，则加权局部蒸馏的最优预测是
$$p_W^*(Z)=\frac{\mathbb E[WQ\mid Z]}{\mathbb E[W\mid Z]},\qquad p_W^*(Z)-p_1^*(Z)=\frac{\operatorname{Cov}(W,Q\mid Z)}{\mathbb E[W\mid Z]},$$
其中 $p_1^*(Z)=\mathbb E[Q\mid Z]$ 是不加权的最优预测。

*证明.* 对固定 $Z$，$\mathbb E[W\,\mathrm{KL}(Q\Vert p)\mid Z]$ 与 $p$ 有关的部分是 $-\sum_c\mathbb E[WQ_c\mid Z]\log p_c$，即以 $\mathbb E[WQ\mid Z]/\mathbb E[W\mid Z]$ 为目标的交叉熵，最小点就是这个目标。∎

**白话.** 权重只有在“学生看起来一样的裁剪，教师却给出不同目标，而且权重和这些目标有关联”时才改变学生该学的东西。如果每个裁剪在学生眼里都独一无二、学生又能逐个记住，那么任何正权重的最优解都一样：照抄教师。实际中权重起作用要靠三条路：学生参数共享（九个裁剪共用骨干和细节分类器）、容量有限，以及和标签损失 $G$ 的相互牵制。

**加权也可能有害（反例）.** 在同一个 $Z$ 下，设真实首类概率是 $1/2$。两组裁剪占比 $3/4$、$1/4$，教师给首类的概率分别是 $3/5$、$1/5$。不加权时最优预测是 $3/4\cdot3/5+1/4\cdot1/5=1/2$，正好等于真值。若给离真值更近的第一组权重 2、第二组权重 1，最优预测变成 $19/35$，标签交叉熵反而变差（附录核对）。原因是两组教师的偏差本来互相抵消，加权打破了这种抵消。这是代数反例，不代表鸟类数据上会发生。

**加权确实有益的一个充分条件（附录）.** 在同一个 $Z$ 下，事先按与分数和结果无关的规则把裁剪分成两组；第 1 组平均权重更高；两组内部权重与教师目标不相关。此时加权目标是“原来的混合目标”与“第 1 组教师均值”之间的凸组合。只要第 1 组均值相对真实后验的交叉熵比原混合目标更小，加权就让这个 $Z$ 上的交叉熵严格下降。要推广到整体风险，还要控制其他 $Z$ 上的变化。折外分数和部位标注本身并没有保证这些条件成立。

## 2. 换评分头改变了哪些权重

**命题 3(a)（折外分数不含本图的直接拟合）.** 假设：同一重复组的图在同一折；给定全部标签，不同重复组的（图像，裁剪）独立同分布；折号只由标签与图像 ID 的哈希决定。**把 $\lambda$ 和 $\tau_k$ 当作固定值时**，第 $k$ 个折外头只依赖第 $k$ 折以外的数据，因此对第 $k$ 折中的图 $i$，它给图 $i$ 裁剪的分数和“同一个头给同类新图打分”同分布。

**两处弱依赖要写明.** $\lambda$ 是用全部训练图和验证集选出来的；$\tau_k$ 是在第 $k$ 折本身的全局视角上拟合的。两者都只是一个标量，单张图的影响很小，但严格说折外分数并不完全独立于图 $i$。所以论文只说“折外头没有直接用图 $i$ 拟合”，不说“统计独立”。

**命题 3(b)（换头后分数怎么变，精确公式）.** 设第 $k$ 折 $S$ 有 $m$ 张图，两个头用同一个 $\lambda$。在同一温度下比较一个裁剪 $x$ 的真类对数分，$d_x=s_{\theta_F}(x)-s_{\theta_{-k}}(x)$。记 $\bar H$ 为“缩放后的删折目标”$\frac{n-m}{n}J_{-S}$ 在 $\theta_{-k}$ 到 $\theta_F$ 连线上的平均 Hessian，$\bar u_x$ 为同一路径上分数梯度的平均。在去掉“所有类别偏置同加一个常数”这一不可辨识方向后 $\bar H$ 可逆，则
$$d_x=\frac1n\,\bar u_x^{\top}\bar H^{-1}\Big(\sum_{i\in S}\big[-\nabla\ell_i(\theta_F)\big]-m\lambda\nabla R(\theta_F)\Big),\qquad R=\tfrac12\lVert W\rVert^2.$$

*证明.* 缩放删折目标等于全数据目标减去 $\frac1n(\sum_{i\in S}\ell_i+m\lambda R)$。它在 $\theta_{-k}$ 处梯度为零，在 $\theta_F$ 处梯度为 $-\frac1n(\sum_{i\in S}\nabla\ell_i+m\lambda\nabla R)$。由积分形式的中值定理，两点梯度之差等于 $\bar H(\theta_F-\theta_{-k})$；再对分数做同样的路径积分即得。∎

**白话与推论.**
- $d_x$ 由两部分组成：整折 $m$ 张图被正式头“学过”的拉动，以及“正式头的正则相对更弱”带来的修正。后者对训练图和新图都存在，前者只作用在训练图上。
- 同一张图两个裁剪 $j,l$ 的对数权重比，换头前后恰好相差 $\gamma(d_j-d_l)$。全库归一化只能除掉 $d$ 的整体平均，图之间、图之内的差别原样进入权重。合成数据上 $d$ 的方差约一半来自同一张图内部（附录），而整体平均很小，所以换头改变的主要是**图与图之间、同一张图内部的相对高低**，不是整体高低。
- $d_x$ 是两个梯度的内积，可正可负。“难图的裁剪一律被抬分”不是定理，只能作为训练前预测去检验（第 7 节 E1）。
- Wraw 用温度 $\bar\tau$，B_w 用各自的 $\tau_k$。比较两者时，除同温换头的 $d_x$ 外，还要算上换温度的那一部分。

## 3. 重新分配怎样改变学生的梯度

**命题 4（梯度分解，恒等式）.** 在同一个学生状态下，令 $g_{ij}$ 为第 $(i,j)$ 个局部 KL 对学生参数的梯度，$\bar w_i,\bar g_i$ 为同一张图九个局部的平均，$K=9aT^2/10$。对全体训练图平均：
$$\nabla L_{B_w}-\nabla L_{W_m}=K\,\mathbb E_i\operatorname{Cov}_j(w_{ij},g_{ij}),\qquad \nabla L_{W_m}-\nabla L_{B}=K\operatorname{Cov}_i(\bar w_i,\bar g_i).$$
若九循环 $\sigma$ 在全部 $8!$ 个九循环中均匀随机，则 $\mathbb E_\sigma[\nabla L_{B_w}-\nabla L_{W_s}]=\tfrac98(\nabla L_{B_w}-\nabla L_{W_m})$。

*证明.* 第一式：每张图 $\sum_j(w_{ij}-\bar w_i)g_{ij}=9\operatorname{Cov}_j$。第二式用到全库平均权重为 1。第三式：均匀九循环下每个位置等概率收到其他八个位置的权重，期望权重为 $(9\bar w_i-w_{ij})/8$。∎

**白话.**
- B_w 比 Wm 多出来的东西，完全由“同一张图里，权重高的裁剪梯度往哪边”决定。Wm 比 B 多出来的，完全由“哪些图整体权重高”决定。这就是这两个对照各自检验的东西。
- 协方差为正只说明在这个学生状态下加权方向有利，并不解释折外分数为什么能事先选对裁剪。结论只对同一状态下的梯度成立；推广到小步梯度下降要另加步长与光滑性条件，推广到 AdamW 和测试召回率需要实验。
- **单个批次的修正.** 第二式用的是全库平均权重为 1。对一个实际批次 $\mathcal B$，Wm 相对 B 还多出 $K(\mathbb E_{\mathcal B}\bar w_i-1)\mathbb E_{\mathcal B}\bar g_i$，即每一步的梯度尺度会随批次浮动。
- **Ws 的识别力有限.** 在期望上，Ws 只是把 B_w 向 Wm 收缩：B_w 与 Ws 的差是 B_w 与 Wm 之差的 $9/8$ 倍。实际实现按图像 ID 固定一个循环，学生会依赖这组固定配对，9/8 只是同一状态下期望梯度的关系。

**引理 A（图内重新分配的梯度上界）.** 记 $\mathrm{CV}_{\rm 图内}(w)=\sqrt{\mathbb E_i\operatorname{Var}_j(w_{ij})}$（全库平均权重为 1，方差与协方差都按九个局部取总体口径）。则
$$\big\lVert\mathbb E_i\operatorname{Cov}_j(w_{ij},g_{ij})\big\rVert\le\mathrm{CV}_{\rm 图内}(w)\,\sqrt{\mathbb E_i\mathbb E_j\lVert g_{ij}-\bar g_i\rVert^2}.$$

*证明.* 每张图内 $\operatorname{Cov}_j(w_{ij},g_{ij})=\mathbb E_j(w_{ij}-\bar w_i)(g_{ij}-\bar g_i)$，由 Cauchy–Schwarz，其范数不超过 $\sqrt{\operatorname{Var}_j w_{ij}}\sqrt{\mathbb E_j\lVert g_{ij}-\bar g_i\rVert^2}$。对图像平均时先用三角不等式把范数移进期望，再用一次 Cauchy–Schwarz。∎

**白话.** 同一张图九个权重几乎一样时，B_w 相对 Wm 的梯度改动必然很小；Flowers 上 DINOv2 权重表的 $\mathrm{CV}_{\rm 图内}=0.082$（研究方案“训练前诊断”第 2 条）。反过来不成立：图内离散度大只说明权重分得开，不保证权重与梯度相关，更不保证改动有益（命题 2 的反例）。

## 4. 按真类加权会压低哪部分知识

**命题 5（非真类知识的系数）.** 按 DKD 的分解，局部 KL 可以拆成“真类对其余”的二分 KL，加上 $(1-q_{ij,y})$ 倍的“非真类之间相对分布”的 KL。乘上权重后，非真类部分的系数正比于 $w_{ij}(1-q_{ij,y})$。若评分头与目标头相同、温度相同（$r=q_y$），这个系数正比于 $q_y^\gamma(1-q_y)$，在 $q_y=\gamma/(\gamma+1)$ 处最大。

*证明.* DKD 的分解是 KL 的链式法则；对 $q^\gamma(1-q)$ 求导即得极大点。∎

**白话.** 教师对真类越没把握的裁剪，它的分布里关于“像哪些近邻类”的信息越多，而按真类分数加权正好压低这些裁剪。RAVD 的评分头（折外）和目标头（正式）不同，上面的式子只适用于两个因子的乘积，但方向一样。这是方法本身的代价，论文作为局限写明。

**可检验的预测.** 若这项代价在 CUB 上真实存在，B_w 相对 B 应在 CUB 的近邻类之间出现更多混淆。近邻类按教师在验证集上的混淆矩阵事先确定，在冻结测试上和精度一起报告。

**引理 B（$\gamma$ 怎样移动归一化权重）.** 令 $\pi_\gamma(i,j)\propto r_{ij}^\gamma$（遍历训练集的全部局部）。对 $w_{ij}(\gamma)=r_{ij}^\gamma/\operatorname{mean}r^\gamma$，
$$\frac{\partial\log w_{ij}(\gamma)}{\partial\gamma}=\log r_{ij}-\mathbb E_{\pi_\gamma}[\log r].$$

*证明.* $\log w_{ij}=\gamma\log r_{ij}-\log\operatorname{mean}r^\gamma$；第二项对 $\gamma$ 的导数是 $\operatorname{mean}(r^\gamma\log r)/\operatorname{mean}r^\gamma=\mathbb E_{\pi_\gamma}[\log r]$。∎

**白话.** 增大 $\gamma$ 时，凡对数分数低于 $\pi_\gamma$ 加权均值的裁剪，权重一律下降，不区分纯背景与含判别部位、但教师不自信的近邻裁剪。与命题 5 合起来看：同头同温时非真类系数正比于 $q_y^\gamma(1-q_y)$，导数 $q_y^{\gamma-1}(\gamma-(\gamma+1)q_y)$ 在 $q_y<\gamma/(\gamma+1)$ 时为正，即在这一段分数越低，非真类系数越小。

**D-RAVD 与一致性门控.** D-RAVD（[预登记修订](../../../outputs/ravd/frozen/预登记修订_D-RAVD与B_oof_w.md)第 2 节）把命题 5 的两部分分开门控：真类部分乘折外真类权重，非真类部分乘 $\beta_{\rm nc}$ 与折外全景–局部一致性权重（全库归一化的 $\exp(-\gamma_{\rm js}\mathrm{JS}(\tilde q_{ij},\tilde q_{i0}))$），并保留系数 $(1-q_{ij,y})$，所以两张表相同且 $\beta_{\rm nc}=1$ 时恒等于 B_w。一致性门控能否保住近邻知识，取决于近邻裁剪的分布形态，不是定理。玩具例：$C=200$，全景分布为真类 0.90、两个近邻类各 0.04、其余均分，自然对数，取 $\gamma_{\rm js}=4$ 示意（实际表的 $\gamma_{\rm js}$ 按变异系数匹配求出，见权重表 `index.json`）。

| 局部分布（玩具） | $q_y$ | $\mathrm{JS}$ | $e^{-4\,\mathrm{JS}}$ |
|---|---:|---:|---:|
| A 近邻部位，真类与两个近邻类各 0.33 | 0.330 | 0.199 | 0.451 |
| B 近邻部位，教师更偏向一个近邻类（0.80，真类 0.10，另一近邻 0.08） | 0.100 | 0.398 | 0.203 |
| C 背景，200 类均匀 | 0.005 | 0.613 | 0.086 |
| D 背景，自信地判成另一类（0.70） | 0.002 | 0.643 | 0.076 |

A 型的一致性权重明显高于背景，B 型不到 A 型的一半，介于 A 型与背景之间。所以只写成可检验的预测：若 D-RAVD 有效，它相对 B_w 应减少事先锁定的近邻类对之间的混淆，在冻结测试上与 B、B_w 一起报告。

## 5. 附录级结论

**近可分时样本内分数两极化.** 设训练全局特征能被某个线性分类器严格分开。
1. $\lambda\to0$ 时，正式头在每张训练图上的真类概率都趋于 1。*证明：* 把分开数据的分类器放大 $c$ 倍，平均交叉熵趋于 0，惩罚项 $\frac\lambda2c^2\lVert W^\star\rVert^2$ 在 $\lambda\to0$ 时趋于 0；所以最优点的平均交叉熵趋于 0，每张图的交叉熵不超过总和，也趋于 0。∎
2. 若进一步参数方向收敛（Rosset、Zhu、Hastie 的间隔最大化结论；多类情形的确切条件待核对原文），在固定温度下裁剪分数趋于 0 或 1，连续加权退化成 FerKD 式的硬筛选。

折外头用同一个 $\lambda$，同样可能饱和；实际的温度校准会改变分数的相对尺度。所以 Wraw 的权重离散程度无法事先断定，Wraw 与 B_w 要在相同离散程度下比较（冻结配置 v0 第 5 节）。正式头是否处在这一区间，由第 7 节 E2 实测。

**逆方差加权（风格化模型）.** 若每个裁剪给待学量一个独立、无偏、方差为 $\sigma_{ij}^2$ 的带噪目标，归一化权重 $v$（和为 1）的估计方差比最优的逆方差权重 $v^*\propto\sigma^{-2}$ 多出 $\sum\sigma_{ij}^2(v_{ij}-v^*_{ij})^2$。均匀权重的方差是最优的 $\overline{\sigma^2}\cdot\overline{\sigma^{-2}}$ 倍。排序完全正确但过度集中的权重，可能比均匀权重还差（附录给出一例）。这个模型要求共同均值、独立无偏噪声和固定权重，只用来说明“降权有可能提高效率，也可能过头”，不用来预测精度。

## 6. 命题与对照的对应

| 结论 | 说的是什么 | 检验它的比较或诊断 |
|---|---|---|
| 命题 1 | $\gamma$ 控制偏向高分裁剪的程度 | B_w − B；$\gamma$ 网格在开发集上的走势 |
| 命题 2 | 权重只在“同 $Z$ 不同目标且与权重相关”时改变最优解 | B_w − B 的大小；反例说明其可为负 |
| 命题 3 | 换评分头主要改变图内排序 | B_w − Wraw（相同离散程度）；E1 |
| 命题 4 | 图内与图间重新分配各自的梯度来源 | B_w − Wm、Wm − B、B_w − Ws |
| 引理 A | 图内离散度限制 B_w 相对 Wm 的梯度改动 | 各数据集的 $\mathrm{CV}_{\rm 图内}$ 与 B_w − Wm |
| 命题 5、引理 B | 按真类加权压低非真类知识；$\gamma$ 越大，低分裁剪降得越多 | 近邻类混淆的变化；$\gamma$ 网格的走势 |
| D-RAVD | 非真类部分改用一致性门控 | D-RAVD − B_w、D-RAVD − D_same；近邻类混淆 |
| 折外分数的角色 | 折外预测当权重，而不是当目标 | B_w − B_oof（B_oof：目标改用折外头、权重为 1）；B_oof,w 补齐 2×2 |
| 附录 | 样本内分数两极化 | E2；Wraw 匹配到的 $\gamma$ 与可达性 |

## 7. 训练前可检验的预测（不训练学生）

都在服务器的教师缓存上计算，在任何学生训练之前写入诊断。五个教师 / 数据集组合的实测结果见[训练前诊断 E1–E3](../../../outputs/ravd/analysis/训练前诊断E1-E3.md)。

- **E1（换头带来的分数变化）.** 训练裁剪：$D^{\rm tr}_{ij}=s_{\theta_F}(x_{ij},y_i;\tau_{k(i)})-s_{\theta_{-k(i)}}(x_{ij},y_i;\tau_{k(i)})$。验证裁剪：对每个折外头 $k$ 算同样的差 $D^{\rm val}_{ij,k}$。两个头都没见过验证图，所以 $D^{\rm val}$ 只含“训练量和正则不同”的部分；$D^{\rm tr}$ 与 $D^{\rm val}$ 分布之差，估计的就是“正式头学过这张图”带来的部分，不依赖任何近似。报告两组分布、$D^{\rm tr}$ 去掉全库均值后的离散、图内与图间离散，以及 $D^{\rm tr}$ 图均值与样本内残差 $1-p_{\theta_F}(y_i\mid\phi_i)$ 的 Spearman 相关。
- **E2（饱和）.** 正式头的 $\lVert W\rVert$、训练全局视角上的样本内精度与平均交叉熵、训练裁剪样本内分数（温度 $\bar\tau$）落在 $(0.01,0.99)$ 之外的比例，以及折外分数的同一比例。
- **E3（分数能否反映目标质量）.** 在验证图的裁剪上用五个折外头打分，取平均真类概率 $r^{\rm val}$，分成十个等频组。主要证据是每组的教师裁剪级 top-1 正确率：若分数有意义，它应随 $r^{\rm val}$ 单调上升。每组内五个折外头之间的平均 JS 散度只描述打分的稳定性，不代表正确性，因为几个头可能一致地犯错。第二教师缓存可用后，加报两个教师在每组上的一致率。

## 8. 范围与局限

- 命题 1、2、3(b)、4、5 和附录第 1 条是精确结论；命题 3(a) 在把 $\lambda,\tau_k$ 当作固定值时成立；附录第 2 条依赖待核对的方向收敛结论；逆方差加权是风格化模型。正文按这一区分措辞。
- 理论说明权重如何改变学生的目标与梯度，不保证精度提升，也不说明折外分数为什么能事先选对裁剪；后者只能靠 E1–E3 和受控对照给出证据。
- 理论不主张双头分工在一般意义上占优，也不主张 D-RAVD 严格改进 B_w：B_w 与 B_oof 依赖同一套用五分之四数据拟合的折外头，目标函数值之差也推不出学生解或测试召回率之差。两者由 B_oof,w 构成的 2×2 与 D − D_same 实测回答。
- 引理 A、B 是精确结论；引理 A 是必要条件式的上界，不给出下界。
- 折外头比正式头弱（训练量约为五分之四）。折外分数反映的是这个较弱头的判断，与正式头的能力差由 E1 和折外头—正式头的验证精度差一起报告。

## 9. 与已有工作的关系

- **交叉拟合用于蒸馏：** Dao、Kamath、Syrgkanis、Mackey（arXiv 2104.09732）把数据分成若干折，每折的教师只在折外数据上训练，学生直接用折外教师概率作蒸馏目标，另加一项残差修正；理论上去掉了误差界对教师复杂度的依赖。实验是表格数据和 CIFAR-10，按样本切折，没有裁剪，也没有按置信度给损失加权。RAVD 中折外预测的角色不同：目标始终来自正式头，折外头只决定每个裁剪损失的系数。两种做法在同一缓存上直接比较（B_oof；同时换目标与权重的 B_oof,w 补齐 2×2），论文不主张哪种分工在一般意义上更好。
- **用折外预测评估数据质量：** Confident Learning（Northcutt、Jiang、Chuang，JAIR 2021）用 K 折样本外概率找标签错误；Double/Debiased ML（Chernozhukov 等，2018）用交叉拟合去除过拟合偏差。
- **影响分析：** 命题 3(b) 是删折情形下的精确影响公式，与 Pregibon（1981）的逻辑回归诊断和 Koh & Liang（ICML 2017）的影响函数同源。
- **知识分解：** 命题 5 用的是 DKD（Zhao 等，CVPR 2022）对 KL 的真类 / 非真类分解。
- **样本加权：** 命题 1 把逐视角权重写成裁剪分布的指数倾斜，与重要性加权、WSLD 的样本权重同属一类；RAVD 的权重在训练前固定，与学生无关。

## 附录　合成数据核对

用 `teacher.fit_linear_head`（与正式头相同的目标函数）在合成数据上核对：命题 3(b) 的整折精确公式（同一个 $\lambda$ 删去整折重拟合）、命题 4 的两个恒等式与 9/8 关系（枚举全部 40,320 个九循环）、第 1 节反例、命题 5 的极大点、附录的两极化与超额方差公式、引理 A 的上界（随机情形与取等情形）、引理 B 的导数（中心差分）。数据为合成，只核对推导，不是实验结果。在仓库根目录运行 `.venv/bin/python <脚本>`（Python 3.11）。

<details>
<summary>核对脚本与输出（Python / NumPy / SciPy）</summary>

```python
import sys
from fractions import Fraction
from itertools import permutations
import numpy as np
from scipy.special import log_softmax, softmax
from scipy.stats import spearmanr

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else ".")
from experiments.ravd.teacher import fit_linear_head  # mean NLL + (lam/2)||W||^2, bias unpenalised

rng = np.random.default_rng(20261202)


def make(n, d, C, noise):
    """Global features phi_i; nine crops mix phi_i with background noise at random strength."""
    y = rng.integers(0, C, n)
    phi = 1.5 * rng.normal(size=(C, d))[y] + noise * rng.normal(size=(n, d))
    a = rng.uniform(0.1, 0.95, size=(n, 9, 1))
    return phi, a * phi[:, None] + (1 - a) * noise * rng.normal(size=(n, 9, d)), y


def flat(W, b):
    return np.concatenate([W, b[:, None]], 1).ravel()


def log_score(theta, C, x, y):
    M = theta.reshape(C, -1)
    lp = log_softmax(x @ M[:, :-1].T + M[:, -1], axis=-1)
    return np.take_along_axis(lp, np.broadcast_to(y[:, None, None], lp.shape[:-1] + (1,)), -1)[..., 0]


def score_grad(theta, C, x, y):
    """Gradient of log softmax(z(x))[y] with respect to the flattened (W, b)."""
    M = theta.reshape(C, -1)
    p = softmax(x @ M[:, :-1].T + M[:, -1], axis=-1)
    return np.kron(np.eye(C)[y] - p, np.r_[x, 1.0])


def hessian(theta, C, phi, n_scale, lam_scale):
    """Hessian of (1/n_scale) sum_rows NLL + lam_scale/2 ||W||^2."""
    M = theta.reshape(C, -1)
    P = softmax(phi @ M[:, :-1].T + M[:, -1], axis=1)
    F = np.hstack([phi, np.ones((len(phi), 1))])
    H = sum(np.kron(np.diag(p) - np.outer(p, p), np.outer(f, f)) for p, f in zip(P, F)) / n_scale
    return H + lam_scale * np.kron(np.eye(C), np.diag(np.r_[np.ones(phi.shape[1]), 0.0]))


# 1. Whole-fold refit: exact path formula vs refits with the same lambda
n, d, C, lam, K = 300, 8, 4, 1e-2, 5
phi, x, y = make(n, d, C, noise=1.6)
folds = rng.permutation(np.arange(n) % K)
S = folds == 0
m = int(S.sum())
WF, bF, _ = fit_linear_head(phi, y, C, lam)
Wm, bm, _ = fit_linear_head(phi[~S], y[~S], C, lam)
tF, tm = flat(WF, bF), flat(Wm, bm)
d_exact = log_score(tF, C, x[S], y[S]) - log_score(tm, C, x[S], y[S])
nodes, wts = np.polynomial.legendre.leggauss(16)
path = [tm + (u + 1) / 2 * (tF - tm) for u in nodes]
Hbar = sum(w / 2 * hessian(t, C, phi[~S], n, lam * (n - m) / n) for w, t in zip(wts, path))
gF = sum(score_grad(tF, C, phi[i], y[i]) for i in np.flatnonzero(S))
reg = lam * np.kron(np.eye(C), np.diag(np.r_[np.ones(d), 0.0])) @ tF
step = np.linalg.lstsq(Hbar, (gF - m * reg) / n, rcond=None)[0]
d_formula = np.zeros_like(d_exact)
for a, i in enumerate(np.flatnonzero(S)):
    for j in range(9):
        u = sum(w / 2 * score_grad(t, C, x[i, j], y[i]) for w, t in zip(wts, path))
        d_formula[a, j] = u @ step
P_F = softmax(phi[S] @ WF.T + bF, 1)
resid = 1 - P_F[np.arange(m), y[S]]
print(f"fold refit: max |exact - formula| = {np.abs(d_exact - d_formula).max():.2e}, "
      f"max |d| = {np.abs(d_exact).max():.3f}")
print(f"fold refit: mean d = {d_exact.mean():.4f}, sd after removing the mean = {d_exact.std():.4f}, "
      f"within-image share of variance = {d_exact.var(1).mean() / d_exact.var():.3f}")
print(f"fold refit: Spearman(image-mean d, in-sample residual) = {spearmanr(d_exact.mean(1), resid)[0]:.3f}")

# 2. Gradient decomposition and the 9/8 relation (exact enumeration of all 9-cycles)
N, D = 40, 6
w = rng.gamma(2.0, 0.5, size=(N, 9))
w /= w.mean()
g = rng.normal(size=(N, 9, D))
grad = {"Bw": (w[..., None] * g).mean((0, 1)),
        "Wm": (w.mean(1, keepdims=True)[..., None] * g).mean((0, 1)),
        "B": g.mean((0, 1))}
wc, gc = w - w.mean(1, keepdims=True), g - g.mean(1, keepdims=True)
cov_within = (wc[..., None] * gc).mean((0, 1))
wbar, gbar = w.mean(1), g.mean(1)
cov_between = ((wbar - wbar.mean())[:, None] * (gbar - gbar.mean(0))).mean(0)
print(f"identity Bw - Wm = E_i Cov_j: max err = {np.abs(grad['Bw'] - grad['Wm'] - cov_within).max():.1e}")
print(f"identity Wm - B = Cov_i: max err = {np.abs(grad['Wm'] - grad['B'] - cov_between).max():.1e}")
cycles = []
for rest in permutations(range(1, 9)):
    order = (0,) + rest
    sigma = np.empty(9, dtype=int)
    sigma[list(order)] = np.roll(order, -1)
    cycles.append(sigma)
cycles = np.array(cycles)
Ws_mean = np.mean([(w[:, s][..., None] * g).mean((0, 1)) for s in cycles], axis=0)
print(f"9-cycles enumerated = {len(cycles)}, max |E[Bw - Ws] - 9/8 (Bw - Wm)| = "
      f"{np.abs(grad['Bw'] - Ws_mean - 9 / 8 * (grad['Bw'] - grad['Wm'])).max():.1e}")

# 3. Counterexample: weighting the closer group breaks bias cancellation
groups, means, true = [Fraction(3, 4), Fraction(1, 4)], [Fraction(3, 5), Fraction(1, 5)], 0.5
uniform = sum(p * q for p, q in zip(groups, means))
weighted = (2 * groups[0] * means[0] + groups[1] * means[1]) / (2 * groups[0] + groups[1])


def ce(eta, q):
    return -(eta * np.log(float(q)) + (1 - eta) * np.log(1 - float(q)))


print(f"counterexample: uniform target = {uniform}, weighted target = {weighted}, "
      f"CE uniform = {ce(true, uniform):.4f}, CE weighted = {ce(true, weighted):.4f}")

# 4. Non-target KL coefficient q^gamma (1 - q) peaks at gamma / (gamma + 1)
q = np.linspace(1e-4, 1 - 1e-4, 200001)
print("NCKD coefficient argmax:", ", ".join(
    f"gamma={gm:g}: {q[np.argmax(q ** gm * (1 - q))]:.4f} (gamma/(gamma+1) = {gm / (gm + 1):.4f})"
    for gm in (0.5, 1, 2)))

# 5. In-sample scores at fixed temperature as lambda -> 0 on separable data
n, d, C = 120, 30, 4
phi, x, y = make(n, d, C, noise=0.8)
for lam in (1e-1, 1e-2, 1e-3, 1e-4, 1e-6):
    W, b, _ = fit_linear_head(phi, y, C, lam)
    r_crop = np.exp(log_score(flat(W, b), C, x, y))
    r_global = np.exp(log_score(flat(W, b), C, phi[:, None], y))
    print(f"separable lambda={lam:g}: min in-sample global r = {r_global.min():.4f}, "
          f"share of crop r in (0.01, 0.99) = {((r_crop > 0.01) & (r_crop < 0.99)).mean():.3f}")

# 6. Excess variance of normalised weights v relative to inverse-variance weights v*
s2 = rng.gamma(0.8, 1.0, 2000) + 0.05
v_star = (1 / s2) / (1 / s2).sum()
for name, v in (("uniform", np.full(s2.size, 1 / s2.size)),
                ("same order, power 6", (1 / s2) ** 6 / ((1 / s2) ** 6).sum())):
    excess = (s2 * v ** 2).sum() - (s2 * v_star ** 2).sum()
    print(f"excess variance {name}: direct = {excess:.6f}, formula = {(s2 * (v - v_star) ** 2).sum():.6f}, "
          f"ratio to optimum = {(s2 * v ** 2).sum() / (s2 * v_star ** 2).sum():.3f}")

# 7. Lemma A: ||E_i Cov_j(w, g)|| <= CV_within(w) * sqrt(E_i E_j ||g - g_bar||^2), equality when aligned
def lemma_a(w, g):
    wc = w - w.mean(1, keepdims=True)
    gc = g - g.mean(1, keepdims=True)
    lhs = np.linalg.norm((wc[..., None] * gc).mean(1).mean(0))
    rhs = np.sqrt((wc ** 2).mean()) * np.sqrt((gc ** 2).sum(-1).mean())
    return lhs, rhs

ratios = []
for _ in range(200):
    w = rng.gamma(rng.uniform(0.3, 5), size=(50, 9))
    w /= w.mean()
    g = rng.normal(size=(50, 9, 7)) + rng.uniform(0, 3) * w[..., None] * rng.normal(size=7)
    lhs, rhs = lemma_a(w, g)
    ratios.append(lhs / rhs)
u = rng.normal(size=7)
w = rng.gamma(2.0, size=(50, 9))
w /= w.mean()
lhs, rhs = lemma_a(w, 3.0 * (w - w.mean(1, keepdims=True))[..., None] * u + rng.normal(size=(50, 1, 7)))
print(f"lemma A: max lhs/rhs over 200 random cases = {max(ratios):.4f}; aligned case lhs/rhs = {lhs / rhs:.12f}")

# 8. Lemma B: d log w_ij / d gamma = log r_ij - E_{pi_gamma}[log r], central differences
r = rng.beta(0.7, 0.9, size=(300, 9)).clip(1e-6, 1)
for gamma in (0.5, 1.0, 2.0):
    h = 1e-5
    logw = lambda gm: gm * np.log(r) - np.log((r ** gm).mean())
    numeric = (logw(gamma + h) - logw(gamma - h)) / (2 * h)
    pi = r ** gamma / (r ** gamma).sum()
    exact = np.log(r) - (pi * np.log(r)).sum()
    print(f"lemma B gamma={gamma:g}: max |finite difference - formula| = {np.abs(numeric - exact).max():.1e}, "
          f"share of crops whose weight falls = {(exact < 0).mean():.3f}")
```

输出：

```text
fold refit: max |exact - formula| = 5.33e-05, max |d| = 1.492
fold refit: mean d = 0.0148, sd after removing the mean = 0.2671, within-image share of variance = 0.479
fold refit: Spearman(image-mean d, in-sample residual) = 0.635
identity Bw - Wm = E_i Cov_j: max err = 8.2e-17
identity Wm - B = Cov_i: max err = 1.0e-16
9-cycles enumerated = 40320, max |E[Bw - Ws] - 9/8 (Bw - Wm)| = 4.2e-16
counterexample: uniform target = 1/2, weighted target = 19/35, CE uniform = 0.6931, CE weighted = 0.6968
NCKD coefficient argmax: gamma=0.5: 0.3333 (gamma/(gamma+1) = 0.3333), gamma=1: 0.5000 (gamma/(gamma+1) = 0.5000), gamma=2: 0.6667 (gamma/(gamma+1) = 0.6667)
separable lambda=0.1: min in-sample global r = 0.8694, share of crop r in (0.01, 0.99) = 1.000
separable lambda=0.01: min in-sample global r = 0.9669, share of crop r in (0.01, 0.99) = 0.884
separable lambda=0.001: min in-sample global r = 0.9936, share of crop r in (0.01, 0.99) = 0.650
separable lambda=0.0001: min in-sample global r = 0.9990, share of crop r in (0.01, 0.99) = 0.495
separable lambda=1e-06: min in-sample global r = 1.0000, share of crop r in (0.01, 0.99) = 0.329
excess variance uniform: direct = 0.000277, formula = 0.000277, ratio to optimum = 2.955
excess variance same order, power 6: direct = 0.000474, formula = 0.000474, ratio to optimum = 4.341
lemma A: max lhs/rhs over 200 random cases = 0.9883; aligned case lhs/rhs = 1.000000000000
lemma B gamma=0.5: max |finite difference - formula| = 6.3e-11, share of crops whose weight falls = 0.549
lemma B gamma=1: max |finite difference - formula| = 5.7e-11, share of crops whose weight falls = 0.646
lemma B gamma=2: max |finite difference - formula| = 2.4e-10, share of crops whose weight falls = 0.756
```

</details>
