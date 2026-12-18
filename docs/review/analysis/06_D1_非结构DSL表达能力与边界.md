# D1 现有的非结构网格 DSL 能写出 OpenFOAM 的哪些循环

日期:2026-11-20。

> **怎么读这份报告**:正文由主会话撰写,其中的结论除另有说明外,都重新对照原文或源码核验过。附录是调研代理(Sonnet 5.5)的底稿原文,用来查细节;底稿里没有在"可信度"一节列出的内容,没有逐条复核。整个调研只读论文和源码,没有编译或运行任何代码,性能数字都是原作者自己报告的。

## 调研问题

论文设想不让 agent 直接写 CUDA,而是让它在一个受限的范围里工作:用"集合、映射、带访问模式的并行循环"描述计算,再由工具生成 GPU 代码。这种描述方式已有现成的领域专用语言(DSL),例如 OP2、MeshTaichi、Simit。

本方向要回答三个问题:

1. laplacianFoam 一个时间步里有四类循环,现有的 DSL 各能写出哪几类?
2. 写不出来的是哪一类,原因是什么?
3. 能不能把 OP2 原样交给 agent 使用?

这四类循环是:

| 记号 | 循环 | 特点 |
|---|---|---|
| (a) | 按面遍历、装配矩阵系数 | 多个面会往同一个单元上累加 |
| (b) | 边界面片的贡献 | 每种边界一个小循环 |
| (c) | 矩阵乘向量 | 只读邻居、只写自己 |
| (d) | 预条件和光滑(Gauss-Seidel、DIC、DILU) | 后一步要用前一步刚算出的值,称为递推 |

## 与论文的关系

这个方向决定论文的主贡献要自己做多少。

- 如果现有 DSL 能写出全部四类循环,主贡献就退化成"把 OP2 交给 agent",新意很小。
- 如果连装配都写不出,就得从头设计一门 DSL,工作量和论文性质都不同。
- 论文还设想了一个"底层出口":DSL 写不了的部分,允许 agent 退回手写 CUDA。这个出口有没有必要,也取决于本方向的答案。

调研的结果介于两者之间:前三类能写,第四类不能,所以出口确实需要;但出口应该长什么样,比原先设想的复杂。

## 主要发现

**一、装配、边界、矩阵乘向量,现有 DSL 都能写。**
OP2 的示例程序 Airfoil 里就有与 OpenFOAM 装配循环同构的写法:按边遍历,对两侧单元各累加一次;边界边单独成一个循环。MeshTaichi、Simit、Ebb 也都支持这种"间接累加写"。

**二、矩阵乘向量只能写成"按面累加"的形式。**
OpenFOAM v2606 的矩阵乘向量有两条路径。一条按面遍历、往两侧单元累加;另一条按单元遍历、把邻居的贡献收集到自己身上。后一条没有写冲突,更适合 GPU,但它需要"每个单元的邻居列表",而邻居数不固定。OP2 的映射要求每个元素对应固定个数的目标,没有找到表达变长邻居列表的办法。这是推断,OP2 的文档里没有正面或反面的说明。

**三、递推类循环,没有一个 DSL 能在语言内写出来。**
PyOP2、Simit、OP-PIC 都把求解交给外部库(PETSc 或 Eigen)。OP2 自己既没有矩阵类型,也没有求解器接口。

**四、OP2 的新旧两个翻译器,对"间接读写"的处理不同。**
间接读写是指通过映射去读并修改别的元素的数据,递推正属于这种情况。

- 旧翻译器直接报错,拒绝生成代码。
- 新翻译器的 Fortran 路径遇到它会自动改用着色:把互不冲突的元素分成若干"颜色",同一颜色并行执行。这相当于多色扫描,结果与 OpenFOAM 按固定顺序的串行递推不同,但没有数据竞争。
- 新翻译器的 C++ 路径不拒绝,也不自动保护。默认配置下它会生成有数据竞争的代码;只有手动改配置、关掉原子操作,才会按颜色执行。

所以"OP2 完全写不了递推"说得过头了。准确的说法是:它能写出多色版本的扫描,但写不出按固定顺序的串行递推,而且 C++ 路径需要使用者自己保证配置正确。

**五、官方 GPU 分支处理 DIC 的办法是换一个算法,而不是把原算法并行化。**
它新增了一个"近似 DIC"预条件器,头文件里写明是近似。原来的 DIC 要做一遍前向、一遍后向的代入,每一步都依赖上一步;近似版改成两遍互不依赖的并行收集。两者在数学上不等价,近似版会让求解需要的迭代次数发生变化,而官方没有给出变化多少。同一分支里原始的 DIC 没有任何 GPU 代码。

**六、OP2 能调的执行选项,新翻译器比旧的更适合我们。**
"用原子操作还是用着色来避免写冲突"在旧翻译器里是写死在脚本里的常量,在新翻译器里是可以按循环设置的配置项。分区大小、线程块大小、重排、数据布局也都可调。

## 对论文的影响

1. **循环级的描述方式可以直接借用 OP2 的抽象**,覆盖装配、边界和按面的矩阵乘向量。
2. **"按单元收集"应该做成一个可选的执行方式**,由工具负责生成邻居列表,而不是让 agent 自己写重排代码。
3. **底层出口确实需要,但它不只有"手写精确递推"一种形态。** 至少有四种做法:多色扫描、官方那样的两遍近似、调用外部库、手写精确实现。前两种会改变迭代次数,所以验收时必须比较达到同一残差所需的总时间,不能只看单次迭代的耗时。
4. **应以 OP2 的新翻译器为基础。** 但"遇到间接读写必须关掉原子操作"这条规则,要由我们自己的检查来保证。
5. **"把 OP2 原样交给 agent"不够。** 缺三样东西:按单元收集、递推的出口、对配置正确性的检查。

## 可信度

主会话重新核对过的:

- 旧翻译器拒绝间接读写的报错语句。
- 新翻译器 Fortran 路径自动着色、C++ 路径默认不保护的代码位置。
- OP2 的映射是定长的;OP2 里检索不到矩阵和求解器接口。
- 近似 DIC 的头文件描述和两遍收集的实现。
- 官方分支里原始 DIC 的源码与原版 v2606 完全相同。
- PyOP2 的文档提到 CUDA 后端,但当前代码里检索不到。
- Simit 的求解依赖 Eigen;Taichi 主仓库里有网格编译器和稀疏求解器的源码。

核对时纠正了底稿的两处错误:底稿说 OP2 拒绝间接读写,这只对旧翻译器成立;底稿说本地没有 Taichi 的网格编译器源码,实际上主仓库的快照里有。

没有核对、直接采用底稿说法的:Ebb、OP-PIC、MeshTaichi 的细节;各 DSL 自己报告的性能数字(除 OP2 的两组外)。

## 还没弄清的

- OP2 有没有表达变长邻居列表的推荐写法。
- 官方的近似 DIC 让迭代次数变化多少。没有公开数据,只能自己测。
- 官方分支里还有一种按进程着色的分布式 DIC 和 DILU,没有读。
- Simit 的 GPU 后端做了哪些变换;Taichi 网格编译器的分块机制。
- Liszt 没有本地代码,只有论文。

## 详细依据

下面各节给出上述发现的出处。标记含义:**已核验**指主会话重新打开源码或论文确认过;**代理所述**指来自调研底稿、带出处、但主会话没有逐条复核;**判断**指推论。

路径简写:`OP2/` 指本机 `/home/superxcx/code/DG/review/ref-code/OP2-Common`(提交 760ac45b0f32);`OF/` 指本机 OpenFOAM v2606 源码;`ecse/` 指 `ref-code/OpenFOAM-v2606-GPU-ecse`。
### 表达能力矩阵

| DSL | (a) 面装配 | (b) 边界面片 | (c) 矩阵向量乘 | (d) 递推 |
|---|---|---|---|---|
| OP2 | 能 | 能 | 按面累加:能;按单元变长收集:没有找到原语 | 旧翻译器:报错拒绝。新翻译器:可用着色表达多色扫描,不能表达按面序的串行递推 |
| PyOP2 | 能,经稀疏矩阵类型装配;只有 CPU | 能 | 交给 PETSc | 交给 PETSc |
| Simit | 能,语言原生的稀疏矩阵装配 | 能 | 语言内置的矩阵乘向量 | 交给 Eigen,只有 CPU |
| Ebb | 能 | 能 | 能 | 未能确认;语言规则排斥同一遍内的读改写 |
| MeshTaichi / Taichi | 能,默认原子操作 | 能(推断) | 能 | 语言内没有顺序更新原语;Taichi 另有稀疏直接求解器,GPU 上走 cuSPARSE |
| OP-PIC | 能(沿用 OP2 风格) | 能(推断) | 未能确认 | 交给 PETSc |

依据:

- **OP2 的 (a)(b)**:示例程序 Airfoil 的 `res_calc` 对边两侧单元各做一次累加写,`bres_calc` 对边界边单独成循环(`OP2/apps/c/airfoil/airfoil_plain/dp/airfoil.cpp:245-261`)。与 OpenFOAM 的 `negSumDiag` 面循环(`OF/src/OpenFOAM/matrices/lduMatrix/lduMatrix/lduMatrixOperations.C`)结构相同。代理所述。
- **OP2 旧翻译器拒绝间接读写**:`OP2/translator/c/op2_gen_cuda.py:143-147`,报错信息为 "Error: indirect OP_RW not supported by op2_gen_cuda code generator"。已核验。
- **OP2 新翻译器的处理**:`OP2/translator-v2/op2-translator/fortran/schemes.py:126-142`,遇到带映射且访问模式为读写的数据参数时设 `use_coloring = True` 并关闭原子操作。已核验。C++ 的 CUDA 路径(`cpp/schemes.py:73-119`)里没有看到同样的检查,它对间接读写生成什么代码**未能确认**。
- **OP2 没有矩阵或求解器接口**:在运行时头文件和源码里检索不到 PETSc、hypre、cuSPARSE 或矩阵类型。已核验(检索)。
- **OP2 的映射是定长的**:`OP2/op2/include/op_lib_core.h:153`(映射带一个固定的 `dim`)。已核验。"因此不能表达变长邻接收集"是判断;没有在 OP2 文档里找到正面或反面的说明。
- **PyOP2 的矩阵装配**:`ref-code/PyOP2/pyop2/types/mat.py:26-34`,底层调用 PETSc。代理所述。
- **PyOP2 的 GPU 后端**:文档 `doc/sphinx/source/backends.rst:13-16` 仍描述 CUDA 和 OpenCL 后端,但 `pyop2/` 源码目录里检索不到 CUDA。已核验。结论是"曾经有,现在的代码里没有";移除时间没有查。DSL 调研报告(05)里"检索不到 CUDA 代码"的说法成立,但应补上"文档显示曾有"。
- **Simit**:装配语法见 `ref-code/Simit/apps/fem/poisson_2D_triangles.sim:34-74`(代理所述);求解依赖 Eigen,`src/runtime.cpp:353-357` 的报错信息为 "Solvers require that Simit was built with Eigen."(已核验)。GPU 后端是否接管求解未能确认。
- **Ebb**:语言规则见 `ref-code/Ebb/docs/manual.md:287-295`。代理所述。
- **Taichi**:底稿说本地没有网格编译器源码,**这不对**。Taichi 主仓库快照里有 `taichi/ir/mesh.cpp`、`taichi/transforms/make_mesh_block_local.h`、`demote_mesh_statements.cpp`;只是 MeshTaichi 那个仓库只含示例。稀疏求解器在 `python/taichi/linalg/sparse_solver.py:22-37`,支持 LLT、LDLT、LU,CUDA 上调用 cuSPARSE。已核验(只看了文件存在和接口,没有读实现)。
- **OP-PIC**:README 把 PETSc 列为可选依赖,用于稀疏求解。代理所述。

### OpenFOAM 四类循环的实际形态

这一节决定了"能否表达"的参照物。

- **(a) 装配**:`negSumDiag` 是按面循环,对两侧单元的对角项做累加写。代理所述。
- **(b) 边界**:`gaussLaplacianScheme` 里按面片循环,耦合与非耦合面片走不同分支(`OF/src/finiteVolume/finiteVolume/laplacianSchemes/gaussLaplacianScheme/gaussLaplacianScheme.C`)。代理所述。
- **(c) 矩阵向量乘有两条路径**:有下三角 CSR 地址时按单元收集(只读邻居、只写自己,没有写冲突);否则按面累加。已核验(本会话早先读过 `lduMatrixATmul.C`,官方分支把按单元路径套进了并行算法)。
- **(d) 递推**:Gauss-Seidel 按单元序原地更新,后处理的单元读到前面已改的值;DIC 的构造和应用都是按面序的前向与后向递推(`OF/.../smoothers/GaussSeidel/GaussSeidelSmoother.C`、`OF/.../preconditioners/DICPreconditioner/DICPreconditioner.C`)。代理所述,与本会话早先读到的一致。

含义(判断):(c) 的"按单元收集"不是另一个算法,而是把面地址预先重排成按单元的邻接表。这正是"计划层"里重排与布局的一个真实实例。

### 官方 GPU 分支怎么处理 DIC

已核验,出处 `ecse/src/OpenFOAM/matrices/lduMatrix/preconditioners/aDICPreconditioner/`:

- 头文件描述为 "Approximated simplified diagonal-based incomplete LU preconditioner ... good for GPUs"(`aDICPreconditioner.H:35-38`)。
- 应用阶段是两遍并行收集:第一遍每个单元从"自己是邻居"的面读入 owner 侧的旧值;第二遍从"自己是 owner"的面读入第一遍更新后的值(`aDICPreconditioner.C:193-248`)。每遍写到临时数组再整体拷回。
- 构造阶段同样用收集并写到独立缓冲,注释说明原因是原子加 "not supported on GPUs"(`aDICPreconditioner.C:85-98`)。
- 同一分支里原始的 `DICPreconditioner.C` 没有任何并行或 GPU 路径(检索不到并行策略或开关)。

含义(判断):

- 它与原始 DIC 在数学上不等价。每遍内部用的是上一遍的值,更接近 Jacobi 式的内迭代。**它对迭代次数的影响没有任何数据**,本轮也没有做数值分析。
- 这说明"出口"有三种可能的形态:落到底层精确实现递推、调用外部稀疏库、换成可并行的近似算法。官方选了第三种。论文若主张 agent 应走第一种,需要说明为什么。
- 同一分支还有按进程着色的分布式 DIC/DILU(`processorColour.H`),没有读。

### 各 DSL 可调的执行计划参数

**OP2**(代理所述,除注明外):

| 参数 | 含义 | 怎么设 | 出处 |
|---|---|---|---|
| 分区大小 | 每个循环的小分区大小 | 编译期宏或命令行 | `OP2/translator/c/op2_gen_cuda.py:646-647`;`op2/src/core/op_lib_core.cpp:215-218` |
| 线程块大小 | CUDA 线程块 | 编译期宏或命令行 | `op2_gen_cuda.py:727-728`;`op_lib_core.cpp:206-210` |
| 着色分期方式 | 两层着色的几种分期 | 宏 | `op2/include/op_lib_core.h:118-121` |
| 原子操作还是着色 | 处理累加写冲突的方式 | **旧翻译器里是脚本内的常量**(`translator/c/op2_gen_cuda_simple.py:118`,`atomics=0`);**新翻译器里是目标配置项,CUDA 默认开**(`translator-v2/op2-translator/target.py:48`)。两处都已核验 | 同左 |
| 第二种着色 | 按全局着色重排 | 新翻译器的配置项 `color2`(`target.py:48`;模板 `resources/templates/cpp/cuda/loop_host.hpp.jinja:203-215`)。已核验 | 同左 |
| 重排 | 对指定映射做带宽缩减重排,应用代码显式调用 | `op_renumber` | `op_lib_core.h:409` |
| 布局转换 | 运行时把结构数组转成数组结构 | 命令行 | `op_lib_core.cpp:243-246` |

底稿称"原子还是着色是硬编码,agent 调不了"。**这只对旧翻译器成立**;新翻译器把它做成了配置项。

**其他 DSL**:MeshTaichi 的 README 称可以在不改计算代码的前提下尝试不同的局部化属性和内存排序,加载网格时显式声明要建哪些关系(`ref-code/MeshTaichi/README.md:9,32-36`);具体接口没有读到。Simit 的 GPU 后端目录里有循环切分、临时量局部化、kernel 融合几个文件,正文没有读。Ebb 和 OP-PIC 没有读到更细的调度参数。以上均为代理所述。

### 自报性能

| 来源 | 数字 | 条件 | 核验 |
|---|---|---|---|
| G34(OP2 局部性优化) | 相对此前的 OP2 实现快 1.1–1.75 倍 | P100、V100 | 已核验(摘要) |
| G48(OP2 循环融合) | 双融合改进 6.124%,单融合 2.19%;原文称 "small compared to the total execution time" | 分区大小 64 的最佳配置;硬件底稿记为 M2050,没有复核 | 数字已核验 |
| D07(Simit) | GPU 相对自己优化过的 CPU 版快 4–20 倍 | 硬件未读到 | 代理所述 |
| D08(MeshTaichi) | 相对已有网格数据结构和编译器快 1.4–6 倍 | 硬件未读到 | 代理所述 |

### 新翻译器 C++ 路径的补充核实

- C++ 的 CUDA 方案没有重载配置函数,用的是目标的默认配置,其中原子操作是开的(`OP2/translator-v2/op2-translator/cpp/schemes.py:73-119`;`scheme.py:38-39`;`target.py:48`)。已核验。
- 模板里,只有"累加写且开了原子操作"的参数走局部缓冲;其余间接参数(包括读写)直接取全局数据的指针(`OP2/translator-v2/resources/templates/cpp/cuda/loop_host.hpp.jinja:55-74`)。已核验。
- 开原子操作时整个集合在一次启动里并行执行(同一模板 `:341-364`);关掉后按颜色循环(`:371` 起)。已核验。
- 配置可按循环名覆盖:命令行 `-c` 选项接受 JSON,按正则匹配循环名(`__main__.py:57`;`scheme.py:41-47`)。已核验。
- OP2 自带的 C 语言示例里检索不到间接读写的用法。已核验。

调研代理的底稿原文在 `metadata/agent_reports/survey_d1_dsl_expressiveness_raw.md`。本报告没有附它,因为其中有上面提到的两处错误,详细依据已由主会话重写。
