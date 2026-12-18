# 相关 DSL 调研

调研日期:2026-11-20。服务对象:"在非结构隐式求解器上,agent 该在哪个抽象层级工作"这一论文方向。本文回答三个问题:有哪些 DSL 可以充当 agent 的动作空间;哪些 DSL 本身就是必须对照的先例;哪些地方没有 DSL 覆盖。

**证据等级**(每行都标):

- **A**:读了论文摘要、结论或针对性段落,或查看了本地源码。
- **B**:只见到检索结果、网页摘要或仓库首页。
- **C**:凭记忆,本轮没有核实。状态(活跃、归档)一类的说法多数属于这一级。

没有编译或运行任何 DSL。性能数字均为作者自报。

## 1. 核心结论

1. **没有检到"LLM 或 agent 以非结构网格 DSL 为动作空间来生成 GPU 求解器 kernel"的工作。** 最接近的三项都不在非结构网格上:K26(稠密 kernel 的紧凑 DSL)、ADSL-PDE(agent 在 DSL 表示的搜索状态上设计神经 PDE 求解器,论点与本方向同构)、LAAFD(agent 直接写 FPGA 的 stencil kernel,性能追平 DSL 生成器 SODA)。
2. **稀疏"按结构专用化代码生成"有一条成熟的编译器路线,此前的查新漏掉了。** Sympiler(2017)在编译期对稀疏结构做符号分析并生成专用代码;后续的 ParSy、HDagg 覆盖到不完全 Cholesky 和不完全 LU;Sparse Fusion(SC 2023)把带递推的稀疏核与其他核融合。GPU 上有 AG-SpTRSV(2024),对每个矩阵搜索三角解的最优方案。这直接覆盖了 DIC/DILU 专用化,也给"递推类算子"提供了不用 LLM 的基线。
3. **非结构网格的循环级 DSL 至少有六个**(OP2、Liszt、Ebb、Simit、MeshTaichi、OP-PIC),抽象都是"集合 + 映射 + 带访问模式的循环"。它们主要面向显式的间接循环;隐式求解里的递推一般交给外部库(这一点是我的归纳,没有逐个核实)。
4. **OpenFOAM 生态里已有两处 DSL 式的优化。** NeoN 有方程级 DSL,并带一个把散度项和拉普拉斯项合并装配的表达式优化器(本地源码可见);官方 GPU 分支和 AMD 的移植用表达式模板做 kernel 融合。
5. **"agent 写低层代码"与"DSL 生成器"的直接对比已有一例**(LAAFD 对 SODA,结论是打平)。这对本方向是个提醒:DSL 层未必占优。

## 2. 非结构网格的循环级 DSL

这一组是"循环级动作空间"的候选。

| 名称 | 抽象 | GPU 后端 | 与本方向的关系 | 证据 | 资料 |
|---|---|---|---|---|---|
| OP2 | 集合、映射、数据,带访问模式的并行循环;翻译器生成各后端代码,运行时生成着色与分块计划 | CUDA、HIP、SYCL、OpenMP | 首选候选。有十多年的 GPU 优化积累:自动调参(G32)、局部性优化 1.1–1.75 倍(G34)、循环融合(G48,GPU 上增益很小)。间接读写的递推可能在表达边界外(见本机 DG 调研包的分析,未细读) | A | G29–G36、G48–G50;代码在本机 `DG/review/ref-code/OP2-Common` |
| PyOP2 | OP2 的 Python 运行时代码生成版,Firedrake 的底层 | 独立仓库已归档;本包快照里检索不到 CUDA 或 OpenCL 代码 | 不适合作 GPU 候选。价值在于"运行时按具体问题生成代码"这一思路 | A(源码检索) | G40;`ref-code/PyOP2` |
| Liszt | 嵌入 Scala 的网格 DSL;编译器通过程序分析推断并行性、局部性和同步 | 有 GPU 后端;论文称与手写 C++ 差距在 12% 以内 | 历史先例。仓库匿名访问失败 | A(摘要) | G47 |
| Ebb | 物理仿真 DSL,多种内建域(网格、规则格、粒子),关系式数据模型 | CPU 与 GPU;论文称 Lulesh 上比 Liszt 快约一倍,代码量约为手写 GPU 版的三分之一 | Liszt 的后继,展示"同一 DSL 多种域" | B | D06;代码在 `ref-code/` |
| Simit | 超图上的物理仿真语言;用户写局部装配,编译器生成全局稀疏矩阵运算 | 有 GPU 后端 | 少数把"稀疏矩阵装配"纳入语言的 DSL,与隐式求解最相关 | C(机制凭记忆) | D07;代码在 `ref-code/` |
| MeshTaichi | 网格编译器;用户以引用方式写邻域查询,编译器检查代码后划分网格、准备所需关系,运行时用 GPU 共享内存或 CPU 一级缓存 | GPU;论文称相对已有网格数据结构和编译器快 1.4–6 倍 | 最新的循环级网格 DSL,且在活跃的 Taichi 生态里。"检查用户代码后按网格划分"接近按网格专用化 | B | D08、D09;代码在 `ref-code/` |
| OP-PIC | OP2 思路扩展到非结构网格上的粒子方法 | CUDA、HIP、SYCL | 说明这条路线仍在延续(ICPP 2024) | B | G37;`ref-code/OP-PIC` |
| PyFR | 用模板语言写点运算 kernel,运行时为各后端生成代码 | CUDA、OpenCL、HIP、Metal 等 | 高阶非结构求解器;"模板 + 运行时生成"是另一种轻量 DSL | B(摘要);后端列表为 C | D18;代码在本机 `DG/review/ref-code/PyFR` |
| FleCSI、Regent | 拓扑抽象框架;任务式并行语言(Ebb 的一个后端) | — | 相邻工作,未检索到有效结果 | C | 未收 |

## 3. 方程级与离散级 DSL

这一组的抽象更高:用户写方程或离散格式,系统生成循环。可作为"更高一层"的候选,也说明高层抽象在哪里丢失优化杠杆。

| 名称 | 抽象 | 网格 | 与本方向的关系 | 证据 | 资料 |
|---|---|---|---|---|---|
| OpenFOAM 自身的方程语法 | `fvm::laplacian`、`fvm::ddt` 等模仿方程的 C++ 写法,格式和边界由算例字典在运行时选择 | 非结构多面体 | 被改写的对象本身就是一个嵌入式 DSL,只是没有编译期优化 | A(源码) | 本机 OpenFOAM v2606 |
| 官方 GPU 分支的表达式模板 | 在场代数上做 kernel 融合 | 同上 | 通用移植已经在这一层做了融合;AMD 的移植报告表达式模板把某一部分耗时降了约 16 倍(G04) | A | G03、G04;`ref-code/OpenFOAM-v2606-GPU-ecse` |
| NeoN / NeoFOAM | 方程级 DSL(隐式与显式算子分开书写),基于 Kokkos;带表达式优化器,能把散度项和拉普拉斯项合并装配 | 非结构 | OpenFOAM 生态里唯一检到的独立 DSL。它的优化器是"方程级改写"的现成例子 | A(源码);论文未读 | `ref-code/NeoN`、`NeoFOAM` |
| Firedrake(UFL、TSFC、COFFEE、PyOP2) | 弱形式到装配循环的多层代码生成 | 非结构,有限元 | 分层最清楚的代码生成栈;装配后的求解交给 PETSc | A(摘要) | G41–G43;代码在 `ref-code/` |
| Finch(Julia) | 有限元与有限体积的 DSL 和代码生成 | 非结构 | 少数明确支持有限体积的方程级 DSL | B | D10;代码在 `ref-code/` |
| XCALibre.jl | 不是 DSL:Julia 的非结构有限体积库,靠 KernelAbstractions 跨后端 | 非结构 | 对照项。文档承认部分内部对象不兼容 GPU kernel,造成主机与设备间的数据传输 | B | D11、D12;代码在 `ref-code/` |
| DiFVM、JAX-FVM | 把有限体积算子写成静态的散射与收集原语,由 JAX/XLA 即时编译并做算子融合 | 非结构 | 用通用的数组编译器当 DSL。等于按算例即时编译 | A(摘要) | G25、G26 |
| Devito、OpenSBLI、OPS | 符号有限差分到 stencil 代码 | 结构网格 | 对照项:结构网格上代码生成已成熟 | A/C | D17;代码在本机 `express/refcode` |
| GT4Py、icon4py | 天气气候的 stencil DSL;icon4py 把 ICON 的非结构(二十面体)动力核心改写到 GT4Py | 结构与二十面体 | 2026 年的 GMD 论文称 GT4Py 版动力核心的性能超过 OpenACC 版。说明 DSL 在非结构的生产代码上可以追平手工移植 | B | D13;代码在 `ref-code/` |
| PSyclone(LFRic) | 算法层、并行系统层、kernel 层三层分离;通过变换脚本加 OpenACC/OpenMP | 水平方向非结构 | "由变换脚本决定优化"与 agent 写变换脚本的设想最接近 | B | D30;代码在 `ref-code/` |
| pystencils、ExaStencils、Saiph | stencil 或多重网格的代码生成 | 结构网格 | 相邻,只作背景 | C | 未收 |

## 4. 中间表示与变换框架

这一组不规定领域,规定"程序怎么被变换"。它们对应另一种动作空间:agent 不写 kernel,而是写变换序列。

| 名称 | 机制 | 与本方向的关系 | 证据 | 资料 |
|---|---|---|---|---|
| loopy | 先简洁描述计算,再由用户用 Python 控制变换成 CPU/GPU 代码(并行化、布局变换、循环分块等) | "变换级动作空间"的首选候选;pyJac-v2 和 Pyrometheus 都用它 | A(README) | G44;`ref-code/loopy` |
| DaCe | 以数据流图为中间表示,通过图变换做优化 | 已用于为 CFD 代码 Neko 的一个关键 kernel 生成可移植代码(D15)。Neko 是谱元法,kernel 是小张量运算,不是非结构间接寻址 | A(摘要) | D14、D15;代码在 `ref-code/` |
| xDSL / MLIR | Devito 和 PSyclone 共享的编译栈(stencil、分布式内存等方言) | 只覆盖结构网格的显式 stencil;没有检到非结构网格方言 | B | D16;代码在 `ref-code/` |
| Exo | 用户可调度语言:优化由用户写的重写规则完成 | "调度即程序"的代表,适合作 agent 动作空间的参照 | C(机制凭记忆) | D21;代码在 `ref-code/` |
| TileLang | 面向 AI 负载的 tile 级 DSL | 本机已有;Forge 系列和 K59 的 DSL 都属于这一类 | B | D22;代码在本机 `deepseek-ai/huawei/refcode/tilelang` |
| Halide、TVM | 算法与调度分离 | K30 发现 LLM 在 TVM IR 上迭代优化时性能反而下降,在 CUDA 上单调改进。说明训练语料里少见的表示会拖累 agent | A(K30 摘要) | K30 |

## 5. 稀疏求解的按结构专用化

> **更正(2026-11-20,依据 [D4 报告](09_D4_递推类算子与稀疏专用化.md) 的核验)**:本节有四处不准确。(1) 稀疏编译器路线没有"直接覆盖 DIC/DILU 专用化":Sympiler 只生成三角解和 Cholesky,只有 CPU;GPU 上只有 AG-SpTRSV 做单个三角解的搜索。(2) Sparse Fusion 正式版(D03,本地已有)的数字是 4.2 倍和 4 倍,下表的 1.6 倍和 5.1 倍来自早期版本 D02。(3) G14 不是新的多色 DILU,而是对 AmgX 已有光滑器的无同步重写,算子不变。(4) 递推类算子更直接的非 LLM 对照是官方 GPU 分支的两阶段光滑器与近似 DIC、经 OGL 接入的 Ginkgo、AmgX 的多色 DILU;AG-SpTRSV 只适合单个三角解。

这一组对"递推类算子"(Gauss-Seidel、DIC、DILU、三角解)最重要,也是此前查新的缺口。

| 名称 | 做了什么 | 平台 | 证据 | 资料 |
|---|---|---|---|---|
| Sympiler(SC 2017) | 把符号分析从数值计算里分离出来,在编译期按稀疏结构生成专用代码。摘要明确以"许多实际仿真里稀疏结构很少变化或不变"为出发点;称相对 Eigen 和 CHOLMOD 平均快 3.8 倍和 1.5 倍 | CPU | A(摘要) | D01;代码在 `ref-code/` |
| ParSy(SC 2018) | 在 Sympiler 上加并行:把任务粗化成负载均衡的层级。针对三角解和 Cholesky | 多核 CPU | B | 未收 PDF |
| HDagg | 处理依赖图不是树的情形,即不完全 Cholesky 和不完全 LU;称相对 MKL 平均快 3.56 倍 | 多核 CPU | B | 未收 PDF |
| 带递推的核与其他循环的组合;Sparse Fusion(SC 2023) | 把两个稀疏核融合成一份并行代码,至少其中一个带循环依赖;称相对 ParSy 和 MKL 平均快 1.6 倍和 5.1 倍 | 多核 CPU | A(D02 摘要);D03 未取得 | D02、D03 |
| AG-SpTRSV(2024) | 把三角解的优化过程抽象成"方案",对具体矩阵搜索最优方案,并用学习到的轻量性能模型降低搜索成本;预处理耗时为单次执行的 3.4–245 倍 | GPU(A100、RTX 3080 Ti) | B | D04 |
| Böhnlein 等(2025) | 三角解的并行调度,称优于 HDagg | CPU | B | D05 |
| TACO、SparseTIR | 稀疏张量代数的编译器;格式与调度可组合 | CPU;SparseTIR 有 GPU | B/C | D19、D20;代码在 `ref-code/` |
| AlphaSparse、SparseDitto | 按矩阵自动设计格式和 kernel;后者用 LLM | GPU | A(摘要) | G23、K17 |
| G14(多色 DILU) | 无同步的多色 DILU,依赖矩阵的符号分析 | GPU(AmgX) | A | G14 |

含义:

- **"按矩阵结构生成专用的递推代码"在 CPU 上有完整的编译器路线,在 GPU 上有按矩阵搜索的框架。** 论文方向里"DSL 表达不了递推,所以 agent 必须落到底层"的假设仍可检验,但对照组必须加上 AG-SpTRSV 这类非 LLM 的搜索框架。
- **摊销问题已有数据。** AG-SpTRSV 的预处理是单次执行的 3.4–245 倍;时间推进里矩阵结构不变,这个成本可以摊掉,但它不是新问题。
- 这条线都只做单个核或一对核,没有放进 CFD 时间推进里按"达到同一残差的总时间"评价。

## 6. 化学机理代码生成

已在[线2 报告](03_化学机理代码生成与GPU化学查新.md)和综合报告 §6.3 覆盖,这里只列与 DSL 相关的一点:**这一侧的"DSL"就是机理文件本身**,生成器(KPP 与 KPPA、pyJac、pyJac-v2、CEPTR、KinetiX、ChemGen、PreJacGPU、Zirwes 等的转换器)都是从机理文件到源码的确定性翻译。Pyrometheus 和 pyJac-v2 的后端是 loopy。

## 7. 可移植层(不是 DSL,但是必须对照的一层)

| 名称 | 在 OpenFOAM 上的使用 | 证据 |
|---|---|---|
| ISO C++ 标准并行 | 官方 GPU 分支(G03);Malenza 等(G02) | A |
| OpenMP target | AMD 的移植(G04、G05) | A |
| 自定义可移植抽象 + 内存池 | SPUMA(G01) | A |
| Kokkos | NeoN;FESOM2 的 LLM 移植(K31);Fortran 到 Kokkos 的 LLM 翻译(K62) | A/B |
| OCCA、SYCL、KernelAbstractions | OCCA(G45);OP2 的 SYCL 后端(G46);XCALibre.jl | B |

## 8. agent 与 DSL 结合的已有工作

| 工作 | agent 在哪一层动手 | 对象 | 主要结论 | 证据 | 编号 |
|---|---|---|---|---|---|
| K26(µCUTLASS) | 约 170 行语法的紧凑 DSL | 稠密 GPU kernel | 弱模型从 0.40 倍变成 1.27 倍;用理论上限引导搜索并识别作弊 | A | K26 |
| K59(Ave) | tile 级 Python DSL,用数据流不变量作编译期护栏 | GPU kernel | 未细读 | B | K59 |
| K30 | CUDA 对 TVM IR | kernel 优化 | CUDA 上单调改进,TVM IR 上退化;LLM 近乎贪心,无视输入规模 | A | K30 |
| ADSL-PDE | 编辑 DSL 程序而不是直接写 Python | 神经 PDE 求解器的设计 | 摘要的核心论点是"自动设计本质上是搜索空间的表示问题":在不受限的程序空间里,有效解极其稀疏,LLM 把大部分搜索能力花在实现失败上;DSL 去掉无效区域、提高有意义候选的密度。**这与本方向的论点同构,只是对象不同** | A(摘要) | D23 |
| LAAFD | 直接写高层次综合的 C++ | FPGA 上的 stencil 求解器 | 15 个 kernel 上达到手工调优基线的 99.9%(几何平均);stencil 上追平 DSL 生成器 SODA | A(摘要) | D24 |
| ALL-FEM、PDEAgent-Bench、CodePDE、AutoNumerics、LLM-PDEveloper | 写 FEniCS、Firedrake、DOLFINx、deal.II 等库的用户代码 | 生成 PDE 求解器 | 关注能否写对,不关注 GPU 性能 | B | D25–D29 |
| LAMMPS 输入脚本评测(arXiv 2603.20630) | 领域输入语言 | 分子动力学 | 语法通过率高,多步耦合流程的科学正确率低 | B | 未收 |
| OpenFOAMGPT、Foam-Agent、SwarmFoam、算例包(K56) | OpenFOAM 的算例字典 | 设置和运行算例 | 都停在"用求解器",不改求解器 | A/B | G21、G22、K56 |
| FESOM2(K31)、CReSS(K33)、Fortran2Kokkos(K62) | Kokkos 或 OpenACC | 既有代码的移植 | 一次性翻译,不做搜索调优 | A | K31、K33、K62 |

## 9. 对论文方向的含义

**各层的候选**(按与 laplacianFoam 四类循环的贴合度):

| 层 | 首选 | 备选 | 理由 |
|---|---|---|---|
| 循环级 | OP2 | MeshTaichi | OP2 的 C/C++ 接口与 OpenFOAM 同语言,代码和分析本机都有;MeshTaichi 更新、更活跃,但要跨到 Python |
| 变换级 | loopy | DaCe | loopy 已在包内,化学侧生成器也用它;DaCe 有用于 CFD 代码的先例 |
| 方程级 | NeoN | 官方分支的表达式模板 | NeoN 就在 OpenFOAM 生态里,且自带一个表达式优化器 |
| 递推类算子的非 LLM 对照 | AG-SpTRSV | Sympiler 系列 | 前者在 GPU 上按矩阵搜索 |

**需要修正或补充的判断**:

- 上一轮说"DSL 表达不了递推,agent 落到底层才有机会"。现在要加一句:稀疏编译器这条线专门解决递推,所以对照组不能只有 OP2。
- 上一轮把"agent 对 DSL 加调参"当作没人做过的对比。LAAFD 做过一个(FPGA、stencil),结论是打平。本方向的差异在非结构、GPU、隐式。
- NeoN 的表达式优化器说明"方程级改写"在 OpenFOAM 生态里已有雏形,方向 1(整步融合)要把它列为先例。

**仍然空着的**:

- 非结构网格 DSL 与 LLM 的结合。
- 把按结构专用化的稀疏核放进时间推进,按达到同一残差的总时间评价。
- 没有检到 MLIR 或 xDSL 的非结构网格方言。

## 10. 局限

- 学术检索接口对组合关键词命中率很低,Crossref 中途被限流;大部分新条目来自网页检索的摘要,**没有读正文**。
- 状态类信息(是否活跃、后端列表)多数凭记忆,标为 C。
- 没有覆盖中文文献;也没有系统检索各国气象中心、航空机构的内部 DSL。
- "所有 DSL"做不到穷尽。有意略去的类别:纯 stencil 的 DSL(只列代表)、图计算 DSL、有限元弱形式语言的其他实现。
- ParSy、HDagg 只见到作者主页的 PDF 链接,没有收进本包。
