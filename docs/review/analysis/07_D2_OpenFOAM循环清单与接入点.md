# D2 OpenFOAM 一个时间步里有哪些循环,生成的代码能接到哪里

日期:2026-11-20。

> **怎么读这份报告**:正文由主会话撰写,其中的结论除另有说明外,都重新对照原文或源码核验过。附录是调研代理(Sonnet 5.5)的底稿原文,用来查细节;底稿里没有在"可信度"一节列出的内容,没有逐条复核。整个调研只读论文和源码,没有编译或运行任何代码,性能数字都是原作者自己报告的。

## 调研问题

论文设想把 agent 生成的 GPU 代码做成动态库,挂进原来的 OpenFOAM 程序,并且能用一个开关在"原实现"和"新实现"之间切换,方便对照。要做到这一点,先得弄清三件事:

1. laplacianFoam 推进一个时间步,实际执行了哪些循环?
2. 已有的几个 GPU 移植(官方分支、AMD、SPUMA 等)对每类循环做了什么改动?
3. OpenFOAM 的哪些环节允许外部动态库替换,哪些不允许?

## 与论文的关系

这个方向决定系统怎么搭,也决定基线是谁。

- **接入方式。** 如果装配这一层不能从外部替换,就只能接管线性求解,数据每一步都要在主机和显卡之间来回搬,整体收益会很有限。
- **对照方式。** 论文要求"同一个程序、一个开关",需要确认 OpenFOAM 本身支持这种切换。
- **性能上限怎么估。** 要估算"这个算例最少需要读写多少数据",必须先有完整的循环清单。

## 主要发现

**一、一个时间步并不是"装配一次、求解一次"。**
laplacianFoam 为了处理网格不正交带来的误差,会在每个时间步里把装配和求解重复做几遍。官方的 flange 算例设的是修正 2 次,所以每步装配 3 次、求解 3 次。每一次装配内部也不只是一个面循环,还包含系数插值、完整的梯度计算、非正交修正和散度计算。

**二、装配这一层可以从外部整体替换,而且 OpenFOAM 原版自带一个先例。**
拉普拉斯项的离散格式是按名字在运行时选择的。在算例文件里把格式名从 `Gauss` 换成另一个名字,并在控制字典里加载对应的动态库,就完成了替换。

原版 v2606 的 `src/fused` 目录提供了一套名为 `fusedGauss` 的格式,配套教程 `pitzDaily_fused` 的运行脚本用同一份算例,先用 `Gauss` 跑一遍,再用 `fusedGauss` 跑一遍。这正是论文想要的"单开关对照",官方已经这样做了。

**三、这套"融合格式"不是 GPU 优化。**
它在 v2512 引入,发布说明写的目的是"避免大部分内存分配,并大幅简化面向卸载的按单元循环的实现"。它的隐式装配部分和标准格式结构相同,只是用就地运算代替了临时数组。更重要的是,官方 GPU 分支里这个库和原版一字不差,里面没有任何 GPU 代码。没有找到它的性能数据。

**四、线性求解这一层有三处可以替换。**
求解器、预条件器、光滑器各有一张按名字选择的表。petsc4Foam、OGL、AmgX4Foam 三个外挂库都是注册在求解器这张表里。

**五、外挂代码拿到的是"装配好之后"的方程。**
边界的贡献已经并进了对角项和右端项,原始的分块信息看不到了。另外,求解器对象每次求解都会重新创建,所以需要跨多次求解保留的东西(格式转换的结果、显卡上的数据副本、预条件器)必须由外挂库自己保存。现有的外挂库都是这样做的。

**六、有几段代码接不进去。**
方程两边相减、边界系数的合并、求解前的数据拷贝,都写在矩阵类内部,没有按名字选择的机制。时间导数项要另外换格式。因此,即使同时接管了装配和求解,两者之间仍有一段代码在主机上运行。

**七、原版的矩阵乘向量默认走"按面累加"的路径。**
"按单元收集"的路径只有在有人先请求了一份额外的地址数据之后才会启用。原版里没有任何地方发出这个请求;官方 GPU 分支里是新增的光滑器触发的。

**八、两篇移植论文里的数字要小心引用。**
官方论文报告的最高加速比是 18.1 倍,原文自己说明这主要来自卸载后多重网格的迭代次数不同。AMD 论文里的"带宽模型"只是两种硬件内存带宽的比值(预期 10.4 倍,实测约 10.3 倍),不能当作每个循环的性能下限。

## 对论文的影响

1. **系统可以完全建立在已有的替换机制上。** 装配走离散格式的选择,求解走求解器、预条件器、光滑器的选择,都不需要修改求解器主程序,也都能做单开关对照。
2. **融合格式要列为先例,但它不是 GPU 上的对手。** 它证明了"装配层可替换"和"单开关对照"是官方认可的做法;把融合后的装配搬上 GPU,目前还没有人做。
3. **"数据一直留在显卡上"需要两处替换配合。** 中间那段接不进去的主机代码会不会导致数据来回迁移,目前没有任何数据。这是搭系统之前最该先验证的一点。
4. **估算访存下限要用完整的循环清单**(见附录 §2),不能只按四类循环粗估。
5. **引用别人的加速比时要说明口径。** 特别是官方论文的 18.1 倍。

## 可信度

主会话重新核对过的:

| 结论 | 核对方式 |
|---|---|
| flange 算例每步修正 2 次,用共轭梯度加 DIC | 读算例的 `fvSolution` |
| 原版自带融合格式库和对照教程 | 读 `src/fused/finiteVolume/` 和教程的运行脚本 |
| 融合格式的定位 | v2512 发布说明原文;头文件说明为 "Variant of GaussLaplacian that avoids intermediate fields" |
| 官方 GPU 分支里融合格式库与原版相同 | 逐目录比较,无差异 |
| 矩阵乘向量的两条路径及其触发条件 | `lduMatrixATmul.C:76`;在原版和官方分支里分别检索调用者 |
| 官方分支里一处宏的拼写错误 | `fvMatrix.C:352` 写成 `FOAM_OFFLAOD`,全库仅此一处,这段代码因此不会启用 |
| 18.1 倍含迭代次数差异 | 官方论文原文:"it is mainly due to a different number of iterations in the GAMG solver" |

没有核对、直接采用底稿说法的:循环清单里每一行的文件位置和执行次数;各家移植的逐项对照;外挂代码能拿到和拿不到的数据清单;AMD 分支的 DILU 是一种近似(调研代理自己说明这只是它的读法)。

## 还没弄清的

- 中间那段主机代码对"数据留在显卡上"的实际影响。
- 融合格式的性能效果。
- NeoN 的论文、SPUMA 的文档、zeptoFOAM 的示例求解器没有读。
- AMD 的 OpenMP 分支快照里找不到卸载到显卡的代码。

## 附录:调研底稿原文

以下是调研代理的底稿,未经改写,只把标题降了一级。文中的"§n"指底稿自己的节号;`SRC/` 指本机 OpenFOAM v2606 的 `src/`。

### 0. 约定

- **证据等级**:A = 读了原文正文或源码;B = 只读了摘要、README、网页;C = 凭记忆。未标者为 A。
- **出处写法**:
  - 源码:`路径:行号`。`SRC` = `/home/superxcx/code/OpenFoam/OF-2606/OpenFOAM-v2606/src`(原始 v2606);`ECSE` = `ref-code/OpenFOAM-v2606-GPU-ecse/src`;`HMM` = `ref-code/OpenFOAM_HMM/src`;`UNITO` = `ref-code/OpenFOAM-stdpar-unito/src`;`SPUMA` = `ref-code/SPUMA/src`。
  - 论文:`编号 p.页码`(页码为 PDF 页序,用 pdftotext 逐页定位,不一定等于期刊印刷页码)+ 原文引文。
- **标签**:【事实】= 直接来自源码或论文;【推断】= 我的判断,依据写在旁边。
- 没有编译、没有运行任何求解器或下载来的代码,没有任何本地性能数据。所有性能数字是作者自报。
- 假设(影响字节数):`WM_PRECISION_OPTION=DP`、`WM_LABEL_SIZE=32`(`OpenFOAM-v2606/etc/bashrc:75,79`),即 scalar = 8 B,label = 4 B,vector = 24 B。
- 记号:nC = 单元数,nF = 内部面数,nB = 边界面总数。

### 1. 先给结论(摘要)

1. 【事实】laplacianFoam 的一个时间步不是"一次装配加一次求解"。`simple.correctNonOrthogonal()` 在循环里返回 `nNonOrthCorr+1` 次 true(`SRC/finiteVolume/cfdTools/general/solutionControl/solutionControl/solutionControlI.H:78-100`),所以装配和求解各执行 `nNonOrthogonalCorrectors+1` 次。官方 flange 算例取 2(`tutorials/basic/laplacianFoam/flange/system/fvSolution`),即**每步装配 3 次、求解 3 次**。
2. 【事实】装配这一层(面循环装配、边界面片贡献、非正交修正)用的"循环"远多于清单直觉:一次 `fvm::laplacian` 内部含 1 次 γ 插值、1 次 `negSumDiag` 散射、1 次完整的 Gauss 梯度(含面插值、面散射、边界散射、边界修正)、1 次非正交点积插值、1 次面通量散度(又一个面散射)。清单见 §2。
3. 【事实】装配层有运行时选择表可以整体替换:`laplacianScheme` 的 `Istream` 构造表(`laplacianScheme.H:100-107`),在 `fvSchemes` 里写 `laplacian(DT,T) <名字> linear corrected;` 即可切换,名字在 `controlDict` 的 `libs` 加载的动态库里用 `makeFvLaplacianScheme` 注册。**v2606 自带先例**:`src/fused` 库的 `fusedGauss`,教程 `pitzDaily_fused` 用同一个 `fvSchemes` 模板在 `Gauss` 和 `fusedGauss` 之间切换并两个都跑(`tutorials/incompressible/simpleFoam/pitzDaily_fused/Allrun:11-25`、`system/controlDict:17`)。
4. 【事实】求解层有三张选择表:`lduMatrix::solver`(sym/asym)、`lduMatrix::preconditioner`(sym/asym)、`lduMatrix::smoother`(sym/asym)(`SRC/OpenFOAM/matrices/lduMatrix/lduMatrix/lduMatrix.H:184,207,374,397,523,535`)。外挂插件(petsc4Foam、OGL、AmgX4Foam)都是注册进 `lduMatrix::solver` 表。插件拿到的是**已装配完毕**的系统(边界对角和边界源已并入 diag 和 source,见 §4)。
5. 【事实】"递推型"循环(DIC、DILU、GaussSeidel)在所有已读的 GPU 移植里都没有被如实并行化:ECSE 和 SPUMA 保留原 DIC 在主机上跑并另加近似版 aDIC/aDILU;AMD 的 HMM 把 DILU 改成了非递推的近似;RapidCFD 直接用 AINV 顶替 DIC;stdpar-unito 只做对角预条件。官方发布说明明说不要用 DIC/DILU/GaussSeidel。细节见 §3.3 和 §5。
6. 【事实】G03 的 0.5–18× 差异,论文自己给出的原因:内存管理方式(NVIDIA 默认池、调大的池、Umpire)、线性求解器类型(PCG 对 GAMG)、GAMG 在 offload 后因聚合不同而迭代数不同、边界面片多造成小 kernel、湍流模型未全部 offload、MI300A 上原因不明。详见 §5.1。

### 2. 循环清单表(laplacianFoam,Euler ddt,Gauss linear corrected,PCG+DIC)

配置依据:`tutorials/basic/laplacianFoam/flange/system/{fvSchemes,fvSolution}`(`ddtSchemes Euler`;`grad(T) Gauss linear`;`laplacian(DT,T) Gauss linear corrected`;`T: solver PCG; preconditioner DIC; tolerance 1e-6; relTol 0`;`nNonOrthogonalCorrectors 2`)。边界:`patch1/patch3 zeroGradient`,`patch2/patch4 fixedValue`(`flange/0.orig/T`)。这是一个例子配置,不等于论文最终算例。

访问模式缩写:**D** = 直接(下标与循环变量相同);**G** = 间接读(gather);**S+** = 间接累加写(scatter-add,并行需要原子或改写为 cell 循环);**REC** = 递推(迭代之间有数据依赖);**RED** = 全局归约。

#### 2.1 时间步框架

| # | 循环/操作 | 位置 | 遍历集合 | 读 | 写 | 模式 | 每步次数 |
|---|---|---|---|---|---|---|---|
| T0 | `T.oldTime() = T` | `SRC/OpenFOAM/fields/GeometricFields/GeometricField/GeometricField.C:925-961`(由首次非 const 访问触发,条件 `timeIndex_ != time().timeIndex()`) | 单元 + 边界 | T | T_0 | D | 1 |
| — | 时间循环 | `applications/solvers/basic/laplacianFoam/laplacianFoam.C:85` | — | — | — | — | — |
| — | 非正交修正内循环 | `laplacianFoam.C:89`;计数 `solutionControlI.H:78-100` | — | — | — | — | nNonOrth+1(flange: 3) |
| W | `write.H`:`fvc::grad(T)` 等 | `laplacianFoam/write.H:1-58` | 单元 | T | gradT 等 | S+(梯度) | 仅写盘步 |

【推断】T0 的触发依据:`storeOldTimes()`(GeometricField.C:925)只在 `field0Ptr_` 存在且时间索引变化时复制;`primitiveFieldRef()`(同文件 :885-896)会调用它。具体由 `fvMatrix::solveSegregated` 里 `psi.primitiveFieldRef()`(`fvMatrixSolve.C:237`)触发,我没有逐步追踪调用栈。

#### 2.2 一次非正交修正内的"装配"(每步执行 nNonOrth+1 次)

`fvScalarMatrix TEqn(fvm::ddt(T) - fvm::laplacian(DT,T) == fvOptions(T))`(`laplacianFoam.C:91-96`)。

| # | 循环 | 位置 | 遍历集合 | 读 | 写 | 模式 |
|---|---|---|---|---|---|---|
| A0 | 3 个 `fvMatrix` 构造(ddt、laplacian、fvOptions(T)):source 清零、各面片 internalCoeffs/boundaryCoeffs 清零、`boundaryFieldRef().updateCoeffs()` | `SRC/finiteVolume/fvMatrices/fvMatrix/fvMatrix.C:356-396` | 单元;各面片 | — | source,coeffs | D;每面片一个小循环 |
| A1 | ddt:`diag = rDeltaT*Vsc`;`source = rDeltaT*T0*Vsc` | `SRC/finiteVolume/finiteVolume/ddtSchemes/EulerDdtScheme/EulerDdtScheme.C:383,391` | 单元 | V,T0 | diag,source | D |
| A2 | γ 线性插值到面:`interpolate(gamma)` → `dotInterpolate(geometricOneField, vf, lambdas)` | `SRC/finiteVolume/finiteVolume/laplacianSchemes/laplacianScheme/laplacianScheme.C:93`;`…/surfaceInterpolationScheme/surfaceInterpolationScheme.C:265-271`(`sfi[fi] = Sfi[fi] & (lambda[fi]*(vfi[P[fi]] - vfi[N[fi]]) + vfi[N[fi]])`) | 内部面 | DT[P],DT[N],λ | γ_f | **G** |
| A2b | 同上边界部分:`sfbf[pi] = …boundaryField()[pi]`(非耦合面片拷贝) | 同文件 :275-300 | 各面片 | DT 边界值 | γ_f 边界 | D |
| A3 | `gammaMagSf = gamma*mesh.magSf()` | `SRC/finiteVolume/finiteVolume/laplacianSchemes/gaussLaplacianScheme/gaussLaplacianSchemes.C:47-50` | 内部面+边界面 | γ_f,magSf | gammaMagSf | D |
| A4 | `fvm.upper() = deltaCoeffs*gammaMagSf`(`deltaCoeffs` = 缓存的 `nonOrthDeltaCoeffs`,`correctedSnGrad.H:113`) | `…/gaussLaplacianScheme/gaussLaplacianScheme.C:65` | 内部面 | deltaCoeffs,gammaMagSf | upper | D |
| A5 | `fvm.negSumDiag()`:`Diag[l[face]] -= Lower[face]; Diag[u[face]] -= Upper[face]` | `SRC/OpenFOAM/matrices/lduMatrix/lduMatrix/lduMatrixOperations.C:53-69`(循环 :63-67);调用 `gaussLaplacianScheme.C:66` | 内部面 | upper(=lower),l,u | diag | **S+** |
| A6 | 边界面片系数:`internalCoeffs = pGamma*gradientInternalCoeffs()`;`boundaryCoeffs = -pGamma*gradientBoundaryCoeffs()`;fixedValue 的两个系数函数各自再生成一个临时场(`-one*deltaCoeffs`、`deltaCoeffs*(*this)`) | `gaussLaplacianScheme.C:68-87`;`SRC/finiteVolume/fields/fvPatchFields/basic/fixedValue/fixedValueFvPatchField.txx:143-154` | **每个面片** 4 个以上小循环 | pGamma,patch deltaCoeffs,面片值 | internalCoeffs,boundaryCoeffs | D |
| A7 | 非正交修正(1):T 线性插值到面 | `gaussGrad.C:122-137` 调 `interpolate`;循环同 A2 | 内部面 | T[P],T[N],λ | ssf | **G** |
| A8 | Gauss 梯度,内部面散射:`igGrad[owner] += Sf*ssf; igGrad[nei] -= Sf*ssf`(vector) | `SRC/finiteVolume/finiteVolume/gradSchemes/gaussGrad/gaussGrad.C:81-87` | 内部面 | Sf,ssf,own,nei | igGrad | **S+** |
| A9 | Gauss 梯度,边界散射:`igGrad[pFaceCells[facei]] += pSf*pssf` | `gaussGrad.C:89-102` | 每个面片 | pSf,pssf,faceCells | igGrad | **S+**(同一单元可有多个边界面,需原子) |
| A10 | `igGrad /= mesh.V()`;`gGrad.correctBoundaryConditions()` | `gaussGrad.C:104-106` | 单元;面片 | grad,V | grad | D |
| A11 | 梯度边界修正:`gGradbf += n*(snGrad() - (n & gGradbf))`,`n = Sf/magSf`(临时场) | `gaussGrad.C:205-230`(`correctBoundaryConditions`) | 每个面片 | Sf,magSf,patch snGrad,梯度边界值 | 梯度边界值 | D;每面片多个小循环 |
| A12 | 非正交修正(2):`dotInterpolate(nonOrthCorrectionVectors, grad)`:`sfi = corrVec & (λ(gP − gN) + gN)` | `SRC/finiteVolume/finiteVolume/snGradSchemes/correctedSnGrad/correctedSnGrad.C:46-56`;循环 `surfaceInterpolationScheme.C:265-271` | 内部面 | corrVec(vector),grad[P],grad[N],λ | corr | **G** |
| A13 | `gammaMagSf*correction(vf)`(面乘) | `gaussLaplacianSchemes.C:81-86` | 内部面+边界面 | gammaMagSf,corr | 通量 | D |
| A14 | `fvc::div` → `surfaceIntegrate`:`ivf[owner] += issf; ivf[nei] -= issf` | `SRC/finiteVolume/finiteVolume/fvc/fvcSurfaceIntegrate.C:58-62` | 内部面 | 通量,own,nei | ivf | **S+** |
| A15 | 同上,边界:`ivf[pFaceCells] += pssf` | `fvcSurfaceIntegrate.C:64-75` | 每个面片 | pssf,faceCells | ivf | **S+** |
| A16 | `ivf /= Vsc`;结果场 `correctBoundaryConditions()` | `fvcSurfaceIntegrate.C:77,109-110` | 单元;面片 | ivf,V | ivf | D |
| A17 | `fvm.source() -= mesh.V()*div(...)` | `gaussLaplacianSchemes.C:81-86` | 单元 | V,div,source | source | D |
| A18 | `ddt - laplacian`:tmp−tmp 复用左矩阵,`lduMatrix::operator-=`(`diag -=`;左为对角矩阵时 `upper() = -A.upper()`)、`source_ -=`、`internalCoeffs_ -=`、`boundaryCoeffs_ -=` | `SRC/finiteVolume/fvMatrices/fvMatrix/fvMatrix.C:1639-1665`;`SRC/OpenFOAM/matrices/lduMatrix/lduMatrix/lduMatrixOperations.C:227-296`(`operator-=`) | 单元;内部面;面片 | 两个矩阵的 diag/upper/source/coeffs | 左矩阵 | D |
| A19 | `== fvOptions(T)`:再 `-=` 一个空矩阵(lduMatrix 部分不做事,source 与 coeffs 仍逐元素减) | `fvMatrix.C:2018-2060`、`fvMatrix.C:1639-1665` | 单元;面片 | 空矩阵 | 左矩阵 | D |
| A20 | `fvOptions.constrain(TEqn)`、`fvOptions.correct(T)` | `laplacianFoam.C:98,100` | 无 fvOptions 时空操作 | — | — | — |

【推断】A18 中左矩阵的存储复用:`operator-(tmp,tmp)` 用 `tmp<fvMatrix> tC(tA.ptr())` 复用 A 的存储是对 `operator-(const tmp&)` 单目版本(fvMatrix.C:2203-2211)的读法;双目版本的具体路径我只读到 `fvMatrix.C:2425-2445` 的 `(A,B)` 版本(复制 A 再 `-=`)。两种路径的拷贝次数不同,我没有精确定位 `(tmp,tmp)` 版本,因此 A18 的读写量按下界(不含复制)估计。

#### 2.3 一次非正交修正内的"求解"(每步 nNonOrth+1 次;`TEqn.solve()` → `fvMesh::solve` → `solveSegregatedOrCoupled` → `solveSegregated`)

调用链:`fvMatrixSolve.C:355-358` → `fvMatrix::solve(dict)` `:323-329` → `fvMesh::solve` (`SRC/finiteVolume/fvMesh/fvMesh.C:580-586`) → `solveSegregatedOrCoupled` `fvMatrixSolve.C:61-107` → `solveSegregated` `:111-246`。

| # | 循环 | 位置 | 遍历集合 | 读 | 写 | 模式 | 备注 |
|---|---|---|---|---|---|---|---|
| S1 | `scalarField saveDiag(diag())` | `fvMatrixSolve.C:147` | 单元 | diag | 拷贝 | D | |
| S2 | `Field<Type> source(source_)` | `:149` | 单元 | source | 拷贝 | D | |
| S3 | `addBoundarySource(source)`:`source[addr[facei]] += pbc[facei]` | `:154` → `fvMatrix.C:175-220`(非耦合 :195-202,循环 :62-65) | 每个面片 | boundaryCoeffs,faceCells | source | **S+** | 耦合面片 `:204-216` 另有 `patchNeighbourField` 逐面循环 |
| S4 | `psiCmpt = psi.component(cmpt)` | `:167` | 单元 | psi | 拷贝 | D | 标量场也走分量拷贝 |
| S5 | `addBoundaryDiag(diag(), cmpt)`:原地改 diag | `:168` → `fvMatrix.C:122-147` | 每个面片 | internalCoeffs,faceCells | diag | **S+** | 求解后 `:238` 用 saveDiag 恢复 |
| S6 | `sourceCmpt`、`bouCoeffsCmpt`、`intCoeffsCmpt` 拷贝 | `:170-180` | 单元;各面片 | source,coeffs | 拷贝 | D | |
| S7 | `initMatrixInterfaces` + `updateMatrixInterfaces`(耦合面片的显式部分) | `:188-214`;`SRC/OpenFOAM/matrices/lduMatrix/lduMatrix/lduMatrixUpdateMatrixInterfaces.C:30-200` | 耦合面片 | psi,耦合系数 | source | 面片级;串行无 | 单进程算例无耦合面片 |
| S8 | `lduMatrix::solver::New(...)->solve(psiCmpt, sourceCmpt, cmpt)` | `:219-227` | — | — | — | — | **每个分量每次求解都新建求解器对象** |
| S9 | 求解后 `psi.primitiveFieldRef().replace(cmpt, psiCmpt)`;`diag() = saveDiag` | `:237-238` | 单元 | psiCmpt,saveDiag | psi,diag | D | |
| S10 | `psi.correctBoundaryConditions()` | `:241` | 每个面片 | T 内部值 | T 边界值 | zeroGradient 为 gather 拷贝;fixedValue 空 | |

#### 2.4 PCG 内部(`SRC/OpenFOAM/matrices/lduMatrix/solvers/PCG/PCG.C:69-217`)

每次求解的 setup 部分执行 1 次,迭代部分执行 nIter 次(与算例和容差相关,我没有运行,无数据)。

| # | 循环 | 位置 | 遍历集合 | 读 | 写 | 模式 | 次数 |
|---|---|---|---|---|---|---|---|
| P1 | `matrix_.Amul(wA, psi,…)`(初始 A·psi) | `PCG.C:97` → `SRC/OpenFOAM/matrices/lduMatrix/lduMatrix/lduMatrixATmul.C:37-152` | 单元;内部面 | diag,upper,lower,l,u,psi | wA | 默认:`ApsiPtr[u] += lower*psi[l]; ApsiPtr[l] += upper*psi[u]`(`:132-136`)= **S+**;有 `lowerCSR` 时走 cell 循环(`:76-121`)= **G** | setup 1 次 |
| P2 | `rA = source - wA` | `PCG.C:100` | 单元 | source,wA | rA | D | 1 |
| P3 | `normFactor`:`sumA`(单元清零后面散射 + 耦合面片),`tmpField *= gAverage(psi)`,`gSum(mag(Apsi-tmp)+mag(source-tmp))` | `PCG.C:111` → `lduMatrixSolver.C:235-274`;`sumA` `lduMatrixATmul.C:219-265` | 单元;内部面 | diag,upper,lower,l,u,psi,Apsi,source | tmpField | **S+** + **RED** | 1 |
| P4 | `gSumMag(rA)` | `PCG.C:119-121` | 单元 | rA | — | **RED** | 1 |
| P5 | 构造预条件器 `preconditioner::New`,DIC 构造 = 拷贝 diag + `calcReciprocalD` | `PCG.C:132-138`;`SRC/OpenFOAM/matrices/lduMatrix/preconditioners/DICPreconditioner/DICPreconditioner.C:46-91`(面循环 :78-81 `rD[u] -= upper²/rD[l]`,单元循环 :87-90) | 内部面;单元 | diag,upper,l,u | rD | **REC**(rD[u] 依赖 rD[l] 已更新,依赖面序) | 每次求解 1 |
| P6 | `precondition`:`wA = rD*rA` | `DICPreconditioner.C:116-119` | 单元 | rD,rA | wA | D | nIter |
| P7 | 前向扫:`wA[u] -= rD[u]*upper*wA[l]` | `DICPreconditioner.C:121-124` | 内部面(正序) | rD,upper,l,u,wA | wA | **REC** | nIter |
| P8 | 后向扫:`wA[l] -= rD[l]*upper*wA[u]` | `DICPreconditioner.C:126-129` | 内部面(逆序) | 同上 | wA | **REC** | nIter |
| P9 | `wArA = gSumProd(wA, rA)` | `PCG.C:151` | 单元 | wA,rA | — | **RED** | nIter |
| P10 | `pA = wA + beta*pA`(首次迭代 `pA = wA`) | `PCG.C:153-168` | 单元 | wA,pA | pA | D | nIter |
| P11 | `Amul(wA, pA)` | `PCG.C:172` | 同 P1 | 同 P1 | wA | 同 P1 | nIter |
| P12 | `wApA = gSumProd(wA, pA)` | `PCG.C:174` | 单元 | wA,pA | — | **RED** | nIter |
| P13 | `psi += alpha*pA; rA -= alpha*wA` | `PCG.C:184-188` | 单元 | psi,pA,rA,wA | psi,rA | D | nIter |
| P14 | `finalResidual = gSumMag(rA)/normFactor` | `PCG.C:190-192` | 单元 | rA | — | **RED** | nIter |

每次迭代的 **RED** 有 3 个(P9、P12、P14),每个在 MPI 下是一次全局 allreduce;GPU 上是一次 device→host 标量回传(推断:`gSumProd` 返回主机标量,`PCG.C:151,174,190` 用其结果做主机侧控制流)。

#### 2.5 其他预条件/光滑选项(laplacianFoam 可选,表中不计入基线)

| 选项 | 位置 | 模式 |
|---|---|---|
| diagonal 预条件 | `SRC/OpenFOAM/matrices/lduMatrix/preconditioners/diagonalPreconditioner/diagonalPreconditioner.C:48-89` | D(构造一个单元循环,应用一个单元循环) |
| DILU | `…/DILUPreconditioner/DILUPreconditioner.C:64-136`(`calcReciprocalD` :79-82;`precondition` :120-135) | **REC**,非对称矩阵用 lower 和 upper |
| GaussSeidel 光滑 | `…/smoothers/GaussSeidel/GaussSeidelSmoother.C:71-175`(每扫:`bPrime = source`、耦合面片更新、逐单元 `psii -= upper*psi[u]` 再 `bPrime[u] -= lower*psii`,:148-173) | **REC**(单元顺序 + 对 owner 起点 `ownerStartAddr`) |

### 3. 各家移植对照

#### 3.1 各家移植对象和范围(先说"是什么")

| 项目 | 快照/论文 | 技术路线 | 对原二进制的关系 |
|---|---|---|---|
| 官方 ecse(gpuFOAM) | `ref-code/OpenFOAM-v2606-GPU-ecse`(gitlab `openfoam/gpu/openfoam-ecse`,分支 feature-gpu,提交 559823f7d1b8,2026-10-15);论文 G03 | C++17 `std::execution::par_unseq`,nvc++ `-stdpar=gpu -gpu=cc90,mem:unified,managed -DFOAM_OFFLOAD`(`ECSE/../wmake/rules/General/Nvidia-gpu/c++:6`) | 同一源码树,新增 `linux64Nvidia-gpu` 构架,编译期开关(`FOAM_OFFLOAD`) |
| AMD OpenMP(HMM) | `ref-code/OpenFOAM_HMM`(`suyash/hmm`,2024-12-20);G05(ISC'24);G04(ISC'26) | OpenMP `target teams distribute parallel for if(n>CUTOFF)` + `requires unified_shared_memory` + Umpire 池;`-DUSE_OMP -DWITH_CSR`(`HMM/../wmake/rules/linux64Clang/c++Opt:3`) | 同一源码树,编译期开关 |
| `ref-code/openfoam-openmp` | gitlab `openfoam/gpu/openfoam-openmp` master 2024-11-20 | 【事实】全树只有 2 个文件含 `#pragma omp`(`MappedFileFilterFieldTemplates.C` 和测试程序 `Test-openmp.cpp`),**没有 `omp target` 代码**;无法作为 AMD 移植的代码依据 | — |
| SPUMA | `ref-code/SPUMA`(基于 v2412);G01 | 自建 `executor` 抽象(`SPUMA/OpenFOAM/device/executor/`:`cudaExecutor.cu`、`hipExecutor.hip`、`cpuExecutor.H`),lambda + `exec.parallelFor`,原子用 `foamAtomic::AtomicAdd`;三种内存池 | 同一源码树,编译期 |
| stdpar-unito | `ref-code/OpenFOAM-stdpar-unito`(`of-stdpar`,基于 v2412);G02 | `std::execution::par`,只对 `OpenFOAM`、`finiteVolume`、`fvOption` 三个库加 `-stdpar=gpu -gpu=managed`(`README_STDPAR.md`) | 同一源码树 |
| NeoN / NeoFOAM | `ref-code/NeoN`、`ref-code/NeoFOAM` | Kokkos + Ginkgo,新代码库,自带 DSL(`dsl/`)和 CSR 稀疏格式;NeoFOAM 提供 OpenFOAM 与 NeoN 之间的网格和场拷贝(`NeoFOAM/README.md` "Structure") | **不是**原二进制;是独立可执行程序(如 `neoIcoFoam`) |
| zeptoFOAM | `ref-code/zeptoFOAM`(GitHub 镜像,2025-03) | 重构 `OpenFOAM` 和 `finiteVolume` 两个库为并行的 `device*` 类层次,CUDA,原子用 `atomicAdd` | 插件库,有独立的 `deviceLaplacianFoam` 等求解器,不是原求解器二进制 |
| RapidCFD | `ref-code/RapidCFD` | Thrust/CUDA 全移植,基于 Foundation 旧版 | 独立 fork |
| gpuFoam-vtt | README | 【事实】只有 `gpu_chemistry`(README "Overview"),与 laplacianFoam 无关,略 | — |
| petsc4Foam / OGL / AmgX4Foam | 见 §4 | 外挂线性求解器 | 动态库,同一二进制 |

#### 3.2 对照表:行 = 循环类别,列 = 各家(单元格 = 做了什么变换,带出处)

说明:ECSE 列的"在 laplacianFoam 默认配置下是否被覆盖"我是对照 §2 的清单逐项核对源码得到的。HMM 列是 `ref-code/OpenFOAM_HMM` 这个 2024-12 快照的状态;G04(ISC'26)描述的是之后的演进,其中面→单元变换等已进入 ECSE 线。

| 循环类别 | 官方 ecse(`FOAM_OFFLOAD`) | AMD OpenMP(HMM 快照;G04 论文) | SPUMA | stdpar-unito | NeoN |
|---|---|---|---|---|---|
| 逐元素场代数(A1、A3、A4、A13、A17、P2、P6、P10、P13) | `FieldM.H` 的 `TFOR_ALL_*` 宏在 `FOAM_OFFLOAD` 下改为 `apply_policy` + `std::for_each(par_unseq)`(`ECSE/OpenFOAM/fields/Fields/Field/FieldM.H:160-215` 等,开关 :39-43);`UList::fill_uniform`、`deepCopy` 同理(`containers/Lists/List/UListI.H:38-51,85-136`);线程阈值 `use_offload(n)`:n≥1000(`containers/Lists/policy/ListPolicy.H:163-166`) | `FieldM.H` 里 18 处 `omp target`(`HMM/OpenFOAM/fields/Fields/Field/FieldM.H`);`if(n>TARGET_CUT_OFF)` 阈值(默认 10000,`HMM/.../lduMatrixATmul.C:60-62`);G04 另用表达式模板融合并把内部场与全部边界面片合成一个 kernel(MCI,G04 p.6-7) | 每个 for 循环改为 `exec.parallelFor(lambda,n)`(`SPUMA/OpenFOAM/matrices/lduMatrix/preconditioners/aDICPreconditioner/aDICPreconditioner.C:60-66` 为例) | `FieldM.H` 宏改为 `std::for_each(std::execution::par, iota…)`(G02 p.14 Listing 12);`std::fill_n(par…)`(G02 p.10 Listing 6) | Kokkos `parallelFor`(`NeoN/src/finiteVolume/cellCentred/operators/gaussGreenLaplacian.cpp:47-83`) |
| 面→单元 间接读(A2、A7、A12) | 面循环本身无写冲突,只加 `apply_policy`(`ECSE/finiteVolume/interpolation/surfaceInterpolation/surfaceInterpolationScheme/surfaceInterpolationScheme.C:169-185,277-295`;snGrad `snGradScheme.C:128-143`) | 面循环加 omp target(未逐文件核对插值文件) | `exec.parallelFor`(未逐文件核对) | 插值循环改 `for_each(par)`(G02 p.9 Listing 3,4) | 面循环(未核对插值) |
| 面循环累加型间接写,装配 `negSumDiag`(A5) | 改为按单元归约:用 `ownerStartAddr`、`losortStartAddr`、`losortAddr` 对每个单元遍历其 owner 面和 neighbour 面,无原子(`ECSE/OpenFOAM/matrices/lduMatrix/lduMatrix/lduMatrixOperations.C:51-68,86-103` 调 `matrixOperation`,定义见 `lduAddressingFunctors.H:55-190`) | omp target + `atomicAccumulator`(HMM `lduMatrixOperations.C` 6 处 omp target;面散射仍用原子,见 `HMM/finiteVolume/finiteVolume/fvc/fvcSurfaceIntegrate.C:70-77`) | 原子 `foamAtomic::AtomicAdd`(`SPUMA/.../lduMatrixATmul.C` 面循环 `LambdaOffDiag`) | 【事实】`negSumDiag` 在 `UNITO/OpenFOAM/matrices/lduMatrix/lduMatrix/lduMatrixOperations.C:68` 处用 `for_each(par)`;具体是否用 owner/neighbour 重排,未逐行核对 | 默认 `FaceBasedIterator`:内部面循环,对角用 `Kokkos::atomic_sub`;另有 `CellBasedIterator` 按单元写(`gaussGreenLaplacian.cpp:356-384` 和 `:387-423`;选择 `:490-515`) |
| 面循环累加型间接写,梯度/散度(A8、A9、A14、A15) | 同上的 cell 归约:`cellReduceFunctor`、`patchCellReduceFunctor`,边界面片用新增的 `lduAddressing::patchSortCells/patchSortAddr/patchSortStartAddr`(`ECSE/finiteVolume/finiteVolume/gradSchemes/gaussGrad/gaussGrad.C:82-131,150-190`;`fvcSurfaceIntegrate.C:55-99,117-153`;`lduAddressing.C:33-192`) | 快照中用 `atomicAccumulator`(`HMM/.../gaussGrad.C:129-137,255-263,288-291`);G04 的"面→单元循环变换"把它们改为单元循环,"约 20% 提升"(G04 p.9 Code Snippet 10 和 p.10) | 原子(G01 p.24 称梯度核含大量原子:"a kernel containing several atomic operations") | 按 RapidCFD 的做法重排 owner/neighbour 列表为"列表的列表"(`ownerStart/ownerList/neighbourStart/neighbourList`),梯度循环改 cell 循环(G02 p.11-13 Listing 8,10) | 面循环 + `Kokkos::atomic_add/sub`(显式 Laplacian:`gaussGreenLaplacian.cpp:47-76`) |
| 边界面片贡献(A0、A6、A9、A11、S3、S5) | 每面片一个小 kernel(官方说明"no patch fusing, so every patch is handled separately",`M02_openfoam_com_node_684.html` "Results");`fvMatrix::addBoundaryDiag/Source` 用 `patchSortCells` 排序后归约(`ECSE/finiteVolume/fvMatrices/fvMatrix/fvMatrix.C:53-100,150-199,265-301,334-351`);**耦合面片分支有拼写错误** `#ifdef FOAM_OFFLAOD`(`fvMatrix.C:352`),所以该分支实际走原串行路径 | G04:内部场 + 所有非耦合面片合成一个 kernel(MCI,每个线程二分查找所属容器),或网格预处理合并同类面片(G04 p.6-7) | SPUMA 未逐文件核对边界处理 | `facePatchIndex/facePatchStart` 按面片重排,面片内按单元并行(G02 p.13-14) | 全部面片并成一个 `nBoundaryFaces` 循环,`Kokkos::atomic_sub`(`gaussGreenLaplacian.cpp:138-197`) |
| 矩阵向量乘 Amul(P1、P11) | 默认路径:`std::transform` + `matrixMultiplyFunctor<3>`,每单元用 `ownStart/losortStart/losort` 收集 owner 侧和 neighbour 侧,展开 3(`ECSE/.../lduMatrixATmul.C:51-139,242-266`);若矩阵已有 `lowerCSR` 则走 CSR 单元循环(:183-239)。`Tmul` 没有 offload(:300 起无 `FOAM_OFFLOAD`) | 快照默认 `-DWITH_CSR`:`L_J_CSR/L_offsets_CSR` + `lowerCSR()` 单元循环(`HMM/.../lduMatrixATmul.C` 约 :290-330);另有原子版和 `USE_OPT_LDU` 版;G04 p.9 称新增 `Lcsr`"resolves atomic contention" | 默认原子版(`foamAtomic::AtomicAdd`),`useLowerCSR` 只在 smoothSolver、GAMG、Richardson、Chebyshev 里按字典项开,默认 false(`SPUMA/.../lduMatrixATmul.C`;`smoothSolver.C:95`) | 按 owner/neighbour 重排的 `for_each` 两个循环(`UNITO/.../lduMatrixATmul.C:149,174`,G02 p.11 的"三部分拆分"思路) | Ginkgo CSR SpMV(矩阵为 COO→CSR,`NeoN/src/linearAlgebra/csrSparsityPattern.cpp`) |
| 归约(P3、P4、P9、P12、P14) | `sumProd`、`sumMag` 等走 `*Offload` 函数,内部 `std::transform_reduce`(`ECSE/.../FieldFunctions.C:505-516`;`FieldOffload.C:58-190`) | omp target 归约(未逐行核对) | `exec` 的 reduction 接口(G01 p.9 "reduction summation") | `FieldFunctions.C` 改写(G02 p.14) | Kokkos/Ginkgo |
| 递推:DIC(P5、P7、P8) | **未覆盖**:`DICPreconditioner.C` 在 ECSE 与原版相同(diff 为空)。新增 `aDIC`:先用原对角做一次 cell 收集得到 rD,应用时两次 cell 收集扫,**不是**逐面递推(`ECSE/.../preconditioners/aDICPreconditioner/aDICPreconditioner.C:72-141,143-end`)。官方说明:"Do not use explicitly serial linear solver routines such as DIC, DILU, GaussSeidel, or symGaussSeidel"(`M02_openfoam_com_node_684.html` "Risks") | 快照 `DICPreconditioner.C` 无 `omp target`(0 处)。`DICSmoother` 有可选并行版(`DICSmoother_PARALLEL`),把前后向扫改成"用上一轮值"的非递推形式(`HMM/.../smoothers/DIC/DICSmoother.C:~100-130`) | 原 DIC 保留在主机(`DICPreconditioner.C` 无 `exec`),G01 p.24:"Using a more effective CPU preconditioner as DIC, which involves data transfer, does not reduce the walltime";新增 `aDIC`、`aDILU`,用原子累加 | **未移植**,只用对角预条件(G02 p.16 "The selected solver is … PCG with a diagonal precondition") | NeoN 里没有 IC 类预条件的内建;预条件走 Ginkgo(`NeoN/include/NeoN/linearAlgebra/ginkgo.hpp`),未逐个核对可用预条件 |
| 递推:DILU(非对称) | 未覆盖;新增 `aDILU` | 【推断】快照 DILU 把 `calcReciprocalD` 改成"原子累加原始 D"的一次性计算(`HMM/.../DILUPreconditioner.C:105-123`),`precondition` 在 CSR 路径用 `wA_temp` 做两次单元 SpMV(:230-275)。这在代码上不再是原来的逐面递推,即**数值上是近似**,对迭代数的影响论文未讨论 | 新增 `aDILU` | 未移植 | — |
| 递推:GaussSeidel(GAMG 光滑) | 未覆盖(官方建议换 `twoStageGaussSeidel`);`twoStageGaussSeidel` 用 `lowerCSR` 单元 SpMV + 多项式展开,`polynomialExpansionOrder` 默认 1(`ECSE/.../smoothers/twoStageGaussSeidel/twoStageGaussSeidelSmoother.C:~70-300`,构造中 `matrix_.lowerCSR()` 在 :114) | `GaussSeidelSmoother.C` 有 8 处 omp(快照);G04 p.9 Algorithm 2 为 two-stage GS | `Richardson`、`Chebyshev`、`twoStageGaussSeidel`、`multicolorGaussSeidel`(`SPUMA/.../smoothers/`);G01 p.24 称实现了 Richardson 与 two-stage GS | 未移植(laplacianFoam 不用) | 未涉及 |
| 非正交修正(A7–A17) | 梯度、插值、surfaceIntegrate 都有 offload(上面各行);**默认 `Gauss` 方案仍然生成中间面场**,只有 `fusedGauss` 用表达式模板避开(`SRC/fused/finiteVolume/fusedGaussLaplacianSchemes.C:35-80`)。ECSE 的 `src/fused` 与原版 v2606 相同(`diff -rq` 为空) | 【事实】G04 用表达式模板把内部场和边界面片合成一个 kernel,例 `kOmegaSSTBase::F1` 从多 kernel 到 3 个 kernel,"a factor of 16×"(G04 p.7-8 Fig.4) | — | 【事实】`gaussLaplacianScheme.C:46-250` 直接改写,边界系数写成 `for_each(par)`(`UNITO/finiteVolume/finiteVolume/laplacianSchemes/gaussLaplacianScheme/gaussLaplacianScheme.C:83,135,160,195,224`),没有改成"新方案名" | `computeLaplacianNonOrthCorrImpl`(隐式面修正,`gaussGreenLaplacian.cpp:254-330` 附近),`DivLapOptimizer` 把隐式散度与拉普拉斯合并成一个面循环(`NeoN/include/NeoN/dsl/optimizer.hpp:55-95`) |
| 矩阵装配后的格式 | 保持 LDU,不转 CSR | 保持 LDU,另存 `Lcsr`(G04 p.9) | 保持 LDU;外挂 AmgX 时做 LDU→CSR(G01 p.15) | 保持 LDU | COO 稀疏模式 → CSR,面到矩阵地址映射 `faceToMatrixAddress`(`NeoN/src/linearAlgebra/faceToMatrixAddress.cpp`) |

#### 3.3 被 `FOAM_OFFLOAD` 覆盖和没覆盖的部分(官方 ecse,对 laplacianFoam 的一个时间步)

方法:`diff -rq` 原版 `OpenFOAM-v2606/src/{OpenFOAM,finiteVolume,fused}` 与 `ECSE`,再逐个看被改文件。

**覆盖(源码里有 `FOAM_OFFLOAD`/`apply_policy` 路径)**:
- 场代数宏、`fill`、`deepCopy`、归约:见上表。
- 插值 `surfaceInterpolationScheme.C`、`snGradScheme.C`、`fvPatchField::snGrad`(`fvPatchField.txx:236-250`)、`fvMeshGeometry.C`(`delta`)。
- `gaussGrad`、`fvcSurfaceIntegrate`(单元归约)。
- `lduMatrix`:`Amul`(非 CSR 默认路径)、`sumA`(:364-425)、`residual`(:443-560)、`H1`(:577-)、`negSumDiag/sumDiag/sumMagOffDiag`、`operator*=`;`lduAddressing` 新增 `patchSort*`。
- `fvMatrix`:`addBoundaryDiag/Source`(非耦合)、`setValuesFromList`。
- `PCG`、`PBiCGStab`、`PBiCG`(`apply_policy` 出现在三者源文件);`diagonalPreconditioner`、`aDIC`、`aDILU`;GAMG 的 agglomerate、restrict、prolong、scale、Vcycle 中的循环;`twoStageGaussSeidel`。
- 表达式模板:`fvMatrixExpression.H:298`、`GeometricFieldExpression.H:170` 把原版 `__STDPAR__` 条件改为 `FOAM_OFFLOAD`(原版 v2606 已带这些 ET 的 stdpar 钩子)。

**没覆盖**:
- `DICPreconditioner`、`DILUPreconditioner`(仅构造里的 `std::copy` 加了策略,`DILUPreconditioner.C:55-58`)、`FDIC`、`GaussSeidelSmoother`、`symGaussSeidel` 等串行递推(官方文档与 G03 slides p.30 均说明)。
- `lduMatrix::Tmul`(`lduMatrixATmul.C:300` 起)。
- 耦合面片的 `addBoundarySource` 分支(拼写错误 `FOAM_OFFLAOD`,`fvMatrix.C:352`)。
- 各 `fvPatchField` 的 `gradientInternalCoeffs/gradientBoundaryCoeffs`、`updateCoeffs`、`evaluate` 等虚函数里的循环(只有 `snGrad` 被改);边界条件基类这一层多为每面片一个小循环(G03 p.7-8、G04 p.3 Bottleneck 1)。
- 默认 `Gauss` 拉普拉斯方案的"中间面场"路径(`fusedGauss` 才用 ET)。
- 【推断】`I/O`、网格构造、`write.H` 的写盘:G02 p.17 报告 I/O 成为剩余瓶颈。

【事实】ECSE 的 laplacianFoam 与原版相同(`diff -rq applications/solvers/basic/laplacianFoam` 为空),所以 flange 示例的 `PCG+DIC` 在 ECSE 里 DIC 部分仍是原串行循环(P5、P7、P8);G03 自己做 cavity3D 实验时把预条件从 DIC 换成 diagonal:G03 p.6 "the only change is in the preconditioner type for the pressure equation: from Diagonal Incomplete Cholesky (DIC) to diagonal … We plan to port the DIC preconditioner in the near future."

### 4. 数据常驻与内存管理

#### 4.1 各家做法

| 项目 | 做法 | 出处 |
|---|---|---|
| 官方 ecse | nvc++ 统一内存/托管内存(`-gpu=mem:unified,managed`);可选 Umpire 池,`FOAM_MEMORY_POOL=host|device|managed` 或 `etc/controlDict` 的 `memory_pool`,可加 `size=nn;incr=nn`(MB);大于阈值的 `List/Field` 走池(`ListPolicy.H:153-158`:n≥3000 用池,n≥200 对齐 256 字节);NVIDIA 池参数 `NVCOMPILER_ACC_POOL_SIZE/THRESHOLD` | `Nvidia-gpu/c++:6`;`SRC/OpenFOAM/memory/pool/MemoryPool.H:25-45`;`argList.C:2188`;G03 p.5 |
| AMD HMM | `#pragma omp requires unified_shared_memory`;Umpire 池(>5K 元素的缓冲用池);host/device/managed 三种,"irrespective of the choice of memory pool" 约 0.83 s/步(G04 p.10) | G05 p.8;G04 p.8,10;`HMM/.../lduMatrixATmul.C:44-47` |
| SPUMA | 托管内存 + 三种池(dummy、fixedSize、Umpire);每个 `Field` 自动入池,`List` 手动指定;"The porting to GPUs is completed as soon as data processed by GPUs are not moved back and forth" | G01 p.12-14;`SPUMA/README.md` 的 `-pool/-poolSize` |
| stdpar-unito | nvc++ `-gpu=managed`;默认池在大网格装配上掉速,调池参数后恢复 | G02 p.17;`README_STDPAR.md` |
| NeoN | Kokkos Host/Device 空间显式分配(`NeoN/src/core/memory/kokkos.cpp:16-20`),可选 `umpire.hpp`;`copyTo` 显式拷贝 | `NeoN/include/NeoN/core/memory/` |
| zeptoFOAM | 显式内存池管理器(README:"explicit memory management via a memory pool manager"),有 CUDA 托管/非托管池执行器(`cudaMemoryPoolExecutor.cu`、`cudaManagedMemoryPoolExecutor.cu`) | `zeptoFOAM/README.md`;文件列表 |
| 外挂(petsc4Foam) | LDU→CSR 转换,**默认每个时间步转换一次**,可设缓存(none/always/periodic/adaptive);矩阵拷到设备,二次求解可复用预条件器 | `SRC/../modules/external-solver/README.md`("The default behaviour of the library is to convert the matrix from LDU to CSR at each time step");`petscSolver.C:203-215`(`needsMatrixUpdate`→`updateMat`)。G27 p.9:"one time per time step (except for caching…)" |
| 外挂(OGL) | 求解器注册为 `GKOCG` 等,`updateRHS` 默认 true:"whether to copy the system matrix to device on every solver call";稀疏结构缓存 | `OGL/README.md` "Usage" 表 |
| 外挂(AmgX4Foam) | 首次 `setOperator`,之后按 `doUpdateMatrixCoefficients()` 调 `updateOperator`,LDU→CSR 用置换映射,`applyPermutation(matrix_)` | `foamExternalSolvers-AmgX4Foam/src/AmgX4Foam/AmgXSolver.C:93-126`;G01 p.15(置换由 Radix sort 算出) |

#### 4.2 论文自报的开销数字(均为作者自报)

- **G03 p.6**(GH200,cavity3D,PCG,对比 32 核 Xeon Gold 6448Y):无内存管理 1.8×/6.5×/6.7×(1M/8M/64M 单元);开 NVIDIA 池 8M 从 6.5× 升到 7.7×,64M 从 6.7× 降到 5.9×("exceeds at runtime the default maximum memory pool allocation triggering extra unwanted memory operations");Umpire 1.8×/7.6×/10.8×。MI300A 无内存管理 0.5×/1.1×/2.2×,配 Umpire 后 1.8×/6.2×/7.8×。
- **G03 p.7**(GAMG cavity3D):GH200 无管理 1.6×/5.0×/1.8×;Umpire 1.7×/8.4×/18.1×,作者注:"The latest value would seem even above the memory bandwidth ratio, however it is mainly due to a different number of iterations in the GAMG solver due to a different agglomeration procedure occurring when offloading."
- **G02 p.17**(laplacianFoam 装配时间,单 GPU 对 MPI):Mesh-M(8M)在 GH200 上 8.96×;Mesh-L(27M)降到 0.45×(H100)/0.59×(GH200);设置分配器后 10.78×(GH200)和 9.16×(H100);Mesh-XL 0.59×/0.47× 变 11.14×/9.93×。原因按作者:大场放不进默认池导致"the deallocation happens at the end of every assembly phase"。I/O 成为剩余瓶颈。
- **G01 p.22 Table 10**(DrivAer22M,100 步):1 GPU 无池 822.68 s,fixedSize 池 141.40 s,Umpire 140.63 s;2 GPU 无池 431.81 s,池 77.14/77.55 s("about 4X")。Umpire 对 fixedSize 池没有额外好处。Table 7(p.21):D2D 52.70%、H2D 18.62%、D2H 15.44%(CUDA 上下文时间占比)。
- **G04 p.10 Fig.5**(motorbike Large,单 APU 6 rank,MI300A):无池 5.26 s/步,池 1.34 s,面→单元 1.11 s,kernel fusion 0.83 s;2 APU 0.49 s,4 APU 0.35 s;CPU 基线(96 核)图上虚线,文中写总加速 9.7×。读数来自图(我渲染 PDF 第 10 页读图确认标签),CPU 基线数值为 0.35×9.7≈3.4 s 的反推,图中虚线位置与之相符,但原文没有写出这个数。
- **G05 p.9**:"On dGPUs, more than 65% of the time is spent in page migrations";"MI300A … 4x speedup over a system with H100-SXM and 5x speedup over … MI210"。p.8:用池"for buffers larger than 5K elements"。p.7:"the HPC motorbike benchmark requires more than 80 GB of GPU memory and consumes almost 2x more system memory" 指**第三方接口(PETSc)**方案相对无加速的 OpenFOAM。
- **G07 p.2**:外挂方案"it can only offload the linear solver; consequently, matrix assembly remains on the CPU. This limits performance benefits to cases where matrix assembly contributes only a small share of the total computational costs."
- **G10 p.7**:"The current approach carries out matrix assembly on the CPUs";"converting the matrix format from LDU to CSR and transferring data between RAM and GPU memory. These processes introduce time overheads"。
- **STFC slides(M01)p.13**:o-LAS(装配等)约 40%、LAS 约 60% 的 Amdahl 估算,AmgX 外挂 = 1/(0.4+0.6/10)=2×,全部移植 10×(p.16)。这是作者的估算,不是测量。

### 5. 接入点分析(动态库能接到哪一层)

#### 5.1 机制

【事实】
- 选择表宏 `declareRunTimeSelectionTable(ptrWrapper, baseType, argNames, argList, parList)`(`SRC/OpenFOAM/db/runTimeSelection/construction/runTimeSelectionTables.H:173`)生成 `HashTable<word → 构造函数指针>`;派生类用 `addXXXConstructorToTable<Derived>` 静态对象在**库加载时**注册。
- `controlDict` 的 `libs` 在 `Time` 构造时打开(`SRC/OpenFOAM/db/Time/Time.C:477,551,622,689`),早于 `createMesh` 之后的方案/求解器查找,所以插件库里的静态注册对后续选择可见。

#### 5.2 哪些类有选择表,能否由外部动态库替换

| 层 | 选择表 | 选择方式(算例文件) | 注册方式 | 外部库能替换吗 |
|---|---|---|---|---|
| 线性求解器(PCG、PBiCGStab、GAMG、smoothSolver …) | `lduMatrix::solver::symMatrixConstructorTable/asymMatrixConstructorTable`(`lduMatrix.H:184,207`);`solver::New` 按字典 `solver` 取名(`lduMatrixSolver.C:119-211`),对角矩阵直接返回 `diagonalSolver`(:47-60) | `fvSolution` → `solvers { T { solver <名>; … } }` | `lduMatrix::solver::addsymMatrixConstructorToTable<X>`,例:`PCG.C:38-39`、petsc4Foam `petscSolver.C:~50`、OGL `src/Solver/CG.cpp:16`、AmgX4Foam `AmgXSolver.C:42-45` | **能**,三个外挂已证明 |
| 预条件器(DIC、DILU、diagonal、GAMG …) | `lduMatrix::preconditioner` sym/asym(`lduMatrix.H:523,535`);`preconditioner::New`(`lduMatrixPreconditioner.C:60-150`) | `preconditioner <名>;` 或子字典 | 同上;`DICPreconditioner.C:38-40` | **能**。注意:预条件器在 `PCG::scalarSolve` 内部**每次求解构造一次**(`PCG.C:132-138`) |
| 光滑器 | `lduMatrix::smoother` sym/asym(`lduMatrix.H:374,397`) | `smoother <名>;` | `GaussSeidelSmoother.C:36-40` | 能 |
| 离散格式:拉普拉斯 | `laplacianScheme<Type,GType>::IstreamConstructorTable`(`laplacianScheme.H:100-107`);`New` 按 `fvSchemes` 里方案名查表(`laplacianScheme.C:43-80`,查表 :66) | `fvSchemes` → `laplacianSchemes { laplacian(DT,T) <名> linear corrected; }` | `makeFvLaplacianScheme(SS)` 宏对 15 个 `(Type,GType)` 组合注册(`laplacianScheme.H:240-256`);`gaussLaplacianScheme` 的 `TypeName("Gauss")` | **能**,且原版自带先例 `fusedGauss`(`SRC/fused/finiteVolume/fusedGaussLaplacianScheme.H:97`) |
| 其他离散格式:ddt、grad、snGrad、插值、div、convection | 各自 `declareRunTimeSelectionTable`:`ddtScheme.H:119`、`gradScheme.H:91`、`snGradScheme.H:104`、`surfaceInterpolationScheme.H:85,97` 等 | `fvSchemes` 对应小节 | 同上,`fused` 库对 grad/div/convection 也各有 `fusedGauss*` | 能 |
| 边界条件 | `fvPatchField` 三张表(`fvPatchField.H:352,364,378`) | `0/T` 的 `type <名>;` | `makePatchTypeField` 宏 | 能;但只覆盖面片级小循环(`gradientInternalCoeffs/BoundaryCoeffs` 等虚函数) |
| fvOptions | `fv::option` 选择表 | `constant/fvOptions` | — | 能;在 `fvOptions(T)`(源项)和 `constrain(TEqn)`(拿到 `fvMatrix&`)有钩子(`laplacianFoam.C:95,98`),可以改装配好的矩阵,但不能替换装配本身 |
| `fvMatrix` 类、`fvm::ddt/laplacian` 自由函数、求解器主程序 | **无选择表**;`fvm::laplacian` 是模板自由函数,内部 `laplacianScheme::New(...)`(`fvmLaplacian.C:205-222`) | — | — | **不能**直接替换;只能通过上面的方案名间接替换 |
| `fvMatrix::solve` | 无表;但 `fvMatrix::solve(dict)` 转调 `psi_.mesh().solve(*this, dict)`(`fvMatrixSolve.C:323-329`),`fvMesh::solve` 是 **virtual**(`fvMesh.H:400`) | 网格类型 | — | 【推断】理论上可由派生网格类重载,但会牵动 `dynamicFvMesh` 体系,不推荐 |

#### 5.3 替换时拿得到什么数据

求解器/预条件器/光滑器构造函数的参数(`lduMatrix.H:184-205` 和 `:523-536`):`fieldName`、`const lduMatrix& matrix`、`interfaceBouCoeffs`、`interfaceIntCoeffs`、`interfaces`、`solverControls`(求解器),预条件器是 `(const solver& sol, const dictionary&)`。

【事实】拿得到:
- `matrix.diag()`、`upper()`、`lower()`(对称时 `lower()` 返回 `upper`,`lduMatrix.C:287-304`)、`hasLower()`;`lduMatrix.H:103` 的 `lowerCSR()`(需求时构造,`lduMatrix.C:383-408`)。
- `matrix.lduAddr()`:`lowerAddr`(=owner)、`upperAddr`(=neighbour)、`ownerStartAddr`、`losortAddr`、`losortStartAddr`、`lowerCSRAddr`、`patchAddr(patchi)`(`lduAddressing.C:60-232`;均按需计算并缓存)。
- `matrix.mesh()`;有 db 时 `matrix.mesh().thisDb()` 可转成 `fvMesh`(petsc4Foam 就这么做,`petscSolver.C:~145`),因此几何量也拿得到。
- `solve(psi, source, cmpt)` 的 `psi`、`source`(`solveSegregated` 已把非耦合边界的 `boundaryCoeffs` 并入 source,`fvMatrixSolve.C:154`;把 `internalCoeffs` 并入 diag,`:168`)。
- 耦合面片:`interfaces`(`lduInterfaceFieldPtrsList`)和 `interfaceBouCoeffs/IntCoeffs`,通过 `initMatrixInterfaces/updateMatrixInterfaces` 触发(`lduMatrixUpdateMatrixInterfaces.C`),处理器面片的实现在 `processorFvPatchField.txx:398-447`。

【事实】拿不到(或不是以原形式拿到):
- `fvMatrix` 对象本身(求解器只收到基类 `lduMatrix`),所以 `source_`、`internalCoeffs_`、`boundaryCoeffs_` 的原始分块不可见,只能看到合并后的 diag/source。
- 非正交修正项、面通量修正(`faceFluxCorrectionPtr`)。
- 求解器对象**每个分量、每次求解都新建**(`fvMatrixSolve.C:219-227`),所以任何跨求解的缓存(CSR 转换、设备常驻副本、预条件器)必须由插件自己按 `eqName` 持有,petsc4Foam、AmgX4Foam 都是这样做的(`linearSolverContextTable`、`petscLinearSolverContexts`)。

#### 5.4 "装配"这一层是否有可替换入口、单开关对照在哪一层做

【事实】
- **有**:`laplacianScheme`(以及 ddt、grad、snGrad、插值)的方案名。替换 `Gauss` 为自写方案,就能接管 §2.2 中的 A2–A17(γ 插值、upper、negSumDiag、边界系数、非正交修正、散度),并构造 `fvMatrix` 返回。**不能**接管:`fvm::ddt`(要另换 `ddtSchemes`)、`operator-`/`==`(A18、A19,在 `fvMatrix` 类里)、`fvMatrix::solveSegregated` 里的 S1–S7(这些在 `fvMatrix` 类里)。
- 单开关对照:
  - 装配层:`fvSchemes` 里 `Gauss` ↔ `<自写名>`,v2606 的 `pitzDaily_fused` 就是这样跑 A/B(`Allrun:11-25`,`sed s/GAUSS/Gauss/` 和 `s/GAUSS/fusedGauss/`)。
  - 求解层:`fvSolution` 里 `solver PCG; preconditioner DIC` ↔ `solver <自写名>`;外挂已证明可行。
  - 同一二进制内:这两个开关都不要求重新编译求解器,只要库在 `libs` 里。
  - 两个开关**不能**覆盖 `fvMatrix` 类内部循环(S1–S6、A18、A19)和 `fvOptions` 之外的求解器主程序。
- 【推断】生成的 kernel 要"常驻显存"就必须同时拿下装配层和求解层(否则每步付 LDU→CSR 和主机↔设备传输,见 §4.2 G07、G10、G27 的说法);这意味着两个开关要联动,且 S1–S6 的主机侧拷贝仍会存在(它们在 `fvMatrix` 类里不可替换,在统一内存上它们是主机访问,会引起页迁移,我没有数据)。

### 6. 各家论文报告的瓶颈和局限

#### 6.1 G03(官方 PASC)的 0.5–18× 差异的原因(作者原文)

- 范围声明:p.1 摘要:"Speedup versus a full socket 32-core CPU ranges from 0.5x to 18x, according to the complexity of boundary conditions, turbulence model and solver type."
- **0.5×**:p.6,MI300A 上 cavity3D 1M 单元、PCG、"without any memory management … surprisingly lower in performance: 0.5x, 1.1x and 2.2x"(1M/8M/64M)。其他偏低点:motorbike Large + PCG + NVIDIA 池 0.8×(p.7);motorbike Large + GAMG 无 Umpire 仅达 CPU 的 42%(p.8);DrivAer Grace-Grace 75%(p.8)。
- **18×**:p.7,cavity3D 64M 单元,GAMG + twoStageGaussSeidel,GH200 + Umpire 的 18.1×;作者承认超过带宽比约 13:p.6 "tracking very closing the memory bandwidth ratio between the GPU and the CPU (∼ 13)",且 p.7 解释"mainly due to a different number of iterations in the GAMG solver due to a different agglomeration procedure occurring when offloading"。**这个数字不是同一算法的纯硬件加速**。
- 差异的论文内原因(逐条):
  1. 内存管理:NVIDIA 池默认大小对大算例不够("exceeds at runtime the default maximum memory pool allocation",p.6);Umpire 修复扩展性(p.7);MI300A 无管理时性能低。
  2. 求解器:PCG "poor scalability"(p.6);GAMG 更稳。
  3. 预条件器:cavity3D 为能 offload 把 DIC 换成 diagonal(p.6)。
  4. 边界面片数量:motorbike 面片多,"small kernels, which put under stress the continuous thread scheduling, allocation and deallocation on the GPU"(p.7-8);"The OpenCFD developer team is working on a solution to group those patches"(p.8)。
  5. 湍流模型:"some sections of the turbulence model are still not offloaded"(p.7,8,9 多处,措辞为"suggests"/"we suspect",**是猜测不是测量**)。
  6. 硬件:MI300A 比 GH200 低"further investigation is necessary"(p.7);Grace-Grace 对 32 核 Xeon 只有 1.0–1.4×(PCG 重归约)。
- 论文自己列的局限:p.9 "a) the turbulence model seems to have a detrimental impact … b) the use of boundary patches puts a lot of stress on the GPU kernel launch, memory allocation and deallocation"。
- 官方发布说明另给:p."Risks"(`M02_openfoam_com_node_684.html`):GPU 并行带来**非确定性**("the ordering of operations can vary from run to run"),结果与 CPU "slightly different";`-stdpar=multicore` "not properly supported";"The current results are far from the theoretical maximum"。

#### 6.2 G04(AMD ISC'26)的带宽模型

【事实】G04 p.10 Sec.V-A "Performance model for APU advantage":
- 假设:"We assume that OpenFOAM kernels are memory bandwidth-limited."
- 方法:用标准 `daxpy` 内核测带宽,"Memory Bandwidth = Total Data Transferred (Bytes) / Time taken (Seconds)"。
- 数值:"about 1.2 TB/s on the CPU [96 核,四路] and about 12.4 TB/s on the APU [4 个 MI300A]","we can expect a speedup of about 10.4×"。
- 对照:p.10 motorbike 节点级实测"about 9.7×";p.11 OHC-1 "about 10.3× … very close to the estimated 10.4×";图注 "maximum estimated speedup of 10.42× based on the APU versus CPU peak BW ratio"。
- 【推断/判断】这是**节点级、用 daxpy 带宽比做的整体上限估计**,没有按循环统计字节数,也没有区分间接访问的有效带宽;因此它不能用作"每个循环的下界"来源。G04 其他可引用的:Bottleneck 1(小 kernel,p.3)、Bottleneck 2(原子,p.3)、Bottleneck 3(频繁分配,p.3-4);优化后"Eliminating global atomics results in about 20% performance gains"(p.10);最佳实践清单 p.11。
- G04 自己的局限:只在 MI300A 统一内存上验证;p.11 脚注说其他架构"should carry over unchanged"是预期,未测。

#### 6.3 其他

- **G01(SPUMA)**:p.5 "LDUorderedCOO … rely on an implicit degrees of freedom (DOF) map … adoption of an alternative matrix data structure without an explicit conversion is impossible without radically changing the entire code";p.6 托管内存指针传给 GPU-aware MPI 触发隐式传输,"All results presented in this paper are affected by these implicit memory transfers";p.24 GAMG 是 DrivAer 压力求解最慢部分(COE <100),"Effective GPU parallelization of the GAMG solver is not a trivial task";kernel 占比表(p.21 Table 7 附近的 profile):SpMV 21.79%、gradf 15.06%、cellLimitedGrad 13.94%、aDILU 9.07%(simpleFoam DrivAer22M,2 GPU,GAMG,fixedSize 池)。wiki 另说"chemical reactions are not supported"(线1报告引,我没读 wiki)。
- **G02**:p.8 作者的 Valgrind 剖面(CPU,laplacianFoam):fvMesh 构造 13.84%、写盘 8.97%、solve 31.47%、`fvm::laplacian` 40.31%;"When only the solver phase is offloaded to the GPU and the assembly phase remains on the CPU, the necessary data transfers … introduce significant overhead"。局限:只用对角预条件 PCG(p.16);I/O 在 GPU 后成为主要未加速部分(p.17-18);只 NVIDIA。
- **G05**:p.5-7 PETSc 接口只卸载 KSPSolve,装配与预条件器设置留在 CPU;统一内存使内存足迹接近原 CPU 码。局限:依赖 APU 的统一物理内存;dGPU 上 >65% 时间在页迁移。
- **G07**:外挂路线的 over/under-subscription(p.1,11);给的是装配与求解的比值模型;"industrially relevant cases often an equal ratio between matrix assembly and linear solver costs is reported"(摘自 p.12 结论,线1报告引,我没逐页核对该句页码)。
- **G10**(amgx4Foam):p.7 装配在 CPU;最优配置"one GPU per CPU node"。我没有读到性能数字段。
- **G27**(PETSc4FOAM):p.7 "The matrix conversion introduces a slight overhead";p.9 转换每步一次,可缓存。

### 7. 每步必须读写的数组和字节数(初步清单,只列事实)

口径:每个数组在每个循环里按"至少读/写一次"计;间接读(gather)只计该数组一次(完美复用的下界),不含缓存未命中放大和写分配(write-allocate)。标量 8 B,label 4 B,vector 24 B。nC、nF、nB 同前。"RMW" = 读+写各一次。对称矩阵 `lower` 与 `upper` 是同一个数组。我没有运行任何东西,这里不做性能预测。

#### 7.1 流场常驻数据(一次性,不随步变化,静态网格)

| 数组 | 大小 | 来源 |
|---|---|---|
| `lowerAddr`(owner)、`upperAddr`(neighbour) | 各 4·nF | 网格 `faceOwner/faceNeighbour` |
| `ownerStartAddr`、`losortStartAddr` | 各 4·(nC+1) | `lduAddressing.C:198-217`(按需计算并缓存) |
| `losortAddr` | 4·nF | `lduAddressing.C:60-95` |
| `lowerCSRAddr`(可选) | 4·nF | `lduAddressing.C:170-182` |
| 面几何:Sf(24)、magSf、weights、nonOrthDeltaCoeffs、nonOrthCorrectionVectors(24)、V | 约 (24+8+8+8+24)·nF + 8·nC | `surfaceInterpolation` 与 `fvMesh` 的 `mutable unique_ptr` 缓存(`fvMesh.H:101-131`) |
| T、T_0、DT | 8·nC 各(+边界) | `createFields.H` |

#### 7.2 每步一次

| 操作 | 读 | 写 |
|---|---|---|
| T0 | 8nC | 8nC |

#### 7.3 每次非正交修正(装配),每步 nNonOrth+1 次

| 循环 | 读 | 写 |
|---|---|---|
| A0 构造 3 个 fvMatrix | — | 3×8nC(source 清零)+ 3×16nB(coeffs 清零) |
| A1 ddt | V 8nC;T0、V 16nC | diag 8nC;source 8nC |
| A2 γ 插值 | DT 8nC(G);λ 8nF;P、N 8nF | 8nF |
| A3 γ·magSf | 16nF | 8nF |
| A4 upper | 16nF | 8nF(+zero-init 8nF) |
| A5 negSumDiag | upper 8nF;l、u 8nF | diag RMW 16nC |
| A7 T 插值 | T 8nC(G);λ 8nF;P、N 8nF | 8nF |
| A8 梯度面散射 | Sf 24nF;ssf 8nF;own、nei 8nF | grad RMW 48nC(+zero-init 24nC) |
| A9 梯度边界散射 | pSf 24nB;pssf 8nB;faceCells 4nB | grad RMW(≤48nB) |
| A10 /V | grad 24nC;V 8nC | 24nC |
| A12 非正交点积插值 | corrVec 24nF;grad 24nC(G);λ 8nF;P、N 8nF | 8nF |
| A13 面乘 | 16nF | 8nF |
| A14 surfaceIntegrate | 通量 8nF;own、nei 8nF | ivf RMW 16nC |
| A16 /Vsc | 16nC | 8nC |
| A17 V·div | 16nC | 8nC |
| A17b `source -=` | 16nC | 8nC |
| A18 `operator-=` | diag、source 各 16nC;upper 8nF | diag、source 各 8nC;upper 8nF;coeffs 约 4×8nB |
| A6、A9、A11 及各 BC | 每面片多个以 nB 计的小循环 | — |

#### 7.4 每次非正交修正(求解的非迭代部分)

| 循环 | 读 | 写 |
|---|---|---|
| S1、S2、S4 | 各 8nC | 各 8nC |
| S3 | pbc 8nB;faceCells 4nB | source RMW 16nB |
| S5 | internalCoeffs 8nB;faceCells 4nB | diag RMW 16nB |
| S6 | source 8nC;coeffs 16nB | 同量 |
| S9 | psiCmpt 8nC;saveDiag 8nC | psi 8nC;diag 8nC |
| P1 Amul(setup) | diag 8nC;psi 8nC;upper 8nF;l、u 8nF | wA 8nC(+RMW 读 8nC) |
| P2 | 16nC | 8nC |
| P3 | sumA(diag 8nC;upper 8nF;l、u 8nF;RMW 16nC);`*= gAverage`(8nC 读 + 8nC RMW);`gSum`(psi、Apsi、source、tmp 共 32nC) | 约 24nC |
| P4 | 8nC | — |
| P5 DIC 构造 | diag 8nC;upper 8nF;l、u 8nF;rD gather+RMW | rD 8nC×2 |

#### 7.5 PCG 每次迭代(DIC 预条件,对称),下界汇总

| 循环 | 读 | 写 |
|---|---|---|
| P6 | rD、rA 16nC | wA 8nC |
| P7 | upper 8nF;l、u 8nF;rD 8nC;wA 8nC | wA 8nC(RMW) |
| P8 | 同 P7 | 同 P7 |
| P9 | wA、rA 16nC | — |
| P10 | wA、pA 16nC | pA 8nC |
| P11 Amul | diag、pA 16nC;upper 8nF;l、u 8nF;wA RMW 读 8nC | wA 8nC |
| P12 | 16nC | — |
| P13 | psi、pA、rA、wA 32nC | psi、rA 16nC |
| P14 | rA 8nC | — |

按上表**逐项相加**:每次迭代约 **216·nC + 48·nF** 字节(DIC 版);把 DIC 换成 diagonal 预条件(去掉 P7、P8 的 16nF+24nC 各一份,P6 保留)约 **168·nC + 16·nF**。若取 3D 六面体块的 nF≈3nC(【推断】,依据:六面体内部每单元约 3 个"自有"面;未对 flange 网格核对),DIC 版约 360·nC 字节/迭代。**这是严格下界**,不含 gather 的缓存未命中放大,也不含 `solveScalar` 与 `scalar` 精度不同时的转换(`PrecisionAdaptor`,`fvMatrixSolve.C:189-190`;DP 构建下二者同为 double,无转换)。

### 8. 未能确认的问题清单

1. 官方 ecse 的 wiki(GPU 构建与使用指南)未能读取:gitlab 页面是 JS 渲染,WebFetch 只取回标题。需要手动下载 `https://gitlab.com/openfoam/gpu/openfoam-ecse/-/wikis/home` 及其子页。
2. 没有 PCG 迭代数、各循环真实耗时、GPU 上 DIC 主机执行的页迁移成本的任何数据(未运行)。§7 的字节数仅是数组清单。
3. A18 `operator-(tmp,tmp)` 的精确拷贝路径(§2.2 的推断)。
4. `lowerCSR()` 在 v2606 CPU 默认路径是否从未被调用:我 grep 了 `src/`、`applications/` 的 `.C/.H`,只有 Amul 内部、流式构造、ECSE 的 `twoStageGaussSeidel` 调用;但 v2606 把模板实现放在 `.txx/.cxx`,我对这两类扩展名没有做同样的全树 grep。结论"默认 Amul 走面散射路径"取决于此,【推断】。
5. HMM 快照与 G04 论文的对应关系:快照提交日 2024-12-20,G04(2026)描述的面→单元、表达式模板、MCI 等在快照里只部分可见(快照里梯度/surfaceIntegrate 仍是原子)。G04 的代码是否与 ECSE 同源,我只能说 ECSE 作者里有 Janssens(G03、G04 共同作者),未核实。
6. `aDIC` 的来源(SPUMA 与 ECSE 的 `aDIC` 头文件描述语句逐字相同:"Approximated simplified diagonal-based incomplete LU preconditioner for asymmetric matrices good for GPUs"),谁借鉴谁未能确认;也未找到 aDIC 对迭代数影响的论文数据。
7. HMM 的 DILU/DIC 并行化是否在数值上等价:我的读法是近似(§3.2),论文 G05、G04 没有讨论,需要作者或实验确认。
8. NeoN:论文未读;其 GPU 内存空间(是否统一内存)、可用预条件器未逐个核对;NeoN 的 `AGENTS.md`/`CLAUDE.md`、`examples/mcp` 说明该项目已面向 LLM 编码流程(`NeoFOAM/README.md` "Agentic coding"),与我们论文的相关性值得后续单独核对。
9. SPUMA 的边界面片处理、surfaceInterpolation、归约在源码中的具体实现我没有逐文件看;SPUMA wiki 未读。
10. zeptoFOAM:只读了目录和少数 `.cu`;`deviceLaplacianFoam` 的具体流程没读。
11. 没读的论文:G06(OHC-1)、G09(Oliani)、G08(Hetmann)。G07、G10 只读了与外挂相关的段落。
12. `ref-code/openfoam-openmp` 里没有 OpenMP 卸载代码;如果有真正的 gitlab openfoam-openmp 分支内容,需要另取。
13. 官方 `fused` 方案在 ECSE 上是否推荐/被验证用于 GPU,文档里没有找到;`pitzDaily_fused` 教程里没有用 GPU 解法(`controlDict` 只写了 `libs`)。
14. `gaussLaplacianScheme` 的 `fluxRequired` 分支(`gaussLaplacianSchemes.C:62-78`)对 laplacianFoam 的 T 是否触发:T 默认不需要通量,未核对 `fvSchemes` 的 `fluxRequired`。

### 9. 新增素材

- 无。没有下载任何文件,`survey_d2_materials/` 目录未创建。
- 临时读取:`ref-paper/fulltext/` 中 G01–G05、G07、G10、G27 的 pdftotext 文本放在会话 scratchpad(非调研包内),未纳入包。
- 需要手动下载:
  - 官方 ecse 仓库的 wiki 页面(见 §8 第 1 条)。
  - 【可选】SPUMA 的 wiki(`gitlab.hpc.cineca.it/exafoam/spuma`,匿名访问线1报告称 403,我没有重试)。

### 10. 关键文件索引

- 原版:`SRC/…/laplacianFoam.C`、`gaussLaplacianScheme.C`、`gaussLaplacianSchemes.C`、`laplacianScheme.{H,C}`、`fvMatrix.C`、`fvMatrixSolve.C`、`lduMatrixATmul.C`、`lduMatrixOperations.C`、`PCG.C`、`DICPreconditioner.C`、`gaussGrad.C`、`fvcSurfaceIntegrate.C`、`surfaceInterpolationScheme.C`、`src/fused/finiteVolume/`、`modules/external-solver/src/petsc4Foam/solvers/petscSolver.C`。
- ECSE:`wmake/rules/General/Nvidia-gpu/c++`、`src/OpenFOAM/fields/Fields/Field/{FieldM.H,FieldOffload.{H,C}}`、`src/OpenFOAM/matrices/lduMatrix/lduMatrix/{lduMatrixATmul.C,lduMatrixOperations.C,lduMatrixFunctors.H}`、`lduAddressing/{lduAddressing.{H,C},lduAddressingFunctors.H}`、`preconditioners/aDICPreconditioner/`、`smoothers/twoStageGaussSeidel/`、`src/finiteVolume/fvMatrices/fvMatrix/fvMatrix.C`、`gaussGrad.C`、`fvcSurfaceIntegrate.C`。
- 其他:`HMM/OpenFOAM/matrices/lduMatrix/{lduMatrix/lduMatrixATmul.C,preconditioners/DILUPreconditioner/DILUPreconditioner.C,smoothers/DIC/DICSmoother.C}`;`SPUMA/OpenFOAM/{device/executor,matrices/lduMatrix}`;`UNITO/finiteVolume/finiteVolume/laplacianSchemes/gaussLaplacianScheme/gaussLaplacianScheme.C`;`NeoN/src/finiteVolume/cellCentred/operators/gaussGreenLaplacian.cpp`、`NeoN/include/NeoN/dsl/optimizer.hpp`;`zeptoFOAM/src/OpenFOAM/matrices/devicelduMatrix/`;`RapidCFD/src/OpenFOAM/matrices/lduMatrix/preconditioners/DICPreconditioner/DICPreconditioner.C`(把 DIC 换成 AINV:`"Using AINV preconditioner instead of DIC."`,:48-58)。
