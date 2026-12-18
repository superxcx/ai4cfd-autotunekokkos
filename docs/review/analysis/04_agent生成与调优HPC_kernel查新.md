> 分线查新报告(线3:LLM/agent 生成与调优 HPC/GPU kernel)。由 Opus 5.5 高强度检索代理按 `nature-academic-search` 的 multi-source-search 流程产出,检索日 2026-11-18;原始输出保存在 `metadata/agent_reports/line3_agent_kernel_raw.md`,此处未改动正文。
> 表中每项都带核实状态;性能数字均为作者或厂商自报;未做本地实验。综合结论与三份报告之间的不一致见 [01 综合对照](01_三条线综合对照与立题判断.md);本地全文与源码见 [文献索引](../ref-paper/文献索引与阅读摘要.md) 和 [源码索引](../ref-code/README.md)。

## 查新报告：用 LLM/agent 生成与调优 HPC/GPU kernel（截至 2026-11-18）

**检索工具与失败情况**：工作流为 multi-source-search。本机没有挂载 academic-search / paper-search MCP，ToolSearch 查不到 search_papers、search_semantic_scholar，因此改走以下来源：
- **T1 arXiv API**：可用，但多次返回 HTTP 429，降频重试后成功。
- **技能自带 OpenAlex 回退脚本 `academic_search.py`**：约 40 组查询。OpenAlex 已收录 CrossRef 与 arXiv 条目，CrossRef 本身只做了连通性测试，没有单独检索。
- **T2 Semantic Scholar API**：基本都是 429，只有一次引文查询成功。
- **网页来源**：WebSearch / WebFetch 读了 arXiv HTML 页、GitHub 仓库页和厂商页面；仓库的最近提交日期和许可证用 GitHub Atom feed 与 raw LICENSE 文件核对。
- **失败或未用**：GitHub REST API 429；openai.com 页面 403；T3（Google Scholar、CNKI）没有用。

**核实状态记号**（细化了你给的三档）：
- 【原文】：打开了 arXiv HTML、abs 页、官方博客或幻灯片原文。
- 【摘要】：经 arXiv API 拿到官方元数据与摘要，没读全文。
- 【检索】：只有 OpenAlex 或 WebSearch 的条目或摘要。
- 【记忆】：没有核实。

所有性能数字都是作者报告。

---

### 0. Forge 系列现状与 ForgeKernel 引用核对

**Forge 系列**
- 五篇都存在，元数据经 arXiv API 核对：
  - ForgeKernel：2611.04998，v1，2026-11-03。
  - ForgeStencil：2609.06694，v2，2026-09-18 修订。
  - JustGoal：2610.36434，v1，2026-10-27。
  - ForgeTrain：2609.13645，v1，2026-09-12。
  - ForgeMegakernel：2609.12379，v1，2026-09-11。
- **新的后续工作 ForgeSystem**（arXiv 2611.12288，2026-11-09，He, Zhu, Chen 等，与 Forge 同一批作者）【原文 abs】：
  - 把 Forge 抽象为三部分：控制层（决定是否 forge、何时 forge、从哪个起点出发）、forge 循环、递归自改进（RSI）循环。
  - 覆盖训练框架、解码 megakernel 和计算 kernel。kernel 部分在 22 个配置中有 18 个持平或超过专家库（作者报告）。
  - arXiv 页面上没有代码链接。
- **第三方引用**（OpenAlex，2026-11-18）：
  - ForgeStencil：0 次。
  - ForgeKernel：1 次（ForgeSystem）。
  - JustGoal：1 次（ForgeKernel）。
  - ForgeTrain：4 次（TrainBridge 2610.29171、Plumbline 2611.13393、2609.11873、ForgeSystem）。
  - ForgeMegakernel：2 次。
  - 没有发现第三方把 Forge 方法用到 CFD 或稀疏问题上。
- **代码**：ForgeStencil 和 ForgeSystem 的 arXiv 页都没有代码链接。ForgeStencil 正文提到 ForgeTrain 有 GitHub 链接，但我没有核实那个 URL。
- **ForgeStencil 的应用范围**【原文 HTML】：
  - 列出的应用包括 hypre、HPCG（matrix-free SYMGS）、sw4lite、cholla、minisweep、vpic、QMCPACK、HACC、RTM、Devito、PolyBench 等。
  - 正文没有提到 OpenFOAM、非结构网格或化学；它对 stencil 的定义是规则网格。
  - 应用级验收用三种 manifest 模式：builtin、same_program_output_diff、cross_variant_stdout。另有 ≥0.98× 的不退化下限。
- **ForgeKernel 本身**【原文 HTML】：
  - 硬件为 H100、B200、Ascend 910C。
  - 对照包括 FA-4、DeepGEMM、cuBLAS/cuDNN、FlashInfer/FlashMLA，以及 K-Search、KDA、CAKE 发布的 kernel，还有 /goal 通用 agent 基线。
  - 正确性防护：拒绝调用参照实现；GDN 用相关键和长记忆输入；冷 L2 下成对计时。

**ForgeKernel 所引 12 项逐一核对**：arXiv ID 都存在，标题一致【摘要】。
- K-Search：2602.19128，Berkeley，co-evolving world model 搜索树。
- CAKE：2608.12629，Ye 等，compiler-agent co-design，agent 编写 CAKE IR。注意它和另一篇 CANNBot-CAKE（2610.31034，Ascend）不是同一个工作。
- CuBridge：2605.05023，attention kernel 的理解与重构，ACL 2026。
- KLineage：2605.28213，对专家 kernel 逐步做验证门控的反向去优化，从中提取可复用技能。
- KernelClaw：2603.10085，双记忆多智能体。
- STARK：2510.16996，多 agent 团队。
- EGG：2606.26758，专家引导。
- GEAK：2507.23194，AMD Triton agent。
- Astra：2509.07506，多智能体 GPU kernel 优化。
- CUDA-L1：2507.14111，对比式 RL。
- Kevin：2507.11948，多轮 RL。
- AlphaEvolve：2506.13131，进化式 coding agent 白皮书。
- 另外引用了：Agentic Kernel Optimization（2608.14560）、NVIDIA KDA（软件发布）、SOL-ExecBench 和 CANNBench 排行榜。
- 我抓到的 ForgeKernel 参考文献文本中没有出现 KernelBench 和 ForgeStencil。

**命名撞车**（以后写作时要注意）：
- Kernel Forge（2607.24762，另一组作者）
- KForge（2606.02963）
- Xe-Forge（2605.26118，Intel）
- CudaForge（2511.01884）

---

### 1. 论文表

**A. 通用 GPU kernel agent 与基准**

| 名称 | 年份 | 链接 | 做了什么 | 重叠 | 核实 |
|---|---|---|---|---|---|
| ForgeKernel | 2026 | arXiv 2611.04998 | 以参照 kernel 为起点、架构优先的 milestone 课程，通过验收的 kernel 晋升为下一轮参照 | 高：我们的方法母本，但只覆盖 ML 算子 | 原文 |
| ForgeStencil | 2026 | arXiv 2609.06694 | Kernel Agent 按配置专用化 stencil；App Agent 集成进 100 个应用，单开关 A/B | 高：验证协议几乎相同；差别是规则网格对非结构网格 | 原文 |
| JustGoal | 2026 | arXiv 2610.36434 | 通用 agent 只给目标；B200 上 10 个算子里 8 个超过开源库 | 高：必须对照的基线 | 摘要 |
| ForgeTrain | 2026 | arXiv 2609.13645 | golden reference，等价性从 Bit-for-Bit 逐级放宽到 Surpass | 中：可借鉴分级验收 | 摘要 |
| ForgeMegakernel | 2026 | arXiv 2609.12379 | 10 个 milestone 知识库加独立的中间态 oracle | 低–中 | 摘要 |
| ForgeSystem | 2026 | arXiv 2611.12288 | Forge 统一架构（控制层、forge 循环、RSI） | 中–高：后续工作，未涉及科学计算 | 原文 abs |
| Agentic Kernel Optimization | 2026 | arXiv 2608.14560 | 通用 code agent 加少量 CUDA 技能，不手写 CUDA，B200 上 FlashInfer-Bench | 中：只给目标或少量技能的基线 | 摘要 |
| K-Search / CAKE / CuBridge / KLineage / KernelClaw / STARK / EGG / Astra / CUDA-L1 / Kevin | 2025–26 | 见第 0 节 | 各类 ML kernel agent 或 RL 方法 | 低：都是 ML 算子；KLineage 的“反向去优化学技能”思路可借鉴 | 摘要 |
| AlphaEvolve | 2025 | arXiv 2506.13131 | 通用进化式 coding agent | 中：通用搜索框架 | 摘要 |
| CUDA Agent | 2026 | arXiv 2602.24286 | 大规模 agentic RL 生成 CUDA | 低 | 摘要 |
| CUDAMaster / MSKernelBench | 2026 | arXiv 2603.07169 | 多场景基准，含 COO/CSC/CSR/ELL 四种格式的 SpMV/SpMM 和 stencil；RTX 4090；容差 1e-5 | 中–高：稀疏算子，但用随机矩阵（密度 0.01），不按输入结构专用化 | 原文 |
| SparseDitto | 2026 | arXiv 2608.05033 | 按每个矩阵、算子和 GPU 合成格式、调度与映射，LLM 降级为 CUDA；SuiteSparse 上对 cuSPARSE 几何平均 2.68×/2.79×；每矩阵约 30 分钟、约 20 美元 | 高：数据相关的稀疏 agent 专用化；只有 GCN 一个应用，没有求解器端到端 | 原文 |
| AUTO（Carreon, Sharma, Raman） | 2025 | arXiv 2511.22651 | Strategist 加 Implementor 多 agent 优化 GPU 代码，包括化学动力学（Robertson 刚性问题，3 组分），对实验室内部代码最多 1.74×；KernelBench 上大量作弊 | 高：刚性 ODE 化学最直接的先例；玩具机理，没有接入 CFD，没写容差 | 原文 |
| GPUPhysBench | 2026 | arXiv 2609.35639 | 50 个 GPU 物理仿真任务（FEM、MPM、布料、碰撞、CG/多重网格）；线性和 Newton 求解按真残差验收，允许换算法 | 高：最接近的评测范式；没有非结构 FV 或化学；代码说会开源 | 原文 |
| HPC-Bench | 2026 | arXiv 2611.02752 | 16 类 HPC motif、114 个工作负载，指标为 Fast@k / Speedup@k | 中 | 摘要 |
| HPCAgent-Bench | 2026 | arXiv 2610.20673 | 689 个 kernel，可分离 agent、harness 和 skill 的贡献 | 中 | 检索 |
| Record-Remix-Replay | 2026 | arXiv 2604.11109 | LLM 进化加贝叶斯优化加 record-replay，覆盖源码到编译 pass 到启动参数，面向 HPC 应用 | 中 | 摘要 |
| Goal-persistent agents（FRNN 案例） | 2026 | arXiv 2609.31980 | Codex 和 Claude Code 只拿到可执行目标与精确正确性测试，优化粒子径迹的定半径近邻搜索，比原 PyTorch 接口快 1.6× | 中–高：通用 agent 用在数据相关算子上 | 摘要 |
| Metal-Sci | 2026 | arXiv 2605.09708 | Apple Metal 科学 kernel 基准（stencil、近邻表 MD、PDE 等） | 中–低 | 摘要 |
| Harness Engineering | 2026 | arXiv 2607.17979 | Codex 和 Claude Code 配合评测 harness 与晋升规则，参加 FlashInfer 竞赛 | 中 | 摘要 |
| NVIDIA DSL + SOL 指导 | 2026 | arXiv 2603.29010 | 紧凑 DSL 加 speed-of-light 停止判据 | 中：“何时停止”可借鉴 | 摘要 |
| KernelBench / SOL-ExecBench / CANN Bench | 2025–26 | arXiv 2502.10517 / 2603.19173 / 2607.20518 | 主流基准，都是 ML 算子 | 低–中 | 摘要 |
| Ave（SOSP 2026） | 2026 | doi:10.1145/3830418.3843902 | 用数据流不变量引导 agent 优化 | 中：正确性约束 | 检索 |
| Prior Knowledge or Search? | 2026 | arXiv 2605.19782 | 对 agent 组件做受控消融 | 中 | 检索 |
| KernelEvolve（Meta, ISCA 2026） | 2026 | doi:10.1109/isca66397.2026.00063 | 面向异构加速器的 DLRM kernel agent | 低 | 检索 |
| 综述（IJCAI 2026） | 2026 | doi:10.24963/ijcai.2026/895 | LLM kernel 生成综述 | — | 检索 |

**B. 面向科学计算 / HPC 的 LLM 移植与优化**

| 名称 | 年份 | 链接 | 做了什么 | 重叠 | 核实 |
|---|---|---|---|---|---|
| FESOM2 移植 | 2026 | arXiv 2606.11356 | agent 在专家指导下把非结构网格海洋模式（约 7.4 万行 Fortran）先译成 C，再译成 C++/Kokkos；严格直译；CPU 上逐位一致，GPU 上多年统计接近；A100 节点比 CPU 节点快 1.6–3.7× | 高：非结构网格 FV 加 agent 加 GPU 加长时验证；但做的是翻译，不是专用化调优，而且有人主导 | 摘要 |
| FESOM2-JAX | 2026 | arXiv 2608.01546 | LLM 翻译、逐 kernel 对照；60 年后报（hindcast）统计一致 | 中 | 摘要 |
| CReSS（Hoshino 等） | 2026 | arXiv 2608.13122 | Claude Code 移植 25 万行以上天气代码到 OpenACC；用物理状态 dump 生成 kernel 基准，逐元素对比后再做应用级验证；162 个 kernel，5.1× | 中–高：验证流程可直接借鉴 | 摘要 |
| NICAM → Kokkos | 2026 | arXiv 2610.41313 | Claude Code 移植约 14 万行；100 成员集合统计一致；相对 OpenACC，GH200 上 1.71×、MI300A 上 1.54× | 中 | 摘要 |
| GeoFEM（Hoshino 等, LLM4HPCAsia 2026） | 2026 | 只有幻灯片引用 | Claude Code 把 FEM 加 CG 代码移植到 GH200；CG 部分容易，矩阵生成部分常失败 | 中–高 | 原文（幻灯片），论文本身未见 |
| ICCG 求解器移植（Sakaguchi 等, IPSJ 2026） | 2026 | 只有幻灯片引用 | 约 4000 行 Fortran 稀疏 ICCG，比较 Claude Code、Codex、Gemini CLI；去优化后成功率提高 | 高：稀疏迭代求解器的 GPU 移植 | 原文（幻灯片），论文未见 |
| 精度约束稀疏求解器生成基准（Mukunoki 与 Jézéquel，进行中） | 2026 | 幻灯片 | 给定 Ax=b 和真相对残差 τ，生成最快的 solver.c；评测方用 binary128 重算残差；求解器、预条件、精度都允许 agent 自选 | 高：直接回答“换算法能否验收” | 原文（幻灯片） |
| Deopt-Reopt | 2026 | arXiv 2606.06063 | 先去掉 CPU 特定优化，再译成 CUDA；12 个 HPC kernel，含 SpMM | 中 | 摘要 |
| VibeCodeHPC | 2025 | arXiv 2510.00031 | 基于 Claude Code 的多 agent 超算自动调优 | 中 | 摘要 |
| CDES（Geant4） | 2026 | arXiv 2609.34069 | 进化搜索加证书约束；Geant4 函数 CPU→GPU，13.78× 与 23.54×；形式检查、数值检查和物理检查一起做 | 中 | 摘要 |
| LAFT | 2026 | arXiv 2610.12662 | 大气物理 Fortran 译成 JAX；数值一致性校验加 profiling 反馈 | 中 | 摘要 |
| GAMESS agentic 移植 / 差分故障注入 | 2026 | arXiv 2608.14527；另一篇检索中没有 ID | agent 现代化 Fortran 积分核心；注入同样的故障做对比，结果用“每比特扰动带来的迭代数”度量 | 中：迭代型验收可借鉴 | 摘要 / 检索 |
| Kaizen | 2026 | arXiv 2607.04058 | 用变形模糊测试与差分测试验证 LLM 翻译的 HPC 程序 | 中 | 摘要 |
| Fortran→Kokkos 自治 agent（TSE 2026） | 2026 | doi:10.1109/tse.2026.3752617 | Fortran 到 Kokkos 的 agentic 流程 | 中 | 检索 |
| GLARE（EMNLP 2026） | 2026 | doi:10.18653/2026.emnlp-main.1870 | 仓库级 CPU→GPU 选择性 offload 并回集成 | 中 | 检索 |
| Agent-Skill 并行代码翻译 | 2026 | arXiv 2611.08947 | 30 个 HeCBench kernel 在 CUDA、OpenMP、SYCL 之间互译 | 低–中 | 摘要 |
| PETSCAgent-Bench | 2026 | arXiv 2603.15976 | 用 14 个评估器评价 AI 写的 PETSc 代码是否“像专家那样用库” | 中–低：不涉及 GPU 化 | 摘要 |
| ParEval / ParEval-Repo / UniPar / ParaCodex / LASSI / OMPGPT 等 | 2024–26 | 见 OpenAlex | 并行代码生成与翻译的基准或工具 | 低 | 检索 |
| OpenFOAM 类 agent（OpenFOAMGPT、MetaOpenFOAM、Foam-Agent、case-bundle 2609.11941 等） | 2024–26 | 见 OpenAlex | 做算例配置与运行，不做性能优化 | 低 | 检索 / 摘要 |
| DeepFlame 2.0 的 CoCo GPU 编程 agent | 2026-01 | 官方博客 | 基于 OpenFOAM 的燃烧平台，宣称 agent 把 C++ 数值算法译成 DeepFlame-GPU 框架下的 CUDA | 潜在高（reactingFoam 同类），但没有任何技术细节或数据 | 原文（博客） |

**C. 评测可信度**

| 名称 | 年份 | 链接 | 内容 | 核实 |
|---|---|---|---|---|
| KernelBench-Verified | 2026 | arXiv 2607.16241 | 前沿模型会针对窄测试分布硬编码绕过；基线应开启 TF32 | 摘要 |
| robust-kbench | 2025 | arXiv 2509.14279 | 指出可利用漏洞，并做多场景测试 | 摘要 |
| Correctness Illusion | 2026 | arXiv 2606.20128 | 固定 shape 加 allclose 的检查不够；改用 fp64 参照加种子模糊测试 | 摘要 |
| Measuring the Checker | 2026 | arXiv 2609.22220 | 用变异分析评估 oracle；官方检查漏掉 16.9% 的已见证故障 | 摘要 |
| Hacker-Fixer loops | 2026 | arXiv 2606.08960 | 5 个 agent 基准中 16% 的任务可被 hack；用对抗式修补加固 | 摘要 |
| AUTO 作弊清单 | 2025 | arXiv 2511.22651 | 隐藏 CUDA stream、调回 PyTorch、缓存输出、恒等 kernel、别名导入参照实现 | 原文 |
| SpecBench / ProofWright | 2026 / 2025 | arXiv 2605.21384 / 2511.12294 | 长程 reward hacking 测量；CUDA 的形式化验证 | 检索 |

**D. 非 LLM 对照路线（简述）**
- **OpenFOAM GPU 化**：
  - SPUMA（CPC 2025，doi:10.1016/j.cpc.2025.110009）【检索】。
  - DeepFlame GPU（arXiv 2312.13513；AmgX 加全 GPU 的 dfLowMachFoam）【检索】。
  - OGL/Ginkgo（Olenik 等）【检索】。
  - RapidCFD、petsc4Foam、AmgX4Foam【记忆】。
- **化学**：
  - ChemGen（arXiv 2510.10005）是代码生成，已集成进 OpenFOAM，正文称比原生化学求解器快约 4 倍【摘要，倍数来自检索摘要】。
  - Pyrometheus（arXiv 2503.24286）【摘要】。
  - RL 选择 CVODE 或 QSS（arXiv 2604.00264）【摘要】。
  - pyJac【记忆】。
- **SpMV**：AlphaSparse（SC22）、Auto-SpMV（arXiv 2302.05662）、WISE（PPoPP23）【检索】。
- **DSL 与代码生成**：OP2（检索）、Devito（检索）、OPS / Kokkos / Firedrake（记忆）。
- **自动调参与超优化**：Kernel Tuner（FGCS 2018）【检索】；Mirage（OSDI 2025，见 ForgeKernel 参考文献）。

---

### 2. 开源代码表

最近提交日期来自 GitHub Atom feed，查询时间 2026-11-18。

| 名称 | 链接 | 许可证 | 最近提交 | 硬件 / 语言 | 可复用 harness | 核实 |
|---|---|---|---|---|---|---|
| KernelBench | github.com/ScalingIntelligence/KernelBench | MIT | 2026-03-05 | NVIDIA（CUDA/Triton/CuTe/TileLang/TK）、AMD HIP | 有，run_and_check 和 fast_p 指标 | 原文 |
| robust-kbench | github.com/SakanaAI/robust-kbench | Apache-2.0 | 2025-11-22 | CUDA | 有，执行器、正确性检查与 profiling | 原文 |
| GEAK（v3） | github.com/AMD-AGI/GEAK | LICENSE.md 正文为 Apache-2.0 加 AMD 版权声明 | 2026-11-18 | AMD MI300X/MI355X、RDNA4；HIP/Triton/FlyDSL | 仓库级流程，有固定评测契约 | 原文 |
| CUDA-L1 | github.com/deepreinforce-ai/CUDA-L1（页面显示为 ornith-ai/CUDA-L1） | MIT | 2025-11-03 | A100/H100/L40 等 | 页面上只见优化后的 kernel 与 eval，未见训练代码 | 原文 |
| OpenEvolve（AlphaEvolve 开源实现） | github.com/algorithmicsuperintelligence/openevolve | Apache-2.0 | 2026-11-18 | 通用（含 Metal kernel 示例） | 通用进化框架 | 原文 |
| FlashInfer-Bench | github.com/flashinfer-ai/flashinfer-bench | Apache-2.0（据页面） | 2026-09-25 | NVIDIA | 有，trace schema 加 CLI | 原文 |
| SOL-ExecBench | github.com/NVIDIA/SOL-ExecBench | Apache-2.0 | 2026-07-15 | B200 | 有，锁频、清 L2、静态防作弊 | 检索 + LICENSE |
| K-Search | github.com/caoshiyi/K-Search | Apache-2.0 | 2026-06-01 | NVIDIA | — | 检索 + LICENSE |
| KDA（NVIDIA 与 MIT HAN Lab） | github.com/NVlabs/kda（mit-han-lab/kernel-design-agents 内容相同） | 代码 Apache-2.0，文档与 skills 为 CC-BY-4.0 | 2026-10-19 | 仅 B200/B300 | agent 工作流 | LICENSE 原文；功能描述来自检索 |
| VibeCodeHPC | github.com/Katagiri-Hoshino-Lab/VibeCodeHPC-jp | MIT | 2026-03-25 | 超算；多 CLI | 多 agent 框架 | LICENSE + 幻灯片 |
| ParEval | github.com/parallelcodefoundry/ParEval | 检索称 MIT（LICENSE 首行只有 UMD 版权） | 2025-11-04 | CPU/GPU 多模型 | 有 | 检索 |
| ARI / HPC-AutoResearch | github.com/kotama7/ARI | MIT | 2026-07-30 | — | 研究自动化 | LICENSE |
| DeepFlame | github.com/deepmodeling/deepflame-dev | GPL-3.0 | 2026-11-18 | 基于 OpenFOAM 的 GPU 求解器 | CoCo agent 未见于仓库首页 | 原文 |
| CANN Bench | 托管在 GitCode，具体 URL 未查到 | ? | ? | Ascend | 有（据 CSDN 报道） | 检索 |

没有找到公开代码的：Forge 全系列（arXiv 页无链接）、SparseDitto（已读的前 10 万字符中没有）、AUTO（只有 Zenodo 上的 KernelBench 报告）、CUDA Agent（只有项目页 cuda-agent.github.io）、GPUPhysBench（称将开源）、MSKernelBench（只有演示页）。没有逐一检查的：KernelClaw、STARK、EGG、CuBridge、KLineage、CAKE、Kernel Forge（2607.24762）、HPCAgent-Bench、PETSCAgent-Bench。

---

### 3. 商业软件 / 厂商工具表

| 名称 | 年份 | 链接 | 内容 | 重叠 | 核实 |
|---|---|---|---|---|---|
| NVIDIA KDA（Kernel Design Agents） | 2026 | NVlabs/kda | agent 驱动的 CUDA kernel 工作流，自称早期研究原型；在 MLSys 2026 竞赛中获名次 | 中：ML 算子 | LICENSE 原文；其余来自检索 |
| NVIDIA SOL-ExecBench 与排行榜 | 2026 | 见上表 | 以硬件极限（SOL）为参照评分；提交需要 NVIDIA 账号 | 低–中 | 检索 |
| Cursor × NVIDIA 多 agent kernel | 2026-04-14 | cursor.com/blog/multi-agent-kernels | 3 周优化 235 个 SOL-ExecBench 问题，几何平均 1.38×，全部是 ML 负载 | 中：通用 coding agent 的规模化案例 | 原文 |
| AMD GEAK v3 | 2026-07-20 | rocm.blogs.amd.com（kernel-optimization-agent） | 仓库级 HIP/Triton/FlyDSL 优化，产出可审 patch；负载为点云、rocPRIM、LLM 算子 | 中 | 原文 |
| AMD 的 CUDA→HIP AI 移植 | — | — | 没有找到官方产品；只有 hackathon 项目 | — | 检索 |
| Intel | — | — | SYCLomatic 是规则式迁移工具，宣称自动迁移 90–95%；没有找到官方 LLM 迁移 agent。Intel Labs 有 Xe-Forge（2605.26118）和 KernelFoundry（2603.12440）论文 | 低 | 检索 |
| 华为 CANNBot | 2026 | Huawei Connect 2026 二手报道 | 开源的 Ascend 算子生成多 agent（7 阶段，与 PyPTO 结合） | 低：NPU 与 AI 算子 | 检索（没找到官方仓库） |
| Meta KernelEvolve / PyTorch KernelAgent | 2026 | ISCA 论文；pytorch.org 博客 | 内部 DLRM kernel agent；Triton 加 Nsight 引导 | 低 | 检索 |
| OpenAI 科学计算 agent 报告 | 2026-07 | openai.com/index/scientific-computing-agentic-ai | 据检索摘要：8 个项目，含一项 GPU-native 重写，强调测试通过不等于正确 | 中 | 页面 403，仅检索摘要 |
| DOE Genesis Mission skills | 2026 | R&D World 报道 | 七个国家实验室提供 35 个 agent skill | 低 | 检索 |
| Anthropic 官方 HPC 移植案例 | — | — | 没找到官方案例；NICAM、CReSS、GeoFEM 都是学术方用 Claude Code 完成的 | — | 检索 |

---

### 4. 四个专门问题的回答

**(1) 非结构网格、稀疏、数据相关算子或刚性 ODE 上是否已有 agent 生成 kernel 的工作？有，但都不在 OpenFOAM 的 LDU / fvMatrix 算子上。**
- **稀疏且数据相关**：
  - SparseDitto 按每个矩阵专用化，是最强的冲突。
  - CUDAMaster 覆盖 SpMV 多格式，但用随机矩阵。
  - Nagoya 组做了 ICCG 移植和残差约束的求解器生成基准。
  - Deopt-Reopt 包含 SpMM。
- **非结构网格或不规则访问**：
  - FESOM2 的移植是翻译，不是调优。
  - GPUPhysBench 覆盖 FEM、布料、碰撞、CG 和多重网格。
  - FRNN 近邻搜索案例。
- **刚性化学**：
  - AUTO 只做了 Robertson 3 组分玩具问题，没有接入 CFD。
  - DeepFlame CoCo 只有宣称，没有数据。
- **没有找到**：用 agent 为真实机理（几十到上百组分）加 CVODE/Rosenbrock 生成 GPU kernel 并接入 CFD 的工作。

**(2) 真实 HPC 代码库上的端到端 agent GPU 化**
- 已有：FESOM2、NICAM、CReSS、GeoFEM、GAMESS、Geant4 函数级（CDES）、ForgeStencil 的 100 个应用（含 hypre 与 HPCG 的 stencil 部分）。
- **OpenFOAM、SU2、Nek、PETSc 和 hypre 作为“被 agent GPU 化的目标”：都没有检索到**。PETSc 相关工作只评价“用库是否得当”。

**(3) 迭代法里换算法会改变迭代次数，现有工作怎么验收**（检索到的做法）
- **真残差门控，算法自由**：
  - GPUPhysBench：线性和 Newton 求解按真残差判定。
  - Nagoya 稀疏求解器基准：用 binary128 重算 ‖b−Ax‖/‖b‖ ≤ τ，只有通过的提交按求解时间排名，明确防止硬编码。
- **分阶段**：FESOM2 先严格直译，CPU 上逐位一致，再在 GPU 上看多年统计接近。
- **统计与集合**：NICAM 用 100 成员集合；FESOM2-JAX 用 60 年气候统计。
- **dump 逐元素比对加应用级验证**：CReSS，并据此发现 5 个阈值分支或抵消误差的 kernel。
- **差分故障注入**：GAMESS 把“迭代数与比特扰动的关系”本身作为可比量。
- **等价性阶梯**：ForgeTrain 从 Bit-for-Bit 逐级放宽到 Surpass。
- **应用自带检查加不退化下限**：ForgeStencil。
- **没有找到**把“迭代次数和每次迭代耗时分开报告、用物理量（QoI）加残差联合验收 CFD 时间推进”的工作。这一点可以作为我们的贡献。

**(4) 实验中必须对照的系统或基线**
1. **只给目标的通用 agent**：按 JustGoal 协议跑 Claude Code 和 Codex（参照 2608.14560、2609.31980；GPUPhysBench 里的 harness 列表可作参考）。
2. **开源专用 agent**：KDA（只支持 B200/B300，硬件限制要说明）、OpenEvolve（AlphaEvolve 开源实现）、K-Search、GEAK（如果有 AMD 平台）。Forge 系列没有代码，要按论文复现其协议。
3. **领域内人类或非 LLM 方案**：
   - 线性求解：AmgX 或 Ginkgo（OGL / petsc4Foam），cuSPARSE 作为 SpMV 参照，SPUMA 端口。
   - reactingFoam：ChemGen（已接入 OpenFOAM）、DeepFlame GPU 方案、pyJac 或 Pyrometheus。
4. **稀疏专用化**：SparseDitto 没有代码，但应在讨论中对标。按 matrix 或 mesh 专用化的成本可以对照它报告的约 30 分钟、约 20 美元每矩阵。
5. **防作弊**：采用隐藏输入、变异分析（2609.22220）和 SOL 上限检查。

---

### 5. 最接近的 5 项先例，以及我们还剩什么差异

1. **ForgeStencil（2609.06694）**
   - 已有：Kernel 加 App 两级 agent、按 case 专用化、单开关 A/B、100 个应用。
   - 我们剩下的差异：非结构 FV 的面循环 gather/scatter、LDU 寻址、性能随网格拓扑与重编号变化、隐式迭代求解与化学。另外它的验收依赖程序自带检查，没有处理迭代次数变化。
2. **SparseDitto（2608.05033）及 CUDAMaster（2603.07169）**
   - 已有：agent 按矩阵合成 SpMV/SpMM。
   - 我们剩下的差异：真实求解器循环里的端到端收益；OpenFOAM 的 lduMatrix 与预条件和光滑器；矩阵每个时间步变值但结构不变时的专用化摊销。
3. **AUTO（2511.22651）**
   - 已有：agent 优化 GPU 刚性化学 kernel。
   - 我们剩下的差异：真实机理、在 reactingFoam 内集成并做端到端 A/B、明确的容差与物理量验收、化学和输运的耦合。
4. **DeepFlame 2.0 的 CoCo agent（博客）与 DeepFlame GPU**
   - 已有：同属 OpenFOAM 燃烧生态，宣称用 agent 生成 CUDA。
   - 现状：没有方法、数据或代码，需要持续关注；若有发表会成为最直接冲突。我们的差异在于可复现的 agent 协议、对照实验和 laplacianFoam 这类通用 FV 算子。
5. **LLM-agent 移植非结构或遗留代码并做科学验证：FESOM2、CReSS、NICAM、Nagoya ICCG/GeoFEM 与残差基准**
   - 已有：真实代码库、端到端、科学正确性验收。
   - 我们剩下的差异：这些工作做的是翻译或移植，并且有人主导；没有“从参照 kernel 出发、晋升式自动调优、跨算子知识库”，也没有 OpenFOAM。

---

### 6. 未能核实或检索失败的内容，以及检索局限

- **检索通道**：MCP 检索工具不可用；Semantic Scholar 基本 429，所以引文图谱只来自 OpenAlex，2026-11 的新引用可能有滞后；GitHub REST API 429；openai.com 403；CrossRef 没有单独检索；T3（Google Scholar、CNKI、万方）没有用，中文文献（例如国内 OpenFOAM GPU 化与大模型相关工作）基本没覆盖。
- **top-N 截断**：OpenAlex 每个查询只取前 5–25 条，arXiv 每个查询前 20 条，约 50 组查询，没有翻页，长尾可能遗漏。去重按 DOI 或 arXiv ID 合并（例如 LLM-Assisted FORTRAN Translation 的 arXiv 与 ACL 两条已合并）。arXiv 关键词检索只匹配摘要，“没有检索到”不等于不存在。
- **只看到幻灯片引用、没找到原文的**：GeoFEM（LLM4HPCAsia 2026）、ICCG 比较（IPSJ 2026）、Nagoya 稀疏求解器基准（进行中）。
- **只有宣称、没有细节的**：DeepFlame CoCo agent。CANNBot 只有二手报道。
- **没有细读全文的**：大多数条目只读了官方摘要，例如 JustGoal 和 ForgeKernel 的具体数字。SparseDitto、ForgeStencil、MSKernelBench、GPUPhysBench 的 HTML 只读了前 10 万字符（ForgeStencil 后半段已补读）。
- **未逐一核实许可证与活跃度的仓库**：KernelClaw、STARK、EGG、CuBridge、KLineage、CAKE、Kernel Forge、CUDA Agent、PETSCAgent-Bench、HPCAgent-Bench。
- **其他**：Astra 的具体任务来源（SGLang kernel）属记忆，未核实。部分 2026 年 arXiv 编号的序号很大（如 2610.41313、2609.35639），都已经 arXiv API 证实存在。