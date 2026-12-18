# Forge 系列论文索引

核对日期：2026-11-04。范围为 ForgeKernel 本文、直接关联的 JustGoal，以及官方仓库关联的 Forge 系列工作；不是整个 GPU kernel 自动生成领域的穷尽综述。

| 工作 | 完整标题 | arXiv / 本地版本 | PDF |
|---|---|---|---|
| ForgeKernel | ForgeKernel: Self-Evolving Kernels Catching and Surpassing Experts and Agents | [2611.04998](https://arxiv.org/abs/2611.04998), v1，16 页 | [PDF](Chen_2026_ForgeKernel_arXiv_2611.04998.pdf) |
| JustGoal | JustGoal: With Only a Goal, the AI Baseline Is Above the Expert Kernels | [2610.36434](https://arxiv.org/abs/2610.36434), v1，20 页 | [PDF](Chen_2026_JustGoal_arXiv_2610.36434.pdf) |
| ForgeTrain | ForgeTrain: Forging Production-Grade Training Frameworks via Harness-Driven AI Development | [2609.13645](https://arxiv.org/abs/2609.13645), v1，21 页 | [PDF](He_2026_ForgeTrain_arXiv_2609.13645.pdf) |
| ForgeStencil | ForgeStencil: Automating Per-Case Stencil Specialization from Kernels to 100+ Real Applications | [2609.06694](https://arxiv.org/abs/2609.06694), v2，17 页 | [PDF](Chen_2026_ForgeStencil_arXiv_2609.06694.pdf) |
| ForgeMegakernel | ForgeMegakernel: A General Framework for Efficient Auto-Regressive Model Decode Megakernels | [2609.12379](https://arxiv.org/abs/2609.12379), v1，14 页 | [PDF](Li_2026_ForgeMegakernel_arXiv_2609.12379.pdf) |

## 阅读关系

- **ForgeKernel**：参照驱动的架构分析、milestone 课程、跨运行硬件知识复用，以及把验证通过的实现晋升为下一代参照。arXiv v1 提交于 2026-11-03。它的参考文献 [5] 明确引用 JustGoal。
- **JustGoal**：研究仅给目标与约束的通用 coding agent 基线，检验专用优化工作流在相同模型和任务范围下的额外价值。不是 ForgeKernel 的另一个标题。
- **ForgeTrain**：把同类专用实现思路扩展到完整训练框架，以参照框架和分阶段等价性约束控制生成与优化。
- **ForgeStencil**：针对 stencil 配置生成专用 CUDA 实现，并由应用级 agent 将优化集成到真实科学与工业程序；与 CFD 方向最直接相关。
- **ForgeMegakernel**：以 milestone 知识库和独立中间状态检查生成模型解码 megakernel，关注跨算子融合、调度和同步。

针对 CFD 的建议阅读顺序：ForgeStencil → ForgeKernel → JustGoal → ForgeTrain → ForgeMegakernel。这是按应用相关性给出的判断，不代表论文的先后依赖。

## 版本与证据边界

- 仓库 [refcode/ForgeKernel/kernels/README.md](../../refcode/ForgeKernel/kernels/README.md) 链接 [OpenReview 同名稿](https://openreview.net/forum?id=EtV3f5BPD4)，标注为 ICLR 2027 审稿中。本次 OpenReview 页面/PDF API 返回 HTTP 403，因此未独立核实其当前评审状态，也未比较该稿与 arXiv 稿的差异。
- ForgeTrain 官方仓库另有 [技术报告 PDF](https://github.com/OpenBMB/ForgeTrain/blob/main/assets/forgetrain_paper.pdf)。本次发现它与 arXiv 版本的作者列表及摘要不同；本目录保存有 arXiv 编号的版本，未把两者作为独立论文计数。
- 本地 ForgeKernel README 的实验统计与新 arXiv 摘要并不完全一致。写作引用应明确版本，不应将不同版本数字拼接。
- 五份 PDF 均检查了 PDF 文件头、页数和首页标题。来源、版本、文件大小和 SHA-256 见 `forge_papers_manifest.json`。
- 本次通过 arXiv 项目名检索、官方 GitHub 仓库、PDF 首页与参考文献交叉核对。通用 web 搜索接口报错，OpenAlex 返回 HTTP 429；因此这里只声称已核实五篇，不声称没有其他相关论文。

## 扩展检索入口

ForgeKernel 的参考文献还包括 K-Search、CAKE、CuBridge、KLineage、KernelClaw、STARK、EGG、GEAK、Astra、CUDA-L1、Kevin 和 AlphaEvolve 等方法，以及 FlashAttention、FlashInfer 等算子/系统论文。它们属于方法背景或对比工作，不属于上述五篇 Forge 系列论文。本次没有把参考文献中的软件条目、排行榜和硬件手册当作论文，也没有批量下载这些扩展文献。

## 代码位置

文献相关代码统一放在 [`ai4cfd/refcode`](../../refcode/)。现有 ForgeKernel 完整仓库位于 [`ForgeKernel/`](../../refcode/ForgeKernel/)；ForgeStencil 官方完整源码位于 [`ForgeStencil/`](../../refcode/ForgeStencil/)（Git 浅克隆）；此前分析使用的选定文件仍保存在 [`source_snapshot/`](../../refcode/ForgeStencil/source_snapshot/)。
