# D1:非结构循环级 DSL 的表达能力与边界(底稿)

调研日期:2026-11-20。方向 D1,服务对象:判断现有非结构网格循环级 DSL(以 OP2 为重点)能否表达 laplacianFoam 一个时间步里的四类循环——(a) 面循环装配(累加型间接写)、(b) 边界面片贡献(多个小循环)、(c) 矩阵向量乘(纯收集)、(d) 预条件/光滑(递推)——并判断"原样把 OP2 交给 agent 作动作空间"是否够用。

**本底稿只做阅读和源码静态分析,没有编译或运行任何代码,没有本地性能数据。** 所有性能数字标注为作者自报,并注明硬件和对比对象。

**证据等级**:A = 读了论文正文/摘要原文或本机源码;B = 只读了 README/文档/摘要转述;C = 凭记忆,未核实。本次新读的源码一律标 A,并给出路径:行号;沿用已有调研包判断的地方标注来源文件。

---

## 0. 本轮实际阅读的材料清单

- OP2-Common(`/home/superxcx/code/DG/review/ref-code/OP2-Common`,固定提交 `760ac45b0f325774ce5a223738963a0ffa961e95`):`op2/include/op_lib_core.h`、`op2/include/op_rt_support.h`、`op2/src/core/op_rt_support.cpp`、`op2/src/core/op_lib_core.cpp`、`op2/src/externlib/op_renumber.cpp`、`op2/src/mpi/op_mpi_part_core.cpp`、`translator/c/op2_gen_cuda.py`、`translator/c/op2_gen_cuda_simple.py`、`translator-v2/`(目录结构 + grep)、`apps/c/airfoil/airfoil_plain/dp/airfoil.cpp`、`apps/c/airfoil/airfoil_plain/dp/airfoil_mpi.cpp`、`apps/c/airfoil/airfoil_plain/dp/res_calc.h`。
- nssolver-op2(`/home/superxcx/code/DG/review/ref-code/nssolver-op2`):`docs/OP2_SOLVER.md`(grep 核实无隐式/Gauss-Seidel)。
- MG-CFD-app-OP2(本包 `ref-code/MG-CFD-app-OP2`):`euler3d.cpp`、`global.h`、`flux.h`(grep 核实"smoothing"只是限制器系数,不是 Gauss-Seidel)。
- PyOP2(本包 `ref-code/PyOP2`,固定提交 `4f6c72098ec9`):`pyop2/types/mat.py`、`pyop2/compilation.py`、全仓库 grep `cuda`/`CUDA`;另读 `doc/sphinx/source/backends.rst`、`linear_algebra.rst`(历史文档)。
- Simit(本包 `ref-code/Simit`,固定提交 `bfdb5f5d558a`):`README.md`、`apps/fem/poisson_2D_triangles.sim`、`src/runtime.cpp`、`src/intrinsics.cpp`、`src/backend/gpu/` 目录结构。
- Ebb(本包 `ref-code/Ebb`,固定提交 `442bdfac36ff`):`README.md`、`docs/manual.md`(phase-checking、GPU 移植段落)。
- MeshTaichi(本包 `ref-code/MeshTaichi`,固定提交 `768217c6e245`):`README.md`(仓库只含示例,无编译器源码)。
- Taichi(本包 `ref-code/Taichi`,固定提交 `ba0e81dce559`):`taichi/transforms/demote_atomics.cpp`。
- OP-PIC(本包 `ref-code/OP-PIC`,固定提交 `2f4e1c02e498`):`README.md`。
- OpenFOAM v2606 本机源码树(`/home/superxcx/code/OpenFoam/OF-2606/OpenFOAM-v2606`):`src/finiteVolume/finiteVolume/laplacianSchemes/gaussLaplacianScheme/gaussLaplacianScheme.C`;`src/OpenFOAM/matrices/lduMatrix/lduMatrix/lduMatrixOperations.C`(negSumDiag);`src/OpenFOAM/matrices/lduMatrix/lduMatrix/lduMatrixATmul.C`(Amul);`src/OpenFOAM/matrices/lduMatrix/smoothers/GaussSeidel/GaussSeidelSmoother.C`;`src/OpenFOAM/matrices/lduMatrix/preconditioners/DICPreconditioner/DICPreconditioner.C`。
- 官方 GPU 移植分支快照(本包 `ref-code/OpenFOAM-v2606-GPU-ecse`):`src/OpenFOAM/matrices/lduMatrix/preconditioners/aDICPreconditioner/aDICPreconditioner.C`、`aDICPreconditioner.H`;`src/meshTools/matrices/lduMatrix/preconditioners/distributedDILUPreconditioner/`(目录名确认,未读正文)。
- 论文原文片段(`pdftotext` 直读,非既有索引转述):G32、G34、G48 第 1 页;D07(Simit,ACM TOG 2016)第 1 页;D08(MeshTaichi,ACM TOG 2022)第 1 页。
- 已有二手分析(标注 B,未重新核实,仅引用其判断):`/home/superxcx/code/DG/review/analysis/17_HyRES_OP2适配性评估.md` 及其附录 A(OP2-Common/nssolver-op2 的更早一轮源码分析,与本轮独立交叉验证,结论一致)。

未读:Liszt(无本地代码,只读了 05 报告转述的摘要结论,标 C)、MeshTaichi/Taichi 的网格编译器核心源码(仓库快照本身只含示例,见下)、Simit 的 GPU 后端代码细节(只看了目录结构,没有读 `gpu_backend.cpp` 正文)、OP-PIC 的 `opp_lib` 源码(只读了 README)。

---

## 1. 每种 DSL 的抽象模型摘要(≤10 行,带出处)

### OP2
集合(`op_set`)+ 映射(`op_map`,集合间的固定维度索引关系)+ 数据(`op_dat`,挂在集合上的定长字段)+ 并行循环(`op_par_loop`,用户核函数 + 迭代集合 + 一串 `op_arg_dat`,每个参数标 `OP_READ/WRITE/RW/INC/MIN/MAX` 访问模式)。核函数本身是受限的 C/C++(标量和定长数组参数),由 translator 生成各后端的包装代码;运行时按 map 和访问模式构造"执行计划"(着色、分块)。[A,`op2/include/op_lib_core.h:108-194`;`op2/include/op_seq.h:145-157`]

### PyOP2
Python 运行时版的 OP2:`Set`/`Map`/`Dat`/`par_loop`,核函数用字符串内嵌 C 代码,按具体问题即时生成并 JIT 编译。额外提供 `Sparsity`/`Mat`(按行列两套 map 对定义非零结构,底层调用 PETSc `MatMPIAIJSetPreallocation` 等),这是本组里唯一把稀疏矩阵装配纳入核心类型系统的实现。[A,`pyop2/types/mat.py:26-34`]

### Simit
以超图为数据模型:`element`(节点类型)+ `set`(超边,关联若干节点)+ `map ... to ... reduce +`(对每个超边元素跑一段局部装配函数,用 `A(v(i),v(j)) = ...` 直接写进全局稀疏矩阵 `A`,再按 `+` 归约到共享的行列项上)。矩阵、向量作为一等值,`A \ b` 是语言内置的线性求解表达式。[A,`apps/fem/poisson_2D_triangles.sim:1-85`]

### Ebb
物理仿真 DSL,嵌入 Lua/Terra。核心抽象是"关系"(relation,即集合)上的字段,`rel:foreach(func)` 并行迭代;用"相位检查"(phase-checking)的静态规则保证同一函数内对任一关系的字段只能通过"centered key"写或归约,通过非 centered(即间接)的 key 只能读。移植到 GPU 只需一个命令行参数。[A,`docs/manual.md:287-295`;`docs/manual.md:17`]

### MeshTaichi / Taichi
在 Taichi 的 kernel/field 模型上加一层网格关系(`mesh.verts`/`mesh.cells`/…),用户以"引用风格"写邻域查询(`c.verts[0].force`),不手写下标;编译器在编译期检查用户代码决定要建哪些关系(`relations=[...]`)并据此划分网格以提升局部性。对字段的写(含通过邻接引用的间接写)默认编译成原子操作,只有编译器能证明同一并行循环内该地址不会被其他迭代写时才"降级"为普通加法。[A(README 示例代码),`README.md:88-115`;A(Taichi 源码),`taichi/transforms/demote_atomics.cpp:32-40`]

### OP-PIC
"OP2 思路扩展到非结构网格粒子方法":集合/映射/数据/并行循环的 API 基本沿用 OP2 风格,新增对粒子(可变数量、按网格单元分组)的支持;后端覆盖 seq/OpenMP/MPI/CUDA/HIP/SYCL 及其 MPI 组合。文档把 PETSc 列为"可选依赖,用于线性/非线性稀疏矩阵求解",即隐式线性代数仍在 DSL 之外。[A,`README.md:1-27`]

---

## 2. 表达能力矩阵

行 = laplacianFoam 的四类循环,列 = 各 DSL。每格给"能/部分/不能"+ 依据。

| DSL | (a) 面装配,累加型间接写 | (b) 边界面片贡献,多个小循环 | (c) 矩阵向量乘,纯收集 | (d) 预条件/光滑,递推 |
|---|---|---|---|---|
| **OP2(CUDA 后端)** | **能**。`op_par_loop` 以边/面集合为迭代域,两侧单元各一个 `OP_INC` 参数,generator 按颜色分组后执行,语义等价于 OpenFOAM `negSumDiag` 的面循环。airfoil 的 `res_calc` 就是同构例子。[A,`apps/c/airfoil/.../airfoil.cpp:245-253`;`translator/c/op2_gen_cuda.py` 的 `OP_INC` 分支] | **能**。边界面另建一个 `op_set`(如 `bedges`),map 到单侧单元,单参数 `OP_INC`;每种边界条件类型对应一个单独的 `op_par_loop`/核函数,天然对应"多个小循环"。airfoil 的 `bres_calc` 即此模式。[A,同上 `:255-261`] | **部分/能**。若把矩阵-向量乘写成"面循环累加"(OpenFOAM 的回退路径,`ApsiPtr[u]+=lower*psi[l]; ApsiPtr[l]+=upper*psi[u]`),这是 `OP_INC` 直接能表达的面循环,和 (a) 同构。若要表达 OpenFOAM v2606 新增的"按 CSR/losort 地址逐 cell 纯收集"写法(见 §5 OpenFOAM 证据),则需要把 map 从"面→两个 cell"重排成"cell→其邻接面列表"的可变长度邻接表;OP2 的 `op_dat` 是定长字段,`op_map` 是定长维度映射,原生不支持每个 cell 邻居数不同的收集,需要应用层自己做 CSR 填充再喂给一个"固定最大度数"或"每条边单独算一次再在 cell 侧用 OP_READ 收集"的变通写法。**没有找到 OP2 原生的可变长度邻接收集原语**,这一半的能力边界未在源码里直接验证,记为"推断"。 | **不能**。CUDA 生成器对"间接 `OP_RW`"直接报错退出(`Error: indirect OP_RW not supported by op2_gen_cuda code generator`),而 Gauss-Seidel/DIC 的核心操作正是"读当前已被同一次扫描更新过的邻居值、再写回"——这既不是纯 `OP_READ`(值会变),也不是可交换的 `OP_INC`(顺序决定结果),是真正的间接读改写;`op_par_loop` 的执行模型假定同一循环调用内各次迭代(在未着色前)相互独立、着色后同色内无冲突,这和递推所需的"严格按某个顺序先后处理"矛盾。OP2-Common 全仓库 grep 不到 `petsc`/`hypre`/`cusparse`/`op_mat`/`sparsity`,说明官方从未给它配一个外部稀疏直接法或预条件库接口。[A,`translator/c/op2_gen_cuda.py:143-147`;grep 结果见 §0] |
| **PyOP2** | **能**(经 `Mat`/`Sparsity` 装配),但**只在 CPU 上**。`par_loop` 写入 `Mat` 对象,按 (row_map, col_map) 对确定非零结构,再交给 PETSc 组装成稀疏矩阵;这是本组唯一把"稀疏矩阵装配"做成一等类型的循环级 DSL。[A,`pyop2/types/mat.py:26-34`] | **能**(同上机制,边界集合可以是 `Subset`)。 | **能**,但执行落到 PETSc 的 `MatMult`,不是 PyOP2 自己生成的收集代码;**本质是把 (c)(d) 都转交给 PETSc**,PyOP2 只管装配。 | **不能在 DSL 层**。递推解算(包括任何预条件/光滑)整段委托给 PETSc 的 KSP/PC;PyOP2 没有自己的 GPU 后端可用(见 §4),因此即使 PETSc 有 GPU 预条件器,"PyOP2 生成的循环"这条路径本身不触及 GPU。 |
| **Simit** | **能,语言原生**。`map assemble to tri reduce +` 对每个网格元素跑局部装配函数,`A(v(i),v(j)) += ...` 直接写全局稀疏矩阵,编译器负责生成冲突处理代码。[A,`apps/fem/poisson_2D_triangles.sim:34-74`] | **能**(单独写一个 `func` 遍历边界集合 `Line`,设置标志或直接改 `A`,如示例里的 `identify_boundary`)。[A,同上 `:76-80`] | **部分**。若写成"矩阵 × 向量"的显式表达式(`A*x`),是语言内置算子,编译器会生成收集式代码;但看不到(c) 作为独立可调度步骤被用户控制分块/布局的接口,只能当作语言内置算子整体使用。 | **不能,委托给 Eigen(CPU)**。线性求解符号 `A \ b` 在后端通过 `src/runtime.cpp` 调用 Eigen 的稀疏 Cholesky/三角解(`cMatSolve_f64`、`triangularSolve`,注释写明"Solvers require that Simit was built with Eigen"),这段代码**没有 GPU 路径**。GPU 后端(`src/backend/gpu/`)存在且处理装配/逐元素/融合阶段,但没有找到它接管 `\` 求解的证据。[A,`src/runtime.cpp:353-378`] |
| **Ebb** | **能**。对边集合做 `foreach`,通过 centered key 累加写两侧单元字段,受 phase-checking 的规则约束(centered 可写/归约,非 centered 只读)。[A,`docs/manual.md:287-295`] | **能**(边界作为独立关系/子集,单独写 `foreach`)。 | **能**(单元字段按邻接关系 `foreach` 收集,读取邻居只需非 centered 读权限,phase-checking 允许)。 | **推断为不能/需绕过语言**。本次只读了 manual,没有找到 Ebb 自带稀疏直接法/预条件器的内置原语或章节;phase-checking 的规则(非 centered key 只能读,不能读改写)结构上排斥"同一遍里一个元素的更新依赖同一遍里另一个刚更新的元素"这种递推,除非像 OpenFOAM 的新 CSR 写法那样把它转成纯收集+多遍迭代(即换算法,不是直接表达递推)。标记"未能确认":没有找到 Ebb 的线性求解器文档或源码佐证。 |
| **MeshTaichi/Taichi** | **能**。`for c in mesh.cells: c.verts[i].force += ...` 直接是间接累加写,编译器默认用原子加保证正确性(不需要用户关心着色)。[A,`README.md:88-115`;`taichi/transforms/demote_atomics.cpp:32-40`] | **能**(对边界面/顶点建子网格或过滤条件,仍是普通 `mesh-for`)。本次未见到官方边界专用 API,推断用普通集合划分实现,未核实。 | **能**(`for v in mesh.verts: ... for c in v.cells: ...` 风格的邻域查询收集)。 | **未能确认**。本地快照只含应用示例,没有网格编译器本体源码,找不到 Taichi/MeshTaichi 官方给出的稀疏直接法或 ILU/Gauss-Seidel 预条件器实现;结构上,"读改写同一遍里刚被其他迭代更新的值"同样会被当成一次性原子操作处理,不会自动得到跨迭代顺序保证,所以若要表达真正的顺序递推,需要用户自己拆成多次 kernel 调用(多次 `mesh-for`,每次只处理一层/一色),这是"用多次并行遍代替一次递推"的变通,语言本身不提供"序贯更新"原语。标记"推断"。 |
| **OP-PIC** | **能**(沿用 OP2 风格的 `op_par_loop`,未读到与 OP2 的语义差异证据)。 | **能**(同上,推断)。 | **未能确认**(README 未给出)。 | **不能,在 DSL 之外**:README 把 PETSc 列为可选依赖,专门用于"线性/非线性稀疏矩阵求解",即隐式部分同样被移出语言。[A,`README.md:23`] |

**小结**:(a)(b) 在六个 DSL 里普遍"能",这与它们的设计初衷(显式间接循环)一致;(c) 多数"能"但实现路径不同(OP2/Ebb/Taichi 走原生循环或原子,PyOP2/Simit 走调用外部矩阵库);(d) 没有一个 DSL 在语言内原生支持——OP2 在生成器层面直接报错拒绝,PyOP2/OP-PIC/Simit 都委托给外部库(PETSc 或 Eigen),且这些委托路径里能确认"有 GPU 实现"的只有 PyOP2+PETSc(但 PyOP2 本身的 par_loop 层没有 GPU 后端,见 §4),Simit 的 Eigen 路径确认是纯 CPU。

---

## 3. 各 DSL 可调的执行计划参数清单

### OP2(源码级,本轮新核实)

| 参数 | 取值/含义 | 设置方式 | 出处 |
|---|---|---|---|
| `OP_PART_SIZE_<N>` | 第 N 个 `op_par_loop`(按生成顺序编号)的 mini-partition 大小,编译期宏 | 生成代码里 `#ifdef OP_PART_SIZE_<N>`,需要编译时 `-D` 定义;也有运行时命令行 `OP_PART_SIZE=<n>` 整体覆盖 | A,`translator/c/op2_gen_cuda.py:646-647`;运行时解析见 `op2/src/core/op_lib_core.cpp:215-218` |
| `OP_BLOCK_SIZE_<N>` | 第 N 个循环的 CUDA block 线程数,编译期宏 | 同上,或运行时 `OP_BLOCK_SIZE=<n>` | A,`op2_gen_cuda.py:727-728`;`op_lib_core.cpp:206-210` |
| `part_size`(运行时 `op_plan_get` 参数) | 传给执行计划构造函数的分块大小,决定着色和共享内存布局 | `op_plan_get(name, set, part_size, ...)` 调用处 | A,`op2/include/op_rt_support.h:111-112` |
| 两层着色(block 内 thread color + block color) | `op_plan_core` 内两段独立的贪心图着色(先 thread 内冲突着色,再跨 block 着色),默认策略,不暴露为显式"选哪种着色算法"的参数,只能通过 `OP_COLOR2`/`OP_STAGE_*` 几个宏切换分期方式 | 源码常量 `OP_STAGE_NONE/INC/ALL/PERMUTE`、`OP_COLOR2`(`op_lib_core.h:118-121`);实际切换逻辑在 `op_rt_support.cpp:690-895` | A |
| `atomics`(是否用 `atomicAdd` 代替着色处理 `OP_INC`) | 0/1,**当前在 `op2_gen_cuda_simple.py` 里硬编码为 0**,要打开需要改生成器脚本本身,不是运行时/命令行参数 | 生成器源码常量,第 118 行;`atomics and ind_rw` 时自动回退为 0(与间接 `OP_RW` 互斥) | A,`translator/c/op2_gen_cuda_simple.py:118,144-147,746-755` |
| `op_color2_force` / `inc_stage` | 生成器内部的"是否强制两阶段分期"开关,硬编码在循环体首,每个 kernel 独立设置,不是外部命令行参数 | `translator/c/op2_gen_cuda_simple.py:116-117` | A |
| `op_renumber(map)` | 对指定 map 做 RCM 风格重排,提升缓存局部性;应用代码要自己显式调用,库本身不会自动重排 | `op2/include/op_lib_core.h:409`;实现 `op2/src/externlib/op_renumber.cpp` | A |
| `op_partition("PARMETIS"/"PTSCOTCH", "KWAY"/"GEOMKWAY"/"GEOM"/"RANDOM", primary_set, map, coords)` | MPI 域分解的分区库与算法选择,面向多 GPU/多节点而非单 GPU 着色 | 应用代码显式调用;airfoil MPI 版用 `op_partition("PARMETIS","KWAY",...)` | A,`op2/src/mpi/op_mpi_part_core.cpp:3010-3123`;`apps/.../airfoil_mpi.cpp:358` |
| `OP_AUTO_SOA` | 是否把 AoS 布局运行时转成 SoA | 命令行 `OP_AUTO_SOA` 或环境变量;runtime 读取 | A,`op_lib_core.cpp:243-246` |
| `OP_CACHE_LINE_SIZE` | 缓存行字节数假设,影响 halo/传输计算 | 命令行 `OP_CACHE_LINE_SIZE=<n>` | A,`op_lib_core.cpp:222-226` |
| `OP_PARTIAL_EXCHANGE`、`OP_HYBRID_BALANCE`、`OP_MAPS_BASE_INDEX`、`OP_CUDA_REDUCTIONS_MIB`、`OP_NO_REALLOC`、`OP_TEST_FREQ` | 分别控制:部分 halo 交换、CPU/GPU 混合负载比例、下标从 0/1、GPU 归约用的共享内存上限(MiB)、是否禁用用户内存重分配/内部拷贝、MPI 非阻塞测试频率 | 全部通过命令行字符串或环境变量在 `op_set_args`/`op_init_core` 里解析 | A,`op_lib_core.cpp:206-269,291-300` |

这份清单印证并细化了既有调研(G32/G34 摘要)里"OP2 2012 年就有自动调参"的说法:调参对象正是这里列的 `part_size`/`block_size` 等,而 `atomics` 这种"着色 vs 原子"的选择目前是生成器脚本里的硬编码常量,**不是一个运行时能调的旋钮**——如果论文想把"着色 vs 原子"也纳入可调的计划参数空间,需要改 translator 脚本,这是一个值得在"计划层"设计里明确写出来的限制。

### PyOP2
- `Sparsity(dsets, maps_and_regions, nest=?, block_sparse=?, diagonal_block=?)`:是否按嵌套块、是否按维度分块构造稀疏结构。[A,`pyop2/types/mat.py` 构造函数签名]
- 编译器选择(`MacClangCompiler`/`LinuxGnuCompiler`/`LinuxIntelCompiler`/`LinuxCrayCompiler`/…):影响 JIT 编译 CPU 代码的工具链,与 GPU 无关。[A,`pyop2/compilation.py:292-409` 的类列表]
- 历史文档里的 `cuda`/`opencl` backend 选择,以及 GPU `Mat` 装配/Cusp 线性代数——**这些是文档描述的历史能力,当前代码树里已无对应源文件**(见 §4),不能当作现在可调的参数。[A,`doc/sphinx/source/backends.rst:1-16`;`linear_algebra.rst:212-294`;以及全仓库 grep `cuda` 的空结果]

### Simit
本轮只读了 FEM 示例和部分后端目录结构,没有找到用户可控的"分块/布局"级参数说明(如 GPU 线程块大小)。`src/backend/gpu/` 下有 `shard_gpu_loops.cpp`、`localize_temps.cpp`、`fuse_kernels.cpp` 等文件名,提示内部有"切分 GPU 循环"“本地化临时变量"“融合 kernel"这几个编译期 pass,但本轮没有读它们的正文,**标记"需要进一步阅读"**,不确认是否暴露为用户可调参数。

### Ebb
Manual 提到 `location` 字段(`CPU`/`GPU`)用于控制某些内部对象的位置,以及"切 CPU/GPU 只需一个命令行参数"。本轮没有找到比这更细的调度参数(如分块大小、着色策略)文档,标记"未能确认进一步存在"。[A,`docs/manual.md:941`,`:17`]

### MeshTaichi/Taichi
README 明确写"compiler decouples low-level optimization options with computations, so users can explore different localized data attributes and different memory orderings without changing their computation code"——即存在"局部化哪些属性""内存排序方式"两类可调项,但本地快照（只含应用示例）没有给出这些选项的具体 API 名称。`Patcher.load_mesh(..., relations=[...])` 里的 `relations` 列表本身就是一个"要不要预先建这条邻接关系"的显式开关。[A,`README.md:9,32-34`;`README.md:36`]

### OP-PIC
README 列出的后端选择本身(`seq/omp/mpi/cuda/hip/sycl` 及其 MPI 组合)是最外层的可调项;ParMETIS 分区的 32 位下标开关(`-DIDXSIZE32`)等编译选项也在 README 里。更细的着色/分块参数未读到,标记"未能确认"。[A,`README.md:13,24`]

---

## 4. GPU 代码生成方式与自报性能

| DSL | 生成方式(着色/原子/分块) | 自报性能(作者原话,硬件,对比对象) | 出处 |
|---|---|---|---|
| OP2 | 两层着色(block 内线程着色 + block 间着色),避免间接 `OP_INC` 的写冲突;`atomics` 路径存在但当前生成器里硬编码关闭;间接 `OP_RW` 直接报错拒绝生成 | Sulyok 等(G34)摘要原文:"We demonstrate significant speedups (1.1–1.75×) compared to the state-of-the-art",硬件为 NVIDIA P100、V100,对比对象是"state-of-the-art"即此前版本的 OP2 优化(两层着色 baseline),不是与手写 CUDA 比较。Bertolli 等(G48)的循环融合在 GPU 上的实测收益很小:正文写"a 6.124% improvement for the double fusion version and 2.19% for the single fusion"(第 1045-1046 行,pdftotext 行号);硬件为 Nvidia M2050 GPU(正文第 138、911 行提到的测试平台),基准为 Airfoil/CFD 应用,对比对象是未融合的 OP2 基线。 | A,`ref-paper/fulltext/G34_Sulyok_LocalityUnstructuredGPU.pdf` 第 1 页;A,`ref-paper/fulltext/G48_Bertolli_MeshIndependentLoopFusion.pdf`(grep 命中段,页码未精确定位,需要二次确认) |
| PyOP2 | 历史文档描述过的 CUDA 后端用显式 kernel 生成 + Cusp 库做 GPU 线性代数;**当前代码树没有对应源文件**,无法确认现版本的生成方式,也没有性能数字可引 | 不适用——文档未给出性能数字,且后端代码缺失,不能验证文档所述机制是否仍然有效 | A(文档),`doc/sphinx/source/linear_algebra.rst:212-294`;A(代码缺失),全仓库 grep 结果 |
| Simit | 编译器在装配阶段把局部贡献映射为全局稀疏结构的写(冲突处理机制本轮未读到实现细节),GPU 后端有独立的 kernel 融合/临时变量本地化/循环切分 pass | 摘要原文:"Simit programs can be compiled for GPUs with no change to the program, delivering 4 to 20× speedups over our optimized CPU code"——对比对象是 Simit 自己优化过的 CPU 版本,不是别的框架;硬件型号本轮未读到(未查摘要之外的实验节)。 | A,`ref-paper/fulltext/D07_Simit.pdf` 第 1 页(ACM TOG 35(2), Article 20, 2016) |
| Ebb | 05 报告转述:Lulesh 上比 Liszt 快约一倍,代码量约为手写 GPU 版的三分之一(本轮未重新核实原文,标 B,沿用既有报告) | 同上,未重新核实 | B(沿用),`analysis/05_相关DSL调研.md` 表格行 |
| MeshTaichi | 编译期检查用户代码决定分区和需要的关系,运行时用 GPU 共享内存/CPU L1 缓存存放邻居属性;写操作默认原子,编译器仅在能证明无竞争时才降级为普通加法 | 摘要原文:"MeshTaichi achieves a consistent speedup ranging from 1.4× to 6×, compared to state-of-the-art mesh data structures and compilers",硬件型号本轮未读到(摘要页未写) | A,`ref-paper/fulltext/D08_MeshTaichi.pdf` 第 1 页(ACM TOG 41(6), Article 252, 2022) |
| OP-PIC | 未读到具体着色/原子机制说明(只读了 README) | 未能确认 | — |

---

## 5. 对照:OpenFOAM v2606 里四类循环的真实代码,及其对 DSL 边界的印证

这一节是本轮新增的直接源码证据,用来校验表达能力矩阵里对 (a)(c)(d) 的判断,比单纯读 DSL 文档更可信。

**(a) 面循环装配(累加型间接写)**——`lduMatrix::negSumDiag()`:
```cpp
for (label face=0; face<l.size(); face++)
{
    Diag[l[face]] -= Lower[face];
    Diag[u[face]] -= Upper[face];
}
```
这与 OP2 的 `OP_INC` 双写模式(airfoil 的 `res_calc`,对 `pecell(0)`、`pecell(1)` 各 `OP_INC` 一次)结构完全同构。[A,`src/OpenFOAM/matrices/lduMatrix/lduMatrix/lduMatrixOperations.C`,`negSumDiag` 函数体]

**(b) 边界面片贡献**——`gaussLaplacianScheme::fvmLaplacianUncorrected`:
```cpp
forAll(vf.boundaryField(), patchi)
{
    const fvPatchField<Type>& pvf = vf.boundaryField()[patchi];
    ...
    if (pvf.coupled()) { ... } else { ... }
}
```
每个 patch 一次迭代,按 patch 类型(`coupled()`/非 coupled)走不同分支,天然对应"多个小循环,每种边界条件类型一个"。[A,`src/finiteVolume/finiteVolume/laplacianSchemes/gaussLaplacianScheme/gaussLaplacianScheme.C` 约第 60-82 行]

**(c) 矩阵向量乘(纯收集)**——`lduMatrix::Amul`,**v2606 里同时存在两条路径**:
- 新路径(`hasLowerCSR()` 为真时),按 cell 遍历、用 CSR 式地址(`ownerStartAddr`/`losortStartAddr`)把邻居贡献"收集"到自己身上,**不写邻居、只读邻居、只写自己**,是严格的 gather,天然无数据竞争:
  ```cpp
  for (label cell=0; cell<nCells; cell++) {
      auto& val = ApsiPtr[cell];
      val = diagPtr[cell]*psiPtr[cell];
      for (i = loStartPtr[cell]; i < loStartPtr[cell+1]; i++) val += lowercsrPtr[i]*psiPtr[lcsrPtr[i]];
      for (i = oStartPtr[cell];  i < oStartPtr[cell+1];  i++) val += upperPtr[i]*psiPtr[uPtr[i]];
  }
  ```
- 回退路径(无 CSR 预处理时),是按面遍历的散射式写,与 (a) 同构:`ApsiPtr[uPtr[face]] += lowerPtr[face]*psiPtr[lPtr[face]]; ApsiPtr[lPtr[face]] += upperPtr[face]*psiPtr[uPtr[face]];`

这证明:**(c) 并不是天生就是纯收集,它有一个"把面地址预先按 cell 重排成 CSR 邻接表"的前置转换**,这正是任务描述里"计划层:重排、布局"这一层的真实对应物,而不是算法本身的差别。OP2 的 `op_map` 是定长维度的面→两 cell 映射,没有现成的"把面 map 转成 cell 的变长邻接 CSR"的内置原语,这个转换需要应用层自己写——这也是 §2 矩阵里把 OP2 对 (c) 判为"部分/能,推断"而非直接"能"的原因。[A,`src/OpenFOAM/matrices/lduMatrix/lduMatrix/lduMatrixATmul.C`,`Amul` 函数体全文]

**(d) 预条件/光滑(递推)**——`GaussSeidelSmoother::smooth` 与 `DICPreconditioner`:

Gauss-Seidel 核心片段:
```cpp
for (label celli=0; celli<nCells; celli++)
{
    psii = bPrimePtr[celli];
    for (facei=fStart; facei<fEnd; facei++) psii -= upperPtr[facei]*psiPtr[uPtr[facei]];
    psii /= diagPtr[celli];
    for (facei=fStart; facei<fEnd; facei++) bPrimePtr[uPtr[facei]] -= lowerPtr[facei]*psii;
}
```
这里 `bPrimePtr[uPtr[facei]]`(即邻居 cell 的"累加到现在的右端项")被当前 cell 的计算结果**原地修改**,而后面的 cell 在被处理到时会读到这个已修改的值——这是一条贯穿整个循环、按 `celli` 严格递增顺序排列的真实数据依赖链,不是可交换的归约,**顺序本身就是算法**。[A,`src/OpenFOAM/matrices/lduMatrix/smoothers/GaussSeidel/GaussSeidelSmoother.C` 约第 145-165 行]

DIC 预条件器的设置阶段(`calcReciprocalD`)和应用阶段(`precondition`)都是同样结构的面序递推(前向一遍、后向一遍):
```cpp
// 设置:不完全 Cholesky 对角分解,前向递推
for (face=0; face<nFaces; face++) rDPtr[uPtr[face]] -= upperPtr[face]*upperPtr[face]/rDPtr[lPtr[face]];
// 应用:前向代入 + 后向代入
for (face=0; face<nFaces; face++)      wAPtr[uPtr[face]] -= rDPtr[uPtr[face]]*upperPtr[face]*wAPtr[lPtr[face]];
for (face=nFacesM1; face>=0; face--)   wAPtr[lPtr[face]] -= rDPtr[lPtr[face]]*upperPtr[face]*wAPtr[uPtr[face]];
```
这正是六个 DSL 都没有原生支持的那类操作:OP2 的生成器直接拒绝(间接 `OP_RW`),PyOP2/Simit/OP-PIC 都整段委托给外部库(PETSc/Eigen)。[A,`src/OpenFOAM/matrices/lduMatrix/preconditioners/DICPreconditioner/DICPreconditioner.C` 全文]

**官方 GPU 移植分支对 (d) 的真实处理方式(关键发现)**:快照 `ref-code/OpenFOAM-v2606-GPU-ecse` 里有一个 `aDICPreconditioner`("approximate DIC"),它没有去并行化上面那条严格递推,而是**换了算法**:
```cpp
// 注释原文:
// "CSR-style addressing ... Used to gather face contributions per-cell
//  instead of scattering them with an atomic add."
std::for_each(policy, ..., [=](label celli){
    solveScalar val = wAPtr[celli];
    for (i = losortStartPtr[celli]; i < losortStartPtr[celli+1]; ++i) {
        facei = losortPtr[i];
        val -= rDPtr[celli]*upperPtr[facei]*wAPtr[lPtr[facei]];   // 只读"owner 侧、本遍未被修改"的值
    }
    wAtmpPtr[celli] = val;
});
```
这一遍只读取"尚未在本遍被更新"的 owner 侧值,把严格的前向/后向代入换成一次并行 gather(类似 Jacobi 式定点迭代而非精确三角解),用 `apply_policy`(ISO C++ 并行算法策略,对应既有调研线 1 的判断)分发到 GPU。**这是"递推写不出来,就在算法层面近似掉"的直接证据**,与任务假设"DSL 表达不了递推,所以 agent 必须落到底层 CUDA"形成对照:官方团队选择的不是"落到底层去精确实现递推",而是"改算法为可并行的近似版本"。另外还看到 `distributedDILUPreconditioner`/`distributedDICPreconditioner` 及配套的 `processorColour.H`(按进程做着色),本轮只确认了文件存在,未读正文,标记"需要进一步阅读"。[A,`ref-code/OpenFOAM-v2606-GPU-ecse/src/OpenFOAM/matrices/lduMatrix/preconditioners/aDICPreconditioner/aDICPreconditioner.C` 全文]

---

## 6. 对"原样把 OP2 作为 agent 动作空间是否够用"的判断

### 支持"够用"的证据
1. (a)(b) 两类循环与 OP2 的 `op_par_loop` + `OP_INC` + 单独边界集合高度同构(airfoil 的 `res_calc`/`bres_calc` 几乎是逐行对应)。[A,§2、§5]
2. OP2 已有十余年的 GPU 优化积累:两层着色、运行时执行计划、自动调参(`part_size`/`block_size`)、RCM 重排(`op_renumber`)、MPI 分区库选择,这些都是现成的、agent 可以直接当"计划层超参数"去搜索的旋钮,不需要重新设计。[A,§3]
3. OP2 的多后端生成(CUDA/HIP/OpenMP/SYCL)和与 OpenFOAM 同为 C/C++ 接口,降低了 agent 生成代码的语言迁移成本(沿用既有报告 05 的判断,未改变)。

### 反对"够用"(或"需要补充出口")的证据
1. **(c) 的"纯收集"形态在 OP2 里不是默认能直接表达的**:OpenFOAM v2606 实际用的是"面 map 预先转成 cell 的 CSR 邻接表"再做收集,OP2 的定长 `op_map`/`op_dat` 模型没有现成的变长邻接收集原语,这个转换必须在应用层手写,等于把"计划层:重排"这一步的一部分工作转嫁给了写 OP2 代码的人(或 agent),不是 OP2 自动给的。[A,§5]
2. **(d) 在 OP2 的生成器层面被明确拒绝**(间接 `OP_RW` 直接报错退出),且 OP2 本身不链接任何稀疏直接法/预条件库(grep 不到 petsc/hypre/cusparse/op_mat)。这意味着如果 agent 的动作空间只有"写 OP2 的 op_par_loop",它**结构性地**写不出 DIC/DILU/Gauss-Seidel 这类递推——这正好印证了论文"需要一个落到底层 CUDA 的出口"的设计动机,但也说明"原样把 OP2"单独给 agent,必须配一个明确的脱离通道,否则 agent 会在这类算子上无解可写或被迫改算法(就像官方 GPU 分支把 DIC 换成近似版 aDIC 一样)。[A,§2、§5]
3. **OP2 的"计划参数"里最契合 Agent 自动调参设想的那个旋钮(着色 vs atomicAdd)目前是生成器脚本里的硬编码常量,不是运行时/命令行可调参数**,如果论文要让 agent 搜索"着色 vs 原子"这个维度,需要先修改 translator 代码本身,这是一项超出"调用现成 OP2"范围的工程量。[A,§3]
4. **OP2 生态里几乎没有隐式/递推求解的实际应用例子**:nssolver-op2(显式 RK)、MG-CFD-app-OP2(显式 RK + 多重网格的"smoothing_coefficient"只是限制器系数,不是 Gauss-Seidel)都不含 Gauss-Seidel/DIC 这类算子,说明 OP2 社区本身也没有在这个方向上积累现成经验或代码可供 agent 参考/模仿。[A,§0 调研清单]
5. 已有的 HyRES/OP2 适配性评估(独立的更早一轮分析,结论方向一致但针对不同代码库)也认为"OP2 不是块稀疏线性代数后端""解析 Jacobian/BSR、GMRES/Newton"需要外部库,这与本轮对 laplacianFoam 的判断相互印证,但不能直接当证据复用(对象不同)。[B(交叉印证,非直接证据),`/home/superxcx/code/DG/review/analysis/17_HyRES_OP2适配性评估.md` §4、附录 A 第 4 节]

### 本节结论(我的判断,非直接读到的论文结论)
**"原样把 OP2 交给 agent"对 (a)(b) 基本够用,对 (c) 需要 agent 自己补一层"面 map→cell CSR"的重排代码,对 (d) 结构性地不够用,必须有一个独立于 OP2 的出口(落到底层 CUDA,或调用外部稀疏库如 PETSc/AmgX,或像官方 GPU 分支那样换算法)。** 这与论文设想的"DSL 子集 + 计划层 + 底层 CUDA 出口"三层架构的动机吻合,且官方 GPU 分支用 `aDICPreconditioner` 换算法而不是硬啃递推这一事实,说明"出口"这一层在真实工程里也可能被"改算法绕开递推"替代,这是论文讨论"出口设计"时值得正面提及的一个真实先例。

---

## 7. 未能确认的问题清单

1. OP2 是否存在"变长邻接收集"的官方扩展或推荐写法(例如用 `OP_MAP` 的 `-1` 之类的特殊索引,或 translator-v2 里是否已支持)——本轮只确认了 translator(v1)的 `OP_RW` 限制,没有找到"收集"原语的直接反例或正例,§2 中 OP2 对 (c) 的判断保留"推断"标签。
2. `op2_gen_cuda_simple.py` 里的 `atomics` 开关在实际应用里是否被任何上游项目手动打开过(例如通过 fork 修改生成器),本轮未检索。
3. translator-v2(Python/C++ 新翻译器)是否放宽了间接 `OP_RW` 的限制——本轮只确认 `translator-v2` 目录里 grep 不到 `OP_RW` 字样,不能排除是因为访问模式枚举命名不同而漏检,需要进一步读 `translator-v2/op2-translator/cpp/` 的解析器源码才能确认。
4. Simit `src/backend/gpu/` 下的 `shard_gpu_loops.cpp`、`fuse_kernels.cpp` 等具体做了什么、是否暴露可调参数——本轮只看了文件名,没有读正文。
5. Simit 的 GPU 后端是否支持装配阶段(map-reduce)之外的任何求解/预条件步骤——本轮只确认 `A \ b` 走 Eigen/CPU,没有反向确认"GPU 后端绝对不处理求解",只是没找到证据,标记"未能确认"而非"确认不支持"。
6. MeshTaichi/Taichi 官方是否有网格上的稀疏直接法或预条件器实现——本地 MeshTaichi 快照只含应用示例,没有编译器本体源码;需要去 Taichi 主仓库里按关键字搜索(本轮只检查了 `demote_atomics.cpp` 一个通用机制文件,没有做网格相关的专项搜索)。
7. Ebb 是否有边界专用 API、是否有可调度的分块/布局参数——本轮只读了 manual 的 phase-checking 和 GPU 移植两段,没有通读全文。
8. OP-PIC 的 `opp_lib` 具体着色/原子机制——本轮只读了 README,没有进 `opp_lib` 源码。
9. Liszt(G47)——本地无代码可核实,只能沿用已有调研包(05 报告)转述的摘要结论(标 C),本轮没有重新核实。
10. (已解决)G48 的硬件型号已核实为 Nvidia M2050 GPU,见正文更新。仍未确认的是该数字对应的具体 benchmark 子集配置细节(论文里 Airfoil 应用的具体问题规模)。
11. `distributedDILUPreconditioner`/`distributedDICPreconditioner`(官方 GPU 分支,`processorColour.H`)的具体机制——本轮只确认文件存在,未读正文,这可能是对"递推如何在分布式/GPU 环境下处理"的另一个真实先例,值得后续专门读一遍。
12. 新增素材:**本轮没有下载任何新论文或代码**,所用材料全部来自调研包已有的 `ref-paper/fulltext/` 和 `ref-code/` 快照,以及本机只读的 OpenFOAM v2606 源码树和 `/home/superxcx/code/DG/review/` 下的 OP2-Common/nssolver-op2 快照。`survey_d1_materials/` 目录已创建但为空。
