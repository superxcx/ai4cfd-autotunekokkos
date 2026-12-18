# D5 补充检索:只读到摘要页或开放 PDF 的来源(2026-11-20)

请求均未携带本机路径、用户名、邮箱;未绕过任何 403 或登录跳转。

| 来源 | 读到的程度 | 状态 |
|---|---|---|
| Giuliani, Krivodonova, "Edge coloring in unstructured CFD codes", arXiv:1601.07613 | 开放 PDF 全文(已存本目录 `Giuliani_Krivodonova_arXiv1601.07613_EdgeColoring.pdf`),读了 §1、§5.1 和表 7 | A |
| Zhang 等, "Re-evaluation of Atomic Operations and Graph Coloring for Unstructured Finite Volume GPU Simulations", SBAC-PAD 2020, https://sol.sbc.org.br/index.php/sbac-pad/article/view/35068 | 只读到出版页摘要(PHengLEI,V100;原子加比优化着色在所有算例更快;求和约 2 倍,求最大值 1.5–2 倍;整体 GPU 相对 18 个 MPI 进程最高 4.8 倍) | B |
| Stone, Walden, Nielsen, Nastac, Zubair, "Performance Optimization Methods for a Memory-Bound, Unstructured-Grid CFD Application on Massively Parallel GPU Platforms"(FUN3D),https://ntrs.nasa.gov/citations/20220002949 | 只读到摘要页(MI100 上用寄存器/共享内存聚合代替直接全局原子,个别核提升近 500%;V100、A100 在双精度原子主导的核上优于 MI100) | B |
| Applied Sciences 13(10):6193(2023,生产级 CFD 代码,face 着色/规约 vs 原子) | MDPI 返回 403,只见到搜索结果摘要片段 | 需要手动下载 |
| Applied Sciences 12(15):7603(2022,FVM 网格重排方法比较) | MDPI 返回 403,未读 | 需要手动下载 |
| Advances in Aerodynamics 3:… (doi 10.1186/s42774-021-00073-y,生产级非结构 FV CFD 的 GPU 加速,含"网格循环模式"与 K80/V100 对比的搜索片段) | Springer 跳转到登录授权地址,未读 | 需要手动下载 |
