# OpenFOAM 非结构网格 GPU 算子自动生成与调优:查新调研包

检索截止 2026-11-18。课题设想:用 LLM coding agent 为 OpenFOAM(ESI v2606)的 laplacianFoam 与 reactingFoam 按算例自动生成并调优专用 GPU 算子,方法上参照 ForgeKernel / ForgeStencil,并在原求解器内单开关对照验证。

**核心判断:完整组合没有检到直接先例,但每个部件都已有强先例,不能按部件声称首创。** reactingFoam 化学一侧比查新前预想的拥挤(GPSODE、Cai 等、vttresearch/gpuFoam、ChemGen、AUTO);OpenFOAM v2606 官方已有 GPU 开发线,它没有并行化原始的 DIC/DILU 这类串行递推预条件器,而是新增近似的 aDIC/aDILU 和两阶段 Gauss-Seidel 来代替。化学侧"按机理在编译期生成专用 GPU kernel 并接入 OpenFOAM"已由 Cai 等(Fuel 2026)做过,剩余空间只在自动调优和 agent 工作方式上。当前的论文设想见第 13 份报告。

## 优先阅读

1. [三条线综合对照与立题判断](analysis/01_三条线综合对照与立题判断.md):核心判断、最需要正面比较的先例、不能再用的说法、仍成立的候选贡献、必须对照的基线、三份分线报告之间的不一致。
2. [线1:OpenFOAM GPU 移植查新](analysis/02_OpenFOAM_GPU移植查新.md):线性求解外挂、整体移植、官方 v2606 GPU 线、商业原生 GPU 求解器;外挂路线端到端收益受限的出处。
3. [线2:化学机理代码生成与 GPU 化学查新](analysis/03_化学机理代码生成与GPU化学查新.md):机理专用代码生成器、GPU 批量刚性积分、逐单元自适应步长的处理方法、OpenFOAM 集成、商业反应流求解器。
4. [线3:agent 生成与调优 HPC kernel 查新](analysis/04_agent生成与调优HPC_kernel查新.md):Forge 系列现状与引用核对、面向科学计算的 LLM 移植、评测可信度、迭代法验收的已有做法。
5. [相关 DSL 调研](analysis/05_相关DSL调研.md):非结构网格循环级 DSL、方程级 DSL、变换框架、稀疏按结构专用化、agent 与 DSL 结合的已有工作,以及对论文方向的含义。
6. 七个方向的系统调研(2026-11-20)。每份的正文依次是调研问题、与论文的关系、主要发现、对论文的影响、可信度、还没弄清的;调研代理的底稿原文放在附录:
   - [D1 现有的非结构网格 DSL 能写出 OpenFOAM 的哪些循环](analysis/06_D1_非结构DSL表达能力与边界.md)
   - [D2 OpenFOAM 一个时间步里有哪些循环,生成的代码能接到哪里](analysis/07_D2_OpenFOAM循环清单与接入点.md)
   - [D3 给 agent 设计受限的工作方式,已有哪些经验](analysis/08_D3_面向agent的DSL设计原则.md)
   - [D4 GPU 上怎么处理"后一步依赖前一步"的算子](analysis/09_D4_递推类算子与稀疏专用化.md)
   - [D5 着色、重排、布局这些执行方式的选择,到底有多重要](analysis/10_D5_数据相关的计划层决策.md)
   - [D6 怎么判定 agent 生成的代码是对的,怎么防止它作弊](analysis/11_D6_验收反作弊与评估指标.md)
   - [D7 各种 agent 系统是怎么工作的,对照组该怎么配](analysis/12_D7_agent工作流与基线配置.md)
7. [这篇论文要做什么:主贡献、方法、新意与实验方案](analysis/13_论文主贡献方法创新性与实验方案.md):根据七份方向报告重新梳理的论文设想,含三个先导实验和分层对比方案。**立题判断以这一份为准**,它与第 1 份不一致的地方以它为准。
8. [待手动下载清单](ref-paper/待手动下载清单.md):论文已全部补齐;只剩 2 项没有稳定下载地址的资料。

## 资料入口

| 内容 | 入口 | 范围 |
|---|---|---|
| 论文 | [文献索引与阅读摘要](ref-paper/文献索引与阅读摘要.md) | 194 条去重记录,全部有本地 PDF(含 OP2/PyOP2 族 G29–G50 和 DSL 调研新增的 D01–D30、七方向调研新增的 S01–S12;其中 33 篇为手动下载的出版商版本);另引用已有的 5 篇 Forge 论文 |
| 引文导出 | [BibTeX](ref-paper/references.bib)、[RIS](ref-paper/references.ris)、[CSV](ref-paper/文献目录.csv) | arXiv 首版日期与正式出版日期分列 |
| 手册与官方页面 | `ref-paper/manuals/` | STFC 的 gpuFOAM 幻灯片;OpenFOAM v2412、v2512、v2606 发布说明页;DeepFlame 2.0 博客页 |
| 源码 | [源码索引](ref-code/README.md) | 69 份快照(68 个仓库的固定提交,加 GPSODE 论文配套程序包;含 DSL 调研新增的 16 个);AmgX4Foam 与 zeptoFOAM 取自 GitHub 镜像,不是 CINECA 主库 |
| 待补资料 | [待手动下载清单](ref-paper/待手动下载清单.md) | 给出每项的链接、失败原因和应保存的文件名 |
| 检索过程 | [检索与版本记录](logs/检索与版本记录.md) | 检索路线、各来源可用情况、截断与去重、版本边界 |
| 质量检查 | [质量检查记录](logs/质量检查记录.md) | 文件、链接、PDF、元数据核查结果 |
| 原始查新报告 | `metadata/agent_reports/` | 三个检索代理的原始输出,未改动 |

## 证据边界

- 本包只做了检索、阅读和资料采集,**没有编译或运行任何求解器,没有任何本地性能数据**。所有性能数字都是作者或厂商自报。
- "有全文"不等于"已精读"。本轮各条只由检索代理核查了摘要、页面或部分正文,核实等级标在分线报告的每一行里。
- 这是定向查新,不声称穷尽。**中文文献基本没有覆盖**;首轮检索时学术检索 MCP 不可用(11-19 起的补查已可用,但 Scopus 和 ScienceDirect 未配置),Semantic Scholar 基本被限流;每条查询只取前 5–25 条。
- 源码是取回日默认分支(或指定分支)的快照,不一定等于对应论文的实验版本。

## 目录与使用

- `analysis/`:中文报告。
- `ref-paper/`:`fulltext/` 为 PDF,`text/` 为可搜索文本,`manuals/` 为幻灯片和官方页面,另有索引、引文导出和待手动下载清单。
- `ref-code/`:上游源码快照,保留原许可证,不含 `.git` 历史,未递归下载子模块。约 3.4 GB,其中 5 份是完整的 OpenFOAM 源码树(官方 GPU 线、OpenMP 线、SPUMA、OpenFOAM_HMM、stdpar 分支),各约 240 MB。
- `metadata/`:种子清单(`paper_seeds.csv`、`code_seeds.csv`)、采集状态(`paper_status.json`、`code_manifest.json`)、arXiv 与 Crossref 原始元数据、校验清单 `SHA256SUMS`。
- `scripts/`:`fetch_papers.py`、`fetch_code.py`(采集)、`build_indexes.py`(生成索引,不访问网络)。
- `logs/`:检索记录、质量检查和采集日志。

无需运行任何脚本即可阅读现有成果。采集脚本对已存在的文件和目录一律跳过,不会覆盖已用于报告的快照。

### 补齐手动下载的资料

1. 按[清单](ref-paper/待手动下载清单.md)里"保存为"一栏的文件名,把 PDF 放进 `ref-paper/fulltext/`。
2. 运行 `python3 scripts/fetch_papers.py`(只登记已有文件、生成文本,不重新下载已有的)和 `python3 scripts/build_indexes.py`。

### 没有重复保存的已有资料

- Forge 系列 5 篇论文:`ai4cfd/docs/literature/`。
- ForgeKernel、ForgeStencil 克隆:`ai4cfd/refcode/`。
- petsc4Foam:本机 OpenFOAM v2606 源码树的 `modules/external-solver/`。
- OP2-Common(760ac45b0f32)、nssolver-op2:`/home/superxcx/code/DG/review/ref-code/`;配套的 OP2 源码分析在同一调研包的 `analysis/17_HyRES_OP2适配性评估.md` 和 `18_HyRES_OP2与Kokkos双路径决策.md`。
- OPS(c0af0f124469)、OpenSBLI、devito:`/home/superxcx/code/test/cuda/express/refcode/`;OPS 论文在 `express/doc/literature/`。
- OP2 CUDA 优化论文(P36):`/home/superxcx/code/DG/review/ref-paper/fulltext/`。
