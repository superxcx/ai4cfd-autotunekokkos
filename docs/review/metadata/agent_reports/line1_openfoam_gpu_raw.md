# 查新报告：OpenFOAM 及同类非结构 CFD 的 GPU 移植与加速（截至 2026-11-18）

**检索工具与来源。** 本机没有挂载 academic-search / paper-search MCP，ToolSearch 查不到 search_papers、search_semantic_scholar 等工具，所以：
- **T1 arXiv**：直接调官方 API。前两轮成功，之后连续 HTTP 429，后续 arXiv 条目改用 WebFetch 打开 abs/html 页核实。
- **T1 CrossRef**：直接调 REST API，成功。
- **T2**：用技能自带的回退脚本 scripts/academic_search.py（OpenAlex）替代，成功，有 1 次 429。Semantic Scholar 和 Google Scholar 没有用（没有 MCP），因此本报告不含 T3 来源。
- **代码与商业软件**：用 WebSearch、WebFetch、GitHub/GitLab API 核实。两个并行子代理分别核实开源仓库和厂商页面。
- **失败的来源**：cadence.com、mdpi.com 返回 403；GitHub 匿名 API 中途配额耗尽，改用搜索 API 和 raw README。

**核实状态标记：**
- **A1**：打开了全文、PDF 或幻灯片。
- **A2**：打开了摘要页、仓库页或官方页。
- **B**：只有检索元数据、CrossRef 摘要或搜索片段。
- **C**：仅凭记忆，未核实。

**数字口径。** 所有性能数字都是作者或厂商自报。

**去重。** 按 DOI 优先，否则按题名加第一作者合并。已合并的有：SPUMA（arXiv 与 CPC）、Olenik 2025（arXiv 与 LNCS）、Kumar 2026（PASC 与 Zenodo）、DeepFlame（arXiv 与 CPC）。

---

## 一、论文

| # | 名称（作者） | 年份 | 链接 | 做了什么 | 与设想的重叠 | 核实 |
|---|---|---|---|---|---|---|
| 1 | ForgeStencil（Chen, Li, Wan, Gan, Yang, Liu） | 2026 | arXiv:2609.06694 | Kernel Agent 按 stencil 形状、网格、精度逐配置生成 CUDA 专用算子；App Agent 在 100 个真实应用里定位热点、改写、验证。A100 上 37 个用例全部胜过最强公开基线（几何均值 2.35×），应用端到端中位数 1.41× | **高（方法论）**：同样是"按算例专用化 + agent"。但摘要只涉及结构网格 stencil，没有提到 OpenFOAM、非结构 FV 或稀疏线性求解 | A2 |
| 2 | SPUMA（Bnà, Giaquinto, Fadiga 等） | 2025/2026 | arXiv:2512.22215；DOI 10.1016/j.cpc.2025.110009 | OpenFOAM（ESI v2412 基线）整体移植到 GPU，支持 CUDA 和 HIP，统一内存加内存池。DrivAer 上 1 张 A100 约等于 200–300 个 SPR 核（每卡 >10M 单元），能耗最多降 82% | **中高**：同为 ESI 版的整体 GPU 化，已移植 laplacianFoam。但它是人工通用移植，不按算例生成，也不做化学 | A2 |
| 3 | Malenza, Stabile, Spiga 等，用 ISO C++ stdpar 做的加速版 OpenFOAM 原型 | 2025 | arXiv:2507.18268 | 用 `std::execution::par` 和 nvc++ 移植 **laplacianFoam**：梯度与组装循环，加原生 PCG（**对角预条件，非 DIC**），使用 managed memory。组装在 Mesh-M 上 6–9×；大网格用默认分配器反而只有 0.45–0.83×，调了内存池后约 9–11×；I/O 成为剩余瓶颈 | **高（例题相同）**：与我们的 laplacianFoam 例题直接重叠，可作为基线。但它是人工移植，不做专用化 | A1 |
| 4 | Kumar, Castagna, Janssens, Tan, Liu, Tabor，PASC 论文 | 2026 | DOI 10.1145/3815572.3815755；配套幻灯片 wiki.openfoam.com/images/4/45/GpuFOAM.pdf | STFC/Hartree 与 OpenCFD 合作，只用 ISO C++ stdpar 跨厂商移植 OpenFOAM，即 gpuFOAM，已并入 v2606 的 GPU 开发线 | **中高**：官方 GPU 路线，也是同一二进制的基线来源 | 论文 B；幻灯片 A1 |
| 5 | Saurabh, Grinberg, Janssens, Heather，ISC 论文 | 2026 | DOI 10.23919/isc.2026.11520483 | 在 AMD MI300A 上用 OpenMP offload 加统一内存优化 OpenFOAM，手段包括表达式模板做 kernel 融合、face→cell 循环变换、内存池 | 中：通用的手工优化 | B（子代理打开了 ISC 页面） |
| 6 | Tandon, Grinberg, …, Olesen, Bnà 等，ISC 论文 | 2024 | arXiv:2405.00436；DOI 10.23919/isc.2024.10528925 | 以 OpenFOAM 为案例，在 MI300A APU 上用 OpenMP 加统一内存做整应用 offload（即 OpenFOAM_HMM） | 中 | A2 |
| 7 | OHC-1，首届 OpenFOAM HPC Challenge（Lesnik, Olenik, Wassermann） | 2026 | arXiv:2603.27565 | occDrivAer 基准，237 个数据点。软件赛道中，整体 GPU 移植（ENGYS、CINECA）每节点 58 MFVOPS，居首；KIT/TUM 用 OGL 只外挂线性求解。GPU 方案的强扩展受限 | 中：可作为评测协议和对照数据来源 | A1 |
| 8 | Olenik, Koch, Anzt，GPU CFD 求解器的矩阵重分区研究 | 2025 | arXiv:2510.08536；DOI 10.1007/978-3-032-07612-0_36 | 针对 OGL 插件"CPU 组装 + GPU 求解"的 over/under-subscription 问题提出矩阵重分区 | 中：给出了外挂路线的限制（见第四节） | A1 |
| 9 | Hetmann，EXASIM 报告 | 2026 | DOI 10.34657/31663 | 工业算例评估 OGL 混合卸载：只在少数、以压力求解为主的情形有限受益；与原生 GPU 代码相比暴露出性能天花板 | 中：外挂路线的反证 | A2 |
| 10 | Oliani, Fadiga, Spisso, Capone, Piscaglia | 2024 | arXiv:2403.07882 | 耦合求解器的组装矩阵卸载到多 GPU（AmgX）。LDU→块 CSR 置换每次求解都在 GPU 上做，组装和湍流方程留在 CPU。NASA CRM 整体 >4× | 中 | A2（细节由子代理读了正文） |
| 11 | Piscaglia & Ghioldi，Aerospace | 2023 | DOI 10.3390/aerospace10090792 | amgx4Foam 把 AmgX 接入 OpenFOAM，摘要原文："Matrix generation… is performed on CPUs"。另外把有限速率化学放到 GPU 当协处理器 | 中：线性求解外挂加化学协处理 | B（CrossRef 摘要；MDPI 403） |
| 12 | Ghioldi & Piscaglia，Computers & Fluids | 2023 | DOI 10.1016/j.compfluid.2023.106041 | 超/高超声速反应流用 CPU–GPU 异构，GPU 上解化学 ODE | 中（reactingFoam 侧） | B |
| 13 | Piscaglia 等，AIAA SciTech | 2025 | DOI 10.2514/6.2025-1866 | OpenFOAM 内的隐式密度基 GPU 耦合求解器 | 低中 | B |
| 14 | Zhu 等，JMSE | 2024 | DOI 10.3390/jmse12122134 | v2312 加 AmgX 做螺旋桨算例，比较四面体/六面体/多面体网格：4 GPU 时四面体 >400%、多面体 >500% | 低中：可作为网格类型影响的参考 | B（CrossRef 摘要） |
| 15 | "OpenFOAM on GPUs using AMGX"，SpringSim HPC | 2017 | DOI 10.22360/springsim.2017.hpc.044 | 早期 AmgX 外挂 | 低 | B |
| 16 | Rathnayake，Univ. Moratuwa 硕士论文 | 年份未注明 | dl.lib.uom.lk/items/53c3710b-… | AmgX 外挂：线性求解 2×，总时间最多快 10% | 低：外挂收益受限的佐证 | A2 |
| 17 | Seveso, Dufrechou, Ezzatti，IPDPSW | 2026 | DOI 10.1109/ipdpsw71298.2026.00079 | 为 AmgX 实现无同步的多色 DILU | 中：与 DIC/DILU 在 GPU 上难并行直接相关 | B |
| 18 | Monakov 等，"On Optimizing OpenFOAM GPU Solvers" | 2012 | DOI 10.15514/ispras-2012-22-14 | 早期 OpenFOAM GPU 线性求解器 | 低 | B |
| 19 | Tomczak 等 | 2012 | arXiv:1207.1571 | 完整的 PISO/SIMPLE GPU 求解器 | 低（历史先例） | B |
| 20 | Molinero 等，RapidCFD 跑 Francis99 | 2021 | DOI 10.1088/1755-1315/774/1/012016 | RapidCFD（OpenFOAM 的 CUDA 整体移植）几乎全程在 GPU | 低中 | B |
| 21 | Mao 等，DeepFlame | 2023 | DOI 10.1016/j.cpc.2023.108842；arXiv:2210.07094 | 基于 OpenFOAM 的反应流平台，DNN 化学在 GPU | 中（反应流） | B |
| 22 | Mao 等，GPU 加机器学习的反应流加速框架，PROCI | 2024 | DOI 10.1016/j.proci.2024.105512；arXiv:2312.13513 | dfLowMachFoam 全 GPU：CUDA kernel 复刻 OpenFOAM 离散与稀疏矩阵组装，化学、热物性、输运都在 GPU，消除 CPU–GPU 拷贝 | **中高**：正对应我们 reactingFoam 侧的全部热点，但是手写的，基于 OpenFOAM-7 | B（arXiv 片段） |
| 23 | DeepFlame 2.0，CPC | 2025 | DOI 10.1016/j.cpc.2025.109595 | 题名为"fully GPU-native ML accelerated reacting flow… low-Mach" | 中高 | B（仅题名；正文未读） |
| 24 | Guo, Mao 等，SC25 | 2025 | DOI 10.1145/3712285.3759850 | 基于 DeepFlame，超临界火焰、详细化学，规模向万亿网格推进 | 中 | B |
| 25 | GPSODE（Dang 等，含 Mao），CPC | 2026 | DOI 10.1016/j.cpc.2026.110315 | GPU 原生的外推隐式刚性 ODE 求解器，用于反应流 | 中：化学 ODE 的 GPU 基线 | B |
| 26 | Koldunov 等，用 LLM 移植 FESOM2 | 2026 | arXiv:2606.11356 | agentic LLM 把**非结构网格** FV 海洋模型（约 7.4 万行 Fortran）先译成 C，再译成 C++/Kokkos 上 GPU。A100 节点比 CPU 节点快 1.6–3.7× | **高（"LLM 改写非结构代码到 GPU"的直接先例）**：但它是整体翻译，不按算例专用化，也不是 CFD/OpenFOAM | A2 |
| 27 | Hoshino 等，CReSS | 2026 | arXiv:2608.13122 | CLI AI agent 把 25 万行以上的 Fortran 气象代码移植到 OpenACC，162 个 kernel 经数值验证，应用整体 5.1× | 中：以验证为中心的 agent 移植 | A2 |
| 28 | Hoshino 等，用 Claude Code 做 GeoFEM/Cube 的 GPU 化（JHPCN 研讨会幻灯片） | 2025-12 | hpc.itc.nagoya-u.ac.jp/…/JHPCN-WS20251205-Hoshino.pdf | Claude Code 把非结构数据结构的 FV Poisson 代码（CG 加系数矩阵生成）改到 OpenMP target/OpenACC/CUDA Fortran，每种生成 10 次。结果参差：部分版本 CG 加组装成功，部分出现数值误差或运行错误 | 中高：agent 改写稀疏 FV 求解器上 GPU | A1（只读了部分文字） |
| 29 | Ong & Xiao，Outram Park | 2026 | arXiv:2608.17504 | 用 Claude Code 加人在环路，把 **OpenFOAM 库移植到 Rust**（Outram-Foam），并做 cavity、Sod 验证 | 中：agent 移植 OpenFOAM，但不上 GPU | A2 |
| 30 | GPUPhysBench（Sun, He, Wang, Zhu） | 2026 | arXiv:2609.35639 | 50 个物理仿真 GPU 编码任务，测 coding agent。最强 agent 全部通过，但只有 22% 的任务达到参考实现速度的 0.9×；迭代求解器是难点之一 | 中：说明 agent 写"正确"容易、写"快"难 | A2 |
| 31 | VibeCodeHPC | 2025 | arXiv:2510.00031 | 基于 agent 的迭代提示式 HPC 代码自动调优 | 低中 | B |
| 32 | Deopt-Reopt：LLM 把优化过的 C++ 移植到 CUDA | 2026 | arXiv:2606.06063 | 先去优化再重写为 CUDA，测 12 个 HPC kernel，结果参差 | 低中 | B（搜索片段） |
| 33 | Xiao 等，Case-Bundle | 2026 | arXiv:2609.11941 | coding agent 搭建并重放 OpenFOAM 算例（interFoam），不涉及 GPU | 低 | A2 |
| 34 | SwarmFoam；OpenFOAMGPT | 2026；2025 | arXiv:2601.07252；DOI 10.1016/j.taml.2025.100623 | LLM 多 agent 自动配置和运行 OpenFOAM 算例，不涉及 kernel | 低 | B |
| 35 | AlphaSparse | 2022 | DOI 10.1109/sc41404.2022.00071 | 直接按稀疏矩阵生成专用 SpMV 代码，非 LLM | 中：与"按网格专用化 SpMV"相邻 | B |
| 36 | UCNS3D 的 OpenMP target 移植 | 2026 | arXiv:2609.07387 | 高阶非结构 FV 可压缩求解器整体显式推进上 GPU | 低中 | B（搜索片段） |
| 37 | DiFVM；JAX-FVM | 2026 | arXiv:2603.15920；arXiv:2607.07385 | 从零写的 GPU 可微非结构 FV（scatter/gather） | 低 | B |
| 38 | PETSc4FOAM（Bnà, Spisso, Olesen 等，PRACE WP294） | 2020 | DOI 10.5281/zenodo.3923779 | 把 PETSc 接入 OpenFOAM | 中（外挂路线代表） | B（CrossRef 查此 DOI 返回 404，元数据来自 OpenAlex） |

## 二、开源代码

仓库元数据（许可证、最近提交、星数）由子代理通过 GitHub API 或仓库页核实。标"搜索元数据"的只来自搜索 API。

| 名称 | 链接 | 许可证 / 最近活跃 | 支持的 OpenFOAM 版本 | GPU 上跑什么 | 重叠 | 核实 |
|---|---|---|---|---|---|---|
| OpenFOAM v2606 GPU 开发线（gpuFOAM，stdpar） | gitlab.com/openfoam/gpu/openfoam-ecse（分支 feature-gpu）；发布说明 openfoam.com/node/684 | GPL-3.0；2026-10-15 | ESI v2606，计划并入 v2612 | 场代数、边界、线性求解（PCG；GAMG 配 twoStageGaussSeidel），是编译期选项。官方说明**不要用 DIC/DILU/GaussSeidel**；结果非确定；性能"far from theoretical maximum"；没提化学 | **高**：同版本，也是最强的官方基线 | A2 |
| SPUMA | gitlab.hpc.cineca.it/exafoam/spuma；镜像 github.com/Eurocc-Italy/SPUMA | GPL-3.0；2026-11 活跃 | ESI v2412（maintenance-v2412） | 整体求解器，含组装和原生 PCG/GAMG 等，可选 AmgX。已移植 laplacianFoam、simpleFoam、pimpleFoam、rhoPimpleFoam 等；wiki 写明"chemical reactions are not supported" | 高 | A2 |
| foamExternalSolvers / AmgX4Foam（CINECA） | gitlab.hpc.cineca.it/exafoam/foamExternalSolvers | GPL-3.0；2026-03-09 | ESI ≥v2506 | 只外挂 AmgX 线性求解；有 CPU/CUDA 两种 CSR 转换；用 resetup 更新系数 | 中 | A2 |
| petsc4Foam（external-solver） | develop.openfoam.com/modules/external-solver（镜像在 gitlab.com/openfoam） | GPL-3.0+；最后提交 2025-01-09 | ESI ≥v1912 | 只外挂线性求解与预条件（PETSc aijcusparse 等）。README 写明"默认每个时间步把矩阵从 LDU 转为 CSR"，可配缓存 | 中 | A2 |
| OGL（Ginkgo 层） | github.com/hpsim/OGL | GPL-3.0+；2026-11-11 | ESI 与 Foundation 均可（徽标 v2212/10）；**是否兼容 v2606 未核实** | 只做线性求解（CUDA/HIP/SYCL/OMP）；updateRHS 默认每次求解都拷贝 | 中 | A2 |
| NeoN；NeoFOAM（原 FoamAdapter） | github.com/exasim-project/NeoN；github.com/exasim-project/NeoFOAM | NeoN 为 MIT；均在 2026-11 活跃 | 需要 ESI ≥2406 | 用 Kokkos 加 Ginkgo 的新 FV 内核，组装和求解都在设备上；有 neoIcoFoam 等。属于新代码库，不是 OpenFOAM 原生二进制 | 中 | A2 |
| zeptoFOAM；yoctoFOAM（CINECA） | gitlab.hpc.cineca.it/exafoam/zeptoFOAM；…/yoctoFOAM-herd | GPL-3.0；zeptoFOAM 2025-03，yoctoFOAM 2024-06 | ESI >2306 | zeptoFOAM 是 core 与 finiteVolume 的 CUDA 重构插件；yoctoFOAM 是 OpenACC 的最小化重实现 | 中（不活跃） | A2 |
| Malenza 等的 stdpar 代码 | github.com/alpha-unito/OpenFOAM（分支 of-stdpar） | 2025-12 | ESI v2412 | laplacianFoam：组装、梯度，加对角预条件 PCG | 高（同例题） | A2（搜索元数据加论文） |
| OpenFOAM_HMM（AMD）；openfoam-openmp | github.com/ROCm/OpenFOAM_HMM；gitlab.com/openfoam/gpu/openfoam-openmp | GPL；后者 2026-11-15 | ESI（openfoam-openmp 基于 v2406） | OpenMP offload 加统一内存（MI300A）；组装和 GAMG 上 GPU | 中 | A2 |
| RapidCFD | github.com/SimFlowCFD/RapidCFD-dev | GPL；2025-04 | Foundation 旧版 fork | 全求解器 CUDA（目标 CUDA 8） | 低中（老旧） | A2 |
| DeepFlame | github.com/deepmodeling/deepflame-dev | GPL-3.0；master 2026-06 | **OpenFOAM-7（Foundation）** | v1.3 起 dfLowMachFoam 全循环上 GPU（组装、AmgX、DNN 化学）。文档仍把 GPU PDE 求解标为"under development"。README 对 v2.0 的描述和 CPC 2.0 题名中的"fully GPU-native"说法不一致 | 中高（反应流） | A2 |
| vttresearch/gpuFoam（GPU 化学） | github.com/vttresearch/gpuFoam | GPL-3.0；2026-09 | Foundation dev | gpuChemistryModel，Rosenbrock 12/23/34 刚性 ODE，支持 CUDA/HIP | **中高**：reactingFoam 化学 GPU 基线，但要移植到 ESI 版 | A2 |
| GPSODE | github.com/GPSODE/GPSODE | MIT；2025-11（仅 1 次提交） | 提供给 OpenFOAM 的 C API | CUDA 版 SD-SEULEX | 中 | A2（与 CPC 论文的对应关系未确认） |
| brae（simd-ai） | github.com/simd-ai/brae | AGPL-3.0；2026-11-17 | 读取 v2412 算例 | 把 simpleFoam、pimpleFoam、rhoSimpleFoam、interFoam 用 CUDA 重写，整步驻留 GPU，有 478 个对照 OpenFOAM 的验证门。自称 GH200 上比 SPUMA 快约 13×，比 AmgX/PETSc 外挂快 26–30× | **中高**：独立重写的"整步 GPU OpenFOAM"，README 没写是否由 LLM 生成 | A2（README） |
| chtMultiRegionGpuFoam；velarc；simplefoam-gpu | github.com/Ailixiya12311/chtMultiRegionGpuFoam；github.com/hitesh100299/velarc；github.com/skipper-hack/simplefoam-gpu | 2026-09 至 11 | 依次为 v2606、Foundation v14、v2412 | 都是单 GPU 整步 CUDA 重写（分别是 CHT 含组分、VoF、simpleFoam），并与 OpenFOAM 逐项对照 | 中：2026 年出现了一批个人仓库，形态很像 agent 辅助开发，但 README 都没有声明 AI 参与 | A2（README） |
| agentic-cfd（Technion 本科毕设） | github.com/tomyud1/agentic-cfd | 2026 | — | 用 Claude Code 驱动 OpenFOAM，另带自写的 gpucfd（看起来不是非结构网格）。自称"OpenFOAM GPU 插件封顶约 1.5×" | 低中 | A2 |
| 历史项目：Cufflink、Paralution、SpeedIT | github.com/chegdan/cufflink-library（停在 2016）；paralution.com（停在 2016，未见 OpenFOAM 插件）；SpeedIT 站点打不开 | 已停止 | — | 只做线性求解 | 低 | A2 / 搜索 |
| ForgeKernel（OpenBMB） | github.com/OpenBMB/ForgeKernel | — | — | 自进化 GPU kernel agent | 方法论参照 | B（未打开） |

**没找到的：**
- Piscaglia/PoliMi 官方的 amgx4Foam 仓库。GitHub 上的 maorz1998/amgx4foam 与他的关系未确认。
- petsc4Foam 的 amgxwrapper 分支已经 404。

## 三、商业软件

由子代理打开厂商页面核实。所有数字均为厂商自报。

| 产品 | GPU 起始 | 非结构网格 | 反应流在 GPU 上 | 链接 | 核实 |
|---|---|---|---|---|---|
| Ansys Fluent 原生多 GPU 求解器 | 2023 R1 | 支持。帮助页写明 poly/hex/tet/pyramid/prism 含悬挂节点，仅 3D | 支持。有组分输运含体积反应、Finite-Rate/EDM、Stiff Chemistry、FGM（2025 R1–R2）；2026 R1 加了 TFM 配化学聚并。KHI 详细化学案例 8–10× | ansyshelp.ansys.com（v252 GPU supported features）；ansys.synopsys.com/blog/whats-new-ansys-fluids-2025-r2；…/whats-new-across-ansys-fluids-2026-r1 | A2 |
| Simcenter STAR-CCM+ GPU-native | 2022.1，基于 CUDA 加 AmgX | 官方博客提到"unstructured meshes"，没明说 polyhedral | 2306 起支持 flamelet（仅搜索片段）；**2606 起 Complex Chemistry、EDC、TFM、EBU、拉格朗日喷雾为 GPU-native**。40M 单元燃烧室：4×GH200 约 2.5 天，1024 核 >4.5 天 | blogs.sw.siemens.com/simcenter/gpu-aerospace-combustion-simulation/ | A2 |
| Cadence Fidelity CharLES 与 Millennium M1 | 2024 | Voronoi 多面体 | FPV flamelet LES 跑在 GPU 上（仅片段）；**没找到**有限速率化学的证据 | digitalengineering247.com（M1 发布报道）；cadence.com 403 | A2 / B |
| CONVERGE 6 | 2026-07 | cut-cell 加 AMR | 新闻稿称 GPU 求解器支持"detailed chemistry for combustion"，无更多细节 | convergecfd.com 新闻稿 | A2 |
| ENGYS HELYX（基于 OpenFOAM） | 2025-03 宣布 GPU 集成仍在开发中 | 是（继承 OpenFOAM） | 没找到。另：OHC-1 中 ENGYS 提交过整体 GPU 移植 | engys.com 新闻 | A2 |
| OpenCFD/Keysight OpenFOAM | v2412 升到 C++17"为 GPU 做准备"；v2512 加内存池和融合离散；**v2606 首个支持 GPU offload，作为独立开发线，计划并入 v2612** | 是 | 未提及 | openfoam.com/node/684、/node/660、/node/614 | A2 |
| Altair AcuSolve | 2020 起 | FE 非结构 | 没找到；GPU 只用于线性求解（片段） | develop3d.com | A2 / B |
| 其他 | — | Flow360 是 GPU 原生非结构，但未提燃烧；AVL FIRE M 只写了"selected applications"；PowerFLOW、ultraFluidX、M-Star 属 LBM 或 SPH，不属于非结构 FV | — | 各厂商页面 | A2 / B |

## 四、重点问题

### 1. 有没有"按算例/按网格专用化生成 GPU kernel"或"LLM/agent 自动把 OpenFOAM（或非结构 CFD）改写到 GPU"的工作？

- **按算例专用化加 agent：没检到针对 OpenFOAM 或非结构 FV 的。** 最接近的是 ForgeStencil（arXiv:2609.06694），但它的摘要只涉及结构 stencil。AlphaSparse（SC22）按矩阵生成 SpMV，但不用 LLM，也不面向整个求解器。
- **LLM/agent 把非结构代码改到 GPU：有先例，但都不是 OpenFOAM。**
  - FESOM2：非结构 FV 海洋模型，经 LLM 译为 Kokkos 后上 GPU。
  - GeoFEM/Cube：用 Claude Code 把含系数矩阵生成和 CG 的代码上 GPU，结果不稳定。
  - CReSS：结构网格气象代码，agent 移植到 OpenACC。
- **agent 移植 OpenFOAM 本身：** 已知的是 Outram Park，用 Claude Code 把 OpenFOAM 库移植到 Rust，没有上 GPU。
- **风险提示：** 2026 年 GitHub 上出现多个"把 OpenFOAM 求解器整步重写为 CUDA、逐项对照 OpenFOAM"的个人仓库（brae、velarc、simplefoam-gpu、chtMultiRegionGpuFoam）。它们的形态很像 agent 辅助开发，但 README 都没有声明，无法核实。
- **结论：** "agent 按算例生成并调优、以运行时选择表动态库接入同一 ESI v2606 二进制、做 A/B 对照，覆盖 laplacianFoam 与 reactingFoam"这一组合，未检到直接先例。

### 2. 线性求解外挂的端到端收益受什么限制？（均为有出处的说法）

- **组装留在 CPU，只有组装占比小时才有收益。** Olenik 等 2025 原文："due to the design of OpenFOAM plugins, it can only offload the linear solver; consequently, matrix assembly remains on the CPU. This limits performance benefits to cases where matrix assembly contributes only a small share"。
  - 同文结论指出，工业算例中组装与线性求解的耗时常接近 1:1。
  - 同文还指出 CPU rank 数与 GPU 数难以平衡，即 over/under-subscription（arXiv:2510.08536，A1）。
- **工业评估中受益有限。** Hetmann 2026：OGL 混合卸载"no or only limited advantages under very specific conditions"，存在性能天花板（A2）。
- **其他报告的端到端缩水幅度：**
  - Piscaglia & Ghioldi 2023 明确写矩阵生成在 CPU 上做。
  - STFC 幻灯片转引 NVIDIA 的结果：AmgX 线性求解 7×（1×V100 对 40 核），整体约 2–3×，且依算例而定。
  - Rathnayake：线性求解 2×，总时间最多快 10%。
  - agentic-cfd 自称插件封顶约 1.5×（学生项目，可信度低）。
- **格式转换和拷贝开销：**
  - petsc4Foam 默认每个时间步做一次 LDU→CSR 转换。
  - OGL 默认每次求解都把系统拷到设备。
  - Oliani 2024 在每次求解时在 GPU 上做 LDU→块 CSR 置换。
- **反面证据（整体驻留 GPU 的方案）：**
  - DeepFlame 全 GPU 方案称消除了 CPU–GPU 拷贝。
  - OHC-1 中整体 GPU 移植的每节点性能领先。
  - Malenza 等发现组装上 GPU 后，内存池配置和 I/O 成为新的瓶颈：默认分配器在大网格上反而降速。
- **DIC 难以并行：** v2606 官方 GPU 线建议不要用 DIC/DILU；Seveso 2026 为 AmgX 做了多色 DILU。这与我们设想的"PCG+DIC 专用算子"直接相关。

### 3. 强基线（能在同一 GPU 上运行、仍在维护）

| 基线 | 维护情况 | 适用侧 | 说明 |
|---|---|---|---|
| OpenFOAM v2606 GPU 开发线（openfoam-ecse） | 官方，同版本 | laplacianFoam | 首选 |
| SPUMA | 2026-11 仍活跃 | laplacianFoam | 基于 v2412，不支持化学 |
| foamExternalSolvers/AmgX4Foam | 支持 ≥v2506 | 外挂基线 | — |
| OGL | 2026-11 活跃 | 外挂基线 | — |
| petsc4Foam（PETSc GPU） | 2025 年后较少更新 | 外挂基线 | — |
| vttresearch gpuFoam 化学 | 活跃 | reactingFoam 化学 | 基于 Foundation 版，需要移植 |
| DeepFlame | 活跃 | reactingFoam 侧 | 基于 OpenFOAM-7，需要移植 |
| GPSODE | — | 化学 ODE | — |
| 商业参照：Fluent GPU、STAR-CCM+ 2606 | — | 化学 | 不是同一二进制，只能作外部参照 |

## 五、最接近的 5 项先例，以及我们还剩的差异

1. **ForgeStencil（arXiv:2609.06694）**
   - 相同点：agent 按算例专用化，同属 Forge 系列。
   - 差异：它面向结构 stencil。我们面向非结构 LDU 稀疏结构、带数据依赖的 DIC/GAMG、化学 ODE，接入方式是运行时选择表，在同一二进制内 A/B 对照，且要满足 OpenFOAM 的数值一致性约束。
2. **OpenFOAM v2606 GPU 开发线 / Kumar 等（PASC 2026）**
   - 相同点：同为 ESI 官方版本。
   - 差异：它是人工写的通用 stdpar 移植，不按算例专用化，回避了 DIC，不做化学。
3. **SPUMA（CPC 2026）与 Malenza 等的 laplacianFoam 移植（arXiv:2507.18268）**
   - 相同点：同例题、同 ESI 线。
   - 差异：都是人工通用移植，没有 agent，没有按网格/按算例调优。Malenza 只用对角预条件 PCG。
4. **FESOM2 的 LLM 移植（arXiv:2606.11356），以及 GeoFEM/Cube 的 Claude Code 移植**
   - 相同点：agent 把非结构 FV 代码改写到 GPU。
   - 差异：它们是一次性整体翻译，不做按算例生成和调优；对象不是 OpenFOAM，也不是插件式同二进制接入。
5. **DeepFlame 全 GPU（PROCI 2024 / CPC 2025），加上 vttresearch gpuFoam 化学**
   - 相同点：覆盖 reactingFoam 侧的化学、热物性、输运与组装。
   - 差异：都是人工编写，基于 Foundation/OpenFOAM-7 而不是 ESI v2606，没有 agent 或专用化。

**备注：** brae 这类 2026 年的个人整步 CUDA 重写仓库，如果事后证实是 agent 生成的，会削弱"agent 改写 OpenFOAM 到 GPU"这一点的新颖性。但它们都不是"按算例生成、调优并插件化接入"。

## 六、未能核实或检索失败的内容，以及检索局限

**工具层面：**
- 没有 MCP 工具，Semantic Scholar 和 Google Scholar 没有检索。
- arXiv API 中途 429，部分 arXiv 查询（LLM、agent、反应流 GPU 相关）没有跑完，改用 WebSearch 补。
- OpenAlex 一次 429（"LLM agent port legacy scientific code GPU CUDA" 这条查询失败）。

**截断：** arXiv 每次查询取前 15 条，CrossRef 取前 15 条，OpenAlex 取前 12–15 条，均按相关度截断。中文文献（CNKI/万方）没有检索。

**只拿到元数据或题名、没读正文的：**
- DeepFlame 2.0 的具体内容和数字。
- PASC 2026（Kumar）与 ISC 2026（Saurabh）的正文和性能数字。
- GPSODE 论文与仓库的对应关系。
- Seveso 2026 是否与 OpenFOAM 相关。
- Piscaglia 2023 的全文：MDPI 403。顺带一提，该文摘要写的是"the assembled matrix is processed on the CPU"，从上下文看疑似笔误，应为 GPU。

**只有搜索片段、没打开原文的：**
- STAR-CCM+ 2306 的 flamelet 上 GPU。
- Cadence CharLES 的燃烧相关内容（cadence.com 403）。
- ForgeKernel 仓库。
- arXiv:2606.06063。

**完全找不到的：**
- PoliMi 官方的 amgx4Foam 仓库。
- Paralution 的 OpenFOAM 插件下载。
- Fluent 2026 R2 的 GPU 更新。
- OP2/Hydra 一类非结构网格代码生成 DSL 的检索没有命中有效结果。我没有把它们写进表里，但它们可能是"按网格专用化代码生成"的相关先例，建议另行核实。

**其他：**
- brae 等个人仓库是否由 LLM 生成，无法确定。它们的性能数字都是作者自报，未经独立验证。
- OGL 与 SPUMA 对 v2606 的兼容性没有核实：OGL 徽标标的是 v2212，SPUMA 的基线是 v2412。
