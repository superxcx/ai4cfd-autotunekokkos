# D5 数据相关的计划层决策:调研底稿(原始,待主会话核验)

调研日期:2026-11-20。只读和分析,未编译、未运行任何代码。

**约定**
- 证据等级:A=读了原文正文/表/图或源码;B=只读摘要、网页、搜索片段;C=凭记忆。未标注者为 A。
- 页码均为 PDF 物理页(arXiv 版或出版社版,与论文自带页码可能差 1)。"读图"表示从图上估读,为近似值。
- "事实"与"判断"分开:标【判断】的是我的推断。
- 文献编号沿用调研包(G/D/K)。额外两篇不在包内:P36(`/home/superxcx/code/DG/review/ref-paper/fulltext/P36_HOUR2D_OP2_CUDA_optimization.pdf`,J Supercomput 80:5832–5846)和 Giuliani–Krivodonova(arXiv:1601.07613,已存素材目录)。
- 本底稿内所有"比值"除特别说明外是我用原文数字算的(标"算"),不是论文自己报告的。

---

## 0. 先给结论(供核验)

1. 非结构 GPU kernel 的计划层决策至少有 10 个维度(见 §1),文献里有量化数据的是:冲突处理策略(原子/全局着色/分层着色)、块与分区大小、重排、AoS/SoA、共享内存暂存、面循环改单元循环、融合、矩阵格式。
2. **影响幅度**:同一 kernel 上最好/最差配置之比,常见 1.3–4 倍(G34 表 2:3.6 倍;G35 表 4/5:1.6–1.8 倍;G32 图 5/6:读图约 4–8 倍),稀疏矩阵格式可到 350 倍(K17)。但落到**整个应用**往往只有几个百分点到几十个百分点(G34:整应用 1–16%;G35:Airfoil 约 35%、Volna 约 50%、BookLeaf 约 3%)。
3. **最优取值强依赖硬件代际和 kernel,对网格的依赖证据较薄**。最强的反转证据:G34(P100/V100)里 miniAero 分层着色胜原子 75%(P100),LULESH 上原子反胜分层着色 17%(P100)、约 2 倍(V100);G46(A100/MI250X,MG-CFD)原子比分层着色快 1.9–2.1 倍,而 Xeon 上 DPC++ 分层着色比原子快约 1.33 倍;P36(V100,DG 代码)分层着色比原子快 1.56/2.69 倍。AoS/SoA 在 Fermi(G32)、Kepler(G29)、Pascal(G34)上结论不同。
4. **能预测最优取值的网格特征**:直接被文献量化过的主要是"每元素邻居数/映射维度"(2D 三角形 2–4 对 3D 六面体 8)、数据复用因子、线程色数、每块缓存行数(G34);行长度的均值/最大值/变异系数和依赖距离(D04、K17、K57)。"带宽"类特征在 OpenFOAM 的 `renumberMesh` 里已有现成的计算(带宽与 profile)。
5. 关于"计划层选择值得成为动作空间的一部分":**有支持,但证据对"网格依赖"和"agent 能自己选对"两点都不充分**;反对/削弱证据包括整应用收益小、硬件换代后最优反转、以及 OP2 自己在 Hydra 上"最优 block size 随问题基本不变,可查表"(G29)。详见 §6。

---

## 1. 决策维度表

| # | 维度 | 取值 | 作用于哪类循环 | 代表出处(+证据) |
|---|---|---|---|---|
| D1 | 间接增量的冲突处理 | (a)全局着色(每色一次 kernel 启动);(b)分层着色(块着色+块内线程着色,共享内存暂存);(c)原子加;(d)大临时数组+单独收集 kernel;(e)元素内寄存器/共享内存先聚合再原子加(FUN3D) | 有 `OP_INC` 的间接循环(面→单元散射) | G34 §2.1–2.2;G46 §2(图1)、§4.3;G35 §3;P36 §3;FUN3D 摘要(B) |
| D2 | 迭代空间(面循环 vs 单元循环) | 面循环散射到两侧单元;单元循环收集(OpenFOAM 的 `ownerStart`/`losort`);MeshTaichi 里用户在 scatter(EV)与 gather(VV)之间选 | 面通量累加、梯度、Amul 等 | G04 §IV-B、"best practice 4";G03 §2.2、图2;G01 p.8–9;D08 §3.2、§8.1 |
| D3 | 块/分区大小 | 分区(mini-partition)大小 `part_size`,线程块大小 `block_size`,二者可相等、倍数或反向倍数;MeshTaichi 的 patch 大小(默认 2048) | 所有间接循环(直接循环只有块大小) | G32 §5;G31 §6;G50 §p.9;D08 §7.1;源码见 §7 |
| D4 | 分块划分算法 | 原顺序切块、GPS 重排后切块、METIS k 路递归划分、k-means、贪心最大化 patch 的方法;负载不平衡容忍度(METIS 的 1.001) | 同上 | G34 §2.3;D08 §4、图8 |
| D5 | 元素/数据重排 | 不重排;GPS(Gibbs–Poole–Stockmeyer);RCM/Cuthill–McKee;Sloan;分区重排;按访问块集合排序数据点;按色重排边/元素使一色内合并访问;随机 | 全部间接访问;分层着色尤其依赖 | G34 §2.3;G29 §3.3(p.16);Giuliani–Krivodonova §5;OpenFOAM `renumberMesh` 见 §7 |
| D6 | 数据布局 | AoS;SoA;按维度阈值自动转 SoA(`OP_AUTO_SOA`);共享内存内布局;向量化加载(float2/float4/double2) | 全部 | G32 §4.2、表3;G29 p.20;G34 §2.1.1、§2.4;D09 表2 |
| D7 | 数据暂存 | 全不暂存(靠缓存);只暂存被增量的数据(`OP_STAGE_INC`);暂存全部(`OP_STAGE_ALL`);只缓存属性不缓存关系(MeshTaichi) | 间接循环 | G29 p.20;G34 §2.2 与 miniAero;D08 §7.2、图9;源码 op_lib_core.h:121–125 |
| D8 | 着色质量与线程排序 | 最少色数 vs 贪心色数;块内线程按色排序以减少 warp 内分支 | 着色路径 | Giuliani–Krivodonova §1、表7;G34 §2.4;G29 p.21 |
| D9 | 稀疏格式/存储(用于 Amul、SpTRSV、DIC/DILU) | LDU(owner/neighbour);下三角另存 CSR(`lowerCSR`/`losort`);CSR、COO、ELL、SELL-C-σ、BSR、Blocked-ELL;SpTRSV 的 warp/线程级、层集 vs 无同步、合并策略 | 矩阵向量乘、三角解、平滑器 | G03 §2.2;G04 §IV-E;K17 附录表3;D04 表2;K57 §2.3 |
| D10 | 融合 | 表达式模板融合逐点运算;多容器索引合并边界 patch;预处理合并同类 patch;OP2 的相邻循环融合 | 逐点场代数、边界求值;相邻循环 | G04 §IV-A;G48 |
| D11 | 编译/启动参数 | 每线程最大寄存器数(`maxrregcount`)、L1/共享内存配比、占用率目标、线程数 | 全部 | G35 p.12–13(寄存器限制);G32 §6;K57 §4 |
| D12 | 算法替换(会改迭代次数) | DIC→对角预条件;Gauss–Seidel→two-stage/着色 GS;Richardson 平滑 | 线性求解器内部 | G03 p.3、p.6;G01 表11 附近(p.24);G04 §IV-E |
| D13 | 内存管理 | 内存池(Umpire/NVIDIA pool)、固定内存 | 全局 | G04 图5;G03 §2.3 |
| D14 | 精度 | 单精度/双精度 | 全部 | G34(Volna 用单精度);G32 图5/6 |

【判断】D1–D8 是"计划层"的核心,与网格拓扑直接相关;D9–D10 偏格式/融合,D12–D13 偏算法/系统。OP2 把 D1、D3、D5(GPS)、D6 暴露为可配置项,其余在代码生成器里固定。

---

## 2. 影响幅度数据表

写法:每行一条。"算"=我用原文数字计算的比值。默认比值方向为"较慢配置 / 较快配置"。

### 2.1 G34(Sulyok 等,JPDC 2019,arXiv:1802.03749v4):全局 vs 分层着色、重排、布局、块大小

**硬件**(表 1,p.15):P100(56 SM,峰值 STREAM 495 GB/s)、V100(80 SM,742 GB/s);CUDA 9.0;主机 Xeon E5-1660。度量:有效带宽=Σ w_d S_d/T · I(p.15)。

| # | 来源 | 应用与 kernel | 网格 | 硬件 | 比较的两种配置 | 数据 | 比值 | 精度 |
|---|---|---|---|---|---|---|---|---|
| 1 | G34 表2 p.17 | Airfoil `res_calc`(2D 欧拉,约 100 flop/边,5 读 4 增量) | 280 万单元 | P100 | 全局着色 AoS 无重排 vs 分层着色分区重排 SoA | 6.12 ms vs 1.83 ms | 算 3.34 | DP |
| 2 | 同上 | 同上 | 同上 | P100 | 最差(全局着色+分区重排 SoA,6.64 ms)vs 最好(分层+分区+SoA,1.83 ms) | 6.64 / 1.83 | 算 **3.63**(表2内最好/最差之比) | DP |
| 3 | 同上 | 同上 | 同上 | P100 | 全局着色内:AoS→SoA(无重排) | 6.12→4.65 ms;读事务 52 424k→45 781k | 算 1.32 | DP |
| 4 | 同上 | 同上 | 同上 | P100 | 全局着色+SoA:无重排→GPS | 4.65→4.15 ms | 算 1.12 | DP |
| 5 | 同上 | 同上 | 同上 | P100 | 全局着色+SoA:无重排→分区重排 | 4.65→6.64 ms(变慢) | 算 0.70 | DP |
| 6 | 同上 | 同上 | 同上 | P100 | 分层着色+SoA:无重排→分区重排 | 2.03→1.83 ms;复用因子 2→3.6;线程色数 3→4;同步停顿 10%→14%(SoA 列 10%/14%) | 算 1.11 | DP |
| 7 | 同上 | 同上 | 同上 | P100 | 分层着色 SoA 分区重排 vs "original"(OP2 原实现,块大小128) | 1.83 vs 1.91 ms | 算 1.04 | DP |
| 8 | G34 表3 p.21 | Volna `SpaceDiscretization`(浅水,FV,边→单元,读1增量4个 float,每边读/增量2单元) | 240 万三角单元(图11 标 3 589 735 边) | P100 | 分层着色:原 vs 分区重排(AoS) | 0.93(original)→0.77 ms;复用因子 1.48→2.8;线程色数 3→4 | 算 1.21(文中称 20%) | SP |
| 9 | 同上 | 同上 | 同上 | P100 | 分区重排下 SoA vs AoS | 0.85 vs 0.77 ms;带宽 134 vs 146 GB/s | 算 1.10 | SP |
| 10 | G34 表4 p.26 | LULESH `IntegrateStressForElems`(hex8,每元素 8 个节点,读3+增量3) | 4 913 000 单元 | P100 | 分层着色无重排:AoS vs SoA | 8.48 ms vs 3.90 ms;占用率 0.15 vs 0.29(96 寄存器/线程) | 算 **2.17** | DP |
| 11 | 同上 | 同上 | 同上 | P100 | SoA:无重排 vs 分区重排 | 3.90 vs 4.31 ms(分区更慢);色数 4→9.8,同步停顿 19%→39% | 算 0.90 | DP |
| 12 | G34 p.25 | 同上 | 同上 | P100 | 原始实现的两种冲突处理:两步(辅助数组)vs 分层着色 | 分层着色比两步快 49%;但"比原始原子版慢 17%" | 原子版/分层着色 ≈1.17 | DP |
| 13 | G34 p.25 | 同上 | 同上 | V100 | 同上 | 分层着色比两步快 51%(270 GB/s,峰值 36%);原子版 561 GB/s(76%),"两倍快" | 原子版/分层 ≈2 | DP |
| 14 | G34 表5 p.29 | miniAero `compute_face_flux`(hex8 网格 3D FV;165 寄存器) | 6 242 304 面 | P100 | 分层着色 GPS:AoS vs SoA | 19.09 vs 15.38 ms | 算 1.24 | DP |
| 15 | 同上 | 同上 | 同上 | P100 | AoS 下 GPS vs 分区 | 19.09 vs 11.04 ms | 算 1.73(表内最好/最差) | DP |
| 16 | 同上 | 同上 | 同上 | P100 | SoA 下 GPS vs 分区 | 15.38 vs 11.38 ms | 算 1.35 | DP |
| 17 | G34 p.28 | 同上 | 同上 | P100 | 分层着色(最佳)vs 原始原子版 | "快 75%" | 1.75(文中数) | DP |
| 18 | G34 p.28 | 同上 | 同上 | V100 | 分层着色 vs 原子版 / vs 两步版 | "158%(原子)和 92%(两步)speedup";268 GB/s(峰值 36%) | 文中未写是 2.58× 还是 1.58×,**未能确认** | DP |
| 19 | G34 图20,21 p.30 | LULESH、miniAero(人工构造 1D/2D/3D 块形状 vs METIS) | 结构化 hex 网格,块大小 128 | P100 | LULESH 手工砖形块 vs METIS | 167 GB/s vs 132 GB/s;miniAero 167 vs 101 GB/s | 算 1.27、1.65 | DP |
| 20 | G34 p.17–18、p.20、p.22、p.25 | 整应用收益(最优 kernel 配置换回整个应用) | 各应用 | P100 / V100 | Airfoil:kernel 快 19%,整应用约 3.3%(P100)、11%(V100,kernel 21%);Volna 整应用 13%(P100)、8%(V100);BookLeaf kernel 15%,整应用约 1%(P100)、0.5%(V100);LULESH 整应用 8–11%(P100)、16%(V100) | 见左 | — | — |
| 21 | G34 p.14 | 预处理成本(Airfoil 网格,单 CPU 核) | 280 万单元 | CPU | GPS 重排约 5 s;分区重排 60–90 s;分层着色 5–9 s | 一次性成本 | — | — |

**需复核的不一致(见 §8)**:行 7 表2 里 AoS 分区列(1.92 ms)与 original(1.91 ms)几乎相同,但正文 p.18 说"AoS 下 kernel 比 original 快 19%";表 2 本身算不出 19%(原因可能是图9用了各自最优块大小,未能确认)。行 17 的 168 GB/s(p.28)与表 5 最高 117 GB/s 不一致。

### 2.2 G35(Balogh 等,arXiv:1711.01845):CUDA 分层着色 vs OpenACC/OpenMP4 全局着色;编译器与寄存器限制

硬件 K40、P100(IBM S824L);nvcc 9.0、clang 6.0、PGI 17.4、XL;Airfoil 280 万单元 DP、SoA 布局(p.7);Volna 240 万 SP;BookLeaf 400 万。

| # | 来源 | 应用与 kernel | 比较 | 数据 | 比值 | 精度 |
|---|---|---|---|---|---|---|
| 22 | G35 表4 vs 表5 p.10–11 | Airfoil `res_calc`,nvcc CUDA | 分层着色 vs 全局着色 | K40:13.118 s vs 21.133 s;P100:3.727 s vs 6.706 s | 算 1.61(K40)、1.80(P100) | DP |
| 23 | G35 表11 p.16 | Volna `SpaceDiscretization`,nvcc CUDA(K40) | 分层 vs 全局 | 1.758 vs 4.150 s | 算 2.36 | SP |
| 24 | G35 表11 | Volna `computeFluxes`(只间接读)| 分层 vs 全局 | 1.336 vs 1.323 | 算 0.99(无差别) | SP |
| 25 | G35 p.17 | BookLeaf `getacc_scatter`(唯一间接增量 kernel) | 分层 vs 全局 | 文中"至少好 50%" | ≥1.5 | DP(未明示,BookLeaf 为 Fortran 双精度,**未能确认**) |
| 26 | G35 p.19(结论) | 整应用 | 分层 vs 全局 | Airfoil 约 35%,Volna 约 50%,BookLeaf 约 3% | — | — |
| 27 | G35 表3 p.10 | Airfoil `adt_calc`(只间接读+直接写) | CUDA(nvcc)vs 指令方式(OpenACC) | K40:2.810 vs 4.071 s;P100:0.869 vs 0.978 s | 算 1.45(K40)、1.13(P100) | DP |
| 28 | G35 p.12–13 | Airfoil 各 kernel | 把每线程寄存器上限从默认降到 56/48/40 以提高占用率 | "CUDA C 版 res_calc 提高 2–5%";上限过低则溢出变慢 | 1.02–1.05 | DP |
| 29 | G35 表1,p.19 结论 | 指令方式 vs CUDA | 复杂 kernel | "平均落后 5–15%,最坏 50%" | — | — |

### 2.3 G32 / G31 / G30 / G49 / G50(OP2 早期,Fermi 时代;Airfoil 同一数据反复出现)

G30、G49、G50 重复使用与 G32 相同的 Airfoil/Fermi 实验趋势(G30 p.7;G50 p.9;G49 §6.2 末),不当作独立数据。

| # | 来源 | 应用与 kernel | 网格 | 硬件 | 比较 | 数据 | 比值 | 精度 |
|---|---|---|---|---|---|---|---|---|
| 30 | G32 图5 p.7(读图) | Airfoil 全应用 | 约 150 万边(G32 p.9) | GTX560Ti/Tesla C2070 | 分区大小(64–1024)×线程块(64–1024)网格上最差 vs 最好 | 单精度:最好约 8 s(分区128、块128);图中最高柱约 55–66 s | 读图约 7–8 | SP |
| 31 | G32 图6 p.7(读图) | 同上 | 同上 | 同上 | 同上 | 双精度:C2070 最好 15–16 s(分区64、块64,p.8 文),最高柱约 63 s | 读图约 4 | DP |
| 32 | G32 表4 p.9 | Airfoil 逐 kernel 自调参结果 | 同上 | C2070 | 每个循环最优 (分区,块) 各不相同:SP `adt_calc` (256,128);`res_calc` (128,128);`bres_calc` (64,256);DP `adt_calc` (128,64);`res_calc` (64,64);`bres_calc` (64,128) | — | — | SP/DP |
| 33 | G32 表3 p.8 | 数据搬运量比(SoA/AoS,按计数缓存行) | 同上 | Fermi,128 B 缓存行 | `res_calc` SP:分区64 为 2.21,分区1024 为 1.18;`bres_calc` 约 2.6;`adt_calc` 1.0–1.07;DP:`res_calc` 1.99→1.22 | AoS 总是搬运更少 | 1.0–2.65 | SP/DP |
| 34 | G32 表4/5 p.9 | Airfoil 总时间 | 同上 | C2070 vs 2×6核 Westmere | GPU 自调参 7.16 s(SP)/15.36 s(DP) vs CPU 24.62/37.89 s | 3.5×/2.5×(文) | — | SP/DP |
| 35 | G31 表6 p.11 | Airfoil | 约 150 万边 | C2050 | 线程着色"关掉"(结果错误,仅测开销) | `res_calc` 13.14→快 23.52%;总体 14.43% | 算 1.23 | DP |
| 36 | G31 表5 p.10 | Airfoil 逐 kernel | 同上 | C2050 | `res_calc` (256,256);`bres_calc` (64,64);`save_soln` 块 128 | — | — | DP |
| 37 | G31 p.10 | 直接循环 | 同上 | C2050 | 线程块大小对直接循环 | "只有很弱的影响" | ≈1 | — |
| 38 | G32 p.7 / G30 p.7 | CPU 上分区大小 | 同上 | Westmere、Nehalem 等 | "不同的分区大小只给出很小的性能变化";GPU 上"显著变化" | — | — | — |

### 2.4 G29(Reguly 等,Hydra 的 OP2 版,arXiv:1403.7209,TOPC)

Rolls-Royce Hydra(300+ 并行循环,5 万行以上),NASA Rotor 37,250 万边,20 迭代;Ruby 节点(2×12 核 + K20)。

| # | 来源 | 比较 | 数据 | 比值 |
|---|---|---|---|---|
| 39 | G29 p.16 | 网格重编号(GPS,Scotch 实现) | Hydra 在 Rotor 37 上"约 17% 收益" | 1.17 |
| 40 | G29 p.16 | 分区器:PT-Scotch vs 递归坐标二分 | "约 8% 改善";PT-Scotch 比 ParMetis"略好" | 1.08 |
| 41 | G29 p.20 | K20,Hydra:去掉共享内存暂存(因寄存器/共享内存压力) | 初始 GPU 版比最好 CPU(2×12 核 24 MPI)慢约 45% | 0.69 |
| 42 | G29 p.20 | 同上:AoS→SoA(Hydra 的 op_dat 维度≥6) | 单 GPU 性能提高约 40% | 1.40 |
| 43 | G29 p.21 | 块大小自调参(查表)+寄存器上限 | 与 SoA 一起再提高约 10% | 1.10 |
| 44 | G29 p.21 | 对带宽型循环按色对块内边排序(减 warp 分支) | 只对受分支开销限制的循环启用;代价是直接数据访问变差 | 定性 |
| 45 | G29 p.21 | 最终 | 单 K20 比原 OPlus 快约 1.8×,比 OP2 MPI 快约 1.5×;2 GPU 比 OP2 CPU 最好快 2.34× | — |
| 46 | G29 表III p.17/19 | 块大小 64–2048 下 Hydra 块色数与块数 | 色数 9–17 | — |
| 47 | G29 p.20(原文) | 作者的总结:"一代 GPU 到下一代,Fermi 上的优化要大幅修改才能在 Kepler 上好" | — | — |

### 2.5 P36(Huang 等,J Supercomput 2024,DG 高阶 2D 非结构,OP2-CUDA)—— 不在包内,本机读取

硬件 V100S;CASE1 65 153 节点,CASE2 259 329 节点(来自 DG 调研包对该文 §7.1 的描述,我另核对了原 PDF 表 4)。

| # | 来源 | 比较 | 数据 | 比值 |
|---|---|---|---|---|
| 48 | P36 §3.4 p.5836–5837 | `rhscal()`、`rhscal_avxvar()`:分层着色 vs 原子(OP2 对 `OP_INC` 的默认) | 分别快 1.56、2.69 倍;逐函数选策略整体快 2.14 倍(CASE1,V100) | 1.56 / 2.69 / 2.14 |
| 49 | P36 表4 p.5843 | CUDA 1000 步:未优化 118.6 s → 加数据竞争策略 55.2 s → 数据传输优化 31.9 s → 局部数组 11.5 s → 寄存器、分区与块大小 9.0 s(CASE1);CASE2 534.7→443.9→328.9→58.0→43.4 s | 数据竞争策略一步:CASE1 算 2.15×,CASE2 算 1.20×;"其他优化(含寄存器、partition/block size)"CASE1 算 1.28× | 见左 |
| 50 | P36 §3.4 | 原文 | "OP2 对 RW 默认全局着色;READ/WRITE/INC 默认原子;把转换器里 `atomics` 变量设为 0 则生成分层着色" | — |

【判断】行 48 的"1.56/2.69 倍"取决于 kernel(`rhscal` 与 `rhscal_avxvar` 差一倍),是"同一网格、同一硬件、不同 kernel 最优幅度不同"的直接证据。

### 2.6 G46(Reguly,SYCL 性能可移植性,arXiv:2309.10075,SC-W 2023):原子 vs 全局 vs 分层

MG-CFD(Rotor37,Rolls-Royce CFD 的代理应用,带多重网格)。图 8、9 是我读图抄下柱子标注值(PDF p.7,已渲染核对);**精度、网格规模在本图附近未写明,未能确认**。

| # | 硬件 | 实现 | 原子 | 全局着色 | 分层着色 | 全局/原子 | 分层/原子 |
|---|---|---|---|---|---|---|---|
| 51 | A100(CUDA) | CUDA | 1.43 s | 3.45 | 2.78 | 算 2.41 | 算 1.94 |
| 52 | A100(DPC++) | DPC++ | 1.30 | 3.57 | 2.74 | 2.75 | 2.11 |
| 53 | A100(OpenSYCL) | OpenSYCL | 1.21 | 3.37 | 2.70 | 2.79 | 2.23 |
| 54 | MI250X 1 GCD(HIP) | HIP | 1.54 | 7.30 | 3.19 | 算 4.74 | 算 2.07 |
| 55 | MI250X(OpenSYCL,仅"safe"原子) | OpenSYCL | 2.73 | 7.45 | 3.85 | 2.73 | 1.41 |
| 56 | Max 1100(DPC++) | DPC++ | 2.97 | 5.37 | 4.09 | 算 1.81 | 算 1.38 |
| 57 | Xeon 8360Y(DPC++) | DPC++ | 10.01 | 10.92 | 7.50 | 1.09 | **0.75(分层更快)** |
| 58 | Xeon 8360Y | 非着色基线:OpenMP 5.79,MPI 5.13,MPI+向量化 4.28 | | | | | 最好是 MPI+Vec |
| 59 | GenoaX(DPC++) | DPC++ | 3.05 | 4.83 | — | 1.58 | — |
| 60 | Altra(OpenSYCL) | OpenSYCL | 13.43 | 25.39 | 13.73 | 1.89 | 1.02 |

文字(p.7):A100 上 L2 命中率 72%/54%/62%(原子/全局/分层);MI250X 上每波前读 3500/39000/8600 字节,L2 命中率 91%/58%/83%;"given the good ordering of the mesh, the atomic version executes adjacent edges on adjacent threads";GPU 上最佳块大小 256,CPU 上 4096(p.7);"Atomics throughput in the Max 1100 appears to be the limiting factor"(p.7);结论(p.9–10):"a single algorithmic variant … will not be performance portable"。

### 2.7 AMD MI300A 上的 OpenFOAM(G04,Tandon/Saurabh 等,ISC 2026):面循环改单元循环、融合、边界合并

OpenFOAM v2412;OpenMP offload;MI300A(CPX 模式);HPC motorbike(中等 17M/大 34M 单元/APU 弱扩展)和 OHC-1(约 8× 更大);k-ω SST + SIMPLE;每次 100 步取最后 5 步均值,5 次平均(p.9–10)。精度未明示(OpenFOAM 默认双精度,**未能确认**)。

| # | 来源 | 配置 | 数据 | 比值 |
|---|---|---|---|---|
| 61 | G04 图5 p.10(已渲染核对) | Motorbike,1 APU 6 rank:无内存池 5.26 s → 内存池 1.34 → 面改单元 1.11 → 核融合 0.83 → 2 APU 0.49 → 4 APU 0.35 s;CPU 基线(96 核)约 3.4 s(读图,虚线) | 总 9.7×(文) | — |
| 62 | 同上 | 面循环→单元循环(去全局原子) | 1.34→1.11 s | 算 1.21(文:"about 20%") |
| 63 | 同上 | 表达式模板+边界 patch 合并 | 1.11→0.83 s | 算 1.34 |
| 64 | G04 图7 p.11 | OHC-1,4 APU:内存池 2.56 → 面改单元 2.11 → 核融合 2.03 s;无内存池约 120 s(读图) | 面改单元算 1.21;核融合仅 1.04 | — |
| 65 | G04 p.6–8 | F1 函数(k-ω SST):表达式模板使"整体耗时降 16×"(图4 p.8);简单表达式 C=sin(A)+cos(B):模板融合 2.8×(p.6),再合并边界 patch 6×(图3 p.7) | 微基准 | — |
| 66 | G04 表1 p.11 | MI300A 分区模式:SPX 1 rank 0.98 s;TPX 3 rank 0.91 s;CPX 6 rank 0.83 s | 算 1.18(SPX/CPX) | — |
| 67 | G04 p.11 脚注 | 作者称这些优化"hardware-agnostic … should carry over unchanged to discrete GPUs",**未验证** | — | — |

【判断】行 62 与 §2.6、P36 的结论方向不矛盾:面改单元收益约 20%,但与 G03 作者"尚未测原子版,若原子表现好很多型 B 改写可去掉"(G03 p.4)说明官方也认为"原子 vs 单元收集"需要在目标硬件上实测。

### 2.8 官方 GPU 线、SPUMA、AmgX 外挂(与网格规模/类型相关的结果)

| # | 来源 | 应用 | 网格 | 硬件 | 数据 | 精度 |
|---|---|---|---|---|---|---|
| 68 | G03 p.6(§4,图4) | icoFoam cavity3D,PCG+对角预条件(从 DIC 改来,"since simplicity of the diagonal algorithm to be offloaded") | 1M / 8M / 64M | H100 vs 32 核 CPU | 1.1× / 4.4× / 5.1×;GH200:1.8× / 6.5× / 6.7×(无内存池);Grace-Grace 1.1× / 2.0× / 1.7×(文中给出的是"相对 32 核 CPU 与整个 socket") | 未明示 |
| 69 | G03 p.6–7(图5) | 同例,GAMG + twoStageGaussSeidel("parallel colored Gauss-Seidel") | 1M / 8M / 64M | 无内存管理 | 1.6× / 5.0× / 1.8×(64M 骤降,"most puzzling") | 未明示 |
| 70 | G12 p.18–20(图16、17) | VP1304 螺旋桨,OpenFOAM v2312 + AmgX 2.5.0 | 固定尺寸 4.5 mm(单元数随类型不同);固定 330 万单元 | 4×Tesla M40 vs 32 核 EPYC 7551P | 固定尺寸:四面体 1 卡 117%,4 卡 402%;六面体主导 4 卡 305%;多面体 4 卡 219%。固定 330 万:多面体 4 卡 >500%,四面体 >500%,六面体主导 300%。单卡:固定尺寸下四面体最慢、多面体最快;固定数量下反过来(p.17) | 未明示 |
| 71 | G10 p.9 | amgx4Foam,压力方程卸到 GPU | S 860万 / M 1800万 / L 3400万 | 单 GPU vs 单 CPU 节点 | "约 2 倍;网格越大加速越强";GAMG 上无明显收益 | 未明示 |
| 72 | G01 表(p.20 附近)和 p.24 | SPUMA,DrivAer(simpleFoam) | 22M 等 | — | 面循环/原子:`cellLimitedGrad` 占 13.94%,`gaussGrad::gradf` 15.06%;"数个原子的梯度核"并行效率 COE 约 140,低于装配的 180;"得益于近年厂商对原子的优化"(p.9) | 未明示 |

### 2.9 MeshTaichi(D08)与 Taichi(D09)

D08(Yu 等,ACM TOG 41(6):252,2022):GPU 实验在 RTX 3090;CPU 在 i7-11700F;A100 只用于混合模拟(p.12);精度**未能确认**。

| # | 来源 | 应用 | 数据 | 比值 |
|---|---|---|---|---|
| 73 | D08 表1 p.18 | 质点弹簧,兔子三角网格,单 RTX 3090 | gather(VV,"需要每根弹簧算两次") vs scatter(EV 原子):1.1×10⁴ 点 0.004 vs 0.007 ms;1.7×10⁵ 点 0.026 vs 0.040 ms;5.8×10⁶ 点 0.929 vs 1.290 ms | 算 1.75 / 1.54 / 1.39 |
| 74 | D08 图9 p.11(已渲染) | 质点弹簧四面体 22.7 万点 | 缓存策略(动态关系 VV):不缓存 0.233 ms;缓存关系 0.155;缓存属性 0.088;关系+属性 0.117。静态关系(EV):0.197;0.193;0.112;0.127 | 不缓存/缓存属性:算 2.65(动态)、1.76(静态);同时缓存两者反而比只缓存属性慢(0.117 vs 0.088、0.127 vs 0.112) |
| 75 | D08 图8 p.11(读图) | 同上,patch 大小 500→3000;ours vs k-means | 四面体:patch 500 时约 0.18 ms,2000 左右约 0.065 ms(约 2.5×),3000 略回升;三角网格曲线近乎平(约 0.03–0.045 ms)。理论全局访存归一化 γ:四面体 3.0(500)→1.6(3000),三角形 1.4→1.17 | 四面体对 patch 大小敏感,三角形不敏感 |
| 76 | D08 p.10 | 贪心划分 vs k-means | 三角网格相当;四面体"约 20% 提升";默认 patch 大小 2048("larger patches … fewer ribbon elements. But … reduces the number of resident blocks per SM") | 1.2 |
| 77 | D08 图10 p.12 | 顶点法线,内存重排(`reorder=True`) | "speedup varies among different meshes"(没有数值表) | 定性 |
| 78 | D08 摘要/p.1 | 与其他网格数据结构和编译器比 | "1.4× 到 6×"(摘要);显式质点弹簧高分辨率下比最快 GPU 竞品 RXMesh 快 2.3×,隐式 2.7×(p.13) | — |
| 79 | D09 表2 p.10 | MLS-MPM 粒子(GTX 1080Ti) | 粒子布局:SOA 有序 3.52 ms、乱序 21.23 ms;AOS 有序 3.15、乱序 4.28 | SOA 乱序/有序 6.03;AOS 1.36 |
| 80 | D09 p.13 | 3D FEM(稀疏体素网格,GTX 1080Ti) | "AOS instead of SOA":GPU 20.992 ms vs 全部优化 2.11 ms | 算 9.9(**布局的作用与 §2.1 相反:这里 SOA 好**) |

注:D08 是 patch/块局部化的论文,"冲突处理"由 Taichi 编译器把 `+=` 默认当作原子并尽量降级(p.5,§4 附近),本身没有着色。

### 2.10 稀疏格式与 SpTRSV(与矩阵侧计划选择相关)

| # | 来源 | 内容 | 数据 | 硬件 | 精度 |
|---|---|---|---|---|---|
| 81 | K17 摘要 p.1、p.2 | 同一矩阵(35.5 万非零元)SpMM:cuSPARSE 用 CSR 37 µs,用 Blocked-ELL 13 ms | 350× | 未写(应为 RTX PRO 6000 或 H200;**未能确认**) | 未写 |
| 82 | K17 p.3 | 最好的替代格式 vs CSR | SpMV 最多 1.47×;SpMM 最多 2.8×;错配最差 0.0029×(350 倍损失)。SELL-C 在 0.08% 切片填充的 stencil 上赢 1.47×,行长不均导致存储膨胀 30× 时输 33×;BSR 在 16×16 瓦片 87% 稠密时赢 1.25×,在幂律图上降到 0.04× | RTX PRO 6000 / H200(摘要) | — |
| 83 | K17 摘要 | 总体 | 几何平均比 cuSPARSE 快 2.68×(RTX PRO 6000)、2.79×(H200),最高 146.61× | 同上 | — |
| 84 | D04 摘要与 §5.2 p.18 | AG-SpTRSV | SuiteSparse 2219 个矩阵,几何平均比 Sync-free 3.81×、cuSPARSE 3.99×、YYSpTRSV 2.14×(A100);RTX 3080 Ti:2.98×、3.57×、2.12× | A100、RTX 3080 Ti | DP |
| 85 | D04 §5.2 p.18 | 优化空间分层:仅固定分块(MF)、+节点合并(NM)、+多层启发式调度、+重排 vs YYSpTRSV | A100:1.66× / 2.02× / 2.08× / 2.38×;3080Ti:1.37× / 1.85× / 1.95× / 2.37× | 同上 | DP |
| 86 | D04 p.18 | 同一矩阵最优方案是否随硬件变 | "the best schemes differ across hardware platforms" | 同上 | — |
| 87 | D04 p.18 | 重排的作用依矩阵类型而变 | Type 1(规则/带状):固定分块已足够;Type 2(图类):重排显著;Type 3(不规则):合并+调度+重排都有用;少数矩阵(12、19)略差于 YYSpTRSV,推测 `dep_dist` 小者"转换和调度反而增加不必要开销" | 同上 | DP |
| 88 | G23 摘要 p.1 | AlphaSparse | 843 个 SuiteSparse 矩阵,A100 上比 5 个人工格式平均 3.2×(最高 22.2×),比传统自调参平均 1.5×(最高 2.7×) | A100、RTX 2080 | — |

### 2.11 其它(Giuliani–Krivodonova,arXiv:1601.07613;表7 p.14)

DG(p=1)Euler,"double Mach reflection",三角网格 D(627 326 单元,942 162 边),GTX 580,1000 步;精度**未能确认**。

| # | 配置 | 运行时间 | 相对"5色、无重排" |
|---|---|---|---|
| 89 | 5 色 | 166.79 s | 基线 |
| 90 | 3 色(最少色) | 158.14 s | 5.1% |
| 91 | 5 色 + 元素重编号 | 177.93 s | 变慢 6.7%(算) |
| 92 | 3 色 + 元素重编号 | 153.31 s | 8.0% |
| 93 | 5 色 + 元素重编号 + 边重排 | 144.75 s | 13.2% |
| 94 | 3 色 + 元素重编号 + 边重排 | 129.34 s | 22.4% |
| 95 | 数据重排预处理成本(哈希表) | 网格 D:7.98 s(表8) | 一次性 |

作者:"using a suboptimal number of colors can decrease execution efficiency by approximately 5 %"(p.4);"maximum speed-up of approximately 20 % … compared to the ordered output from the mesh generator"(引言,指引用的 [6] 的结果)。

### 2.12 FUN3D、PHengLEI(B 级,仅摘要)

| # | 来源 | 内容 | 等级 |
|---|---|---|---|
| 96 | Zhang 等,SBAC-PAD 2020 | PHengLEI(非结构单元中心 FV),V100:"原子在所有测试算例上比我们优化的图着色更快";求和 atomicAdd 约快 2 倍,求最大 1.5–2 倍 | B |
| 97 | Stone 等,NASA NTRS 20220002949(FUN3D) | MI100 上用寄存器/共享内存先聚合再原子,个别核提升近 500%;V100、A100 在双精度原子主导的核上优于 MI100 | B |
| 98 | 搜索摘要片段(出处为 Applied Sciences 13(10):6193 的摘要,MDPI 403 未读) | "face 着色和规约策略在有写冲突的子程序上优于原子" | B(未读正文) |

---

## 3. 依赖性证据

### 3.1 最优配置随**硬件**变化(直接证据)

1. **原子 vs 着色的排序随 GPU 代际/厂商反转**:
   - Fermi(G32、G31):作者选着色,G30 §4.1 说原子"需要硬件支持(尤其双精度)并非所有硬件都有"(页码未核,原文转写自英文,"the necessary hardware support (especially for doubles) is not present on all …")。
   - Pascal(G34 P100):miniAero 上分层着色比原子快 75%;LULESH 上原子反而快 17%(行 12、17)。Volta(V100):LULESH 原子比分层快约 2 倍(行 13)。
   - Ampere/MI250X(G46 图8):原子比分层快 1.9–2.1 倍(行 51、54);Xeon 上 DPC++ 分层比原子快 1.33 倍(行 57)。
   - V100(PHengLEI,B 级):原子全面胜过优化着色(行 96)。V100S(P36):分层着色胜原子 1.56–2.69 倍(行 48)。
   【判断】同在 V100 类硬件上,PHengLEI 与 P36 结论相反——此时决定因素更像是 kernel 类型(数据量大、字段多时原子差)而不是 GPU;因此无法只按硬件选。
2. **AoS/SoA**:Fermi 上 AoS 搬运更少(G32 表3,最多 2.2–2.65 倍);Kepler 上 Hydra 去掉共享内存暂存后,SoA 提高 40%(G29 p.20),作者明说 Fermi 的优化到 Kepler 需大改(p.22);Pascal 上(G34)间接增量 kernel 本身 AoS 在 Airfoil/Volna 更快(+共享内存 float4/向量加载),但整应用 SoA 更好,LULESH 上 SoA 快 2.17 倍。
3. **`adt_calc` 编译器差异**在 K40 上 1.45×、P100 上 1.13×(行 27):同一代码,较新硬件上差距缩小。
4. **AG-SpTRSV**:"最优方案随硬件不同"(行 86);K17:没有固定实现在所有稀疏模式、算子、GPU 上占优(摘要)。
5. **P100→V100**:G34 中同一优化的 kernel 收益相近(Airfoil 19%/21%,Volna 20%/18%),但与原子的对比差一个数量级(LULESH 17% vs 2×)。

### 3.2 最优配置随**kernel 类型**变化

1. G35 表11:同一应用同一硬件,`SpaceDiscretization`(间接增量)分层/全局 2.36×,`computeFluxes`(只间接读)0.99×。
2. P36:`rhscal` 1.56× 与 `rhscal_avxvar` 2.69×(行 48)。
3. G34:Airfoil、Volna、BookLeaf 的 kernel 上 AoS 最好,LULESH 上 SoA 好 2.17×(行 10)。
4. G34 结论:"Volna 的性能与块大小无关(寄存器 28–32,占用率高)",BookLeaf、Airfoil(寄存器 64,占用率约 40%)对块大小敏感(p.20、p.22)。
5. G32/G31 表:同一应用不同循环 (分区,块) 最优不同(行 32、36)。

### 3.3 最优配置随**网格/规模**变化(这是证据最薄的一环)

直接证据:
1. **每元素邻居数(映射维度)**:G34:2D 内核色数低(2–4),LULESH 8 邻居时块色数 8/16/24(全局)、4/5/15(分层),线程色数 11.6;复用因子 2.6–4.8,但同步停顿 39% 抵消收益(p.24–26,"trade-off … especially pronounced in 3D applications, and when the achieved occupancy is low")。分区重排在 2D 上有益,在 LULESH(SoA)上反而更慢(行 11)。
2. **MeshTaichi patch 大小**:四面体网格对 patch 大小敏感,三角网格几乎不敏感(行 75)。
3. **网格有序程度**:G46:原子版在"网格排序良好"时有良好局部性(p.7);G34 miniAero:原始网格顺序下"色数超过库上限 256,无法运行",GPS 18 色、分区 15 色(p.27)。D09:粒子乱序时 SOA 慢 6 倍,AOS 只慢 1.36 倍(行 79)。
4. **网格类型对加速比的影响(整求解器层面)**:G12 行 70:四面体、六面体主导、多面体网格相对同一 CPU 的 AmgX 加速比不同,且"固定尺寸"与"固定单元数"两种口径下排序反转。这是求解器层面的证据,不是 kernel 计划层。
5. **网格规模**:G03 行 68:H100 上 1M/8M/64M 为 1.1×/4.4×/5.1×;G10:"网格越大加速越强";K17:SpMM 的 K、稀疏 nnz、行数是对三类算子都有影响的特征。
6. **D04**:矩阵类型(带状/图类/不规则)决定哪些优化空间有效(行 87)。

间接/缺失:没有一篇做过"同一 kernel、同一 GPU,变网格(规模、拓扑、质量)后原子/着色/分层最优是否改变"的系统实验。G34 的 5 个应用网格各不相同,混杂了 kernel 与网格。**这一缺口对本课题的假设是关键的。**

### 3.4 "不怎么变"的反例

1. **G29 p.21**:Hydra 的块大小自调参结果"可只做一次、按硬件存查找表;解不同问题时性能不太会变"。
2. **G31 p.10 / G30 p.7**:CPU 上分区大小只给"很小的性能变化";直接循环对块大小"很弱"依赖。
3. **G34 图11**:Volna 对块大小不敏感。
4. **GPU 上分层着色相对全局着色**在 G34、G35、G46(A100/MI250X/Max)里方向一致(分层始终优于全局,1.4–4.7×),只在 `computeFluxes` 这种无增量 kernel 上无差别——**"全局着色最差"在 2013–2023 的多篇文献里稳定成立**。
5. **G34 p.31(结论)**:"分层着色(共享内存)与全局相比始终更好";"GPS 改善全局着色,分区改善分层着色"——有稳定的两两搭配规则。
6. **MeshTaichi 默认 patch 2048** 被作者用于所有实验(p.10),说明对其目标应用一个固定值够用。

---

## 4. 已有自动选择机制对照

| 系统 | 机制 | 决策对象 | 特征/输入 | 搜索/训练成本 | 效果(自报) | 出处 |
|---|---|---|---|---|---|---|
| OP2 运行时 plan | 启发式 + 命令行覆盖 | 分区大小;块大小 | `part_size==0` 时 `bsize = MAX((24·1024/(64·maxbytes))·64, 256)`(`maxbytes` 为每元素暂存字节),`maxbytes==0` 时 256;`OP_block_size` 默认 64(`op_lib_core.cpp:55`)| 无(运行时按需建 plan,按名称/集合/参数匹配复用,`op_rt_support.cpp:301–330`) | — | 源码 |
| OP2 自调参框架(G32) | 暴力搜索,可声明参数独立以缩小空间 | 分区、块大小(可按循环);SoA/AoS 与编译选项"未来可参数化" | 运行时间(可换品质因数);每组合重复 10 次取最小(p.9) | 全应用跑多次;文中未给总耗时,**未能确认**;"可复用历史配置、机器学习与性能模型"留作未来(p.10) | 逐循环最优比整应用单一值更好(§3.2) | G32 §6 |
| OP2 对 Hydra | 自调参结果存查找表 | 块大小(+寄存器上限) | 按循环、按硬件 | 一次 | +10% | G29 p.21 |
| OP2 translator 对分层 vs 原子 | 固定默认:v2 translator 默认 `atomics:True`(`translator-v2/op2-translator/target.py:48`);老 generator 默认 `atomics=0`(`translator/c/op2_gen_cuda_simple.py:118`);RW 默认全局着色(P36 §3.4) | 冲突处理 | 访问模式(READ/WRITE/INC/RW) | 无 | 需要人工改转换器配置;P36 逐函数手选得 2.14× | 源码 + P36 |
| G33(OP2 性能模型) | 建模预测 | 集群上的运行时间 | 通信/计算模型 | — | 精度 >90%(摘要附近 p.4;读了摘要、未通读) | G33,B |
| AG-SpTRSV(D04) | 启发式调度 + 搜索 + 学习模型 | SpTRSV 方案(warp 数、子 warp 数、`sw_rnnz`、变换策略、调度) | 10 个特征:m、nnz、rnnz、rnnz_max、rnnz_cov、lnnz、lnnz_max、lnnz_cov、level_num、dep_dist(表3 p.16) | 空间 >3.2×10⁵,实用剪枝到约 1.6×10³;穷举平均预处理 158.6–1227 s(表6);学习模型(3 层 MLP,隐层 32,度2多项式特征)使预处理降 392–428×,执行时间多 13.9–17.3%;模型输出"达到最优 85% 以上"的方案集;MAPE 8.19%;87.1% 的测试达到最优 85%;Type 3 误差最多 32.8%(p.20) | 预处理=执行时间的 2.7(文中)或 3.4(摘要)至 245 倍 | D04 |
| SparseDitto(K17) | 结构特征 + 学习模板排序 + LLM 降低到 CUDA + 实测精炼 | 表示(CSR/COO/ELL/SELL-C-σ/BSR…)、调度、硬件映射(附录表3) | 36 个连续特征:18 个固有模式、8 个表示开销(ρ_ELL、ρ_SELL(c)、ρ_BSR(b))、10 个算子相关(SpGEMM 中间乘积统计);另记录目标 GPU 属性但不放入 36 个 | 能量模型 15.9K 参数,400 个矩阵训练约 2 s;推理<1 µs;每矩阵合成约 30 分钟、约 20 美元(p.11) | 比 cuSPARSE 2.68×/2.79×;AlphaSparse 同预算 9 小时只试 730 个核,Gset/G31 上 1.35× vs 其 4.46× | K17 |
| K17 排序质量 | 附录 D | 模板排序 | 同上 | — | SpMV regret 1.03,capture 95%→96%;SpMM capture 76%→81%;SpGEMM 76%→79%;**GBDT 在 SpMM、SpGEMM 上 regret 更低、capture 更高**(附录 p.15–16)——与正文"优于 MLP 或 GBDT"措辞不完全一致 | K17 |
| AlphaSparse(G23) | Operator Graph + 三级搜索与剪枝 | 格式 + kernel + 参数 | 矩阵结构;XGBoost 用于缩短搜索 | 每矩阵上限 8 小时(p.7、p.10);参数搜索若不剪枝从数小时到数周 | 3.2×(平均)/1.5×(对传统自调参) | G23 |
| Auto-SpMV(K57) | 决策树/随机森林等分类 | 格式(CSR/ELL/BELL/SELL)、`maxrregcount`、线程块大小、内存配置 | 8 个特征:n、nnz、Avg_nnz、Var_nnz、ELL_ratio、Median、Mode、Std_nnz(表2) | 30 个矩阵 × 15 520 条记录(约 7000 万次运行,两块 GPU:GTX 1650-mobile、GTX 1080) | 决策树"100% 准确"(表5)——**只有 30 个矩阵,极可能是小样本的过拟合,不宜作为可迁移证据** | K57 |
| MeshTaichi(D08) | 编译期检查用户代码 → 决定缓存哪些属性/关系并预算关系表;patch 划分与大小为全局默认 | 缓存内容、reorder 开关(用户提示) | 用户代码的访问模式;网格 | 编译时间:兔子 580 万点冷启动 75 s(表1);更大网格几百秒(表2) | 1.4–6×(vs 其他方案) | D08 |
| OpenFOAM 官方 GPU 线 | 人工选择 | 型B改写(Amul 三分拆)、twoStageGaussSeidel、内存池 | — | — | — | G03 |
| K30 的 LLM 零样本 | 无自适应 | 块/瓦片参数 | 提示里给了输入尺寸也无效 | — | Softmax:threads=256 在 36–43.5%,Matmul:TILE=32 约 25–27.5%,融合卷积:threads=256 约 79–82%(附录G 表4 p.17 附近) | K30 |
| K26(µCUTLASS+SOL) | 第一性原理边界 | 剩余余量/终止搜索 | `t_SOL = max(FLOPs/峰值FLOP/s, Bytes/峰值带宽)`,字节数按"每个唯一输入读一次、每个输出写一次、完美缓存"计(p.6) | SOL 引导预算节省 19–43% token | 弱模型从 0.40× 到 1.27×(DSL),1.56×(+SOL) | K26 摘要+§4.1 |

**K30 细节(p.4、p.8、附录 G)**:3 个 kernel(Softmax、带 A⊤ 的矩阵乘、融合 ConvTranspose2d)×10 个尺寸,每格点每温度(0.1/0.5/0.8)20 个零样本核;两个模型(Qwen3-Coder-Next、gpt-oss-120b);A100-80GB;"显式"(多一句要求注意尺寸)与"隐式"提示的通过率曲线几乎重合;块/瓦片/向量宽度/展开因子在整个尺寸网格上塌缩到同几个取值。小尺寸情形下 MetaSchedule 在 69%/67% 的核上胜过 LLM 反馈环(两个模型)。【判断】这是"通用 ML 核、块/瓦片参数"的证据,没有涉及网格特征,也没有在输入里给出非结构网格的度分布等统计量;不能直接外推到"给了网格特征 agent 就会用"。

---

## 5. 候选的"应暴露给 agent 的网格特征"清单

【整张表是我的判断;"支持"列只写文献中有量化或明确论证的,没有则写"无直接支持"。】

| 特征 | 计算方式(廉价性) | 哪个决策受影响 | 文献支持 | 支持强度 |
|---|---|---|---|---|
| 映射维度/每元素邻居数(面数/单元;最大与平均) | O(n) | 分层着色的线程色数与块色数;分区重排是否划算(D1,D4) | G34(LULESH 8 邻居:块色 8/16/24 与线程色 11.6;2D 为 2–4);D08 γ(3D 四面体 vs 2D) | 中(应用混杂) |
| 度分布(单元面数的均值、最大、变异系数、尾部) | O(n) | 单元循环(gather)的负载不均衡 vs 面循环原子;SELL/ELL 填充;`sw_rnnz` | G04("face-to-cell 可能造成负载不均衡但去原子收益更大",p.8);D04(rnnz_max、rnnz_cov);K17(行长统计、形状类:uniform/moderate/skewed/power-law/bimodal;SELL 填充 33× 输);K57 | 中 |
| 矩阵带宽/profile(重排前后) | O(nnz);`renumberMesh.C:216–281` 已计算 | 是否重排、重排方法(D5);缓存行利用率 | G29(重编号 17%);G34(GPS 对全局着色有益);G46(排序良好时原子局部性好);Giuliani–Krivodonova(元素重编号单独使用反而 −6.7%,与按色边重排一起才 +13%) | 中 |
| 面到单元索引的"局部性"指标:相邻面的 owner/neighbour 索引跨度(如 G34 的每块缓存行数/复用因子;K17 的 row span、列索引平均间隔) | O(n) | 原子 vs 着色;块大小;共享内存暂存是否划算(D1,D3,D7) | G34(复用因子 1.5–4.8,缓存行/块 165–747);G46(L2 命中率 91%/58%/83% 与排序相关);K17(row span、mean gap of sorted column indices) | 中–强 |
| 估计色数(贪心着色结果,全局色数;分层的块色数与线程色数) | 贪心着色 O(nnz) | 全局着色的启动次数/每色并行度;分层着色同步次数(D1,D8) | G34 表2–5;G29 表III(9–17);Giuliani–Krivodonova(5 色 vs 3 色约 5%);P36 | 中 |
| 单元数/面数(规模) | 零成本 | 内核启动开销占比、GPU 是否吃饱、GAMG 粗层是否回 CPU | G03 行 68(1M→64M 加速 1.1→5.1×);G10;G01(粗层单元太少回 CPU,p.24);D04(大矩阵加速更稳定) | 强(求解器层) |
| 边界面片数量与大小分布(patch 数、各 patch 面数的分位数;可合并的同类型 patch 数) | O(patches) | 边界求值的启动开销;是否合并 patch(D10) | G04(F1 函数:边界 patch 合并+模板 6×、整体 16×;"best practice 1:minimize the number of boundary patches");G04 §IV-A.3 | 强(OpenFOAM 专属) |
| 网格类型占比(四面体/六面体/多面体/棱柱)与非正交性 | O(n) | 间接影响度分布、GAMG 与预条件器效果 | G12(类型改变 AmgX 加速比,且口径依赖);G10(非正交修正导致多次求解压力方程) | 弱–中 |
| 处理器间界面(coupled patch)的规模与分布 | O(patches) | `OP_COLOR2` 里 halo 分段(`ncolors_core/owned`)、通信重叠 | G03、OP2 源码 `op_rt_support.cpp:844–891` | 弱(分布式层) |
| 度/依赖距离、层数(三角解/DIC/DILU 的并行度) | 一次层集分析 | SpTRSV 方案、DIC/DILU 是否可并行(D9,D12) | D04(level_num、lnnz、dep_dist,表3;dep_dist 近 1 时用小块) | 强(矩阵层) |
| 目标硬件属性(原子吞吐、L2 大小、共享内存/SM、峰值带宽) | 查表 | 原子 vs 着色;暂存内容;块大小 | G46(Max 1100 原子吞吐成瓶颈;MI250X 的 safe/unsafe 原子);G34(表1 共享内存);K17("硬件上下文与 36 个稀疏特征分开记录") | 强 |

【判断】优先级:(1) 度分布与最大面数,(2) 局部性指标(带宽、跨度、复用因子),(3) 估计色数,(4) 规模,(5) 边界面片统计,(6) 硬件属性。K30 的证据提示:仅在提示里放特征不足以让 LLM 用上它,更稳妥的做法是在动作空间里把"特征→候选集"做成可查询的工具或剖析步骤,让实测结果驱动选择。这一点本身没有现成文献检验,需要自己的实验。

---

## 6. 对"计划层选择值得成为动作空间的一部分"的评估

### 6.1 支持证据
1. **同 kernel 的配置比值可观**:G34 行 2(3.63×)、G35 行 22–23(1.6–2.4×)、P36 行 48(1.56–2.69×)、G46 行 51–54(1.9–4.7×)、D09 行 79(6×)、G29 行 42(+40%);稀疏格式 K17 行 81(350×)。
2. **最优随硬件代际反转**(§3.1):原子 vs 着色、AoS vs SoA、寄存器/暂存策略;OP2 作者自己说"一代 GPU 到下一代,优化需要大幅修改"(G29 p.22)——说明手写固定选择会过期,恰是"可搜索的动作空间"的价值所在。
3. **没有一个固定选择在所有 kernel 上占优**:G34 LULESH vs miniAero;G35 的 `SpaceDiscretization` vs `computeFluxes`;P36 两个函数 1.56× 对 2.69×。
4. **OP2 已把 D1、D3、D5、D6 做成可配置并有自调参先例**(G32),且 OpenFOAM 自己的官方分支和 AMD 分支也在手工做这些决策(G03 的型B、G04 的面改单元),说明工程上确实需要决策点。
5. **OpenFOAM 一侧已有未被探索的"开关"**:`renumberMesh` 有 CuthillMcKee/RCM、Sloan、spring、structured、random、manual、zoltan(`LOCAL_HSFC`,即 Hilbert 空间填充曲线)和 `blockSize` 分块重排(见 §7),这些在 GPU 上的收益没有找到已发表数据(见 §8)。

### 6.2 反对/削弱证据
1. **整应用收益小**:G34 行 20(0.5–16%);G35 BookLeaf 整应用仅 3%;G48 循环融合在 GPU 上仅 2.19%/6.124%(M2050,Airfoil;CPU 峰值 20.76%)。若热点不是间接增量 kernel,这类决策的上限很低。
2. **一些关键参数"不怎么变"**:G29 p.21(块大小可查表)、G34 Volna 对块大小不敏感、CPU 分区大小影响小(§3.4)。
3. **着色与原子之争有明确的新近倾向**:新硬件(A100、MI250X、V100 的 PHengLEI,B 级)上原子常常更好(G46、行 96);G01/G03 也走原子或单元收集路线;G04 的面→单元约 20%。若硬件越新原子越好,计划层的"着色"一侧可能在目标硬件上很少值得选。【判断】这会把动作空间里最有分量的选择从"着色 vs 原子"收窄为"原子 vs 单元收集/融合/重排"。
4. **"网格依赖"缺少直接实验**(§3.3):最强的网格依赖证据来自矩阵侧(D04、K17)或求解器层(G12),不是 kernel 计划层。
5. **K30 的负面启示**:LLM 零样本对输入尺寸不敏感;动作空间若只靠提示传递网格特征,效果存疑。K30 本身是 KernelBench 的通用核、不是网格,也没有实测"给了结构化特征后会如何",所以这是风险提示,不是已证事实。
6. **搜索成本与摊销**:AG-SpTRSV 预处理是执行时间的 3.4–245 倍;SparseDitto 每矩阵约 30 分钟与约 20 美元;G34 分区重排 60–90 s(单核)。时间推进中矩阵结构不变可摊销,但每个新网格都要重付一次。
7. **与已有无 LLM 方案的比较缺失**:G32 的暴力自调参、D04 的学习模型已能覆盖其中一部分决策,LLM 增量要靠对照实验证明(K17 自称在同预算下比 AlphaSparse 多、快,但那是矩阵侧、自报)。
8. **同类对照**:LAAFD(见 05 号分析)显示 agent 直接写低层与 DSL 生成器打平;ADSL-PDE 的论点(表示决定搜索空间密度)支持动作空间受限——这两者均不是本方向直接证据,仅列出。

【判断】综合:"把计划层选择暴露给 agent"在方法上有依据(同 kernel 比值大、随硬件反转、OP2 已有先例),但论文需要自己补两类实验才站得住:(a)在 OpenFOAM 的真实面循环 kernel 上,系统扫描 {原子, 全局着色, 分层着色, 单元收集} × {重排方法} × {AoS, SoA} × {块大小},跨 2–3 种网格类型与规模,量化最优是否真的随网格变;(b)与 G32 式暴力自调参和 D04 式学习模型做同预算对照。否则"依赖网格和硬件"的核心假设只在硬件一侧有证据。

---

## 7. 源码证据

### 7.1 OP2-Common(`/home/superxcx/code/DG/review/ref-code/OP2-Common`,提交 760ac45b0f32 见调研包说明)
- **全局参数定义**:`op2/src/core/op_lib_core.cpp:55–56` `OP_diags=0, OP_part_size=0, OP_block_size=64, OP_cache_line_size=128, OP_gpu_direct=0`;`:58` `OP_hybrid_balance=1.0`;`:60` `OP_auto_soa=0`。声明:`op2/include/op_lib_c.h:54`、`op_lib_core.h:94–95`。
- **设置方式**:`op_set_args`(`op_lib_core.cpp:205–260`)解析 `OP_BLOCK_SIZE=`、`OP_PART_SIZE=`、`OP_CACHE_LINE_SIZE=`、`OP_AUTO_SOA`、`OP_HYBRID_BALANCE=`、`OP_PARTIAL_EXCHANGE`、`-gpudirect`;`:342–346` 编译期宏 `OP_BLOCK_SIZE`、`OP_PART_SIZE` 覆盖;`:359–383` 命令行解析的另一路径。
- **逐 kernel 覆盖**:C++ translator-v2 模板 `translator-v2/resources/templates/cpp/cuda/loop_host.hpp.jinja:204–207`(`OP_PART_SIZE_<idx>`)和 `:255–258`(`OP_BLOCK_SIZE_<idx>`);Fortran 的 `makefiles/f_app.mk:8`(`-DOP_PART_SIZE_1=...`)。
- **plan 构建**:`op2/src/core/op_rt_support.cpp:301` `op_plan_core(name,set,part_size,nargs,args,ninds,inds,staging)`;`:315–330` 按(名称、集合、参数个数、`part_size`、各 dat 的 size/dim/map/idx/acc)匹配复用;`:373–378` `bsize = part_size`;为 0 时 `MAX((24*1024/(64*maxbytes))*64, 256)`,`maxbytes==0` 时 256("48kB exactly is too much, make it 24");`:381–382` `staging==OP_COLOR2` 时 `bsize = exec_length`(全局着色一次到位);`:687–753` 线程着色与每块色数 `nthrcol`;`:808–893` 块着色与 `ncolors`、`ncolors_core`、`ncolors_owned`;`:1086–1092` 打印色数、块大小、每色共享内存。
- **staging 常量**:`op2/include/op_lib_core.h:121–125` `OP_STAGE_NONE 0, OP_STAGE_INC 1, OP_STAGE_ALL 2, OP_STAGE_PERMUTE 3, OP_COLOR2 4`。
- **三种冲突处理的生成路径**:`translator/c/op2_gen_cuda_simple.py:118` 默认 `atomics=0`,`:924–930`:非原子时 `inc_stage==1 && ind_inc`→`OP_STAGE_INC`(分层),`op_color2`→`OP_COLOR2`(全局),否则 `op_plan_get`;原子路径 `:746–755` 发射 `atomicAdd`。v2 translator:`translator-v2/op2-translator/target.py:48`(CUDA)、`:55`(HIP)、`:65–67`(c_cuda)默认配置 `{"grouped":True,"device":2,"atomics":True,"color2":False,"gbl_inc_atomic":False}`;模板 `loop_host.hpp.jinja:144`(原子用 `thread_id+start`,否则 `col_reord[...]`)、`:168–171`(`atomicAdd`)、`:213–214`(`color2` 时 `op_plan_get_stage(..., OP_COLOR2)`);`translator-v2/op2-translator/__main__.py:57` 允许 `-c/--config` JSON 覆盖。【判断】v2 默认是原子、老生成器默认是分层着色,两代默认相反。
- **既有分析**:`/home/superxcx/code/DG/review/analysis/17_HyRES_OP2适配性评估.md` 的 §P36 段落记录与 P36 表4 一致,我已对原 PDF 复核表4 与 §3.4。

### 7.2 OpenFOAM v2606(`/home/superxcx/code/OpenFoam/OF-2606/OpenFOAM-v2606`)
- **重排方法**(`src/renumber/`):`renumberMethods/` 下 `noRenumber`("none")、`manualRenumber`("manual")、`randomRenumber`("random")、`CuthillMcKeeRenumber`("CuthillMcKee"与"reverseCuthillMcKee",`CuthillMcKeeRenumber.H:66、133`)、`springRenumber`("spring",`springRenumber.H:99`)、`structuredRenumber`(按挤出层,含 `depthFirst`);`SloanRenumber/`("Sloan",需 boost,`SloanRenumber.H:65`);`zoltanRenumber/`("zoltan",需 Zoltan,`zoltanRenumber.H:71`),字典示例 `ORDER_METHOD LOCAL_HSFC`(`etc/caseDicts/annotated/renumberMeshDict:119`)——即 Hilbert 空间填充曲线,**只在 Zoltan 路径可用;内置方法里没有 Hilbert/Morton**(我对 `src/renumber`、`src/parallel/decompose` grep Hilbert/Morton/zorder/peano 无命中)。
- **块重排**:`renumberMeshDict:36` `blockSize` + `blockCoeffs.method`(scotch/hierarchical)(`:106–107`),注释写明"保持块适合缓存,缓存缺失集中在末尾";`sortCoupledFaceCells`(:27–29 附近)。
- **工具**:`applications/utilities/mesh/manipulation/renumberMesh/renumberMesh.C`,默认 CuthillMcKee(`:37、861`);计算带宽和 profile(`:216–281`);`--renumber-method`(`:861–907`)。
- **官方 GPU 分支**(`ref-code/OpenFOAM-v2606-GPU-ecse`,与 G03 对应):`src/OpenFOAM/matrices/lduMatrix/lduMatrix/lduMatrixATmul.C` 的 `Amul`:(i)`hasLowerCSR()`(`:183`)为真时单元循环:对角项 + 下三角通过 `lowerCSRAddr`/`lowerCSR`(`losortStart`)+ 上三角通过 `ownerStart`(`:183–236`),无原子;(ii)否则在 `FOAM_OFFLOAD` 下 `std::transform` + `matrixMultiplyFunctor<3>`(`:~243–265`,模板展开 3 个邻居,拆为 diag/owner/neighbour 三段,`:39–140`);(iii)非 offload 时原始面循环(`:~268–290`)。对应 G03 §2.2 图2的"三部分拆分"。`lduMatrix.H:686` 的 `hasLowerCSR()`。
- **着色**:该快照里没有单元/面着色实现(对 `colou?r` grep 仅命中 MPI 处理器着色 `processorColour.*` 与无关文件);GAMG 平滑用 `twoStageGaussSeidel`(`smoothers/twoStageGaussSeidel/twoStageGaussSeidelSmoother.H:29–`,出处 arXiv:2111.09512)。**G03 正文称"替换为 colored Gauss-Seidel"并把 twoStageGaussSeidel 叫作"parallel colored Gauss-Seidel smoother"(p.3、p.6),与快照代码(两阶段 Jacobi 式)不吻合**,见 §8。

### 7.3 MeshTaichi
- `ref-code/MeshTaichi` 只是应用示例仓库:用户侧旋钮为 `ti.mesh_local(...)`(如 `mass_spring/ms.py:34、52`)、`place(..., reorder=...)`(`xpbd_cloth/solver.py:17、54、62`)、`ti.loop_config(block_dim=...)`(`xpbd_cloth/solver.py:121`、`projective_dynamics/pd.py:117`)、`ti.block_dim(64/256)`(`lag_mpm/engine/mpm_solver.py:352、363`)。patch 划分在外部 pip 包 `meshtaichi_patcher`(README:20),**不在快照里**。
- 编译器侧(`ref-code/Taichi`):`python/taichi/lang/mesh.py:109` `place(members, reorder=False, needs_grad=False, layout=Layout.SOA)`;patch 元素上限 `set_patch_max_element_num`(`mesh.py:333、459、521`;`taichi/ir/mesh.h:80` `patch_max_element_num`;`taichi/python/export_lang.cpp:1562`),取自 patcher 元数据的 `max_num_per_patch`(`mesh.py:389`);编译配置 `taichi/program/compile_config.h:84–89`:`mesh_localize_to_end_mapping=true`、`mesh_localize_from_end_mapping=false`、`mesh_localize_all_attr_mappings=false`、`experimental_auto_mesh_local=false`、`auto_mesh_local_default_occupacy=4`;自动局部化 `taichi/transforms/make_mesh_block_local.cpp:418–437`(`default_shared_mem_size / auto_mesh_local_default_occupacy`)。论文默认 patch 2048(D08 p.10)。

---

## 8. 未能确认的问题清单

1. **G34 表2 与正文的 19%**:表2 算不出"AoS 分区重排比 original 快 19%"(1.92 vs 1.91 ms);可能在图9(各自最优块大小)。需对照 arXiv 开源仓库 `bgd54/cuda_fot` 或作者的原始数据。
2. **G34 miniAero 168 GB/s**(p.28)与表5 最高 117 GB/s 不一致;"V100 上 158% / 92% speedup"是 2.58×/1.92× 还是 1.58×/1.92×,未能确认。
3. **G46 图8、9 的精度与网格规模**(MG-CFD Rotor37)未在邻近文字中找到,需查 §2/§3 或 OP2 miniapp 说明;各柱对应哪一实现我是按图例和顺序对号入座,图 8 的 Max 1100 无 CUDA/HIP 版。
4. **G04 的精度**(单/双)和 `Face-to-cell` 之外的单独收益(2 APU 以上是并行规模,不是计划层);"约 20%"对应哪些 kernel(`cellLimitedGrad` 等)只见到示例代码,没有逐 kernel 表。
5. **G32 图5/6 的最差/最好比值**为读图估计(SP 约 7–8,DP 约 4),需要用原始数据或作者代码确认。
6. **G03 p.3/6 称"colored GS" vs 快照代码为 two-stage GS**:是论文措辞问题还是快照不含着色实现,未能确认。官方分支的 `Amul` 在什么条件下 `hasLowerCSR()` 为真(哪里构造 `lowerCSR`)未追到(`lduMatrix.C:136` 注释提到)。
7. **G33、G36、G38 没有可用的计划层定量数据**:G33 我只通读了摘要与调参相关段;G36(OP2-Clang)是翻译器论文,未逐页读;G38(Volna-OP2)是误差与可扩展性研究,未含计划层数据(grep 未命中)。
8. **G05、G10**:仅检索了与本方向相关段落,未通读。
9. **GPU 上 RCM/Hilbert/Morton 重排的定量比较**:没有找到(只有 Giuliani–Krivodonova 的元素重编号+边重排、G29 的 GPS 17%、G34 的 GPS 与分区)。MDPI Appl. Sci. 12(15):7603(2022 FVM 网格重排)403 未读。
10. **SU2、PyFR、Nalu-Wind、CODA**:本轮只做了两次搜索,没有找到可核验的非结构 GPU 计划层数据;FUN3D 只读到 NTRS 摘要(B 级);Nalu-Wind、CODA、PyFR 未检到有效来源。
11. **"按网格特征预测着色/原子最优"的学习模型**:未找到已发表的 kernel 级(非矩阵)模型。已找到的特征模型都在矩阵侧(D04、K17、K57、AlphaSparse)。
12. **K17 与 AlphaSparse 的比较条件**:K17 称 AlphaSparse 9 小时只跑 730 个核;自报,未核对 AlphaSparse 自身的搜索设置。K17 摘要 350× 的硬件与精度未写。
13. **D04 预处理倍数**:摘要"3.4–245 倍",正文 §5.4 写"2.7–245 倍",两处不一致。
14. **P36 的 CASE 规模与硬件**是引自 DG 调研包对该文的描述,我只核对了表3、表4、§3.4 原文。
15. **K26 的"理论上限算法"**只读了 §4.1 的定义(p.6);SOL 的具体取值(例如是否按 FP32/TF32)由 LLM 生成报告,tightness 取决于建模假设,正文 p.6 自己承认。
16. **G48** 的结论只来自 Airfoil/M2050/CPU Nehalem,硬件过旧。

---

## 9. 新增素材

- 新增文件(均在 `/home/superxcx/code/test/cuda/ai4cfd/docs/review/metadata/agent_reports/survey_d5_materials/`):
  - `Giuliani_Krivodonova_arXiv1601.07613_EdgeColoring.pdf`(arXiv 开放 PDF)
  - `web_sources_read.md`(只读到摘要页的来源与读到程度)
- 需要手动下载(MDPI 403 / Springer 登录跳转):
  - Applied Sciences 13(10):6193(2023,生产级 CFD GPU,face 着色/规约 vs 原子):https://www.mdpi.com/2076-3417/13/10/6193
  - Applied Sciences 12(15):7603(2022,FVM 网格重排方法比较):https://mdpi.com/2076-3417/12/15/7603
  - Advances in Aerodynamics(doi:10.1186/s42774-021-00073-y,生产级非结构 FV CFD 的 GPU 加速):https://link.springer.com/article/10.1186/s42774-021-00073-y
  - Zhang 等 SBAC-PAD 2020 全文(PHengLEI 原子 vs 着色),出版页:https://sol.sbc.org.br/index.php/sbac-pad/article/view/35068
  - Stone 等 NTRS 20220002949 全文(FUN3D):https://ntrs.nasa.gov/citations/20220002949
- 过程中的临时文本抽取放在会话草稿目录,未写入调研包。
