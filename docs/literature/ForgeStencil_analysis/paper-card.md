# ForgeStencil：论文与公开实现分析

> Source coverage: Full paper，含正文与附录 A–E；未取得正文指向的所有原始测量文件。
> Extraction confidence: Mixed；全文及页码可靠，自动图表识别漏检，人工补全图表清单并检查关键页渲染。
> Locator mode: page-grounded
> Primary analytical lens: methods（方法与系统）
> Secondary analytical lens: resource（算子库、应用集成与实验记录）
> Context verification: Targeted external check；核对官方代码和结果表，未进行整个领域的新颖性检索。
> Card completeness: Complete relative to supplied source；不等于复现全部 GPU 结果。

分析日期：2026-11-04。原文：[本地 PDF](../Chen_2026_ForgeStencil_arXiv_2609.06694.pdf)。以下 PDF 页码从 1 起，与本文件打印页码一致。`[Paper]` 表示论文陈述，`[External]` 表示公开代码/数据核对，`[Analysis]` 表示分析判断，`[Hypothesis]` 表示待验证设想。

## 01 基本信息

- 标题：*ForgeStencil: Automating Per-Case Stencil Specialization from Kernels to 100+ Real Applications*。
- 作者：Yaojian Chen、Yuxuan Li、Wubing Wan、Lin Gan、Guangwen Yang、Zhiyuan Liu；论文首页均列清华大学。
- 版本：[arXiv:2609.06694v2](https://arxiv.org/abs/2609.06694v2)，首页日期 2026-09-18，17 页。本文按预印本分析，不推断已获会议接收。[Paper: PDF p. 1, Metadata]
- 官方代码：[OpenBMB/ForgeStencil](https://github.com/OpenBMB/ForgeStencil)。本次官方树查询返回 `1c8311c8a79abaedd40fc6609d888a4f88dea3a2`；选定源码副本在 [源码快照](../../../refcode/ForgeStencil/source_snapshot/)，来源与哈希见 `registry_check.json`。分析时完整 git clone 因 TLS 连接中断失败，改为逐文件获取。随后已补齐[官方完整源码](../../../refcode/ForgeStencil/)（Git 浅克隆），原分析快照保留。
- 数据范围：41 个被测试配置，37 个有公开比较基线；116 个应用候选、100 个通过集成验证。[Paper: PDF p. 9, Section 7.2.1] [Paper: PDF p. 16, Appendix B]
- 面向 CFD 的定位：结构网格 stencil 与求解器热点优化的工作流参考；不是已验证的通用 CFD 自动优化器。

术语固定如下：

| 术语 | 本文含义 |
|---|---|
| Forge Engineering | 面向具体配置生成并优化专用实现的作者范式 |
| generality tax | 作者称通用规则、模板或库为覆盖多场景而付出的性能代价 |
| Kernel Agent | 对指定算子配置提出、实现、测量优化的 agent |
| App Agent | 从真实应用出发进行结构改写和算子集成的 agent |
| operator map | 按配置保存瓶颈诊断及已验证实现的算子映射/知识库 |
| gate | 正确性、性能及比较口径的准入检查 |

## 02 一句话概括

[Analysis] ForgeStencil 用“应用结构优化 → 按配置生成热点 kernel → 独立评测与回退”的双层工作流，展示了专用 GPU 实现能够覆盖多类 stencil 和 100 个已验证应用；其最充分的证据是具体实现及结果登记，而非“通用方法已被全面取代”。[Paper: PDF p. 4, Figure 2] [Paper: PDF p. 11, Section 7.3]

## 03 研究问题

[Paper] 不同 stencil 类型、网格形状、精度和硬件的最佳实现不同，固定模板可表达的优化有限；单个算子更快，也不保证整个应用更快。[Paper: PDF p. 3, Section 2.1] [Paper: PDF p. 8, Section 5.1]

核心问题是：能否让 coding agent 为具体配置产生结构上不同的实现，并在真实程序中取得经过正确性与公平计时验证的收益？

[Analysis] 需要分别回答三个问题：生成是否比固定模板更有效；收益能否跨越应用集成边界；验证系统是否足以排除误测和错误结果。三者的证据强度并不相同。

## 04 背景与发展路线

[Paper-framed; external verification not performed] 作者把已有路径分为编译/代码生成规则、自动调参搜索模板、通用库或 DSL，并提出 agent 可改变实现结构，从而扩展固定搜索空间。代表包括 Halide、Devito、PATUS、YASK、AN5D、EBISU 等；这里仅复述论文的定位，没有独立证明这些方法的能力上限。[Paper: PDF p. 3, Section 2.2] [Paper: PDF p. 4, Section 2.3]

[Analysis] “结构生成”是有价值的比较维度，但不能将所有 autotuner 简化为只调 block size，也不能假定任何通用库都只有一种结构。判断优越性需要与相同预算的丰富模板搜索和现代 coding-agent 基线比较。

## 05 核心痛点

| 痛点 | 表现及作者解释 | 证据 |
|---|---|---|
| 相同粗粒度瓶颈需要不同结构 | star_1 追求高 occupancy；box_1 为寄存器微块主动降低 occupancy | [Paper: PDF p. 7, Section 4.3] |
| 算子收益不能直接转化为应用收益 | 非热点、launch、数据搬运和同步会限制端到端改善 | [Paper: PDF p. 8, Section 5.1] |
| agent 容易重复失败方向 | 回退的代码不再保留失败原因，需要负面实验日志 | [Paper: PDF p. 6, Section 4.2] |
| 错误测量也能产生漂亮数字 | 代理程序、非对称计时、单数据集选择和错误答案都可能夸大收益 | [Paper: PDF p. 12, Tables 4–5] |

## 06 核心思路

表层方法是两类 agent 加测量 harness。更深层的设计是：**复用瓶颈诊断和优化流程，在具体配置上重新验证实现结构。** operator map 保存成功经验；perf/idea 日志保存失败与后续方向。新配置从邻近配置的诊断出发，而不是假定旧 kernel 直接有效。[Paper: PDF p. 6, Section 4.2]

[Analysis] 可迁移的原则是“证据驱动的专用化”，而不是“每个 shape 必须单独写一份代码”。论文自己的 diamond 例子最终将多个候选归并成同时服务 4/8 步的融合实现，说明结构共享仍可能是最优选择。[Paper: PDF p. 9, Section 7.2.1]

## 07 方法总览

```mermaid
flowchart TD
  A[真实应用与标准输入] --> B[M1 测量原始 GPU 基线]
  B --> C[M2a 改写融合、调度、数据搬运]
  C --> D[M2b 定义热点算子配置]
  D --> E[Kernel Agent 查询 operator map]
  E --> F[Plan → Code → Profile]
  F --> G{算子正确性与历史性能检查}
  G -->|失败| F
  G -->|通过| H[返回验证过的 kernel]
  H --> I[M3 应用正确性与端到端计时]
  I --> J[M4 集成或记录失败状态]
```

[Paper] Kernel Agent 每轮从空上下文启动，读取规则、perf log、idea log、历史最佳和提交记录；只做一项可归因的改动，测目标配置后测全矩阵，接受则提交，否则回退并记日志。连续无收益需改变搜索方向；跨多轮的结构重写可在分支上探索。数值参数扫描交给确定性脚本。[Paper: PDF p. 5, Section 4.1] [Paper: PDF p. 6, Sections 4.1–4.2] [Paper: PDF p. 7, Section 4.3]

[Paper] App Agent 的顺序是 M1 → M2a → M2b → M3 → M4；先确定融合后的算子边界，再优化其内部。只有 App Agent 调用 Kernel Agent，反向调用不存在。[Paper: PDF p. 7, Figure 4] [Paper: PDF p. 8, Section 5.2]

[Analysis] 这是推理时的软件开发与实验过程，没有训练新模型的实验。论文没有充分量化整个 campaign 的 token、GPU 小时、人力与总成本，不能据其“成本可接受”的主张直接计算投入产出。

## 08 模块拆解

| 模块 | 输入 → 输出与作用 | 支撑与移除影响 |
|---|---|---|
| Kernel Agent | 配置/诊断/日志 → 新 CUDA 与测量 | 三臂实验支持迭代反馈优于所选固定 naive kernel 调参及一次生成；未独立分离全部 agent 组件 [Paper: PDF p. 15, Table 6] |
| operator map | 已验证配置 → 邻近诊断和候选方向 | 有案例和轨迹说明；没有充分的“同预算有/无 map”消融，移除后的效果未知 [Paper: PDF p. 6, Section 4.2] |
| 负面日志与分支 | 失败测量 → 避免重复、允许多轮重构 | 321 轮轨迹是行为证据，不是因果归因实验 [Paper: PDF p. 16, Appendix A.7] |
| App Agent | 应用基线 → 结构改写、热点实现、集成 | 100 应用的收益分类；不能仅据结果分类证明各模块必要 [Paper: PDF p. 11, Section 7.3.2] |
| 算子 gate | 独立数值参照与历史最佳 → 接受/回退 | f32/f64 相对误差阈值 1e-4，fp16 1e-2；2% 退化容差 [Paper: PDF p. 9, Section 7.1] |
| 应用 gate | 原程序、输入、开关、输出与时间 → 可报告结果 | 对代理程序、数据集选择等做约束；五项协议移除案例显示具体失真 [Paper: PDF p. 9, Table 2] [Paper: PDF p. 12, Table 5] |

两个不同“基线”须区分：算子迭代中的历史最佳用于防退化；最终比较中的逐 case 最快公开实现用于评估竞争力。不能混成每轮都已击败公开最强基线。[Paper: PDF p. 8, Section 6.2]

## 09 关键公式与符号

1. **Stencil 更新**：

   \[
   u^{t+1}(x)=\Phi(\{u^t(x+\delta):\delta\in S\}),\quad
   u^{t+1}(x)=\sum_{\delta\in S}c_\delta u^t(x+\delta)
   \]

   第二式仅适用于线性常系数情形。邻域集合 S、网格形状、系数与精度共同影响数据复用和代价。[Paper: PDF p. 3, Section 2.1]

2. **算术强度**：\(I=\mathrm{FLOP}/\mathrm{DRAM\ bytes}\)。作者给出七点 fp32 的朴素估计 \(14/32\approx0.44\) FLOP/byte。[Paper: PDF p. 3, Section 2.1]

   [Analysis] 这是按朴素访问次数估算，不是必然的实际 HBM 流量；缓存和相邻输出复用会改变分母。仅有“memory-bound”标签不足以选择共享内存、寄存器块或提高 occupancy。

3. **Amdahl 关系**：

   \[
   S_{\mathrm{app}}=\frac{1}{(1-f)+f/S_k}.
   \]

   f 为基线中目标部分的时间占比，\(S_k\) 为其加速。比如 f=0.2、\(S_k=2\) 时仅有约 1.11× 应用收益。[Paper: PDF p. 8, Section 5.1] 示例数值为 [Analysis]。结构改写会同时改变多个成本项，应重新测量，不把旧 f 直接套到新结构。

4. **多 case 汇总**：\(G=\exp(\frac1n\sum_i\log(T_{orig,i}/T_{ours,i}))\)。这是对论文几何平均口径的数学表达；不等价于生产 workload 按使用频率加权的总节省时间。[Paper: PDF p. 9, Section 6.3]

提取器将 p.9 的第“(3)”项实验目标误识别为 `Equation 3`。原文这里不是公式；本笔记保留原 bundle 并显式纠正，不以该自动编号建立科学结论。

## 10 实验设计与证据链

主要平台为单张 A100；算子还测了 H100/B200。公开对照在 H100 重建，B200 仅支持迁移和重新优化结论。作者称使用七轮交错测量；当前公开运行入口默认三轮或 manifest 配置，复现论文需显式对齐七轮设置。[Paper: PDF p. 9, Section 7.1] [External: ../../../refcode/ForgeStencil/source_snapshot/run_e2e.py, main]

| 实验 | 报告结果 | 支持什么 / 不支持什么 | 定位 |
|---|---|---|---|
| fp32 算子 | 13 个比较 case，几何平均 2.35×；robust 子集缺一个 diamond_ts4 基线，n=12，bootstrap 95% CI [1.86,2.92] | 支持所测同精度实现收益；不等于所有 stencil/硬件都更快 | [Paper: PDF p. 10, Section 7.2.2] |
| fp16 算子 | 24 个 case，几何平均 1.95×；正文明确写 fp16-vs-f32 | 同时含精度和实现因素；不能表述为 24 个同精度胜利 | [Paper: PDF p. 10, Section 7.2.2] |
| 总算子集合 | 37 wins/0 losses，混合汇总 2.08×；另有无基线配置 | 作者定义的比较集合/计时口径内成立；不证明调用延迟全胜 | [Paper: PDF p. 10, Section 7.2.2] |
| 小网格 | star_1 128³：wall-clock 0.87×，ncu 仲裁 1.63×；附录将前者归因于非对称同步/流水计时 | 不能用0.87×直接断言公平调用计时下退化；纯kernel仲裁也不能替代独立的对称API/e2e测量 | [Paper: PDF p. 14, Appendix A.1] |
| 应用集成 | 116 候选，100 验证；中位数 1.41×、几何平均 2.05× | 通过验证的集合条件统计；不是全部尝试的成功率或任意应用预期 | [Paper: PDF p. 11, Section 7.3] [Paper: PDF p. 16, Appendix B] |
| 应用收益来源 | 32 定制 stencil、18 stencil+physics 融合、33 非 stencil kernel、17 host/结构改写 | 说明集成时广泛改写很重要；不能把所有收益归因于算子库 | [Paper: PDF p. 11, Section 7.3.2] |
| 三臂消融 | box_1：调参1.06×、一次生成0.87×、Forge2.29×；diamond_1：1.28×、0.85×、2.73× | 只比较两类 stencil 的受限调参/一次生成；不能代表强 autotuner 或所有 agent 基线 | [Paper: PDF p. 15, Table 6] |
| Tensor Core 负结果 | box_2 512³：CUDA 1.251 ms；im2col 84.3 ms，Toeplitz 7.81 ms，修 bank conflict 后6.42 ms | 反驳这些已测映射；不排除新 packing / 精度 / 时间融合方案 | [Paper: PDF p. 10, Table 3] |
| 跨代 | A100→H100，26 cubic case 1.81×；H100→B200，41 case 1.51×；B200 18 轮得一个主要收益，box_1 512³ +7% | 瓶颈变化可使结构需重做；不能宣称 B200 上全面超过公开最强基线 | [Paper: PDF p. 15, Appendix A.6] [Paper: PDF p. 16, Appendix A.6] |
| 测量协议 | 代理 FDTD 2.03×，真实端到端1.04×；错误答案可把6.23×变13.2× | 显示测量约束的重要性；不能证明实现了不可绕过的安全边界 | [Paper: PDF p. 12, Table 5] |

**公开登记表复算。** [External] 对获取的 `results/integration_registry.json` 计算得到 116 个条目，状态 100 INTEGRATED / 6 RESEARCH / 5 OUT_OF_SCOPE / 3 DROPPED / 2 BLOCKED；100 个 validated 的中位数 1.411、几何平均 2.0486154864。低于 parity 的 `sw4lite=0.998` 仍在接受带内。多 case 条目只有五个：sw4lite(5)、cholla(15)、laplace3d(2)、convolution3D(3)、minisweep(2)。这些是历史结果表的算术核对，没有重新执行 GPU 实验。详见 [registry_check.json](registry_check.json)。

**完整图表库存与论证角色。** 自动提取漏检，以下由正文及页面检查补齐：

| 图表 | PDF 页 | 论证作用 |
|---|---:|---|
| Figure 1 | 2 | 相反优化决策与算子/应用收益分布概览 |
| Figure 2 | 4 | 双 agent、operator map、两个独立 gate |
| Figure 3 | 6 | 配置到主导结构的映射 |
| Figure 4 | 7 | M1–M4 应用流程 |
| Figure 5 | 11 | 37 case 的精度分组性能比较 |
| Figure 6 | 11 | 100 应用端到端时间与收益来源分类 |
| Figure 7 | 12 | 基线质量与收益相关；算子 Pearson -0.60(n=37)，应用 Spearman -0.70(n=43) |
| Figure 8 | 14 | 附录 dispatch 覆盖图 |
| Figure 9 | 14 | 各 case 最快公开基线身份/无基线区域 |
| Table 1 | 7 | Halide/Devito/EBISU 基线归属数量 |
| Table 2 | 9 | 可信测量要求及针对的失真 |
| Table 3 | 10 | Tensor Core 映射失败测量 |
| Table 4 | 12 | 单数据集与全数据集结果的差异 |
| Table 5 | 12 | 五项协议移除造成的失真 |
| Table 6 | 15 | 两个 stencil 的三臂消融 |
| Table 7 | 17 | 代表应用、收益来源与倍数 |
| Table 8 | 17 | E1–E8 实验及原始证据映射 |
| Table 9 | 17 | 两类 gate 各自能支撑的结果范围 |

## 11 结论应如何理解

[Analysis] 最强的实证结论是：作者交付了多种专用结构，并在特定算子配置和所选真实应用上记录了可观收益；登记表的主要应用统计可复算。

需要守住四个边界：

- 100 是验证通过的应用数，不是 100 个显著加速；准入带为 ≥0.98×，论文也明确保留 11 个低于1.05×的条目。[Paper: PDF p. 11, Section 7.3.1]
- 1.41× 是应用级结果，不能拿来证明 stencil map 单独贡献多少；一半条目来自非 stencil kernel 或 host/结构改写。[Paper: PDF p. 11, Section 7.3.2]
- fp16 达到自己的数值误差底限不代表与 fp32 精度等价，更不能证明长时间 CFD 积分误差可接受。[Paper: PDF p. 10, Section 7.2.2] 后半句为 [Analysis]。
- 算子迁移测试主要是单 GPU，不证明 MPI halo、AMR、并行归约和完整多节点求解器收益。

## 12 作者明确承认的局限

原文没有独立的 Limitations 章节，但存在明确限定：

| 明确限定 | 影响与作者后续方向 | 定位 |
|---|---|---|
| Tensor Core 负结果受架构与映射范围限制 | 不排除更好映射；附录指出尚未排除低 density penalty 的边界方案 | [Paper: PDF p. 15, Appendix A.4] |
| B200 未重建公开对照 | 只能报告迁移和 re-forge，不报告该代全面 SOTA | [Paper: PDF p. 16, Appendix A.6] |
| 自主性分析是轻量轨迹描述 | R1–R321 不构成因果归因研究 | [Paper: PDF p. 16, Appendix A.7] |
| 只有五个应用有多个数据集，其余95个只用一个上游数据集 | 多数据集覆盖仍需扩大 | [Paper: PDF p. 12, Section 7.4.1] |
| 尚需扩展领域验证 | 结论明确提出向 stencil 之外测试该原则 | [Paper: PDF p. 12, Section 8] |

## 13 批判性分析与代码核对

以下是 [Analysis]，不冒充作者自述，也不意味着已证明实验数据失实。

| 观察 | 潜在问题与验证办法 | 依据 |
|---|---|---|
| 摘要强调按精度报告，正文24 case却是fp16-vs-f32 | 将“分组披露”与“同精度比较”分开；补相同精度、同数学输出和同误差标准的配对实验 | [Paper: PDF p. 1, Abstract] [Paper: PDF p. 10, Section 7.2.2] |
| 37/37 对小case使用纯kernel仲裁，作者认为原wall-clock计时有非对称同步 | 应重新取得公平对称的API调用计时，并同时报告kernel与完整步进；既不能把失真的0.87×当成真实退化，也不能拿1.63×宣称调用加速 | [Paper: PDF p. 14, Appendix A.1] |
| “equal-compute”没有充分列出可复核的模型/采样/token/GPU预算，且不同臂计时成本不同 | 用统一计时边界、同模型与明确总成本重新比较；保留丰富模板搜索和多次采样基线 | [Paper: PDF p. 15, Appendix A.5] |
| map、负面日志、分支没有各自的充分消融 | 做同预算组件消融，记录成功率、时间到达门槛和最好速度；不能仅凭工作流合理就归因 | [Paper: PDF p. 6, Section 4.2] |
| 应用性能聚合基于100个接受者 | 并列报告全部116个候选、未完成与失败成本；量化维护费用与长期收益 | [Paper: PDF p. 16, Appendix B] |
| 图7的“基线质量”指标和speedup可能共享基线时间因素 | 带宽与速度比的负相关不等于独立证明 generality tax；用独立质量标签、匹配case与预算对照检查 | [Paper: PDF p. 12, Figure 7] |
| 作者把只读评测面描述为强制边界，公开循环脚本未显示对应文件系统隔离 | `--dangerously-skip-permissions` 配合提示词约束不足以独立证明不可修改；需要补部署权限、沙箱或受控评测提交的证据 | [Paper: PDF p. 8, Section 6.1]; [External: ../../../refcode/ForgeStencil/source_snapshot/kernel_agent_loop.sh; ../../../refcode/ForgeStencil/source_snapshot/app_agent_loop.sh] |
| manifest入口检查不等于基线完整性证明 | `verify_real_program` 检查路径、必要字段与名称出现在构建信息中；`baseline_kernel_verbatim` 在该路径仅检查存在，未见自动逐字节比对。应加基线哈希、受控构建和运行身份校验 | [External: ../../../refcode/ForgeStencil/source_snapshot/run_e2e.py, verify_real_program] |
| provenance主要是声明解析 | `provenance.py` 检查字符串类别；标签不能独立证实真实硬件和执行代码。应关联二进制、设备、控制文件和日志 | [External: ../../../refcode/ForgeStencil/source_snapshot/provenance.py] |
| 原程序正确性检查可能只比较少量输出 | 相同残差范数不必然等于场解一致；CFD需守恒、边界、网格收敛和长期稳定性检查 | [Paper: PDF p. 9, Section 6.3]; [External: ../../../refcode/ForgeStencil/source_snapshot/manifest_schema.json] |

[External] 公开 `kernel_agent_loop.sh` 还保留“8 types/38 cases”的历史任务描述，而表格列出九类；与论文41配置/37有基线的集合不同。`optimization_rules.md` 有“除评测有bug外不动评测”规则，说明提示词也不是绝对只读边界。代码与论文需按各自版本阅读，不把当前 main 当作论文 campaign 的完整快照。

公开文件级核对是抽查，不是全仓库安全审计。本次获取的树中未找到论文点名的 `robust_canonical.json`、`notes/ablation_synth_vs_search.py`、`perf_log.md` 等相同路径文件，因此算子统计、消融预算和完整历史轨迹尚未独立闭合。

## 14 可迁移知识

**Agent-derived knowledge candidates**：

1. 相同 roofline 区域不意味着相同最佳结构；要进一步拆分 HBM 带宽、加载发射能力、依赖链、寄存器压力和同步。[Paper: PDF p. 7, Section 4.3]
2. 融合先于内部优化：融合决定内存生命周期和算子边界，再调 tile/warp 才有稳定对象。[Paper: PDF p. 8, Section 5.2]
3. 失败结论须带配置和证据：“该A100映射失败”比“Tensor Core不适合stencil”更有用。[Paper: PDF p. 15, Appendix A.4]
4. 跨代先查约束是否迁移，而不是盲目复制架构或全部重写。[Paper: PDF p. 16, Appendix A.6]
5. 实验状态应允许 BLOCKED/RESEARCH/DROPPED；正确地不给出速度数字也是必要产物。[Paper: PDF p. 16, Appendix B]

## 15 与现有知识和 CFD 的联系

[External] ForgeKernel 官方代码使用 teacher/student 和 milestone 驱动循环；其历史最佳与参照晋升机制见 [本地源码](../../../refcode/ForgeKernel/scripts/self_evolve.py)。[Analysis] 两者都将测量反馈和长期经验放进 agent 开发过程，但 ForgeStencil 的核心对象是配置 map 与应用集成，ForgeKernel 强调从高性能参照蒸馏架构并持续晋升。不能假定前者已具备后者全部保护机制。

[Analysis] 对 CFD，适用性最高的是规则结构网格、清楚的数据依赖和固定配置，如 Laplacian、显式通量更新、规则网格上的局部残差计算。非结构网格 gather/scatter、AMR、MPI halo 和全局归约要重新定义配置、通信语义和验证标准；论文不能直接给这些场景提供速度保证。

值得采用的落地顺序是：固定现有求解器基线和真实case → 识别完整时间步热点 → 优先去掉冗余搬运和launch → 提出一种专用kernel → 原程序开关A/B → 数值与性能联合验收。FP64不能因为本文有FP16收益就自动降精度。

## 16 候选研究方向

以下均为 **Agent-derived research candidates**，未做专门先行工作查新。

**候选一：带求解器数值约束的结构网格专用化。**

- 起点：论文依赖原程序oracle，而CFD长期积分可能需要更强约束。[Paper: PDF p. 9, Section 6.3]
- [Hypothesis] 在保持物理精度与收敛行为的前提下，应用级融合比孤立stencil调参更容易取得可复现的时间步收益。
- 改动：将守恒误差、正性、边界处理、残差历史、网格加密趋势加入硬性gate；先固定FP64或原始精度。
- 如何验证：选择3类真实网格/工况；比较原求解器、仅kernel优化、结构+kernel优化，同模型同GPU小时预算；每组至少3次独立计时并保留控制文件。以完整步耗时和达到同等残差/物理解质量所需总时间为主指标。
- 可能失败：原热点占比太低；融合增加寄存器压力；浮点重排改变非线性收敛。若同质量总耗时不降，否定收益假设。
- 创新状态：unverified，需先行工作检索。

**候选二：包含MPI边界成本的配置map。**

- 起点：单GPU跨代迁移没有覆盖多节点通信。[Paper: PDF p. 16, Appendix A.6]
- [Hypothesis] 把局部网格、halo宽度、进程拓扑和通信占比加入map，可避免单GPU最优kernel导致集群端到端退化。
- 改动：优化对象由纯kernel变为 interior/boundary/packing/communication 完整阶段；测量真实重叠后的关键路径，不能累加重叠区间。
- 如何验证：1/2/4/8 GPU的强弱扩展，固定全局问题与数值gate；同预算比较独立kernel专用化和通信感知专用化。度量每步时间、等待占比及全局守恒；无法改善整体路径则推翻假设。
- 可能失败：网络/halo成为不可压缩瓶颈；局部域太小；重叠实际受MPI进展机制限制。
- 创新状态：unverified。

**候选三：验证经验迁移是否降低优化总成本。**

- 起点：map合理但没有充分的独立贡献证据。[Paper: PDF p. 6, Section 4.2]
- [Hypothesis] 带配置边界的正负实验记忆可在未见shape上降低达到同等性能门槛的GPU小时和token成本。
- 改动：比较无记忆、只复用成功诊断、成功+失败记忆三个条件，固定模型、起始实现和总预算。
- 如何验证：预先划分已见/未见shape，每个条件多次独立运行；统计到达门槛时间、最终性能、错误率及总成本；若只是最终速度相同而成本不降，则不支持记忆收益。
- 可能失败：旧诊断跨硬件失效；上下文噪声抵消节省；负面记忆过早关闭有效方向。
- 创新状态：unverified。
