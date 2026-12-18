> 分线查新报告(线2:化学机理代码生成与 GPU 化学/热物性求解)。由 Opus 5.5 高强度检索代理按 `nature-academic-search` 的 multi-source-search 流程产出,检索日 2026-11-18;原始输出保存在 `metadata/agent_reports/line2_chemistry_raw.md`,此处未改动正文。
> 表中每项都带核实状态;性能数字均为作者或厂商自报;未做本地实验。综合结论与三份报告之间的不一致见 [01 综合对照](01_三条线综合对照与立题判断.md);本地全文与源码见 [文献索引](../ref-paper/文献索引与阅读摘要.md) 和 [源码索引](../ref-code/README.md)。

# 查新报告：化学机理专用 GPU 代码生成与 GPU 化学/热物性求解（截至 2026-11-18）

**检索工具与失败情况**：本次按 nature-academic-search 的 multi-source-search 流程执行。academic-search / paper-search MCP 均不可用，ToolSearch 未找到 search_papers 等工具。T1 层改为直接调用 arXiv API 和 CrossRef API：CrossRef 全部成功；arXiv 约一半查询返回 429。T2 层的 Semantic Scholar API 在无 key 时全部 429。技能自带的 OpenAlex 回退脚本（scripts/academic_search.py）部分成功，部分 429。之后用 WebSearch/WebFetch 打开 arXiv 摘要和 HTML 页、厂商官网、GitHub README 与源码 raw 文件、Mendeley Data 等页面核实。GitHub REST 未认证，查约 28 个仓库后触发限流，gh CLI 也未登录。ScienceDirect、ResearchGate、chemRxiv、Polimi 仓储均返回 403。T3 层（Google Scholar/Scopus/WoS）没有使用，CNKI 未检索。去重以 DOI 为主键，并合并了 arXiv 与期刊双版本。文中所有性能数字都是作者或厂商自报。

---

## 一、关键结论

1. **"LLM/agent 调优化学动力学 GPU kernel"已有直接先例：AUTO（Carreon, Sharma, Raman，arXiv:2511.22651，2025-11 v1，2026-08 v2）。**
   - 做法：Strategist + 多个 Implementor agent（GPT-OSS-120b）对 GPU 化学积分代码做探索/利用式搜索。作者报告最高比实验室手工优化代码快 1.74×；正文约 1.6×；在 10⁶ 单元时为 0.9×，即反而略慢，作者归因于基线的 early-exit 逻辑。
   - 局限：测试问题只有 Robertson 3 组分 3 反应。没有真实燃烧机理，不做机理驱动的代码生成，不接 CFD，不强制 FP64（最优解为混合精度加 FP64 累加），代码未公开。
   - 同组还有 Chain of Unit-Physics（arXiv:2512.01010）：多 agent 生成 0D H₂ 点火求解器，Python + Cantera，显式 RK4，未说明在 GPU 上运行。与我们的重叠较低。
   - 结论：不能声称"首个 LLM 驱动的化学 GPU kernel 调优"。可以主张的差异是"真实机理 + 解析雅可比/符号稀疏 LU + 刚性自适应积分 + OpenFOAM 生产求解器内闭环验证"。
2. **"按机理 + 按硬件"的代码生成早已存在，都是固定模板或规则，没有 LLM。**
   - KPPA（Linford et al. 2011, TPDS）：基于 KPP，按平台参数化生成 CUDA/多核化学 kernel。
   - pyJac-v2（Curtis 2018）：SIMD/SIMT 向量化，可选向量宽度和数据布局。
   - KinetiX（2025）：按 GPU/CPU 分别做循环展开、减少 exp 调用、限制活跃变量等优化。
3. **OpenFOAM 上的 GPU 刚性化学在 2025–2026 年已有成熟工作，是最需要对比的基线。**
   - GPSODE（Dang…Chen, CPC 2026）：作者报告在 OpenFOAM 内化学部分比单核快 172×；多 GPU 对比 32 核节点，化学 18.4×、整体 10.1×；MIT 许可。
   - Cai et al.（Fuel 2026）：全解析化学动力学 + 异构 CPU/GPU 的 OpenFOAM 框架（检索片段中称 preJacGPUFoam）。作者报告 ODE 部分 >100×，整体 6–8×。
   - ChemGen（arXiv:2510.10005）：机理代码生成并接入 OpenFOAM，作者报告比原生化学求解器快约 4×；页面未提 GPU。
4. **经检索，没有一项工作同时具备以下全部要素**：LLM agent、真实机理专用代码生成（含解析雅可比和符号稀疏分解）、GPU 上逐单元自适应刚性积分、在 OpenFOAM（ESI）reactingFoam 内单开关 A/B 并按 FP64 验证。

---

## 二、论文表

| 名称 | 年份 | 链接 | 做了什么（一句话） | 与设想的重叠 | 核实状态 |
|---|---|---|---|---|---|
| **A. LLM/agent 相关** | | | | | |
| AUTO: Automated Design Optimization via Strategic Search with LLMs（Carreon, Sharma, Raman） | 2025/2026 | arXiv:2511.22651 | LLM 多 agent 搜索优化 GPU 化学积分代码（Robertson 问题），最高 1.74×（摘要）；另做了 GEMM 和 KernelBench | **高**：同为 LLM 调优 GPU 化学 kernel。但只是玩具机理，无机理代码生成、无雅可比/稀疏 LU 特化、无 CFD 集成 | 已打开原始页面核实（abs + HTML 正文） |
| Chain of Unit-Physics（Sharma, Raman） | 2025 | arXiv:2512.01010 | 多 agent 加物理单元测试约束，生成 0D H₂ 点火求解器（Python/Cantera/RK4），比专家实现快约 33.4% | 中-低：同为 LLM 加物理验证闭环，但不涉及 GPU，也不是机理专用 kernel | 已打开原始页面核实 |
| Self-Optimizing GPU Kernels for Computational Chemistry: An Autonomous Acceleration Laboratory（Pérez-Sánchez） | 2026 | 10.26434/chemrxiv.15007561/v1 | 三种模式（规则搜索 / LLM 写 kernel / Codex CLI agent）生成 CUDA，先过正确性门、再过性能门 | 中：方法论相近（agent + 校验门）。具体针对哪些化学 kernel 未知 | 仅检索摘要（CrossRef 摘要被截断，chemRxiv 返回 403） |
| FlamePilot（Xiao…Chen） | 2026 | arXiv:2601.01357 | 面向 OpenFOAM/DeepFlame 的 LLM agent，自动读文献、配置算例 | 低：只做工作流自动化，不生成 kernel | 仅检索摘要 |
| ForgeKernel（OpenBMB；README 标注论文为 arXiv:2611.04998） | 2026 | github.com/OpenBMB/ForgeKernel | 自演化 GPU kernel agent，面向注意力、GEMM、卷积等深度学习算子 | 低：方法参照，不涉及化学 | 已打开 README（论文号未单独核实） |
| ForgeStencil（OpenBMB） | 2026 | github.com/OpenBMB/ForgeStencil | Kernel Agent + App Agent 自动生成并部署 stencil 算子，覆盖 100 个应用 | 低-中：方法参照，未提化学或 OpenFOAM | 已打开 README |
| Kernel Forge（Brodsky et al.） | 2026 | arXiv:2607.24762 | 用 MCTS 的 agent harness 优化 PyTorch 模型 kernel | 低 | 已打开原始页面核实 |
| **B. 机理专用代码生成** | | | | | |
| pyJac（Niemeyer et al.） | 2017 | 10.1016/j.cpc.2017.02.004；arXiv:1605.03262 | 生成 C/CUDA 解析雅可比 | 高（覆盖代码生成部分） | 仅检索摘要 |
| pyJac-v2：Using SIMD and SIMT vectorization…（Curtis, Niemeyer, Sung） | 2018 | 10.1016/j.combustflame.2018.09.008；arXiv:1809.01029 | 新的方程表述使雅可比稀疏度达 28.6–92%；基于 OpenCL 做 SIMD/SIMT 向量化，研究数据布局与向量宽度；GPU 稀疏雅可比比有限差分快 45× | 高：直线化、稀疏、向量化都已覆盖 | 已打开原始页面核实 |
| KinetiX（Danciu, Frouzakis） | 2025 | 10.1016/j.cpc.2025.109504；arXiv:2411.02640 | 从 Cantera YAML 生成燃料专用的源项、热物性、混合平均输运代码；GPU 端做展开、减少 exp、限制活跃变量；GPU 上比 PelePhysics 快 1.7× | 高（热物性/输运代码生成直接重叠） | 已打开原始页面核实 |
| Symbolic construction of QSS chemical Jacobian（Hassanaly et al.，CEPTR/PelePhysics） | 2024 | 10.1016/j.combustflame.2024.113740；arXiv:2405.05974 | 符号生成 QSS 机理的产率和解析雅可比 C++ 代码，配合 CSE，并讨论其内存代价 | 高（CSE、符号雅可比） | 仅检索摘要 |
| ChemGen（Johnson et al., NRL） | 2025 | arXiv:2510.10005 | 生成热物性、源项、解析导数的 C++ 代码，并提供隐式积分器、线性求解器和预条件；接入 OpenFOAM 后约 4× | **高**（OpenFOAM + 机理代码生成）。页面未提 GPU，也不用 LLM | 已打开原始页面核实 |
| Automated Code Generation for… Detailed Chemistry in OpenFOAM（Zirwes et al.） | 2018 | 10.1007/978-3-319-68394-2_11 | 为 OpenFOAM 自动生成反应速率代码，总时间最多减少 40%；作者后续工作报告比标准化学快 10× | 高（CPU 版本的同类思路） | 仅检索摘要 |
| Pyrometheus（Cisneros-Garibay et al.） | 2025/2026 | 10.1016/j.cpc.2025.109987；arXiv:2503.24286 | 符号化热化学，生成 Python/C++/Fortran（MFC 中为 OpenACC），支持自动微分 | 中-高 | 仅检索摘要 |
| TChem v3（Kim et al.） | 2023 | 10.1016/j.cpc.2022.108628 | 基于 Kokkos，批量样本并行，雅可比用有限差分或 SACADO 自动微分 | 中：可移植批量化，但不是直线化特化代码 | README 原文已打开；论文仅检索摘要 |
| KPPA: Automatic Generation of Multicore Chemical Kernels（Linford et al.） | 2011 | 10.1109/tpds.2010.106 | 基于 KPP，按平台参数化生成 CUDA/多核化学 kernel | **中-高**：最早的"按机理 + 按硬件"生成（大气化学） | 仅检索摘要 |
| EMAC GPU 化学（Alvanos, Christoudias） | 2017 | 10.5194/gmd-10-3679-2017 | 把 KPP 生成的 Fortran Rosenbrock 源到源转成 CUDA；kernel 4.5×/20.4×，整体应用 1.75× | 中（大气领域） | 仅检索摘要 |
| KROME-X（Lupi, Grassi, Bovino） | 2026 | arXiv:2610.28917 | 按反应网络生成 RHS 和解析雅可比，运行时为 C++ 版 CVODE BDF，支持 GPU；数百组分时 GPU 反而不如 CPU | 中（天体化学） | 已打开原始页面核实 |
| Matrix formulation of kinetics for GPUs（Barwey, Raman） | 2021 | 10.3390/en14092710 | 把化学动力学写成矩阵运算，以利用 GPU（cuBLAS） | 中 | 仅检索摘要 |
| Mutation++（Scoggins et al.） | 2020 | 10.1016/j.softx.2020.100575 | CPU 上的热力学/输运库（等离子体） | 低 | 仅检索摘要 |
| **C. GPU 刚性 ODE 批量求解** | | | | | |
| Niemeyer & Sung（RKC-GPU） | 2014 | 10.1016/j.jcp.2013.09.025；arXiv:1309.2710 | 显式 RKC 方法上 GPU：甲烷最高 57×（对比 6 核 VODE）；刚性增大后优势变小，大步长时反而更慢 | 中 | 已打开原始页面核实 |
| Curtis et al.（GPU 隐式 RK 与指数积分，配合 pyJac；代码为 accelerInt） | 2017 | 10.1016/j.combustflame.2017.02.005；arXiv:1607.03884 | 单 GPU 约等于 12–38 核 CVODE；最刚性的甲烷工况因线程发散只相当于约 3 核；GPU 上改用有限差分雅可比慢 7–241× | 高（证明解析雅可比的必要性，并量化发散问题） | 已打开原始页面核实 |
| Stone et al.（GPU/MIC/CPU 向量化对比） | 2016/2018 | arXiv:1608.05794 | 比较"每线程一个单元"与"每 warp 一个单元"等映射方式 | 中 | 仅检索摘要 |
| Sewerin & Rigopoulos | 2015 | 10.1016/j.combustflame.2014.11.003 | 用 OpenCL 实现隐式 RK 刚性 GPU 积分 | 中 | 仅检索摘要 |
| Shi et al.（GPU 显式 + CPU 隐式混合） | 2012 | 10.1016/j.combustflame.2012.02.016 | 按刚性分派：非刚性单元在 GPU 上显式积分，刚性单元在 CPU 上用 DVODE | 中（按刚性分组的早期做法） | 仅检索摘要 |
| SUNDIALS GPU（Balos et al.） | 2021 | 10.1016/j.parco.2021.102836 | SUNDIALS 的 GPU 支持 | 中 | 仅检索摘要 |
| SUNDIALS for many independent ODE systems（Balos, Day…） | 2024/2025 | 10.1177/10943420241280060；arXiv:2405.01713 | Pele/Nyx 批量锁步积分；MAGMA 批量直接法比 cuSPARSE 快 1.5–10×；按工作量重组 ODE-grid 节省 10–15% | 高（GPU 批量刚性求解的权威经验） | 已打开原始页面核实 |
| Ginkgo batched sparse iterative for computational chemistry（Aggarwal et al.） | 2021 | 10.1109/scala54577.2021.00010 | 批量稀疏迭代线性求解器用于化学系统 | 中 | 仅检索摘要 |
| Kokkos Kernels batched sparse solvers（Liegeois et al.） | 2023 | 10.1109/tpds.2023.3249110 | 性能可移植的批量稀疏线性求解器 | 低-中 | 仅检索摘要 |
| **GPSODE**（Dang, Cai, Zhang, Zhang, Mao, Wang, Chen） | 2026 | 10.1016/j.cpc.2026.110315；数据 10.17632/4wkk5bbd5j.1 | GPU 原生 SD-SEULEX：状态检测、活跃集索引压缩、设备端调度（作者报告约为基线 SEULEX 的 2×）；接入 OpenFOAM 后对单核 172×；多 GPU 对 32 核节点化学 18.4×、整体 10.1×；MIT | **高**：与我们要做的 seulex 类 GPU 化 + OpenFOAM 直接重叠 | 已打开 Mendeley 原始页；论文正文未读（403） |
| A GPU-accelerated stiff ODE solver… fully analytical chemical kinetics…（Cai, Ban, Dang…Chen） | 2026 | 10.1016/j.fuel.2025.137627 | 全解析化学 + 异构 CPU/GPU 的 OpenFOAM 框架；ODE 部分 >100×，CFD 整体 6–8× | **高** | 仅检索摘要（ScienceDirect 返回 403） |
| Hybrid CPU-GPU paradigm（Ghioldi, Piscaglia） | 2024 | 10.1002/fld.5297（另见 10.1016/j.compfluid.2023.106041） | 自适应多块显式 GPU ODE 求解器，作为 CUDA 动态库链接到 OpenFOAM，最高 10× | 中-高 | 仅检索摘要（CrossRef 摘要） |
| GPU compressible combustion solver（Carreon, Singh…Raman） | 2025 | arXiv:2510.23993 | "bulk-sparse"策略：先统计活跃单元 → 全体单元每次最多走 5 步 → 活跃数少于 10⁴ 后用索引表只积分剩余单元；化学部分最高 6× | 高（自适应步长处理的直接方案） | 已打开原始页面核实（HTML 正文） |
| **D. OpenFOAM 集成（CPU）与替代路线** | | | | | |
| DLBFoam（Tekgül et al.） | 2021 | 10.1016/j.cpc.2021.108073 | 化学动态负载均衡 | 中（CPU 基线） | 仅检索摘要 |
| Fast reactive flow… analytical Jacobian and DLB in OpenFOAM（Morev et al.）；会议版 arXiv:2112.05834 | 2022 | 10.1063/5.0077437 | DLBFoam + pyJac + LAPACK；会议版报告比标准 OpenFOAM 快 200× | 高（CPU 强基线） | 已打开 arXiv 页面 / CrossRef 摘要 |
| Vectorized chemistry integration in OpenFOAM（Curtis et al.） | 2022 | 10.1016/j.cpc.2022.108409；arXiv:2205.05681 | pyJac + OpenCL SIMD 积分器接入 OpenFOAM，比原生快 33–35× | 高（CPU） | 已打开原始页面核实 |
| A high-performance chemistry solver… in OpenFOAM（Chi, Hui, Ji, Wang） | 2025 | 10.1063/5.0297050 | 不依赖代码生成，优化速率计算、雅可比构造和负载均衡，约 10×，并称优于 DLBFoam | 中（CPU 基线） | 已打开北航机构页 |
| Chemistry load balancing model for OpenFOAM（Gärtner et al.） | 2024 | 10.1016/j.cpc.2024.109322 | 化学负载均衡 | 低-中 | 仅检索摘要 |
| Sparse analytical Jacobian + DLB（Yang et al.） | 2024 | 10.1063/5.0217601；arXiv:2311.14941 | speedCHEM 稀疏解析雅可比 + DLB + OpenMP + LTS，≥31× | 中 | 已打开 arXiv 页面 |
| ISAT + DAC（Contino et al.，即 OpenFOAM TDAC 的来源） | 2011 | 10.1016/j.proci.2010.08.002 | 表格化 + 动态降维 | 低（替代路线） | 仅检索摘要 |
| DeepFlame / DeepFlame 2.0 / GPU+ML 框架（Mao et al.） | 2023/2025 | 10.1016/j.cpc.2023.108842；10.1016/j.cpc.2025.109595；arXiv:2312.13513 | OpenFOAM + Cantera + Torch；全 GPU 低马赫求解器，用 DNN 替代化学积分 | 低-中（神经网络替代路线） | 仅检索摘要；README 已打开 |
| GPU/ANN LES（Zhang et al.） | 2024 | arXiv:2402.18858 | 用 GPU 加 ANN 替代化学积分 | 低（替代路线） | 仅检索摘要 |

---

## 三、开源代码表

活跃时间取自 GitHub API 的 pushed_at，查询日期为 2026-11-18。

| 名称 | 链接 | 许可证 | 最近活跃 | GPU 后端 | 与 OpenFOAM 对接 | 重叠 | 核实状态 |
|---|---|---|---|---|---|---|---|
| pyJac | github.com/SLACKHA/pyJac | MIT | 2026-08-10 | C/CUDA | 已被 DLBFoam、Curtis 2022 用于 OpenFOAM | 高 | API + 描述已核实 |
| pyJac-v2 | github.com/SLACKHA/pyJac-v2 | MIT | 2019-01（停滞） | OpenCL SIMD/SIMT | 间接 | 中 | API 已核实 |
| accelerInt | github.com/SLACKHA/accelerInt | MIT | 2019-05（停滞） | CUDA（据论文） | 无现成接口 | 中 | API 已核实；后端仅凭论文 |
| KinetiX | github.com/bogdandanciu/KinetiX | BSD-2 | 2025-02-27 | OCCA（CUDA/HIP），SYCL 为可选依赖 | 未见 | 高 | README + API 已核实 |
| PelePhysics（CEPTR、CVODE reactors） | github.com/Pele-Suite/PelePhysics | API 返回 NOASSERTION（应为 BSD 类，未核实） | 2026-11-13 | AMReX（CUDA/HIP/SYCL，凭记忆）；cuSolver batched QR、预计算 Gauss-Jordan、GMRES（文档已核实） | 未见 | 高 | README/文档已打开 |
| SUNDIALS | github.com/LLNL/sundials | BSD-3 | 2026-11-17 | CUDA/HIP/SYCL，MAGMA/Ginkgo/cuSolver 接口（部分凭记忆） | 可作为库链接 | 中 | API 已核实 |
| Ginkgo（batched solvers） | github.com/ginkgo-project/ginkgo | BSD-3 | 2026-11-18 | CUDA/HIP/SYCL | 已有 OGL（OpenFOAM 线性求解器插件，与化学无关，未核实） | 中 | API 已核实 |
| Zero-RK | github.com/LLNL/zero-rk | BSD-3 | 2026-11-18 | CUDA + MAGMA（cmake/gpu.cmake 中 ENABLE_GPU/ENABLE_MAGMA，已读源码） | 有 cfd_plugin 通用耦合；未找到 OpenFOAM 适配；CONVERGE 6 的 GPU 化学即改编自它 | 高（强 GPU 基线） | 源码文件已核实 |
| TChem | github.com/sandialabs/TChem | BSD-2 | 2025-08-29 | Kokkos | 有 C/Fortran 接口，未见 OpenFOAM | 中 | README 原文已核实 |
| DLBFoam | github.com/Aalto-CFD/DLBFoam | GPL-3.0 | 2026-11-13 | 无 GPU | Foundation 版（dev 及最近三个正式版），README 未提 ESI 版 | 高（CPU 基线） | README 已打开 |
| DeepFlame | github.com/deepmodeling/deepflame-dev | GPL-3.0 | 2026-11-18 | CUDA 全 GPU 低马赫求解器、AmgX、DNN；刚性 ODE 仍在 CPU 上用 CVODE | 基于 OpenFOAM（部分沿用 v7） | 中 | README 已打开 |
| GPSODE | 10.17632/4wkk5bbd5j.1（Mendeley Data） | MIT | 2026-08-12 发布 | CUDA | 有 OpenFOAM 集成和 C 接口 | **高** | Mendeley 页已打开；GitHub 地址未找到 |
| ChemGen | 论文称 NRL Open License（source-available） | — | 2025-12（论文 v3） | 未提 | 已接入 OpenFOAM | 高 | 论文页已核实；仓库未找到 |
| Pyrometheus | PyPI pyrometheus；GitHub pyrometheus 组织 | MIT（据 PyPI） | — | 生成 OpenACC/JAX 等 | 无 | 中 | 仅检索摘要 |
| Cantera | github.com/Cantera/cantera | API 返回 NOASSERTION（应为 BSD-3，凭记忆） | 2026-11-01 | 无 GPU | DeepFlame 有耦合 | 低 | API 已核实 |
| Mutation++ | github.com/mutationpp/Mutationpp | LGPL-3.0 | 2026-11-05 | 无（凭记忆） | 无 | 低 | API 已核实 |
| ForgeKernel / ForgeStencil | github.com/OpenBMB/ForgeKernel、github.com/OpenBMB/ForgeStencil | Apache-2.0 | 2026-11-11 / 2026-08-04 | CUDA / CuTe DSL | 无 | 方法参照 | README 已打开 |
| AmgX | github.com/NVIDIA/AMGX | API 未返回许可证 | 2026-07 | CUDA | DeepFlame 用于线性求解 | 低 | API 已核实 |

**OpenFOAM ESI v2606 本身**：官方页面说明 v2606 首次加入基于 C++ std::execution 的 GPU offloading 分支（Keysight/OpenCFD、STFC、Exeter、AMD、NVIDIA 合作），覆盖场代数、线性求解器和边界条件，计划在 v2612 合入。页面未提化学或热物性（已打开 openfoam.com/node/684）。

---

## 四、商业软件表

| 名称 | 年份/版本 | 链接 | GPU 化学能力（官方可核实部分） | 重叠 | 核实状态 |
|---|---|---|---|---|---|
| Ansys Fluent 原生 GPU 求解器 | 2025 R1/R2；2026 R1 | ansyshelp「Features Supported by the Fluent GPU Solver」（v261）；ansys.synopsys.com Fluent 产品页 | 支持体积反应组分输运、Finite-Rate/No TCI 与 EDM、Stiff Chemistry Solver、FGM。2026 R1 产品页称刚性有限速率化学求解器提速 2×，TFM 可与 chemistry agglomeration 同时使用 | 中：通用模板化求解器，不按机理生成代码 | 文档页和产品页已打开；"2025 R2 起 GPU 支持 chemistry agglomeration"来自用户论坛，仅检索摘要 |
| Simcenter STAR-CCM+ | 2606（2026-07-01） | blogs.sw.siemens.com/simcenter/simcenter-star-ccm-2606-released/ | 新增 GPU-native complex chemistry solver，面向多组分燃烧；无性能数字 | 中 | 官方博客已打开；LFC 聚类、EDC/TFM 上 GPU 等细节来自二手页面，仅检索摘要 |
| CONVERGE 6 | 6.x | convergecfd.com/products/converge-cfd-software | GPU 求解器支持详细化学和多 GPU，化学求解器改编自 LLNL Zero-RK；无性能数字 | 中-高（Zero-RK 路线） | 产品页已打开；"CONVERGE 5 的 GPU 为 SYCL 冷流"仅检索摘要 |
| Cadence Fidelity CharLES | 2025 | Cadence 博客（Solar Turbines 案例） | 在 GPU 上跑反应流，但用 FPV 表格化化学，不是详细化学积分 | 低 | 仅检索摘要 |
| Ansys Chemkin | — | — | 未查到 GPU 化学的官方信息 | — | 查不到 |
| Cantera 的商业衍生 | — | — | 未查到 | — | 查不到 |

---

## 五、对"特别要回答"的问题

### 1. 是否有人做过 LLM/agent 生成或调优化学 GPU kernel，或按机理 + 按硬件自动调优？
- **LLM 调优化学 GPU kernel：有，AUTO（arXiv:2511.22651）。** 但只用 Robertson 问题。在大规模（10⁶ 单元）时输给带 early-exit 的基线（0.9×）。不涉及雅可比/LU 特化、真实机理和 CFD 集成，也没有开源。
- **按机理 + 按硬件的代码生成：有，均为非 LLM 的固定模板或规则。**
  - KPPA（2011）：按平台参数化生成 CUDA/多核代码。
  - pyJac-v2（2018）：可选向量宽度和数据布局。
  - KinetiX（2025）：CPU、GPU 各一套手工启发式优化。
  - Pyrometheus：同一符号表示生成多种目标语言。
  - 以上都没有自动搜索或 autotuning 环节，这部分已经过检索。
- **其他检索结果**：ForgeKernel/ForgeStencil、Kernel Forge、通用 KernelBench 类工作都不涉及化学。chemRxiv 2026 的自治加速实验室用 Codex CLI 生成 CUDA，但具体覆盖哪些 kernel 未能核实。

### 2. 现有生成器覆盖了哪些优化，固定模板还留下什么空间？

**已覆盖（经核实）：**
- 直线化/展开：pyJac、CEPTR、KinetiX（`--unroll-loops`）、Zirwes 的 OpenFOAM 代码生成。
- 公共子表达式消除：CEPTR 的 QSS 符号雅可比用了 CSE，作者指出它会增加内存/寄存器压力；KinetiX 消除冗余运算，减少 exp 调用。
- 稀疏雅可比：pyJac-v2（稀疏度 28.6–92%）；Zero-RK 的稀疏预条件；PelePhysics 先生成稠密雅可比再"稀疏化"，文档承认这一步在 CPU 上开销很大。
- SIMD/GPU 向量化：pyJac-v2（SIMD/SIMT、数据布局）、KinetiX（OCCA CUDA/HIP）、KPPA（CUDA）、Pyrometheus（OpenACC）。
- 压力相关反应：CEPTR 对 PLOG 只能固定在单一压力下生成（文档已核实）；pyJac 支持 falloff/PLOG/Chebyshev 属于凭记忆，未核实。
- 符号稀疏 LU：KPP 系列在大气化学中长期生成机理专用的稀疏 LU 代码（凭记忆，未逐篇核实）。燃烧侧没有检到开源工具对固定稀疏模式生成直线化 LU 并接入 GPU 刚性积分。这一点不能断言不存在，只是本次未检到。

**固定模板做不到的部分（以下为基于文献的推断，非文献结论）：**
- 按"机理 × GPU 型号"联合选择：线程映射（每线程一个单元 / 每 warp 一个单元）、寄存器溢出与重算的权衡、CSE 粒度、数据布局、是否把速率/雅可比/LU 融合成一个 kernel。KinetiX 和 CEPTR 的 GPU 优化都是作者手调的启发式规则，Hassanaly 也指出 CSE 带来内存代价，说明这里存在取舍空间。
- LU 主元顺序与填充最小化和积分器（雅可比重用、step 策略）的协同设计。
- 与 OpenFOAM 数据结构对接、逐单元误差守门的闭环验证。
- 另外，AUTO 在 10⁶ 单元时输给 early-exit 基线，说明 LLM 搜索未必胜过领域启发式，需要把领域知识写进搜索空间。

### 3. 逐单元自适应步长在 GPU 上的已知处理方法（均为作者报告）
- **批内锁步、共享步长**（SUNDIALS/Pele，Balos 2024）：最刚性的单元决定整批工作量。按估计工作量重组 ODE-grid 节省 10–15%；tile 化后每 rank 每秒处理的单元数提高 3–4×（A100）；MAGMA 批量直接法比 cuSPARSE 快 1.5–10×。论文把"按相似动力学分组"列为未来工作。
- **每线程独立步进**（Niemeyer 2014、Curtis 2017、accelerInt）：线程发散是主要瓶颈。最刚性的甲烷工况下 GPU 只相当于约 3 核 CVODE。
- **活跃集压缩**：
  - GPSODE 的 SD-SEULEX：GPU 上做状态标记和索引压缩、设备端调度，约为基线 SEULEX 的 2×。
  - Carreon 2025 的 bulk-sparse：全体单元每次最多 5 步并重新计数，活跃数少于 10⁴ 后改用索引表只积分剩余单元，不做数据拷贝。化学部分最高 6×；部分工况（30 组分爆轰）反而慢约 30%。
- **按刚性分派到 CPU/GPU**：Shi 2012（GPU 显式 + CPU DVODE）；Cai 2026 为异构 CPU/GPU（细节未读到）。
- **按刚性排序**：有一篇 AFMC 2016（Eilmer）论文报告对 GPU 单元排序没有带来性能差异。另有检索片段称 RKC-GPU 研究中随机初值比相似初值发散更多（仅检索摘要）。
- **商业软件**：Fluent 的 chemistry agglomeration、STAR-CCM+ 的聚类，都是减少积分次数，而不是处理线程发散。

### 4. 可作为强基线的选项（同一 GPU 可运行、仍在维护、能接 OpenFOAM）
- **GPU 首选：GPSODE**。MIT 许可、CUDA、已接 OpenFOAM、与 seulex 路线同源；但仓库链接需向作者获取。
- **GPU 次选：Zero-RK GPU**。BSD-3、CUDA+MAGMA、有 cfd_plugin C 接口、非常活跃（2026-11-18 仍有提交），且被 CONVERGE 6 商用；但需要自己写 OpenFOAM 适配。
- **通用库组合**：SUNDIALS CVODE + MAGMA 或 Ginkgo 批量求解，配上 pyJac 或 KinetiX 生成的 RHS/雅可比。
- **CPU 强基线**：DLBFoam + pyJac（GPL-3，Foundation 版，需移植到 ESI v2606）；Curtis 2022 SIMD（33–35×，代码维护状态未查）；Chi 2025（约 10×，代码可得性未知）；OpenFOAM 原生 + TDAC。
- **代码生成对照**：KinetiX（GPU 上热物性/输运/速率）；CEPTR（PelePhysics，活跃）；ChemGen（已接 OpenFOAM，但许可受限、未提 GPU）。
- **难以作为基线**：Cai 2026（preJacGPUFoam，可得性未知）、Ghioldi/Piscaglia（代码可得性未知）、accelerInt（2019 后停滞）。

---

## 六、最接近的 5 项先例及剩余差异

1. **AUTO（arXiv:2511.22651）**：剩余差异是真实燃烧机理（数十到数百组分）、按机理生成解析雅可比和符号稀疏 LU、隐式刚性积分器、在 OpenFOAM 生产求解器内单开关 A/B、FP64 下逐单元误差与点火延迟验证、开源可复现。
2. **GPSODE（CPC 2026）及 Cai 等（Fuel 2026）**：已在 OpenFOAM 中做 GPU seulex 类积分，并用活跃集处理逐单元自适应步长。剩余差异是 LLM 驱动的按机理、按硬件生成和调优（它们是手写的固定求解器）。Cai 的"全解析动力学"是否按机理生成代码尚未读到，这是需要优先读全文核实的风险点。
3. **ChemGen（arXiv:2510.10005）**：已有"代码生成 + OpenFOAM + 解析导数 + 隐式积分"。剩余差异是 GPU（页面未提）、按硬件调优、LLM 搜索、刚性排序分批。
4. **KinetiX / pyJac-v2 / CEPTR（含 Hassanaly 2024）**：已覆盖直线化、CSE、稀疏、SIMD/SIMT、GPU 专用启发式和热物性/输运代码生成。剩余差异是模板之外的联合搜索空间、与积分器及 LU 的协同、OpenFOAM 集成。
5. **KPPA（2011）/ KPP→CUDA（Alvanos 2017）**：已有"按机理 + 按平台"生成 CUDA 的 Rosenbrock。剩余差异是燃烧机理（falloff、温度强耦合、能量方程）、现代 GPU、LLM 自动调优、CFD 内验证。

另有两项值得关注：Carreon 2025 的 bulk-sparse 方案是逐单元自适应步长的直接参照；Balos 2024 的锁步批量方案是 Pele 系的标准做法。

---

## 七、未能核实或检索失败的内容，以及检索局限

**工具失败：**
- MCP 工具（academic-search/paper-search）不存在。
- Semantic Scholar API 全部 429。
- arXiv API 约一半查询 429。
- OpenAlex 回退脚本部分 429（含"GPU stiff ODE OpenFOAM""GPU 热物性输运"等查询）。
- GitHub API 未认证，触发限流。
- ScienceDirect、ResearchGate、chemRxiv、Polimi 均 403。
- 因此没有读到全文的有：Cai 2026 Fuel、GPSODE 论文正文、Pérez-Sánchez 2026 完整摘要、Ghioldi/Piscaglia 全文、DeepFlame 2.0 摘要。

**未核实的点：**
- Cai 2026 是否按机理生成代码；"preJacGPUFoam"这一名称仅来自搜索片段。
- GPSODE 的雅可比是否解析、精度是否 FP64、仓库地址。
- ChemGen 仓库地址及是否支持 GPU。
- nekCRF/nekRK 仓库及其与 KinetiX 的关系。
- pyJac 对 PLOG/Chebyshev 的支持、KPP 的符号稀疏 LU、AMReX/SUNDIALS 的完整后端列表（均凭记忆）。
- PelePhysics 与 Cantera 的确切许可证（API 返回 NOASSERTION）。
- ForgeKernel 论文号 arXiv:2611.04998（仅见于 README）。
- FlamePilot 细节（仅检索摘要）。
- STAR-CCM+ 的 LFC 聚类和 EDC/TFM 上 GPU（二手来源）。
- Fluent 2025 R2 的 chemistry agglomeration（论坛来源）。
- NCAR MICM 的 GPU 化学未检索核实。
- Stone & Davis 2013 的 DOI 未核实。

**截断与覆盖：**
- 每条查询的结果数有上限：arXiv 15 条、CrossRef 15 条、OpenAlex 8–12 条、WebSearch 约 10 条。arXiv 关键词检索对 2026 年新论文召回偏低，多项 2026 工作是通过 CrossRef 和网页检索才发现的。
- 中文文献（CNKI/万方）和 Google Scholar 未检索，国内 GPU 化学工作可能有遗漏。
- 未下载任何 PDF，未克隆或运行任何代码。临时脚本仅写在 scratchpad 目录。