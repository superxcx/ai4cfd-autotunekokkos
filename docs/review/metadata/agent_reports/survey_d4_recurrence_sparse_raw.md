# D4 递推类算子与稀疏"按结构专用化":调研底稿(原始,待主会话核验)

日期:2026-11-20。范围:GPU 上 Gauss-Seidel(GS)/DIC/DILU/稀疏三角解(SpTRSV)的处理方法分类、按结构专用化的编译器与搜索框架、可作"不用 LLM"对照的现成实现、OpenFOAM 源码里递推的具体形式。

**约定**
- 证据等级:A=读了原文正文或源码;B=只读摘要/README/网页/搜索摘要;C=凭记忆。每条都标。
- 论文引用写"编号 页码(PDF 页,从 1 数) 或节号 + 引文"。页码为我用 `pdftotext` 逐页检索得到的 PDF 页序号,不等于期刊页码。
- 事实与判断分开:判断一律写"【判断】"。
- 本底稿没有编译或运行任何代码。所有性能数字都是作者自报。
- **阅读范围的如实说明**(任务要求"通读",实际做到的深度):D01 读了摘要、§1、§2.1、§4.1–4.3、结论及相关工作;D02 只读了摘要与引言(它是 D03 的 arXiv 早期版本,没有逐节读);D03 读了摘要、§2 inspector、§4.1、Inspector Time 与 GS 案例;D04 读了摘要、引言、§4 概述、§5.1/5.3/5.4、相关工作;D05 读了摘要、引言、§7.7–7.8、相关工作;G14 通读;G23 读了摘要、§VI 搜索与实验设置、相关工作;K17 读了摘要、引言、§3 概述、§4 评测设置、§4.6、附录片段;K57 读了摘要、引言、§5.3、§7.5;G03/G04 读了与光滑器/预条件器相关的全部段落;X03 全读;G09/G10/G12/G13/G16、C24/C25 只做了关键词定位后读相关段落。

---

## 0. 最重要的发现(先读)

1. **官方 GPU 分支(`OpenFOAM-v2606-GPU-ecse`)里 DIC/DILU/GaussSeidel 的源码与原始 v2606 逐字节相同(DILU 只多了构造函数里一个 `apply_policy` 拷贝),即没有 GPU 路径;它新增的是两类"替代品":`twoStageGaussSeidel` 光滑器和 `aDIC`/`aDILU` 预条件器。** `aDIC`/`aDILU` 不是递推:它们把 DIC 的对角递推改成一遍并行收集(用原始对角),把前代/回代改成两次非递推的 gather。调研包 `analysis/01`、`02` 都没有提到 aDIC/aDILU,只写"官方回避 DIC/DILU"。见 §4。SPUMA 快照里也有 aDIC/aDILU,另有 `multicolorGaussSeidel`(随机图着色)、`twoStageSymGaussSeidel`、Chebyshev、Richardson、l1diagonal。
2. **`twoStageGaussSeidel` 不是着色算法。** G03 正文称它是"parallel colored Gauss-Seidel smoother (twoStageGaussSeidel)",源码里是"一次 SpMV 求残差 + 截断 Jacobi-Richardson 内迭代(多项式阶数默认 1;阶数 0 时是硬编码权重 0.8 的加权 Jacobi)",没有任何着色。它改变的是光滑算子本身(会影响迭代次数),不是同一算子的并行实现。
3. **05 §5/§1 说"稀疏编译器路线直接覆盖了 DIC/DILU 专用化"说过头了。** Sympiler 论文版只实现了三角解和 Cholesky(D01 p3),代码生成器只有 C 后端(`code_gen/src/CodeGen_C.cpp`),没有 GPU,也没有 GS。HDagg/Sparse Fusion 覆盖 SpIC0/SpILU0 的"调度",也只在多核 CPU。GPU 上按矩阵搜索的只有 AG-SpTRSV,只做单个三角解(FP64,用 SuiteSparse 矩阵的下三角部分),不含分解、GS、融合。
4. **到收敛总时间的评价在这条线上极少。** 只有三处同时给了迭代数与总时间:2508.04917(BiCGSTAB+ILU0,AMD MI210,但头条数字不含分区开销)、Thomas 2021(2104.01196,Nalu-Wind 的时间到解)、Thomas 2023(2111.09512,PeleLM 4M 自由度,到相对残差 1e-11)。OpenFOAM 侧的文献(G03/G04/G10/G13/G16)大多只报每步或每次线性求解的加速,换了预条件器/光滑器后迭代数是否变化基本不报(G16 是例外:Jacobi-CG 比 GAMG 多近 700 倍迭代)。
5. **G14(Seveso)不是新算法,也与 OpenFOAM 无关:** 它重写了 AmgX 2.5.0 里**已有**的 MULTICOLOR_DILU 光滑器的前/回代 kernel(原来每个颜色一次 kernel 启动,改成一次 kernel 内用标志位自旋等待)。着色用 cuSPARSE `csrcolor`,算子不变,所以迭代数不变;报的是单次光滑器/单次 AMG 迭代时间。`analysis/01 §4.2`、`02 §144` 写成"Seveso 为 AmgX 做了多色 DILU"需改写。

---

## 1. 方法分类表

列:原理 / 对收敛性的影响 / 并行度来源 / 预处理成本 / 代表工作与出处 / 开源 GPU 实现(本地路径:行号)。

| # | 类别 | 原理(一句话) | 对收敛性的影响 | 并行度来源 | 预处理成本 | 代表工作与出处 | 开源 GPU 实现 |
|---|---|---|---|---|---|---|---|
| 1 | 层调度(level-set / wavefront) | 对依赖 DAG 做拓扑分层,同层并行,层间同步 | 无(与串行三角解数学等价;逐行求和顺序可保持不变) | 每层行数 | 一次 DAG 遍历(结构相关,与数值无关) | D04 §2.1:"The level-set method partitions the solution into several levels...";cuSPARSE csrsv2/SpSM 的 USE_LEVEL(D04 p2、p17);Sympiler 的 CPU 版 `sptrsv_csr_levelset`(`ref-code/Sympiler/include/sympiler/sparse_blas_lib.h:146`) | Ginkgo 的 `trisolve_algorithm::sparselib` 走 cuSPARSE(闭源,层信息内部):`ref-code/Ginkgo/cuda/solver/common_trs_kernels.cuh:55-171`,`include/ginkgo/core/solver/triangular.hpp:40` |
| 2 | 无同步(sync-free,标志位自旋) | 所有行同时发射,每行自旋等待其依赖行写出结果,无全局屏障 | 无 | 依赖已满足的行(warp 级或线程级) | 无或极小(Capellini:"does not need preprocessing to calculate levels",Capellini 摘要 p1) | Liu 等 2016(经 D04 引用,未读原文);CapelliniSpTRSV(ICPP 2020,线程级;摘要 p1:"6.84 GFLOPS/s, which is 4.97x speedup over the state-of-the-art synchronization-free SpTRSV algorithm, and 4.74x speedup over the SpTRSV in cuSPARSE",245 个矩阵、3 块 GPU,作者自报);Ginkgo syncfree | Ginkgo:`common_trs_kernels.cuh:425-ff`(`sptrsv_naive_caching_kernel`,用 NaN 作"未就绪"标志并用原子计数器分配块序;若真实解产生 NaN 则回退 `legacy` kernel,`:596-654`);选择开关 `lower_trs.hpp:103-104`(默认 sparselib);Capellini 官方代码 github.com/JiyaSu/CapelliniSpTRSV(**本地没有,拿到的只有 PDF**) |
| 3 | 点式多色/多色重排 | 对矩阵图着色,同色行无依赖;颜色按序处理。DILU/GS 的"前后向"顺序由颜色序而不是自然序决定 | **有**:算子变了(多色序的 GS/DILU),可能增加 Krylov 迭代数。Thomas 2021 §2(p3):"Multicoloring exposes parallelism but may increase the iteration count for Krylov solvers in certain problems";HBMC §1(p2):"An increase in the number of colors typically results in better convergence, but it also leads to an increase in the number of synchronizations" | 每色行数 | 着色(并行启发式)+ 排序 | AmgX MULTICOLOR_DILU/GS/ILU(见 §5);Seveso(G14);G03 称其为 GPU 友好方案(但实际实现的不是着色,见 §0-2);SPUMA `multicolorGaussSeidel` | AmgX:`ref-code/AMGX/src/solvers/multicolor_dilu_solver.cu`(行 646-775 setup、1766-1900 forward、2772-2870 backward、4045/4109 按色循环);着色算法 `src/matrix_coloring/*.cu`(MIN_MAX、MIN_MAX_2RING、PARALLEL_GREEDY、ROUND_ROBIN、MULTI_HASH、UNIFORM、GREEDY_MIN_MAX_2RING、SERIAL_GREEDY_BFS、GREEDY_RECOLOR、LOCALLY_DOWNWIND,`src/core.cu:489-499`);SPUMA:`ref-code/SPUMA/src/OpenFOAM/matrices/lduMatrix/smoothers/multicolorGaussSeidel/multicolorGaussSeidelSmoother.C:143-235`、`src/OpenFOAM/meshes/graphColoring/randomizedGraphColoring/` |
| 4 | 块多色(ABMC/HBMC) | 先把图分块(块内串行,保持局部性),再给块着色;块内保持自然序 | 比点式多色收敛好、同步少(HBMC §1 p1-2:"fast convergence and fewer thread synchronizations");HBMC 与 BMC 收敛等价(§3,"equivalent in terms of convergence") | 每色块数 | 分块+着色,需预设块数/块大小(Suzuki 2026,arXiv 2609.00561,p1:"requires the number of blocks ... to be specified in advance") | Iwashita–Nakashima–Takahashi IPDPS 2012(**未取得原文**,仅搜索摘要 B);Iwashita–Li–Fukaya(arXiv 1908.00741,CPU,A 仅摘要与引言);Suzuki 2026(arXiv 2609.00561,CPU,B) | 未发现 GPU 开源实现;【判断】可在 OpenFOAM 上用 METIS 分块+着色自行实现 |
| 5 | DAG 聚合/粗化调度(CPU) | 把相邻波前聚成负载均衡的大任务,减少同步 | 无(精确) | 聚合后的任务 | 一次 inspector;见 §3 的摊销数据 | ParSy/LBC(SC18,CPU,D 已下载 PDF);HDagg(IPDPS22,A:摘要"average speedup of 3.56× over MKL");Böhnlein 2025(D05,GrowLocal/Funnel,CPU:"3.32× and 1.42× geometric-mean speed-up" 相对 HDagg 与 SpMP) | `ref-code/Sympiler/aggregation/` **是空目录**(`.gitmodules` 指向 github.com/sympiler/aggregation,子模块没取);Sympiler 里有 LBC 版 SpTRSV 的调用接口 `sparse_blas_lib.h:139-175` |
| 6 | 编译期符号分析+代码生成/融合 | 把只依赖稀疏结构的分析移到编译期,按结构生成专用代码;或把两个核融合调度 | 无(同算法) | 依方法 | 见 §2 卡片 | Sympiler(D01)、Sparse Fusion(D02/D03) | 仅 CPU;`ref-code/Sympiler/code_gen/src/`(C 后端) |
| 7 | 按矩阵搜索方案 | 把优化空间(并行度、图变换、调度)参数化,对具体矩阵搜索或用学习模型预测 | 无(三角解精确);SpMV 类也无 | 方案决定 | 见 §2 卡片(AG-SpTRSV:3.4/2.7–245× 单次执行时间,模型预测下) | AG-SpTRSV(D04);AlphaSparse(G23,SpMV);SparseDitto(K17,SpMV/SpMM/SpGEMM,LLM);Auto-SpMV(K57,SpMV) | AG-SpTRSV:github.com/USTC-ADA/AGSpTRSV.git(D04 p4;**本地没有**);其余本地无代码 |
| 8 | 两阶段(Jacobi-Richardson 内迭代)GS | 用固定次数的 Jacobi-Richardson 内迭代代替三角解 | **有**:每次光滑变弱或不同;"When a small number of inner iterations is sufficient to maintain the Krylov convergence rate, the two-stage GS (GS2) often outperforms the sequential algorithm"(2104.01196 摘要 p1);JR 本身对弹性问题可发散而 GS2 可改善(同摘要) | 每次内迭代是一次 SpMV,完全并行 | 几乎无("the set-up cost for GS2 is minimal",2104.01196 p20) | Thomas–Yamazaki–Berger-Vergiat 等,arXiv 2104.01196(A 部分);G04 实现于 OpenMP 版 OpenFOAM;官方 GPU 线 `twoStageGaussSeidel` | OpenFOAM GPU 线:`ref-code/OpenFOAM-v2606-GPU-ecse/src/OpenFOAM/matrices/lduMatrix/smoothers/twoStageGaussSeidel/twoStageGaussSeidelSmoother.C:163-309`;SPUMA 有 `twoStageGaussSeidel`、`twoStageSymGaussSeidel`;Kokkos Kernels 版**未取** |
| 9 | 截断近似(Neumann/对角近似) | 把递推截断为一两阶 gather,或用加权 Jacobi、l1-Jacobi、Chebyshev | **有**:预条件器质量下降,迭代数上升 | 全并行 | 无 | OpenFOAM 官方线 `aDIC`/`aDILU`(§4);G03 直接把 PCG 的预条件器从 DIC 改为 diagonal(G03 p6:"the only change is in the preconditioner type for the pressure equation: from Diagonal Incomplete Cholesky (DIC) to diagonal");G04 Tab. III 用 `preconditioner diagonal`;G16 的 Jacobi-CG | GPU 线 `aDICPreconditioner.C:72-251`;AmgX 器件版 `GS`(行并行就地更新,`gauss_seidel_solver.cu:199-227`,见 §5) |
| 10 | 迭代式分解与迭代式三角解 | 用不动点迭代近似 ILU/IC 因子(ParILU/ParIC/ParILUT),用 Richardson/Neumann 近似三角解 | **有**:因子是近似的;GPU 上"can take 10 or more iterations"(`par_ilu.hpp:54-60`);三角因子可能高度非正规,Jacobi 不一定收敛,行列缩放可改善(2111.09512 摘要) | 每个非零元 | 无符号分析要求,但需扫描次数 | Chow–Patel(SISC 2015,**未取**);ParILUT(Anzt 等 IPDPS 2019,已下载;ParILUT-GPU 摘要:"develop the first threshold-based ILU factorization for graphics processing units");Thomas 2023(2111.09512) | Ginkgo:`ref-code/Ginkgo/include/ginkgo/core/factorization/par_ilu.hpp`、`par_ic.hpp`、`par_ilut.hpp`;GPU 内核 `common/cuda_hip/factorization/par_ilu_kernels.cpp`、`par_ic_kernels.cpp`、`par_ilut_*.cpp`;OGL 暴露为 `ParILU`/`ParILUT`(`ref-code/OGL/include/OGL/Preconditioner/LU.hpp:31-33`,默认迭代 5) |
| 11 | 近似逆(ISAI/FSPAI) | 预先算出 M≈L⁻¹ 等,应用阶段只做 SpMV | **有**:近似;`sparsity_power`(默认 1)控制质量 | SpMV | 生成阶段要解很多小系统 | Anzt–Huckle–Bräckle–Dongarra,Parallel Computing 2018(**未取到 PDF**;icl 下载 SSL 失败,见 §8) | Ginkgo `include/ginkgo/core/preconditioner/isai.hpp:36-186`,GPU 内核 `common/cuda_hip/preconditioner/isai_kernels.cpp`;OGL `Preconditioner/ISAI.hpp` |
| 12 | 细粒度区域分解 | 把矩阵切成不重叠子域(每子域=一个 thread block,向量放共享内存),子域间依赖丢掉,子域内用自旋或 DAG 三角解 | **有**:"at the expense of a modest increase in the iteration count"(2508.04917 摘要 p1) | 子域数×子域内 | METIS 分区占分区开销 90% 以上(2508.04917 §5);论文头条数字不含该开销 | Gondhalekar 等 arXiv 2508.04917(A,8 页) | 代码未见(**未能确认**) |
| 13 | 就地/混沌松弛 | 每行并行更新 x[i]=x[i]+ω(b−Ax)[i]/d,读到的邻居值新旧不定 | 有且**不确定**(结果随线程调度变化) | 每行 | 无 | AmgX `GS` 器件版 | `ref-code/AMGX/src/solvers/gauss_seidel_solver.cu:199-227,231-248` |
| 14 | 换算法(绕过递推) | 把 DIC-PCG 换成 AMG-PCG 或 GAMG+其他光滑器 | 迭代数大幅变化 | — | AMG setup | G10:CPU 的 PCG+DIC 对 GPU 上 AmgX 的 AMG-CG,压力方程约两倍;对 GAMG 无明显收益;G13:"we could not beat OpenFOAM's multi-grid solver (GAMG) with the multi-grid solver available in AmgX library";G16:GPU 的 Jacobi-CG"needs a large number of iterations",tp1M 用例 CG 比 GAMG 多近 700 倍迭代,CPU GAMG-PISO 比 GPU CG-PISO 快 13 倍(G16 p6) | AmgX、OGL、petsc4Foam 等外挂 |

**对收敛性分三档(【判断】,依据上表引文)**:精确类(1、2、5、6、7)——与串行递推在数学上等价,专用化只影响单次耗时;改算子类(3、4、8–13)——每次迭代便宜,但迭代数会变,必须按"到同一残差的总时间"比;换算法类(14)。**这是论文评价口径的核心:同一"算子"在精确类里可以只比单次耗时,在其余类里必须比总时间。**

---

## 2. 核心论文卡片

### D01 Sympiler(SC 2017;本地为 arXiv 1705.06575v1,12 页)
- **输入/输出**:CSC 格式稀疏矩阵(三角解时还有稀疏右端项的结构)→ 针对该结构生成的 C 源码(再编译)。D01 p3 §2.1:"Sparse triangular solve and Cholesky factorization are currently implemented in Sympiler."(A)
- **专用化对象**:稀疏结构(符号分析,与数值无关)。方法:VI-Prune(用可达集裁剪迭代)、VS-Block(按 supernode 变块)+ 低层变换(unrolling、scalar replacement、loop distribution,p8)。
- **预处理与摊销**:符号分析与代码生成都在编译期。p10 §4.3:"code generation and compilation in Sympiler costs between 6–197× the cost of the numeric solve"(三角解);Cholesky 为"at most 0.3× the cost of numeric factorization"。"even if the numerical code is executed only once ... Sympiler's numeric plus symbolic time is on average 1.27× slower than the Eigen code"(三角解)。论文立论:"the sparsity pattern changes little or not at all"(摘要 p1)。
- **评测口径**:单个核的数值阶段 GFLOP/s 与 符号+数值累计时间;**不是**到收敛。
- **矩阵集**:11 个 SuiteSparse SPD 矩阵(Table 2:cbuckle、Pres_Poisson、gyro、Dubcova2/3、parabolic_fem、ecology2、tmt_sym 等),论文未标注 CFD(parabolic_fem 在 SuiteSparse 里属 CFD 类,这是我的记忆 C,G14 p6 也把它列为"CFD category")。
- **平台**:3.30GHz Intel Core i7-5820K 单核,GCC 5.4,对比 Eigen、CHOLMOD(p8)。
- **主要数字(自报)**:摘要:相对 Eigen 和 CHOLMOD 平均 3.8× 与 1.5×(Cholesky);三角解相对库等价码最多 1.7×(p2)。
- **局限**:只有 2 个核;CPU 单核;论文版没有 GPU;不覆盖 GS;作者自己说 IC0/ILU0/GS 可由同类 inspector 支持但未做:p10"Sympiler with the current set of symbolic inspectors can be made to support many of these matrix methods. We plan to extend..."。
- **本地源码核对**:`ref-code/Sympiler` 的 `code_gen/src/sympiler.cpp:32,37` 仅 `Triangular`、`Cholesky` 两个 kernel;只有 `CodeGen_C.cpp`;`Expr.h:278-279` 的 `DeviceAPI` 枚举里有 CUDA 但没有对应代码生成;`code_gen/README.md`:"The code generator is under major changes";`sparse_blas/spic0.cpp`、`spilu0.cpp` 是串行/OpenMP 库函数,不是生成器输出。许可证:`LICENSE.txt`(MIT 风格,Halide 版权头)。(A)

### D02 / D03 Sparse Fusion(D02=arXiv 2111.12238 早期版;D03=SC'23 正式版,15 页)
- **输入/输出**:两个稀疏核(至少一个带循环依赖)的串联,如 SpIC0→SpTRSV、SpILU0→SpTRSV、SpTRSV→SpMV(D03 Table 1,p7);输出融合并行代码(编译期变换+运行期调度 ICO)。
- **专用化对象**:稀疏结构(两个核的依赖 DAG 与核间依赖矩阵 F)+ 核数/重用比。
- **预处理与摊销**:D03 §2 p3:"The fused schedule can be reused as long as the sparsity patterns of A and L do not change."p9–10 Inspector Time:"SpIC0-TRSV and SpILU0-TRSV only need one iteration to amortize the inspection time and SpTRSV-SpMV, SpTRSV-SpTRSV, and SpMV-SpTRSV need between 11-50 iterations."(NER 公式 = 检查时间 /(基线时间−执行时间)。)融合 LBC 的 NER 为 3.1–745。
- **评测口径**:单次核组合执行时间;另有一个 GS 案例(p11):"The linear system corresponding to each matrix is solved for either the accuracy threshold of 10−6 or the most accurate"——取 2–6 个循环展开融合,选最快;结果:"average speedup of 1.3× and 1.8× over GS ParSy and GS Joint-DAG"。这是少见的"带收敛阈值"的递推评测,但比较对象是不同的并行调度(同算子),不涉及迭代数变化。
- **矩阵集**:所有 >100K 非零的 SuiteSparse SPD 矩阵,用 METIS 重排(p7)。
- **平台**:20 核 Intel CascadeLake 2.5GHz,GCC 11.3;对比 ParSy、MKL(inspector-executor 版)、fused wavefront/LBC/DAGP(p7)。
- **主要数字(自报)**:**D03 摘要:"outperforms the best of unfused implementations using ParSy and MKL by an average of 4.2× and is faster than the best of fused implementations using existing scheduling algorithms, such as LBC, DAGP, and wavefront by an average of 4×"。** D02 摘要的数字是另一版本:"outperforms the existing implementations ParSy and MKL on average 1.6× and 5.1× ... LBC and DAGP ... 5.1× and 7.2×"。(见 §7:05 表里的"1.6×和5.1×"取自 D02 旧版,而 05 写的"D03 未取得"不对,D03 本地有。)
- **局限**:多核 CPU;不含 GPU;METIS 重排是前提(p12 自述"The exploration of techniques that do not rely on METIS is a topic for future work")。
- 证据:A(读了所述部分)。D02 其余部分未读。

### D04 AG-SpTRSV(ACM TACO 21(4), 70, 2024-11;25 页)
- **输入/输出**:CSR 下三角矩阵 → 针对该矩阵选出的方案(代码变体+图变换+调度)并执行 SpTRSV。
- **专用化对象**:矩阵结构(计算图、行非零分布)+ GPU。方案由四阶段构成:Prepare(统一模板的代码变体)、Transform(合并/重排候选图)、Schedule(多层启发式映射到 warp/kernel)、Select(穷举或学习模型)(p3)。**是模板变体的选择与调度参数搜索,不是对每个矩阵编译新代码**(模板预先写好,"By defining a unified code template and preparing code variants",摘要)。
- **预处理与摊销**:空间 "over 3.2e5 schemes",经经验裁剪后约 1.6e3(p15,§4.5)。摘要:"With the performance model enabled ... preprocessing times ranging from 3.4 to 245 times of the execution time"(**注意:§5.4 p20 正文写的是 "2.7 to 245 times",摘要与正文不一致**)。性能模型(3 层 MLP,隐层 32,多项式特征)使预处理平均降低 392×(RTX 3080 Ti)/428×(A100),执行时间平均增加 17.3%/13.9%(p20)。对比:REC 执行更快(1.39×)但预处理"over 10⁵× of the execution time";作者建议:典型迭代求解器迭代 10²–10⁵ 次时用 AG-SpTRSV(p21)。
- **评测口径**:**单次 SpTRSV 执行时间**("All presented times ... are for execution only and do not account for preprocessing time",p19),另给预处理与执行的对照表(Table 6)。不涉及迭代求解器到收敛。
- **矩阵集**:20 个代表矩阵(Table 5,含 tmt_sym、cant、atmosmodd、nlpkkt80 等)+ 2,219 个 SuiteSparse 大矩阵(p19)。"we reserve the lower-triangular-part non-zero elements of all the matrix and add diagonal elements if necessary"(p17)——即用的是矩阵的下三角部分,**不是真实的 IC/ILU 因子**;右端项随机;FP64("All experiments are conducted in double precision",p17)。含 CFD 类矩阵与否:论文引言称 SpTRSV 用于 CFD,但矩阵表按 TYPE 1/2/3 分类,未单列 CFD。
- **平台**:A100 与 RTX 3080 Ti;预处理在 i9-12900KF CPU 上完成;对比 Sync-free、YYSpTRSV(参数全搜)、cuSPARSE `bsrsv2`、REC(p17)。
- **主要数字(自报)**:20 矩阵上几何平均 2.12×–3.99×(摘要);2,219 矩阵上相对 Sync-free/cuSPARSE/YYSpTRSV 几何平均 3.81×/3.99×/2.14×,算术平均 10.56× 起(p19)。
- **局限**:只做三角解;预处理在 CPU;"重排改变存储"(p13)意味着值要按新顺序重排;论文没有讨论值变而结构不变时的重用,只说"Many real-world applications involve multiple iterations of SpTRSV on the same sparse matrix, which can amortize the costs of preprocessing"(p20)。
- 开源:github.com/USTC-ADA/AGSpTRSV.git(D04 p4,B,没有核对仓库内容)。

### D05 Böhnlein 等 2025(arXiv 2503.05408v2)
- **输入/输出**:下三角矩阵 DAG → 同步式(屏障)并行调度 + 重排;输出调度。
- **专用化对象**:结构(DAG)。方法:GrowLocal 调度、Funnel 无环粗化、局部性重排。
- **预处理与摊销**:p16-17 §7.7 的"amortization threshold = scheduling_time / (serial_execution_time − parallel_execution_time)";GrowLocal 与 SpMP 同量级,HDagg 明显更高(METIS 集上 HDagg 中位 44.21);多线程调度(6 线程)中位降到 4.54(§7.8)。引言 p2:"Efficient parallel-computation schedules for SpTRSV are of particular importance in applications where the same sparsity pattern is used repeatedly."
- **评测口径**:SpTRSV 求解时间/相对串行的加速。
- **矩阵集**:SuiteSparse SPD 下三角、METIS 版、Eigen 不完全 Cholesky 产生的 L(iChol 集)、合成随机矩阵(§6.2)。**iChol 集用的是真正的不完全分解因子。**
- **平台**:CPU:Intel Xeon Gold 6238T(22 核)为主,另有 AMD EPYC 7763、鲲鹏 920。
- **主要数字(自报)**:相对 HDagg/SpMP 几何平均 3.32×/1.42×(SuiteSparse,22 核,摘要与 p3)。
- **局限**:纯 CPU;论文提到块分解对 GPU 实现"particularly impactful"(引用 [LLH+16, LNL20])但自己没做 GPU。
- 证据:A(读了所述部分)。

### G14 Seveso–Dufrechou–Ezzatti,IPDPSW 2026(10 页)
- **输入/输出**:CSR 矩阵 + 颜色(cuSPARSE `csrcolor` 给出)→ AmgX 里 MULTICOLOR_DILU 光滑器的前/回代 kernel 的替代实现 SFMILU2D、SFMILU1D(p4-5)。
- **专用化对象**:结构(颜色划分与行长分布,SFMILU1D 要做行分类分析并按 warp 内相近行长成组)+ 硬件(8 线程/行或 32/16/…/1 线程/行)。**算子不变**,只改执行方式:从"每色一次 kernel 启动"改成"一个 kernel 处理全部颜色,用标志数组自旋等待依赖行"。"rows that share a warp must belong to the same color to avoid deadlocks"(p5)。
- **预处理与摊销**:"The creation of structures is performed only once ... However, the initialization of the structures must be performed for each iteration at each level"(p8):依赖标志数组每次光滑都要重新清零。分析阶段的耗时论文**没有单独给出**(未能确认)。
- **评测口径**:(1)隔离测前向/后向/合计时间,1,232 个 SuiteSparse 矩阵,每个重复 100 次;(2)AmgX 的 PCG+AMG(聚合粗化 2 层、V 循环、D2 插值、容差 1e-6)里整个 solve 阶段每次迭代时间;**报的是每次迭代时间,未报迭代数**(因算子不变,迭代数应相同——这是推断)。
- **矩阵集**:隔离测试 1,232 个 SuiteSparse;AMG 测试 6 个 SuiteSparse "CFD" 类矩阵(parabolic_fem、poisson3Da、Goodwin_071、ifiss_mat、raefsky3、ns3Da,Table 1),不是 OpenFOAM 矩阵。
- **平台**:i7-6700 + RTX 3090 Ti,CUDA 11.4,AmgX 2.5.0(p5)。
- **主要数字(自报)**:合计光滑器平均 1.8×(2D)与 3.7×(1D)(p6-7);"reducing the execution time of each iteration of the AMG solver by up to 80%"(摘要);分析显示 DILU 前后向占 AmgX 单次迭代 57.5%(parabolic_fem,p7)。整个 solve 加速 1.2×–5.0×(p8,SFMILU1D)。
- **局限**:颜色多而每色行数少时收益大;颜色少而每色行多(如 parabolic_fem 的最细层)时无收益(p7);着色算法固定为 cuSPARSE csrcolor,未研究着色质量对迭代数的影响;无 OpenFOAM。
- 证据:A(通读)。

### G23 AlphaSparse(SC'22;arXiv 2212.10432v2,14 页)
- **输入/输出**:任意稀疏矩阵 → 机器设计的格式 + SpMV kernel(Operator Graph:Designer、Format & Kernel Generator、Search Engine)。**只做 SpMV。**
- **专用化对象**:结构 + 硬件。
- **预处理与摊销**:搜索耗时上限 8 小时("we also limit the search time to no more than 8 hours",p7);剪枝使搜索时间缩 2.5×(Table III,p10);与 PATUS 8 小时、Halide 2 小时–2 天等离线调优器同量级。用 XGBoost 做性能模型(平均绝对偏差 5%)。
- **评测口径**:SpMV GFLOPS,FP32("single-precision",p8)。
- **矩阵集**:843 个 SuiteSparse(行数>9K、非零数 50K–60M,多数不规则);平台:A100 与 RTX 2080。
- **主要数字(自报)**:相对五种人工格式平均 3.2×(最大 22.2×);相对传统调优(PFS)平均 1.5×(摘要)。
- **局限**:与递推无关;值变而结构不变时格式/kernel 是否复用论文未讨论(未能确认);**代码没有本地副本**。

### K17 SparseDitto(arXiv 2608.05033v3,21 页)
- **输入/输出**:稀疏矩阵+算子(SpMV/SpMM/SpGEMM)+目标 GPU → 专用 CUDA 实现(LLM 引导下沉)。
- **专用化对象**:结构(36 个特征)+ 算子 + 硬件。"计划 = 表示 + 执行调度 + 硬件映射"。
- **预处理与摊销**:§4.6(p11):"SparseDitto takes about 30 minutes per matrix on average ... The API cost for the main evaluation is about $20 per matrix";预算:3 个候选计划分支、每支最多 5 次"下沉-评估"迭代,前两名再 5 次(p8)。缓存键:"The cached result is identified by its sparsity pattern, operator, and target platform. For SpMM, the key also records K"(约 p8)——**键里没有数值,所以结构不变数值变时可直接复用**(推断:论文未明说值变化,但键如此定义)。AlphaSparse 对比:给 9 小时预算,Gset/G31 上 1.35×,SparseDitto 4.46×(30 分钟)。
- **评测口径**:单次 kernel 时间(5 次预热+10 次计时,**"excluding the one-time preprocessing"**,p8);FP32 的 cuSPARSE 输出做正确性参考;端到端只有 GCN 训练(SpMM 加速至多 3.39×)。
- **矩阵集**:60 个 SuiteSparse;平台:RTX PRO 6000 Blackwell 与 H200;LLM:论文写作 "GPT5.6-terra"(reasoning effort low,8,192 token/次,p8)。
- **主要数字(自报)**:几何平均相对 cuSPARSE 2.68×(RTX PRO 6000)与 2.79×(H200),最大 146.61×。
- **局限**:无三角解、无预条件器、无求解器端到端;代码未公开(调研包 `ref-code/README.md` 说查新时未找到)。

### K57 Auto-SpMV(arXiv 2302.05662v1,24 页)
- **输入/输出**:稀疏矩阵特征 → 机器学习分类器选择稀疏格式(运行期模式)与编译参数(如 maxrregcount、线程块大小,编译期模式)。
- **专用化对象**:结构特征(简单稀疏特征)+ 硬件;优化目标含延迟、能耗、功率。
- **预处理与摊销**:运行期模式要在 CPU 上做特征提取+格式转换;论文用模型预测"特征提取+转换"开销,若大于预测收益则不转换(§5.3,§7.5);称对 PCG 一类迭代求解器开销可忽略。
- **评测口径**:SpMV 延迟/能耗(Table 7 为开销)。矩阵集:30 个 SuiteSparse,15,520 条记录;平台:GTX 1650 mobile(Turing)与 GTX 1080(Pascal)。
- **主要数字(自报)**:编译期模式相对默认,延迟最多降 51.9%、能耗 52%;运行期模式平均功率与能效最多改善 34.6% 与 99.7%(摘要)。
- **局限**:只做 SpMV;GPU 老旧;与递推无关。作为"轻量 ML 选格式"的对照有参考价值。

### 其他相关(读了关键段落)
- **G03(Kumar 等,PASC'26,gpuFOAM)**:p3:"Usually, the smoother used in OpenFOAM is a Gauss-Seidel smoother, which is inherently sequential. We replaced it with a colored Gauss-Seidel algorithm";p6:算例 PCG 的预条件器从 DIC 换为 diagonal,"We plan to port the DIC preconditioner in the near future";GAMG 算例"replacing ... symmetric Gauss-Seidel smoother (symGaussSeidel) with the parallel colored Gauss-Seidel smoother (twoStageGaussSeidel)"。结果:GH200 相对 32 核 CPU 最高 18.1×(8.4×/18.1×含 UMPIRE),并说明"a different number of iterations in the GAMG solver due to a different agglomeration procedure"(p7)。**没有给出换光滑器/预条件器后的迭代数对比。**(A)
- **G04(Saurabh 等,AMD OpenMP,ISC)**:§IV-E 描述 Lcsr 存储与两阶段 GS 伪代码(Alg. 2);Tab. III 的求解器设置:p 用 `GAMG` + `twoStageGaussSeidel`、容差 1e-07、relTol 0.01;U/k/omega 用 `PBiCGStab` + `preconditioner diagonal`;并写明"have a different choice of solvers for better performance on APU systems"。测的是每时间步时间(100 步,取最后 5 步平均);没有给出迭代数对比。引文 [17] 把 2104.01196 记为 Berger-Vergiat 等,而该 arXiv 的第一作者是 Stephen Thomas。**本地 `ref-code/openfoam-openmp`(2024-11 快照)里没有 twoStageGaussSeidel**(grep 无命中),AMD 版实现源码位置未能确认。(A)
- **G09/G10/G12/G13(AmgX 外挂)**:G09 p?:GPU 侧"GMRES with AMG preconditioner and Diagonal Incomplete Lower Upper (DILU) smoother",CPU 侧 GMRES+LUSGS;~80% 的迭代时间花在线性系统(§迭代分解)。G10:PCG+DIC(CPU)对 AMG-PCG(GPU),压力方程"roughly two-fold speedup",对 GAMG"substantial performance gains were not evident";**AmgX 光滑器配置文中未给出(未能确认)**;并写明"the definition of the stopping criteria"在两库中不同(p?)。G12 p5:AmgX"primarily employs two strategies: level-scheduling and graph coloring ... they exhibit slight differences in their impact on convergence";CPU 侧速度/湍流用 GAMG/smoothSolver+GS。G13:PBiCG+DILU 的线性求解 441,383 µs(OpenFOAM)对 213,115 µs(OFAmgX),且"we could not beat OpenFOAM's multi-grid solver (GAMG)"。四篇都没有按"同一残差总时间"报告光滑器消融。(A/B:关键段落已读)
- **G16(Tomczak 等,CPC/arXiv 1207.1571)**:GPU 版只用 Jacobi 预条件的 CG/BiCGStab;p6:"a Jacobi-preconditioned CG solver used in the GPU implementation needs a large number of iterations to converge ... In the extreme case of the transient Poiseuille flow, tp1M, the CG solver requires almost 700 times more iterations than GAMG ... a GAMG-based PISO solver running on the CPU turns out 13 times faster than its CG-based counterpart running on the GPU";结论段把"ILU 有大量串行成分"列为 GPU 的障碍。(A)这是 OpenFOAM 兼容求解器里"迭代数 vs 单次迭代耗时"的明确证据。
- **C24(Aggarwal 等,ScalA21)/C25(Liegeois 等,TPDS 2023)**:批量稀疏迭代解,共享稀疏结构("a sequence of linear systems that all share the same sparsity",C24);预条件器只有(块)Jacobi(C24 "preconditioner (Jacobi, in this work)";C25 "left Jacobi preconditioner")。**不含三角递推类算子**,与本方向相关性限于"批量共享结构"这一点(化学侧)。(B)
- **X03(Mukunoki,HPC-GENIE 幻灯片,2026-07-06,第 22–23 页)**:基准"给定 CSR 的 Ax=b 与要求的真相对残差 τ,生成最快的 solver.c(C)",15 个实例;评测器用 binary128 重算残差;"Passing submissions are ranked by measured solve time"。结果:Opus 4.8 通过 15/15、Fable 13/15、Sonnet 12/15、Haiku 1/15;agent 选的策略包括 CG+J、MINRES、ILUT+BiCG、三对角直接解、等;**CPU 上的 C 代码,单个静态系统,无 GPU、无时间推进**;是"到真残差 τ 的总时间"口径在 LLM 求解器生成上的先例。(A)

---

## 3. "结构不变、数值变"支持情况表

| 方法/软件 | 结构相关的可复用产物 | 数值变化后需重做的部分 | 出处 | 等级 |
|---|---|---|---|---|
| Sympiler | 符号分析与生成的代码(编译期) | 无需重生成,运行生成码即可(值走数值阶段) | D01 摘要 p1 "sparsity pattern changes little or not at all";§4.3 p10 "its overheads amortize with repeat executions" | A |
| ParSy/LBC、HDagg、SpMP、GrowLocal(CPU) | 调度(分区/波前) | 不重做;调度只依赖 DAG | D03 p3(同类 inspector);HDagg 论文 p10 NRE;D05 p2、p16 | A/A/A |
| Sparse Fusion | 融合调度 | 不重做 | D03 p3:"The fused schedule can be reused as long as the sparsity patterns of A and L do not change." | A |
| AG-SpTRSV | 选定的方案(图变换+调度+变体) | 值变→推断可复用(图只用结构);但重排会改变存储,值需按新序重排;论文没有显式讨论 | D04 p20:"multiple iterations of SpTRSV on the same sparse matrix";p13 重排"changes the storage data" | A(原文) / 推断(值重用) |
| AlphaSparse | 格式+kernel | 论文未说明值变时是否重转换 | G23 | 未能确认 |
| SparseDitto | 编译好的实现,缓存键=(稀疏模式,算子,平台[,K]) | 键里没有值,可复用(推断) | K17 p8 | A(键) / 推断 |
| Auto-SpMV | 选定的格式/编译参数 | 格式转换需再做 | K57 §7.5 | B |
| AmgX 多色 DILU/GS | 颜色(`coloring_level`),AMG 层次结构 | DILU 的 Einv 在 `solver_setup` 里重新计算:`multicolor_dilu_solver.cu:3734-3768`(`computeEinv`);`AMGX_matrix_replace_coefficients`(`include/amgx_c.h:281`)+`AMGX_solver_resetup`(`:603`);配置项 `structure_reuse_levels`(`src/core.cu:436`,默认 0=全部重建;1=复用最细层着色) | 源码 | A |
| Seveso SFMILU | 颜色、行分组(1D 版分析) | 依赖标志数组每次光滑都要重置(p8) | G14 p8 | A |
| Ginkgo ParILU/ParIC/ParILUT | 稀疏模式(ParILU/ParIC 固定模式;ParILUT 模式随阈值变) | 数值每步重做,迭代 sweep 数参数 | `par_ilu.hpp:52-60,113`,`par_ilut.hpp:34-62` | A |
| Ginkgo ISAI | 稀疏模式 | 需重新生成近似逆(要解小系统) | `isai.hpp:36-62` | A |
| Ginkgo trisolve(sparselib/syncfree) | sparselib 的 `generate` 做分析(`lower_trs_kernels.cu:41-48`);syncfree 无分析 | 数值变后需重新 generate(Ginkgo 的 LinOp 在 generate 时绑定矩阵)(推断) | 源码 | A/推断 |
| OGL(OpenFOAM↔Ginkgo) | **预条件器本身被缓存并在多个时间步复用**,直到某次求解未收敛才重新生成 | 参数 `Caching`、`CachingDelay`:"a cached preconditioner is regenerated after a solve that did not converge"(`OGL/README.md:115-116`;逻辑 `include/OGL/lduLduBase.hpp:319-333`) | 源码 | A |
| 2508.04917 | 分区与重排(METIS) | ILU0 因子随值重做;分区开销随结构一次 | 2508.04917 §5 | A |
| OpenFOAM 原始 DIC/DILU | `lduAddressing`(owner/neighbour/losort)与面序 | `rD_` 每次预条件器构造时重算(`DICPreconditioner.C:37-45`) | 源码 | A |

**【判断】** 精确类(层调度、DAG 聚合、sync-free)的符号结果天然可跨时间步复用,代价只在重算分解的数值;搜索类的复用取决于搜索目标是否包含数值(AG-SpTRSV 与 SparseDitto 的键都只含结构)。OGL 的"缓存+失败重建"是近似算子下的一种工程化处理,也是与"迭代数会变"耦合最紧的一个做法。

---

## 4. OpenFOAM 原始 DIC 与 Gauss-Seidel 的递推形式;GPU 分支与 AMD 分支的替换

### 4.1 原始 v2606(`/home/superxcx/code/OpenFoam/OF-2606/OpenFOAM-v2606/src/OpenFOAM/matrices/lduMatrix/`)
LDU 存储:面按 owner 升序、同一 owner 内按 neighbour 升序排列("increasing order, with groups of identical labels for edges "owned" by the same point. The neighbour labels are also ordered in ascending order",`lduAddressing/lduAddressing.H:40-43`);`lowerAddr`=owner(行号小者 l),`upperAddr`=neighbour(行号大者 u)。(A)

**DIC**(`preconditioners/DICPreconditioner/DICPreconditioner.C`):
- 对角递推(setup),`:78-81`:
  `for face=0..nFaces: rD[u[face]] -= upper[face]*upper[face]/rD[l[face]]`;随后 `:87-90` 取倒数。依赖:处理面 f 时 `rD[l[f]]` 必须已经是最终值,即所有 neighbour=l[f] 的面已处理;面序(owner,neighbour)升序天然满足。
- 应用(`:116-129`):`wA = rD*rA`;**前代** `for face=0..n-1: wA[u] -= rD[u]*upper*wA[l]`(`:121-124`);**回代** `for face=n-1..0: wA[l] -= rD[l]*upper*wA[u]`(`:126-129`)。
- 对称版(只存 upper,L=Uᵀ)。

**DILU**(`DILUPreconditioner/DILUPreconditioner.C`):setup `:79-82` 用 `upper*lower/rD[l]`;应用 `:125-135`(前代用 `lower`,回代用 `upper`);`preconditionT`(`:166-185`)回代按 `losortAddr` 重排面序以满足转置的依赖。

**面序依赖的含义(我的归纳)**:递推依赖图是"cell→cell"DAG:边由面连接小行号 l 到大行号 u;层数取决于网格编号。数学结果只依赖偏序,**任何与该偏序一致的面处理次序给出相同的数学结果**,但浮点累加次序(多个面往同一 `rD[u]` 累减)可能不同,位级结果会变;GPU 版若按 cell 并行就必须改成"按 cell 收集"(见 aDIC)。

**GaussSeidel**(`smoothers/GaussSeidel/GaussSeidelSmoother.C`,单扫 `:117-173`):按 cell 升序,`psii = bPrime[cell] - Σ_{face in owner(cell)} upper*psi[u]`(`:158-161`);`psii /= diag`(`:164`);然后把 lower 贡献**推送**给后面的 cell:`bPrime[u] -= lower*psii`(`:167-170`);写 `psi[cell]=psii`(`:172`)。即 (D+L)x_new = b − U x_old 的前向 GS,依赖链同 DIC 前代:cell i 的新值依赖所有 owner=j<i 且 neighbour=i 的 j。并行边界(处理器接口)被当作 Jacobi 接口,每次扫描开头处理(`:105-142`)。

同目录还有 `symGaussSeidel`、`nonBlockingGaussSeidel`、`DICGaussSeidel`、`DILUGaussSeidel`、`DIC`、`DILU`、`FDIC` 光滑器。(A)

### 4.2 官方 GPU 分支(`ref-code/OpenFOAM-v2606-GPU-ecse`,提交 559823f7d1b8,`feature-gpu`)
- **与 v2606 逐字节相同**(`diff` 结果为空):`DICPreconditioner.C`、`FDICPreconditioner.C`、`GaussSeidelSmoother.C`、`DICSmoother.C`、`symGaussSeidelSmoother.C`、`DICGaussSeidelSmoother.C`;`DILUPreconditioner.C` 只多构造函数里的 `apply_policy` 拷贝(`diff` 的两处)。即**没有 GPU 路径**,这些按串行写法(面循环、带数据依赖)在主机上跑(或通过统一内存访问)。官方发布说明:`ref-paper/manuals/M02_openfoam_com_node_684.html`:"Do not use explicitly serial linear solver routines such as DIC, DILU, GaussSeidel, or symGaussSeidel. Use GAMG with twoStageGaussSeidel as a smoother instead." 并说明"The parallelisation used in the GPU version introduces non-deterministic behaviour"。
- **新增 `twoStageGaussSeidel`**(`smoothers/twoStageGaussSeidel/twoStageGaussSeidelSmoother.C`):头文件引用 arXiv 2111.09512 "Scaled Smoothers for Navier-Stokes Pressure Projection"(该文现名 "Scaled ILU Smoothers for Navier-Stokes Pressure Projection",本地下载的 v7)。流程:(1) 并行 SpMV 求 r=Au(`:174-207`,用 `lowerCSR`/`losortStart` 做按 cell 收集,避免原子);(2) `polynomialExpansionOrder=0`:`u += 0.8*(b−r)/D`(**权重 0.8 硬编码**,`:212-214`);否则 `z=(b−r)/D; u+=z`(`:235-249`),再循环 `order` 次:`r = U z`(只用 upper,`:256-281`)、`z = r/D; u += m z`,m 在 ±1 间交替(`:251,283-308`);默认阶数 1(`:76`)。**不含着色,是截断的 Jacobi-Richardson 近似回代,等价于 2104.01196 的 GS2 思路。**
- **新增 `aDICPreconditioner`/`aDILUPreconditioner`**(`preconditioners/aDICPreconditioner/aDICPreconditioner.C`,已 `Make/files:452-453` 编入):头注释 "Approximated simplified diagonal-based incomplete LU preconditioner for asymmetric matrices good for GPUs";**但 aDIC 注册为对称矩阵预条件器(`:41` `addsymMatrixConstructorToTable`)**,与"asymmetric"注释不一致。算法:
  - `calcReciprocalD`(`:72-140`):**不递推**。`sum[cell] = diag[cell] − Σ_{face∈losort(cell)} upper²/diag[l[face]]`(`:119`),用的是**原始对角** `diag[l]`,而不是原版里已更新的 `rD[l]`(注释 `:94-97` 说明需要独立输出缓冲);再取倒数。
  - `precondition`(`:143-251`):`wA = rD*rA`;sweep 1:`wA'[c] = wA[c] − rD[c]*Σ_{l: faces where c is neighbour} upper*wA[l]`(`:193-221`,读的是 sweep 前的 wA,即一次 gather 而非前代);sweep 2:`wA''[c] = wA'[c] − rD[c]*Σ_{faces where c is owner} upper*wA'[u]`(`:223-250`)。
  - **【判断】** 这等于 M⁻¹=(I−R·U)(I−R·L)R 的一阶截断(R=rD 对角)。我手推此形式对称(U=Lᵀ),是否正定未验证。它把 DIC 的无限深递推换成两次 SpMV 型 gather,并行度极高,但预条件器质量低于真 DIC,迭代数应上升(**未找到官方给出的迭代数对比,未能确认**)。
  - aDILU(`aDILUPreconditioner.C:72-259`)同理,用 `lower`/`upper` 各一遍(`:218`、`:247`),注册为非对称。
- GAMG 相关文件有改动(`GAMGAgglomerate*`、`GAMGSolver*`、`lduAddressing` 新增 `lduAddressingFunctors.H` 等)。我只确认了差异存在,**没有逐处阅读**。

### 4.3 SPUMA(`ref-code/SPUMA`,v2412 线)
有 `aDIC`、`aDILU`(预条件器与光滑器)、`l1diagonal`、`Chebyshev`、`Richardson`、`multicolorGaussSeidel`、`twoStageGaussSeidel`、`twoStageSymGaussSeidel`;其 DIC 预条件器与 v2606 一致(无 GPU 标注)。`multicolorGaussSeidel`:`graphColoring randomized; deterministic true; shrinkingFactor 1.0` 选项,按色分区并行 `exec.parallelFor`(`multicolorGaussSeidelSmoother.C:143-235`),`smooth` 里是真正的着色 GS。(A:读了头与 smooth_ 函数)G01(SPUMA 论文)文本里搜不到 "color"/"aDIC",是否在论文中提到未能确认。

### 4.4 AMD OpenMP 分支(G04)
论文 G04 §IV-E 与 Tab. III:用两阶段 GS(Alg. 2)光滑 GAMG;速度/湍流方程用 PBiCGStab+diagonal 预条件器。源码本地快照缺失(见 §2)。

---

## 5. AmgX 源码要点(`ref-code/AMGX`,版本 2.5.0 `ReleaseVersion.txt`;许可 `LICENSES/BSD-3-Clause.txt`)
- **MULTICOLOR_DILU**(`src/solvers/multicolor_dilu_solver.cu`,4259 行):算子由着色定义。setup kernel 只累减"颜色更小的邻居":`DILU_setup_1x1_kernel`(`:646`),判据 `row_colors[a_col_tmp] < current_color`(`:703`,另 `:142,:471`);前代 kernel 同判据(`:971-979,1856-1864`),后代 kernel 用 `>`(`:2007,2248,2683,2833,2841`)。主机端按色循环:前向 `for i=0..num_colors-1`(`:4047`)、后向 `for i=num_colors-1..0`(`:4109`),**每色一次或多次 kernel 启动**——这正是 G14 优化的对象。`solver_setup` 要求矩阵已着色(`:3747` "Try setting: coloring_level=1")。仅支持行主序块(`:3764`)。
- **MULTICOLOR_GS / MULTICOLOR_ILU / fixcolor GS** 同在 `src/solvers/`;可用配置例:`src/configs/CG_DILU.json`(PCG+MULTICOLOR_DILU 预条件器,容差 1e-6,RELATIVE_INI)、`AGGREGATION_DILU.json`(AMG+MULTICOLOR_DILU 光滑器,`matrix_coloring_scheme: MIN_MAX`,`presweeps/postsweeps: 1`)。
- **着色可选项**:`matrix_coloring_scheme`(默认 MIN_MAX;候选见 `src/core.cu:492`),`coloring_level`(`:489`)、`reorder_cols_by_color`(`:490`)、`coloring_try_remove_last_colors`(`:499`)。
- **`GS`(器件版)**:`src/solvers/gauss_seidel_solver.cu:199-227` 的 `GS_smooth_kernel`:每个线程处理若干行,`Axi=Σ A[j]*x[col]`,`x[i]=x[i]+ω(b−Axi)/diag`,就地写 x——读到的邻居值是新是旧取决于线程调度,**非确定且不是 GS**。
- **结构复用**:`structure_reuse_levels`(`core.cu:436`)、`AMGX_solver_resetup`(`include/amgx_c.h:603`)。
- 与 G14:G14 的基线就是 2.5.0 的这个 kernel。

---

## 6. 对照组建议(【判断】,标明可用性)

| 候选 | 对应方法类 | 许可证文件 | GPU? | 接口形式 | 作为对照的适用性与风险 |
|---|---|---|---|---|---|
| OpenFOAM v2606 官方 GPU 分支的 `GAMG + twoStageGaussSeidel`、`aDIC/aDILU`、diagonal | 8、9 | `LICENSE.md`(GPL) | 是(stdpar) | OpenFOAM 字典选项,原地可用 | **首选基线**:官方、同版本。必须同时报迭代数与单次耗时(算子已改变)。aDIC 在官方文档里没有出现,需确认其状态 |
| SPUMA 的 `multicolorGaussSeidel`、`aDIC` 等 | 3、9 | `COPYING` | 是 | OpenFOAM 字典选项 | 基于 v2412,与 v2606 兼容性未核实 |
| AmgX(经 AmgX4Foam / OGL 外挂 / foamExternalSolvers) | 3(MULTICOLOR_DILU/GS)、13 | `LICENSES/`(BSD-3) | 是 | C API;JSON 配置;已有 `structure_reuse_levels`/`resetup` | 光滑器是 AmgX 内部的,不能直接插入 OpenFOAM 的 PCG-DIC。AmgX4Foam 的光滑器配置**未能确认**(没找到 json) |
| Ginkgo(经 OGL) | 1/2(sparselib/syncfree trisolve)、10(ParILU/ParILUT)、11(ISAI) | `LICENSE`、`LICENSES/`(BSD-3 为主,未逐一核对);OGL:`LICENSES/`(GPL-3.0-or-later、MIT、Unlicense) | 是(CUDA/HIP/SYCL) | C++ API;OGL 提供 OpenFOAM 求解器插件,含 ParILU/ParILUT/ISAI/IC/BJ 与预条件器缓存 | **最贴近"DIC/ILU 类预条件器 + 精确/近似三角解"的现成 GPU 对照**。OGL 标注 ILU/IC 为 experimental(README:101-109)。需把 OpenFOAM 的 LDU 转 CSR(OGL 已处理) |
| cuSPARSE csrilu0/SpSM(层调度) | 1 | 闭源 | 是 | NVIDIA 库 | 通用商业基线;AG-SpTRSV 与 Ginkgo 都以其为基线 |
| AG-SpTRSV | 7 | 未核实(仓库未取) | 是 | 独立 SpTRSV 库,CSR 下三角 | 仅解三角方程,没有分解/GS;只有 FP64 实验;用于单个 SpTRSV 的"不用 LLM 搜索"对照合适,但接入 OpenFOAM 需要把 DIC 因子拆成 CSR 的 L 与 Lᵀ(OpenFOAM 的 LDU 不是 CSR) |
| CapelliniSpTRSV | 2 | 未核实 | 是 | 独立库 | 无预处理的 sync-free 基线,可作"零成本"对照 |
| Sympiler 系列(ParSy、HDagg、LBC 的实现) | 5、6 | `ref-code/Sympiler/LICENSE.txt`(MIT 风格) | **否(CPU)** | C++ 库 + 生成器 | 可作 CPU 参考实现与"摊销数据"来源,不是 GPU 对照;`aggregation` 子模块未取 |
| 2508.04917 的方法 | 12 | 未见代码 | 是(AMD) | — | 只有论文数字 |
| 简单基线:Jacobi/加权 Jacobi、diagonal 预条件的 PCG | 9 | — | — | OpenFOAM 内置 | 必须保留,G16 表明迭代数可能差 700× |

**组合建议(【判断】)**:对每个目标算子给出三层非 LLM 对照:(a) 现成 GPU 库对应方法(Ginkgo/OGL、AmgX);(b) OpenFOAM 官方 GPU 分支的替代算子(twoStage、aDIC);(c) 用专家手写(层调度/着色)的参考实现。统一评价到相对残差 τ 的总时间,同时报迭代数与单次耗时,并计入预处理(着色、分析、搜索)的一次性成本及摊销次数(借用 D03/HDagg 的 NER 公式 = 分析时间 /(基线时间 − 加速后时间))。

---

## 7. 对 `analysis/05_相关DSL调研.md` §5 的逐条核对(需更正处)

| 05 的原话要点 | 核对结果 | 建议 |
|---|---|---|
| 开头 §1-2:"Sympiler... 后续的 ParSy、HDagg 覆盖到不完全 Cholesky 和不完全 LU ... **这直接覆盖了 DIC/DILU 专用化**" | 不准确。Sympiler 论文版只做三角解与 Cholesky(D01 p3);代码生成器仅 C 后端、仅 `Triangular`/`Cholesky`(`sympiler.cpp:32,37`);ParSy 论文 PDF 本身未读细节,HDagg 的 SpIC0/SpILU0 是**调度**,仅多核 CPU(HDagg 摘要)。没有 GPU 版 DIC/DILU 专用化 | 改成"CPU 上有三角解/Cholesky 的结构专用化与 IC0/ILU0 的调度;GPU 上只有 AG-SpTRSV 做单个三角解的搜索" |
| "Sympiler(SC 2017) ... 称相对 Eigen 和 CHOLMOD 平均快 3.8 倍和 1.5 倍 | CPU | A(摘要)" | 数字对,但应注明是 **Cholesky** 的数值阶段;三角解相对库等价码仅最多 1.7×,且符号+数值累计比 Eigen 平均慢 1.27×;编译+生成成本为数值解的 6–197×(D01 p10);单核 i7-5820K | 补充 |
| "ParSy ... B | 未收 PDF" | PDF 已取到(素材目录 `ParSy_SC18_toronto.pdf`);它面向三角解与 Cholesky 的并行(摘要型信息见搜索结果,B) | 更新状态 |
| "HDagg ... 称相对 MKL 平均快 3.56 倍 | 多核 CPU | B" | 属实(摘要 A);HDagg 论文含三个核:三角解、IC0、ILU0;SpTRSV 平均 NRE 16(LBC 24、wavefront 9.4、SpMP 21),SpIC0/SpILU0 的 NRE 平均 0.38/0.41(HDagg p10) | 补 NRE,升 A |
| "Sparse Fusion(SC 2023)... 称相对 ParSy 和 MKL 平均快 1.6 倍和 5.1 倍 | A(D02 摘要);D03 未取得" | **D03 本地已有。1.6×/5.1× 来自 arXiv 2111.12238(D02);SC'23 正式版摘要是 4.2×(相对 ParSy 与 MKL 的最优未融合)和 4×(相对融合版 LBC/DAGP/wavefront)** | 改数字并标明版本;D03 通读到 inspector 与 GS 案例 |
| "AG-SpTRSV(2024)... 预处理耗时为单次执行的 3.4–245 倍 | B" | 摘要如此;但正文 p20 写的是 2.7–245 倍;这是**用性能模型后**的数字,穷尽搜索要多约 392×/428×;模型使执行变慢 17.3%/13.9%;实验 FP64;矩阵取下三角部分 | 补全,升 A;注明矛盾 |
| "含义:...摊销问题已有数据。AG-SpTRSV 的预处理是单次执行的 3.4–245 倍;时间推进里矩阵结构不变,这个成本可以摊掉,但它不是新问题" | 方向对;补一句:摊销在 SpTRSV 层面计算,而 DIC-PCG 每次迭代两次 SpTRSV,且预条件器因子每步都变(值变) | 补充 |
| "Böhnlein 等(2025)... 称优于 HDagg | CPU | B" | 属实,A(几何平均 3.32× 与 1.42×,相对 HDagg 与 SpMP),并给了摊销阈值 | 补充 |
| "TACO、SparseTIR ... B/C | GPU: SparseTIR" | 本地源码快照 `grep` 无 trsv/triangular 命中(A,源码层面)。两者的表示是无依赖的张量/SpMM 类核;**不支持带递推的三角解**(推断) | 补一句 |
| "AlphaSparse、SparseDitto ... A(摘要)" | 属实并升为 A(读了设置与成本):都只做 SpMV(/SpMM/SpGEMM);AlphaSparse FP32、搜索至多 8 小时;SparseDitto FP32、约 30 分钟与约 $20/矩阵、LLM 为论文所称 GPT5.6-terra | 补充 |
| "G14(多色 DILU)... 无同步的多色 DILU,依赖矩阵的符号分析 | GPU(AmgX) | A" | **不准确**:AmgX 本来就有 MULTICOLOR_DILU;G14 是该光滑器的无同步重写,算子不变,"符号分析"实为行分类与每色线程数估计;评测是单次光滑/单次迭代时间(最多降 80%),不含迭代数;与 OpenFOAM 无关 | 改写 |
| "这条线都只做单个核或一对核,没有放进 CFD 时间推进里按'达到同一残差的总时间'评价" | **基本成立但需限定**:2508.04917(BiCGSTAB+ILU0 到收敛)、2104.01196(Nalu-Wind 时间到解)、2111.09512(PeleLM/Nalu-Wind 压力方程 1e-11)有到收敛的评价,但它们是算子改变类方法,不是 Sympiler 系列;且都不是 OpenFOAM | 限定 |
| §9"递推类算子的非 LLM 对照:AG-SpTRSV 首选,Sympiler 备选" | 不全:AG-SpTRSV 只解三角方程;对 OpenFOAM 的 DIC/GS 更直接的对照是 Ginkgo/OGL 与官方 GPU 分支的 twoStage/aDIC,以及 AmgX 多色 DILU | 补充 §6 |
| `analysis/01 §4.2 第 3 条` 及 `02` 的"Seveso 为 AmgX 做了多色 DILU""官方 GPU 线回避了 DIC/DILU" | 见 §0-1、0-5:官方线新增了 aDIC/aDILU;Seveso 是重写 kernel | 更正 |
| `analysis/02` 末尾"Seveso 2026 是否与 OpenFOAM 相关" | 论文正文中没有 OpenFOAM,矩阵为 SuiteSparse(G14 p5) | 回答 |
| 05 §5 表里 TACO、SparseTIR 的"资料:D19、D20;代码在 ref-code/" | 属实 | — |

---

## 8. 未能确认的问题清单

1. `aDIC`/`aDILU` 的迭代数、收敛性和适用范围:官方未给出;是否在 v2612 正式版中保留未知。
2. AMD 两阶段 GS 在 OpenFOAM 的源码位置(`openfoam-openmp` 2024 快照里没有)。
3. G10/G12/G13/G09 的 AmgX 光滑器具体配置(AmgX4Foam 的 json 未找到)。
4. AG-SpTRSV 仓库的实际内容与许可证;值变时方案是否可直接复用(论文没写)。
5. AlphaSparse 值变时是否需重新转换格式。
6. G14 的分析阶段耗时;着色质量对迭代数的影响。
7. cuSPARSE SpSM 的内部算法(层调度还是其他),Ginkgo 的 `sparselib` 分支下闭源。
8. Iwashita 等 IPDPS 2012 的 ABMC 原文、Chow–Patel 2015、Liu 等 2016 sync-free 原文、ISAI 论文:**未取到 PDF**(见下)。
9. ParSy 论文正文我只读到首页,表格与评测(含 GS)未读。
10. 官方 GPU 分支 `GAMG*` 文件的具体改动没有逐处阅读。
11. G09 与 G10 中个别段落的页码我未逐页核对(已标 p?)。
12. Cai 等 / DeepFlame 等其他方向不在本方向范围。

---

## 9. 新增素材清单

目录:`/home/superxcx/code/test/cuda/ai4cfd/docs/review/metadata/agent_reports/survey_d4_materials/`(全部来自 arXiv 或作者主页的开放 PDF,User-Agent `literature-review-fetch/1.0`,未执行)。

| 文件 | 内容 | 来源 |
|---|---|---|
| `arxiv_2508.04917.pdf` | Gondhalekar 等,Mapping Sparse Triangular Solves to GPUs via Fine-grained Domain Decomposition(8 页) | arxiv.org/pdf/2508.04917 |
| `arxiv_2104.01196.pdf` | Thomas 等,Two-stage Gauss–Seidel preconditioners and smoothers for Krylov solvers on a GPU cluster | arxiv.org/pdf/2104.01196 |
| `arxiv_2111.09512.pdf` | Thomas 等,Scaled ILU Smoothers for Navier-Stokes Pressure Projection(v7)——OpenFOAM `twoStageGaussSeidel` 头文件所引文献 | arxiv.org/pdf/2111.09512 |
| `HDagg_IPDPS22_toronto.pdf` | HDagg(11 页) | cs.toronto.edu/~mmehride/papers/HDag.pdf |
| `ParSy_SC18_toronto.pdf` | ParSy | cs.toronto.edu/~mmehride/papers/Parsy.pdf |
| `Capellini_ICPP20.pdf` | CapelliniSpTRSV | weifengliu-ssslab.github.io/assets/papers/2020-su-capellinisptrsv.pdf |
| `ParILUT_GPU_IPDPS19.pdf` | ParILUT-GPU(10 页) | faculty.cc.gatech.edu/~echow/pubs/anzt-ipdps19.pdf |
| `arxiv_1908.00741_HBMC.pdf` | Hierarchical Block Multi-Color Ordering(Iwashita 等,6 页) | arxiv.org/pdf/1908.00741 |
| `arxiv_2609.00561_ABMC_Leiden.pdf` | ABMC 与 Leiden 方法对比(Suzuki 2026) | arxiv.org/pdf/2609.00561 |
| `*.txt`(同名文本抽取:`t1.txt`=2104.01196,`t2.txt`=2111.09512,`t3.txt`=2508.04917 等) | 方便检索 | 本地抽取 |

**需要手动下载(未取到)**:
- ISAI:Anzt, Huckle, Bräckle, Dongarra,Parallel Computing 71 (2018),DOI 10.1016/j.parco.2017.10.003;候选 `https://hpcg.icl.utk.edu/files/publications/2018/icl-utk-1343-2018.pdf`(我的下载 SSL 失败,可重试)。
- Iwashita–Nakashima–Takahashi,IPDPS 2012,DOI 10.1109/IPDPS.2012.51(未找到开放副本)。
- Chow–Patel,Fine-grained parallel incomplete LU factorization,SISC 2015(未找开放副本);ParILUT SISC 2018 候选:`https://perso.ens-lyon.fr/elisa.riccietti/doc/papers_M2/parilut.pdf`(未下载)。
- Liu 等,A synchronization-free algorithm for parallel sparse triangular solves(Euro-Par 2016)。
- Naumov,Parallel solution of sparse triangular linear systems ... on the GPU(NVIDIA TR 2011,层调度的出处)。
- AG-SpTRSV 仓库、Capellini 仓库、`sympiler/aggregation` 子模块(HDagg/LBC 代码)。
- Berger-Vergiat 等 Kokkos Kernels 的两阶段 GS(2104.01196 是其理论/实验论文,Kokkos Kernels 实现代码未取)。

---

## 10. "DSL 出口"需满足的条件(【判断】,依据列在各条后)

假设 agent 在 DSL 表达不了的递推(DIC/DILU/GS/三角解)处落到底层 CUDA。为保证正确,出口必须提供/遵守:

1. **声明算子的数学规约,而不是只给代码。** 必须声明:是精确类(与串行递推数学等价)还是改算子类(两阶段、aDIC、多色、近似逆……)。精确类可与参考实现按位/容差比对;改算子类必须走"到相对残差 τ 的总时间"验收并同时记录迭代数。依据:§1 分类表的收敛性栏;G16 的 700× 迭代差;X03 的评测口径;官方发布说明承认 GPU 版"affects the truncation error"。
2. **提供依赖结构而不仅是数据指针:** 出口必须声明依赖来源(面表 `lowerAddr/upperAddr/ownerStart/losortStart`)与处理方向(前向/后向)、"哪些值是同一偏序下的旧值/新值"。依据:§4.1 的 DIC/GS 递推依赖 `rD[l]` 与 `wA[l]` 的最终值;GS 前向对"后序 cell"用旧值、对"前序 cell"用新值。
3. **声明偏序,并允许任何与偏序一致的执行序,同时声明是否要求位级可复现。** 若要求位级可复现,须固定每个目标行的累加顺序(DIC setup 中多个面累减同一 `rD[u]`,GPU 按 cell 收集会改变顺序)。依据:§4.1 与 aDIC 注释"cells are processed in arbitrary order"(`aDICPreconditioner.C:94-97`);发布说明的非确定性声明。
4. **结构相关的分析产物必须与数值解耦、可缓存,并有失效条件。** 缓存键应含(网格拓扑/addressing 哈希、方法、目标 GPU),不含数值;分析结果须标注"结构变化(如自适应网格、动网格拓扑变)时失效"。依据:D03 p3、K17 缓存键、AmgX `structure_reuse_levels`、OGL 的缓存失败重建。
5. **同步/原子/标志位协议必须是出口模板的一部分,不让 agent 自由发明。** 自旋等待要求:被等待的行已调度(或同 warp 同色)才不会死锁(G14 p5);标志位必须每次调用重置(G14 p8);Ginkgo 用 NaN 作标志并带回退内核(`common_trs_kernels.cuh:596-654`)。agent 写出的自旋类 kernel 必须带死锁检测/超时和降级路径。
6. **边界与并行接口的处理要进入契约。** OpenFOAM 把处理器边界当 Jacobi 接口,在每次扫描前更新(`GaussSeidelSmoother.C:105-142`);GPU 版 kernel 必须保持同样的接口语义,否则多 GPU 结果会偏。
7. **精度与类型:** `solveScalar` 与 `scalar` 区分(`DICPreconditioner.C` 用 `solveScalarField`);出口必须声明工作精度、累加精度,避免 FP32 优化在递推里累积误差。依据:AG-SpTRSV 全 FP64;AlphaSparse/SparseDitto 为 FP32,不能直接类比。
8. **验证协议必须包含:** (a) 逐算子与 CPU 参考实现比对(精确类)或残差下降比对(改算子类);(b) 独立重算真残差(X03 用 binary128;GPUPhysBench 同类思路);(c) 随机/多网格/多拓扑复测以防"只对某个网格正确";(d) 迭代数与单次耗时分别记录。依据:X03、G16。
9. **资源契约:** 一次性分析(着色/DAG/搜索)的时间预算与摊销次数必须披露;搜索类(AlphaSparse 至多 8 小时;SparseDitto 约 30 分钟与 $20/矩阵;AG-SpTRSV 的 3.4/2.7–245×)的成本在"到同一残差"的总时间里要摊入。
10. **何时不该出口:** 若 DSL 层的"改算子类"方案(如 twoStage、aDIC)已让总时间优于任何精确递推实现,出口里的递推专用化只对"必须保持 DIC 数学性质"(例如要求与 CPU 结果逐位一致、或对强各向异性网格必须用 IC)的场景有意义。这是对立题的提醒:官方线已选择绕开递推。

---

## 11. 供主会话优先复核的结论(五条)

1. **GPU 分支里 DIC/DILU/GaussSeidel 与原版相同,新增的是 aDIC/aDILU 和 twoStageGaussSeidel;aDIC 在 setup 用原始对角、在 precondition 做两遍 gather 而不是递推。** 出处:`ref-code/OpenFOAM-v2606-GPU-ecse/src/OpenFOAM/matrices/lduMatrix/preconditioners/aDICPreconditioner/aDICPreconditioner.C:72-251`(尤其 :119、:213、:242);`diff` 对比各原版文件;`Make/files:452-453`。
2. **`twoStageGaussSeidel` 不是着色,是截断 Jacobi-Richardson(默认阶数 1,阶数 0 时权重 0.8 硬编码);G03 正文"colored Gauss-Seidel (twoStageGaussSeidel)"的说法与源码不符。** 出处:`.../smoothers/twoStageGaussSeidel/twoStageGaussSeidelSmoother.C:76、212-214、235-308`;G03 p3、p6。
3. **Sparse Fusion 的数字:SC'23 正式版是 4.2×/4×,05 表里的 1.6×/5.1× 来自 arXiv 旧版;D03 本地有。** 出处:D03 摘要(p1)对 D02 摘要(p1)。
4. **Sympiler 论文版/代码只支持三角解与 Cholesky,只有 C 后端,无 GPU;"直接覆盖 DIC/DILU 专用化"不成立。** 出处:D01 p3 §2.1;`ref-code/Sympiler/code_gen/src/sympiler.cpp:32,37`;`code_gen/src` 只有 `CodeGen_C.cpp`。
5. **G14 是 AmgX 已有 MULTICOLOR_DILU 的无同步重写,算子不变,只报每次迭代时间,与 OpenFOAM 无关;AmgX 原版是每色一次 kernel 启动。** 出处:G14 p4-5、p7-8;`ref-code/AMGX/src/solvers/multicolor_dilu_solver.cu:4047、4109、703`。

另值得核:AG-SpTRSV 摘要 3.4× 与正文 2.7×(p20)矛盾;2508.04917 是本方向唯一明确给出迭代数与到收敛时间且头条数字不含分区开销(§5,p?)的工作。
