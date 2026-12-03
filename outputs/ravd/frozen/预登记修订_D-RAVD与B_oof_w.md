# 预先登记修订：D-RAVD 与 B_oof,w

本文件在冻结配置 v0（[RAVD_CONFIG_V0.md](../../../docs/research/RAVD_CONFIG_V0.md)）与 [expectations.md](expectations.md) 之上增加两组作业及其选择规则，写于 2026-12-03，在任何 CUB 学生结果回传之前。下列规则与 v0 同等效力，不因结果改动。时间证据以本文件所在 git 提交推送到 GitHub 的时间为准。

**写作时可见的信息：** 与 expectations.md 第 3–8 行相同；另加教师回传中的 120 张权重表摘要（`outputs/ravd/returns/20261203_教师缓存_GPU/weights*/index.json`）。本地没有 `outputs/ravd/returns/20261203_CUB开发/`，写作者没有看过任何 CUB 学生的训练或验证结果。

**无条件执行。** 两组作业不论 B_w 是否通过开发门槛都运行，结果都报告。

## 1. B_oof,w：补齐“目标来源 × 权重”的 2×2

| | 均匀权重 | 折外权重 |
|---|---|---|
| 正式头目标 $Q_F$ | B | B_w |
| 折外头目标 $Q_{\rm OOF}$ | B_oof | **B_oof,w** |

- 定义：`method = weighted`，十个视角的逐视角目标改用折外头 logits（`oof_view_logits.npz`，T = 4，与 B_oof 相同），权重表为第 2 步选定的 B_w 表，系数 a 为第 1 步选定值；$G$ 中的中心裁剪全局目标不变。
- 单配置 × 种子 17、29、43，放在第 3 步，与 Wraw 等对照同时排队。
- 报告 $B_{{\rm oof},w}-B_w$（固定折外权重时换目标来源）、$B_{{\rm oof},w}-B_{\rm oof}$（固定折外目标时加权）与交互项 $(B_w-B)-(B_{{\rm oof},w}-B_{\rm oof})$。三项均为支持性分析，不进入主要比较家族。

## 2. D-RAVD：真类与非真类部分分别门控

### 2.1 定义

记正式头目标 $q_{ij}=\mathrm{softmax}(t_{ij}/T)$、学生 $p_{ij}=\mathrm{softmax}(s_{ij}/T)$，$y_i$ 为整图标签，T = 4。按 DKD 的链式分解：
$$\mathrm{KL}(q_{ij}\|p_{ij})=\underbrace{\mathrm{KL}(b^q_{ij}\|b^p_{ij})}_{\mathrm{TC}_{ij}}+(1-q_{ij,y_i})\underbrace{\mathrm{KL}(\hat q_{ij}\|\hat p_{ij})}_{\mathrm{NC}_{ij}},$$
其中 $b^q=(q_y,1-q_y)$，$\hat q=q_{\neg y}/(1-q_y)$（学生同理）。D-RAVD 的逐视角项为
$$V^{\rm D}=\frac{T^2}{10}\cdot\frac1B\sum_i\Big[\mathrm{KL}(q_{i0}\|p_{i0})+\sum_{j=1}^9\Big(w^{\rm tc}_{ij}\,\mathrm{TC}_{ij}+\beta_{\rm nc}\,w^{\rm nc}_{ij}\,(1-q_{ij,y_i})\,\mathrm{NC}_{ij}\Big)\Big],$$
总目标 $G+a\,V^{\rm D}$，全景项权重固定为 1。

- 与 DKD 基线不同，非真类部分保留系数 $(1-q_{ij,y_i})$，因此 $w^{\rm tc}=w^{\rm nc}=w$、$\beta_{\rm nc}=1$ 时 $V^{\rm D}$ 与 $B_w$ 的逐视角项恒等；$w\equiv1$ 时与 B 恒等。
- $w^{\rm tc}$：折外真类概率表 `bw_tc_g1.npz`（γ = 1）。
- $w^{\rm nc}$：折外全景–局部一致性表 `js_match_g*.npz`，即 $\exp(-\gamma_{\rm js}\,\mathrm{JS}(\tilde q_{ij},\tilde q_{i0}))$ 全库归一化，$\tilde q$ 为折外头在各自温度 $\tau_k$ 下的分布，$\gamma_{\rm js}$ 按变异系数匹配到同名 γ 的真类表（见权重表 `index.json`）。
- 两张表都已在教师回传中生成，不需要新的教师计算。

### 2.2 网格与顺序（4 配置 × 种子 17、29、43 = 12 次）

| 顺序 | 标签 | $w^{\rm tc}$ | $w^{\rm nc}$ | $\beta_{\rm nc}$ |
|---|---|---|---|---|
| 1 | `dravd_js1_b1` | `bw_tc_g1` | `js_match_g1` | 1 |
| 2 | `dravd_js0.5_b1` | `bw_tc_g1` | `js_match_g0.5` | 1 |
| 3 | `dravd_js1_b2` | `bw_tc_g1` | `js_match_g1` | 2 |
| 4 | `dravd_js0.5_b2` | `bw_tc_g1` | `js_match_g0.5` | 2 |

- 顺序依据：$\beta_{\rm nc}=1$ 时与 B_w 的总量级相同，放在前面；`js_match_g1` 与 $w^{\rm tc}$ 离散程度相同，排在较平缓的 `js_match_g0.5` 之前。
- $w^{\rm tc}$ 固定为 γ = 1（研究方案“γ = 1 优先”），使 D-RAVD 不依赖第 2 步 B_w 的选择结果，可以和第 2 步同时排队。
- 系数 a 为第 1 步选定值。阶段名 `D_ravd`，由 `selection.py` 按冻结配置 v0 第 1 节同样的规则选出一个配置。

### 2.3 机制对照 D_same（第 3 步）

把选定 D-RAVD 配置的 $w^{\rm nc}$ 换成 $w^{\rm tc}$（`bw_tc_g1`），其余不变。$\mathrm{D}-\mathrm{D_{same}}$ 只差“非真类部分用哪张门控表”。

- 选定 $\beta_{\rm nc}=1$ 时，D_same 与第 2 步的 B_w 候选 `bw_tc_g1` 恒等，直接复用那 3 次拟合，不另跑。
- 选定 $\beta_{\rm nc}=2$ 时，另跑 3 次。

## 3. 最终候选与开发门槛

- **最终候选：** 新增选择阶段 `final`，候选顺序为 [选定的 B_w, 选定的 D-RAVD]，由 `selection.py` 按同一规则选择：D-RAVD 的三种子均值超过 B_w，且差值不小于配对图像抽样标准误时才选 D-RAVD，否则选 B_w。
- **开发门槛：** 对最终候选计算“最终候选 − B”，门槛不变（三种子均值至少 +0.5 pp、至少两个种子为正，同时参考 NLL、翻转数和标准误）。B_w − B 无论最终候选是谁都单独报告。不过门槛时，按执行规划转向分析型稿件，复现与第二教师照常进行。
- **说明：** 开发门槛现在有两个候选，验证集上的估计因此偏乐观；它只决定是否继续，正式结论仍只来自锁定测试。

## 4. 对确认、复现与主要比较家族的影响

- **第一层新增：** B_oof,w 与选定的 D-RAVD（选定 $\beta_{\rm nc}=2$ 时另加 D_same）。它们随第一层进入 CUB × MobileNet 五种子确认，以及 Aircraft × MobileNet、CUB × ResNet-18 复现，沿用 CUB 选定的配置，不重新调参。
- **第二教师：** 最终候选为 D-RAVD 时，在 A、B、B_w、FerKD 式之外加 D-RAVD。
- **主要比较家族：** 最终候选为 D-RAVD 时，家族加入“D-RAVD − B_w”，其余各项不变（“最终候选 − FerKD 式”“最终候选 − 最强同信息基线”中的最终候选随之为 D-RAVD）。最终候选为 B_w 时，D-RAVD − B_w 作支持性分析。
- **近邻类混淆：** 理论稿命题 5 的近邻类混淆检验在冻结测试上同时报告 B、B_w 与 D-RAVD。

## 5. 作业量

| 内容 | 次数 |
|---|---:|
| D-RAVD（第 2 步） | 12 |
| B_oof,w（第 3 步） | 3 |
| D_same（第 3 步，仅 $\beta_{\rm nc}=2$） | 0 或 3 |
| **CUB 开发合计** | **105 或 108**（v0 为 90） |

## 6. 追加预期

写作条件同上。编号接 expectations.md。

7. **D-RAVD − B（选定配置，三种子均值）** 落在 $[-0.5,+0.5]$ pp 内。依据与预测 1 相同：DINOv2 在 CUB 上很强，多数裁剪真类概率集中在高端，门控的有效变化有限。若均值 ≥ +0.5 pp 且至少两个种子为正，本预测不成立。
8. **最终候选为 B_w。** 依据：在预测 1、7 成立时，D-RAVD 与 B_w 之差难以超过配对标准误。若 `final` 阶段选中 D-RAVD，本预测不成立。
9. **B_oof,w ≤ B_w（三种子均值）。** 依据与预测 4 相同：折外头只用五分之四训练图，作为逐视角目标弱于正式头。若 B_oof,w 的三种子均值高于 B_w，本预测不成立。
10. **B_oof,w 与 B_oof：** 不作方向预测。

结果回传后，与 expectations.md 一起逐条标注“符合 / 不符合 / 无法判断”，原文不改。
