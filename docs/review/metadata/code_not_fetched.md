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
