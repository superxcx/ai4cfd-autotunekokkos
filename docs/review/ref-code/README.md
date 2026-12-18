# 参考源码快照

以下源码取自各仓库默认分支在取回日的提交,解包自 GitHub 源码归档,**不含 `.git` 历史**,未递归下载子模块,未编译或运行。默认分支快照不一定等于对应论文的实验版本。完整 SHA、归档 SHA256、字节数见[清单](../metadata/code_manifest.json)。

已有的 ForgeKernel、ForgeStencil 克隆在 `ai4cfd/refcode/`,不在此重复保存。

## 线1 OpenFOAM GPU 移植

| 项目 | 仓库 | 固定提交 | 分支 / 提交日期 | 许可证文件 | 本地入口 | 备注 |
|---|---|---|---|---|---|---|
| SPUMA | [Eurocc-Italy/SPUMA](https://github.com/Eurocc-Italy/SPUMA) | `46e942ca39cf` | develop / Thu, 29 Oct 2026 17:58:28 +0100 | COPYING | [SPUMA](SPUMA/) | GitHub 镜像;主库在 CINECA GitLab |
| OGL | [hpsim/OGL](https://github.com/hpsim/OGL) | `8891343b8837` | dev / Wed, 14 Oct 2026 09:02:48 +0200 | LICENSES | [OGL](OGL/) | Ginkgo 线性求解外挂 |
| NeoN | [exasim-project/NeoN](https://github.com/exasim-project/NeoN) | `72a0f97e1b43` | develop / Wed, 11 Nov 2026 15:13:28 +0000 | LICENSE, LICENSES | [NeoN](NeoN/) |  |
| NeoFOAM | [exasim-project/NeoFOAM](https://github.com/exasim-project/NeoFOAM) | `38a4ca26fe6b` | develop / Fri, 13 Nov 2026 12:52:00 +0100 | LICENSES | [NeoFOAM](NeoFOAM/) |  |
| OpenFOAM_HMM | [ROCm/OpenFOAM_HMM](https://github.com/ROCm/OpenFOAM_HMM) | `c826de489a0d` | suyash/hmm / Fri, 20 Dec 2024 11:33:14 -0600 | COPYING | [OpenFOAM_HMM](OpenFOAM_HMM/) |  |
| RapidCFD | [SimFlowCFD/RapidCFD-dev](https://github.com/SimFlowCFD/RapidCFD-dev) | `975bd36fc843` | master / Mon, 14 Apr 2025 11:16:13 +0200 | COPYING | [RapidCFD](RapidCFD/) |  |
| gpuFoam-vtt | [vttresearch/gpuFoam](https://github.com/vttresearch/gpuFoam) | `4a5b5b136a05` | master / Thu, 3 Sep 2026 09:01:23 +0100 | LICENSE | [gpuFoam-vtt](gpuFoam-vtt/) | GPU 化学 Rosenbrock |
| brae | [simd-ai/brae](https://github.com/simd-ai/brae) | `df3cd8cb9116` | main / Sun, 8 Nov 2026 19:13:49 +0100 | LICENSE | [brae](brae/) | 整步 CUDA 重写 |
| chtMultiRegionGpuFoam | [Ailixiya12311/chtMultiRegionGpuFoam](https://github.com/Ailixiya12311/chtMultiRegionGpuFoam) | `06cfb5b40670` | main / Tue, 20 Oct 2026 19:46:18 -0700 | LICENSE | [chtMultiRegionGpuFoam](chtMultiRegionGpuFoam/) |  |
| velarc | [hitesh100299/velarc](https://github.com/hitesh100299/velarc) | `65fab827daab` | master / Tue, 10 Nov 2026 22:05:35 +0100 | LICENSE, NOTICE | [velarc](velarc/) |  |
| simplefoam-gpu | [skipper-hack/simplefoam-gpu](https://github.com/skipper-hack/simplefoam-gpu) | `e61031ecf1ed` | main / Sat, 14 Nov 2026 12:03:27 +0200 | LICENSE | [simplefoam-gpu](simplefoam-gpu/) |  |
| agentic-cfd | [tomyud1/agentic-cfd](https://github.com/tomyud1/agentic-cfd) | `4a1446c12c48` | main / Mon, 16 Nov 2026 21:18:10 +0200 | 根目录未见 | [agentic-cfd](agentic-cfd/) |  |
| AMGX | [NVIDIA/AMGX](https://github.com/NVIDIA/AMGX) | `91a8413ef267` | main / Wed, 1 Jul 2026 21:59:30 +0000 | LICENSES, NOTICES | [AMGX](AMGX/) |  |
| cufflink | [chegdan/cufflink-library](https://github.com/chegdan/cufflink-library) | `1b6bd644f927` | master / Fri, 15 Jan 2016 12:39:02 -0600 | NOTICE, license | [cufflink](cufflink/) | 历史项目 |
| OpenFOAM-v2606-GPU-ecse | [openfoam/gpu/openfoam-ecse](https://gitlab.com/openfoam/gpu/openfoam-ecse) | `559823f7d1b8` | feature-gpu / Thu, 15 Oct 2026 17:12:32 +0000 | LICENSE.md | [OpenFOAM-v2606-GPU-ecse](OpenFOAM-v2606-GPU-ecse/) | 官方 GPU 开发线(stdpar) |
| openfoam-openmp | [openfoam/gpu/openfoam-openmp](https://gitlab.com/openfoam/gpu/openfoam-openmp) | `1af7874f827a` | master / Wed, 20 Nov 2024 11:46:17 +0000 | COPYING | [openfoam-openmp](openfoam-openmp/) | OpenMP offload 线 |
| foamExternalSolvers-AmgX4Foam | [SimFlowCFD/foamExternalSolvers](https://github.com/SimFlowCFD/foamExternalSolvers) | `4c764d027f8f` | main / Mon, 9 Mar 2026 15:00:49 +0100 | 根目录未见 | [foamExternalSolvers-AmgX4Foam](foamExternalSolvers-AmgX4Foam/) | GitHub 镜像(非官方主库):主库 gitlab.hpc.cineca.it/exafoam/foamExternalSolvers 匿名 403;镜像提交历史含 CINECA 开发者(Bottau/Bna/Zanelli 等),README 自述为 SPUMA/OpenFOAM 的 AmgX4Foam 外挂。AmgX 线性求解外挂 |
| zeptoFOAM | [WDRshadow/zeptoFOAM](https://github.com/WDRshadow/zeptoFOAM) | `a458d21d3e49` | main / Mon, 3 Mar 2025 15:41:18 +0100 | COPYING | [zeptoFOAM](zeptoFOAM/) | GitHub 第三方镜像(非官方主库):主库 gitlab.hpc.cineca.it/exafoam/zeptoFOAM 匿名 403;镜像提交历史含 CINECA 开发者(Zanelli/Bottau/Bna 等),README 与原项目一致;快照停在 2025-03(2025-09 上传),可能落后于主库 |
| OpenFOAM-stdpar-unito | [alpha-unito/OpenFOAM](https://github.com/alpha-unito/OpenFOAM) | `47b6c79e4bbd` | of-stdpar / Wed, 17 Dec 2025 10:52:40 +0100 | COPYING | [OpenFOAM-stdpar-unito](OpenFOAM-stdpar-unito/) | Malenza 等的 stdpar 分支(laplacianFoam) |
| PyOP2 | [OP2/PyOP2](https://github.com/OP2/PyOP2) | `4f6c72098ec9` | master / Wed, 27 Nov 2024 16:22:01 +0000 | LICENSE | [PyOP2](PyOP2/) | OP2/PyOP2 族;已于 2025-03 归档,后续并入 Firedrake(firedrake 仓库 pyop2/ 目录现仅余 compilation/mpi/profiling 等少数文件) |
| OP2-APPS | [OP-DSL/OP2-APPS](https://github.com/OP-DSL/OP2-APPS) | `ba50e4191809` | main / Mon, 12 Oct 2026 07:47:30 +0000 | LICENSE | [OP2-APPS](OP2-APPS/) | OP2/PyOP2 族;OP2 示例应用(Airfoil 等) |
| MG-CFD-app-OP2 | [warwick-hpsc/MG-CFD-app-OP2](https://github.com/warwick-hpsc/MG-CFD-app-OP2) | `df60a4df37a2` | master / Fri, 22 May 2026 21:54:58 +0100 | 根目录未见 | [MG-CFD-app-OP2](MG-CFD-app-OP2/) | OP2/PyOP2 族;MG-CFD 的 OP2 版 |
| OP-PIC | [OP-DSL/OP-PIC](https://github.com/OP-DSL/OP-PIC) | `2f4e1c02e498` | main / Tue, 22 Jul 2025 16:14:59 +0100 | LICENSE | [OP-PIC](OP-PIC/) | OP2/PyOP2 族;非结构网格 PIC DSL |
| loopy | [inducer/loopy](https://github.com/inducer/loopy) | `476a6e1a6e3d` | main / Wed, 28 Oct 2026 15:59:35 -0500 | LICENSE | [loopy](loopy/) | OP2/PyOP2 族(PyOP2 的代码生成后端之一);可选 |
| OCCA | [libocca/occa](https://github.com/libocca/occa) | `65efd39c1fd1` | main / Mon, 2 Jun 2025 16:12:47 -0500 | LICENSE | [OCCA](OCCA/) | OP2/PyOP2 族同类可选 |
| COFFEE | [coneoproject/COFFEE](https://github.com/coneoproject/COFFEE) | `70c1e66a4e4e` | master / Fri, 22 May 2020 14:31:20 +0100 | LICENSE | [COFFEE](COFFEE/) | OP2/PyOP2 族;有限元局部装配优化编译器(可选) |
| TSFC | [firedrakeproject/tsfc](https://github.com/firedrakeproject/tsfc) | `ad93c061c9b9` | master / Fri, 6 Dec 2024 13:41:46 +0000 | LICENSE | [TSFC](TSFC/) | OP2/PyOP2 族;Firedrake 形式编译器,已归档(可选) |

## 线2 化学机理代码生成与 GPU 化学

| 项目 | 仓库 | 固定提交 | 分支 / 提交日期 | 许可证文件 | 本地入口 | 备注 |
|---|---|---|---|---|---|---|
| pyJac | [SLACKHA/pyJac](https://github.com/SLACKHA/pyJac) | `5f54b2d6c04e` | main / Thu, 3 May 2018 13:39:57 -0400 | LICENSE | [pyJac](pyJac/) | 解析雅可比生成 C/CUDA |
| pyJac-v2 | [SLACKHA/pyJac-v2](https://github.com/SLACKHA/pyJac-v2) | `1cdd67bc4bdf` | master / Thu, 18 Oct 2018 11:05:55 -0400 | LICENSE | [pyJac-v2](pyJac-v2/) |  |
| accelerInt | [SLACKHA/accelerInt](https://github.com/SLACKHA/accelerInt) | `d66b615d6143` | master / Sun, 23 Dec 2018 17:20:25 -0500 | LICENSE | [accelerInt](accelerInt/) | GPU 积分器 |
| KinetiX | [bogdandanciu/KinetiX](https://github.com/bogdandanciu/KinetiX) | `55720d30bafd` | master / Thu, 27 Feb 2025 11:01:30 +0100 | LICENSE | [KinetiX](KinetiX/) |  |
| PelePhysics | [Pele-Suite/PelePhysics](https://github.com/Pele-Suite/PelePhysics) | `e2a95959175f` | development / Fri, 13 Nov 2026 15:56:27 +0100 | license.txt | [PelePhysics](PelePhysics/) | CEPTR 与 CVODE reactors |
| SUNDIALS | [LLNL/sundials](https://github.com/LLNL/sundials) | `312fc0f3684f` | main / Thu, 3 Sep 2026 12:06:14 -0700 | LICENSE, NOTICE | [SUNDIALS](SUNDIALS/) |  |
| Ginkgo | [ginkgo-project/ginkgo](https://github.com/ginkgo-project/ginkgo) | `796a388db0e8` | develop / Thu, 12 Nov 2026 15:17:47 +0100 | LICENSE, LICENSES | [Ginkgo](Ginkgo/) | 批量求解器 |
| Zero-RK | [LLNL/zero-rk](https://github.com/LLNL/zero-rk) | `672186f54888` | master / Tue, 20 Oct 2026 16:46:40 -0700 | LICENSE, NOTICE | [Zero-RK](Zero-RK/) | GPU 化学强基线 |
| TChem | [sandialabs/TChem](https://github.com/sandialabs/TChem) | `7fe112ae99f2` | main / Thu, 13 Jul 2023 08:34:55 -0600 | LICENSE | [TChem](TChem/) |  |
| DLBFoam | [Aalto-CFD/DLBFoam](https://github.com/Aalto-CFD/DLBFoam) | `ae07df75c511` | OpenFOAM-dev / Thu, 17 Sep 2026 16:30:38 +0300 | LICENSE | [DLBFoam](DLBFoam/) | CPU 基线 |
| Pyrometheus | [pyrometheus/pyrometheus](https://github.com/pyrometheus/pyrometheus) | `5333aca24677` | main / Fri, 13 Nov 2026 15:54:24 -0600 | LICENSE | [Pyrometheus](Pyrometheus/) |  |
| DeepFlame | [deepmodeling/deepflame-dev](https://github.com/deepmodeling/deepflame-dev) | `c08316a09b50` | master / Wed, 18 Nov 2026 17:19:01 +0800 | LICENSE | [DeepFlame](DeepFlame/) | OpenFOAM 系 GPU 燃烧 |
| GPSODE | [GPSODE/GPSODE](https://github.com/GPSODE/GPSODE) | `46880ce8b5e0` | main / Sun, 30 Nov 2025 19:51:18 +0800 | LICENSE | [GPSODE](GPSODE/) | 与 CPC 论文对应关系待确认 |
| GPSODE-CPC-Mendeley | [Mendeley Data 10.17632/4wkk5bbd5j.1](https://data.mendeley.com/datasets/4wkk5bbd5j/1) | `mendeley-v1` | v1 / 2026-08-11(文件创建时间) | LICENSE | [GPSODE-CPC-Mendeley](GPSODE-CPC-Mendeley/) | CPC 论文配套程序(GPSODE.zip) |

## 线3 agent 生成与调优 HPC kernel

| 项目 | 仓库 | 固定提交 | 分支 / 提交日期 | 许可证文件 | 本地入口 | 备注 |
|---|---|---|---|---|---|---|
| KernelBench | [ScalingIntelligence/KernelBench](https://github.com/ScalingIntelligence/KernelBench) | `423217d9fda9` | main / Thu, 5 Mar 2026 00:38:15 -0800 | LICENSE | [KernelBench](KernelBench/) | 基准与 run_and_check harness |
| robust-kbench | [SakanaAI/robust-kbench](https://github.com/SakanaAI/robust-kbench) | `078f5bab2993` | main / Sat, 22 Nov 2025 16:58:10 +0100 | LICENSE | [robust-kbench](robust-kbench/) | 加固评测 |
| GEAK | [AMD-AGI/GEAK](https://github.com/AMD-AGI/GEAK) | `cec4603cf103` | main / Tue, 17 Nov 2026 08:01:05 +0000 | LICENSE.md | [GEAK](GEAK/) | AMD kernel agent |
| CUDA-L1 | [deepreinforce-ai/CUDA-L1](https://github.com/deepreinforce-ai/CUDA-L1) | `51e8356bf844` | main / Sat, 25 Oct 2025 11:45:36 -0700 | LICENSE | [CUDA-L1](CUDA-L1/) |  |
| OpenEvolve | [algorithmicsuperintelligence/openevolve](https://github.com/algorithmicsuperintelligence/openevolve) | `4c0fa22bf285` | main / Wed, 18 Nov 2026 09:13:04 +0530 | LICENSE | [OpenEvolve](OpenEvolve/) | AlphaEvolve 开源实现 |
| flashinfer-bench | [flashinfer-ai/flashinfer-bench](https://github.com/flashinfer-ai/flashinfer-bench) | `15618a67e8d7` | main / Fri, 25 Sep 2026 16:04:59 -0400 | LICENCE, NOTICE, licenses | [flashinfer-bench](flashinfer-bench/) |  |
| SOL-ExecBench | [NVIDIA/SOL-ExecBench](https://github.com/NVIDIA/SOL-ExecBench) | `a9fa0804c793` | main / Wed, 15 Jul 2026 10:31:28 -0700 | LICENSE | [SOL-ExecBench](SOL-ExecBench/) |  |
| K-Search | [caoshiyi/K-Search](https://github.com/caoshiyi/K-Search) | `53c8fab9a5e8` | main / Mon, 1 Jun 2026 23:54:48 +0300 | LICENSE | [K-Search](K-Search/) |  |
| KDA | [NVlabs/kda](https://github.com/NVlabs/kda) | `acdd79343c5e` | main / Mon, 19 Oct 2026 03:32:57 +0000 | LICENSE | [KDA](KDA/) | NVIDIA kernel design agents |
| VibeCodeHPC | [Katagiri-Hoshino-Lab/VibeCodeHPC-jp](https://github.com/Katagiri-Hoshino-Lab/VibeCodeHPC-jp) | `f99aca3eace5` | main / Wed, 25 Mar 2026 19:07:23 +0900 | LICENSE | [VibeCodeHPC](VibeCodeHPC/) |  |
| ParEval | [parallelcodefoundry/ParEval](https://github.com/parallelcodefoundry/ParEval) | `9e2a9afafa2c` | develop / Tue, 4 Nov 2025 09:04:49 -0800 | LICENSE | [ParEval](ParEval/) |  |
| ForgeTrain | [OpenBMB/ForgeTrain](https://github.com/OpenBMB/ForgeTrain) | `e3aa406ac565` | main / Thu, 12 Nov 2026 15:32:24 +0800 | LICENSE | [ForgeTrain](ForgeTrain/) | Forge 家族 |

## 线4 相关 DSL 调研

| 项目 | 仓库 | 固定提交 | 分支 / 提交日期 | 许可证文件 | 本地入口 | 备注 |
|---|---|---|---|---|---|---|
| Sympiler | [sympiler/sympiler](https://github.com/sympiler/sympiler) | `7591887f2547` | master / Tue, 20 Jun 2023 10:47:11 -0700 | LICENSE.txt | [Sympiler](Sympiler/) | 按稀疏结构生成专用代码 |
| MeshTaichi | [taichi-dev/meshtaichi](https://github.com/taichi-dev/meshtaichi) | `768217c6e245` | main / Mon, 16 Feb 2026 15:07:24 -0500 | 根目录未见 | [MeshTaichi](MeshTaichi/) | 网格操作编译器 |
| Taichi | [taichi-dev/taichi](https://github.com/taichi-dev/taichi) | `ba0e81dce559` | master / Wed, 30 Jul 2025 21:00:47 +0800 | LICENSE | [Taichi](Taichi/) | 稀疏数据结构语言 |
| Ebb | [gilbo/ebb](https://github.com/gilbo/ebb) | `442bdfac36ff` | stable / Fri, 29 Jul 2016 20:32:42 -0700 | LICENSE.txt | [Ebb](Ebb/) | 物理仿真 DSL |
| Simit | [simit-lang/simit](https://github.com/simit-lang/simit) | `bfdb5f5d558a` | master / Fri, 17 May 2019 17:00:25 -0400 | LICENSE | [Simit](Simit/) | 超图物理仿真语言 |
| Finch-FVM | [paralab/Finch](https://github.com/paralab/Finch) | `defa03cfb64f` | master / Tue, 6 Jun 2023 08:30:38 -0600 | LICENSE | [Finch-FVM](Finch-FVM/) | Julia FEM/FVM DSL |
| XCALibre.jl | [mberto79/XCALibre.jl](https://github.com/mberto79/XCALibre.jl) | `130c4f60554c` | main / Tue, 3 Nov 2026 22:34:23 +0000 | LICENSE | [XCALibre.jl](XCALibre.jl/) | Julia 非结构 FVM |
| GT4Py | [GridTools/gt4py](https://github.com/GridTools/gt4py) | `d96453c8e327` | main / Thu, 19 Nov 2026 16:28:33 +0100 | LICENSE | [GT4Py](GT4Py/) | 天气气候 DSL |
| icon4py | [C2SM/icon4py](https://github.com/C2SM/icon4py) | `c9897602c217` | main / Thu, 19 Nov 2026 16:23:23 +0100 | LICENSE | [icon4py](icon4py/) | ICON 的 GT4Py 版本 |
| PSyclone | [stfc/PSyclone](https://github.com/stfc/PSyclone) | `05d58763830d` | master / Thu, 19 Nov 2026 14:25:53 +0000 | LICENSE | [PSyclone](PSyclone/) | 天气气候代码生成 |
| DaCe | [spcl/dace](https://github.com/spcl/dace) | `3d0bab0d82ff` | main / Mon, 16 Nov 2026 13:00:57 +0000 | LICENSE | [DaCe](DaCe/) | 数据中心中间表示 |
| xDSL | [xdslproject/xdsl](https://github.com/xdslproject/xdsl) | `a7eb17c19b27` | main / Thu, 19 Nov 2026 14:49:40 +0000 | LICENSE | [xDSL](xDSL/) | Python 版 MLIR 工具箱 |
| TACO | [tensor-compiler/taco](https://github.com/tensor-compiler/taco) | `0e79acb56cb5` | master / Thu, 5 Oct 2023 12:33:39 -0400 | LICENSE | [TACO](TACO/) | 稀疏张量代数编译器 |
| Exo | [exo-lang/exo](https://github.com/exo-lang/exo) | `defe17283d15` | main / Thu, 3 Sep 2026 02:31:19 +0100 | LICENSE.md | [Exo](Exo/) | 用户可调度语言 |
| SparseTIR | [uwsampl/SparseTIR](https://github.com/uwsampl/SparseTIR) | `9b3f8436de77` | main / Fri, 31 Mar 2023 02:56:05 -0700 | LICENSE, NOTICE, licenses | [SparseTIR](SparseTIR/) | 稀疏编译抽象 |
| Firedrake | [firedrakeproject/firedrake](https://github.com/firedrakeproject/firedrake) | `73a336bc5977` | main / Thu, 19 Nov 2026 14:35:04 +0000 | LICENSE | [Firedrake](Firedrake/) | 有限元代码生成,PyOP2 现位于其中 |

## 未作为快照保存的代码

| 项目 | 位置 | 原因 |
|---|---|---|
| ForgeKernel、ForgeStencil | `ai4cfd/refcode/` | 已有本地克隆,不重复保存 |
| petsc4Foam(external-solver) | 本机 OpenFOAM v2606 源码树的 `modules/external-solver/`;上游 develop.openfoam.com/modules/external-solver | 已随 OpenFOAM 源码存在 |
| SPUMA 主库 | gitlab.hpc.cineca.it/exafoam/spuma | 本包保存的是 GitHub 镜像 Eurocc-Italy/SPUMA;两者是否同步未核对 |
| GPSODE(论文配套程序) | `GPSODE-CPC-Mendeley/`,来自 Mendeley Data 10.17632/4wkk5bbd5j.1 | 已保存。归档 `GPSODE.zip` 的 SHA256 为 `430a9d12e1f78635e636521dbdfdf2a72caac744054251036c39cc7006ded2ba`,与 Mendeley 接口公布的值一致;解包后删除了 `__MACOSX`、`.DS_Store`、内嵌 `.git` 和 `__pycache__`。它与 GitHub 上的 `GPSODE/`(GPSODE/GPSODE)是否为同一版本未核对 |
| ChemGen | 论文称 NRL Open License;仓库地址未找到 | 未取得 |
| yoctoFOAM | gitlab.hpc.cineca.it/exafoam/yoctoFOAM-herd | 2024-06 后不活跃,未取 |
| maorz1998/amgx4foam | GitHub | 与 PoliMi amgx4Foam 的关系未确认,未取 |
| Forge 系列的 ForgeSystem、SparseDitto、AUTO、CUDA Agent、GPUPhysBench、MSKernelBench | — | 查新时未找到公开代码 |
| KernelClaw、STARK、EGG、CuBridge、KLineage、CAKE、Kernel Forge、HPCAgent-Bench、PETSCAgent-Bench | — | 查新时没有逐一检查是否有公开仓库 |
