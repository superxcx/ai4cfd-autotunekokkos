#!/usr/bin/env python3
"""由 metadata/paper_status.json 与 metadata/code_manifest.json 生成索引、引文导出、
待手动下载清单和校验清单。不访问网络,可重复运行。"""
import csv, hashlib, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MD, RP, RC = ROOT/"metadata", ROOT/"ref-paper", ROOT/"ref-code"
LINE = {"openfoam-gpu": ("线1 OpenFOAM GPU 移植", "../analysis/02_OpenFOAM_GPU移植查新.md"),
        "chemistry": ("线2 化学机理代码生成与 GPU 化学", "../analysis/03_化学机理代码生成与GPU化学查新.md"),
        "agent-kernel": ("线3 agent 生成与调优 HPC kernel", "../analysis/04_agent生成与调优HPC_kernel查新.md"),
        "dsl": ("线4 相关 DSL 调研", "../analysis/05_相关DSL调研.md"),
        "survey": ("七方向调研新增素材", "../analysis/08_D3_面向agent的DSL设计原则.md")}
# 已有的 Forge 系列资料不重复下载,只引用现有路径
EXISTING = [
    ("F01", "ForgeKernel", "ForgeKernel: Self-Evolving Kernels Catching and Surpassing Experts and Agents", "2611.04998", "Chen_2026_ForgeKernel_arXiv_2611.04998.pdf"),
    ("F02", "JustGoal", "JustGoal: With Only a Goal, the AI Baseline Is Above the Expert Kernels", "2610.36434", "Chen_2026_JustGoal_arXiv_2610.36434.pdf"),
    ("F03", "ForgeTrain", "ForgeTrain: Forging Production-Grade Training Frameworks via Harness-Driven AI Development", "2609.13645", "He_2026_ForgeTrain_arXiv_2609.13645.pdf"),
    ("F04", "ForgeStencil", "ForgeStencil: Automating Per-Case Stencil Specialization from Kernels to 100+ Real Applications", "2609.06694", "Chen_2026_ForgeStencil_arXiv_2609.06694.pdf"),
    ("F05", "ForgeMegakernel", "ForgeMegakernel: A General Framework for Efficient Auto-Regressive Model Decode Megakernels", "2609.12379", "Li_2026_ForgeMegakernel_arXiv_2609.12379.pdf"),
]
st = json.loads((MD/"paper_status.json").read_text())
seeds = list(csv.DictReader(open(MD/"paper_seeds.csv", encoding="utf-8")))
order = [s["id"] for s in seeds if s["id"] in st]
papers = [st[i] for i in order]

def link(p):
    if p.get("doi"): return f"https://doi.org/{p['doi']}"
    return f"https://arxiv.org/abs/{p['arxiv']}"

# ---------- 文献索引 ----------
full = [p for p in papers if p["status"] == "fulltext"]
miss = [p for p in papers if p["status"] != "fulltext"]
out = ["# 文献索引与阅读摘要", "",
       f"检索日:2026-11-18。本轮新收 {len(papers)} 条去重记录:{len(full)} 份本地 PDF,{len(miss)} 条仅元数据(见[待手动下载清单](待手动下载清单.md))。"
       f"另有 {len(EXISTING)} 篇 Forge 系列论文沿用 `ai4cfd/docs/literature/` 中已有的 PDF,不重复保存。", "",
       "“有全文”与“逐页精读”分开:本轮各条只由检索代理核查了摘要、页面或部分正文,核实等级见对应分线报告,**没有逐页精读**。"
       "标题、作者和日期取自 arXiv API 或 Crossref 元数据;未取到元数据的条目只列编号和链接,不补写。", ""]
out += ["## 已有资料(Forge 系列)", ""]
for i, short, title, ax, fn in EXISTING:
    out.append(f"- **{i}_{short}** · {title} · arXiv:{ax} · [本地 PDF](../../literature/{fn})")
out.append("")
for key, (lname, rep) in LINE.items():
    out += [f"## {lname}", "", f"分线报告:[{Path(rep).name}]({rep})", ""]
    for p in [x for x in papers if x["line"] == key]:
        pid = f"{p['id']}_{p['short']}"
        out.append(f"### {pid} · {p.get('title') or '(未取到题名元数据)'}")
        out.append("")
        au = p.get("authors") or []
        if au: out.append(f"- 作者:{'; '.join(au[:12])}{' 等' if len(au) > 12 else ''}")
        d = []
        if p.get("date"): d.append(f"arXiv 首版日期:{p['date']}")
        if p.get("publication_date"): d.append(f"正式出版日期:{p['publication_date']}")
        if p.get("venue"): d.append(f"出处:{p['venue']}")
        if d: out.append("- " + ";".join(d))
        src = []
        if p.get("arxiv"): src.append(f"[arXiv:{p['arxiv']}{p.get('arxiv_version','')}](https://arxiv.org/abs/{p['arxiv']})")
        if p.get("doi"): src.append(f"[{p['doi']}](https://doi.org/{p['doi']})")
        out.append("- 来源:" + ";".join(src))
        if p["status"] == "fulltext":
            out.append(f"- 资料状态:全文。[本地 PDF](fulltext/{pid}.pdf);[可搜索文本](text/{pid}.txt);{p.get('pages','?')} 页")
        else:
            out.append("- 资料状态:仅元数据,未取得全文,见[待手动下载清单](待手动下载清单.md)")
        if p.get("note"): out.append(f"- 备注:{p['note']}")
        out.append("")
(RP/"文献索引与阅读摘要.md").write_text("\n".join(out), encoding="utf-8")

# ---------- CSV ----------
with open(RP/"文献目录.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["id", "line", "title", "authors", "date", "publication_date", "venue", "doi", "arxiv", "arxiv_version", "status", "reading_scope", "url", "local_pdf", "pages", "sha256", "note"])
    for i, short, title, ax, fn in EXISTING:
        w.writerow([f"{i}_{short}", "forge-existing", title, "", "", "", "", "", ax, "", "fulltext_existing", "见 ai4cfd/docs/literature", f"https://arxiv.org/abs/{ax}", f"../literature/{fn}", "", "", "已有资料,未重复下载"])
    for p in papers:
        w.writerow([f"{p['id']}_{p['short']}", p["line"], p.get("title", ""), "; ".join(p.get("authors") or []), p.get("date", ""), p.get("publication_date", ""),
                    p.get("venue", ""), p.get("doi", ""), p.get("arxiv", ""), p.get("arxiv_version", ""), p["status"], "仅检索代理核查,未逐页精读",
                    link(p), p.get("local_pdf", ""), p.get("pages", ""), p.get("sha256", ""), p.get("note", "")])

# ---------- BibTeX / RIS ----------
def esc(s): return (s or "").replace("{", "").replace("}", "").replace("&", r"\&")
bib, ris = [], []
for p in papers:
    if not p.get("title"): continue
    year = (p.get("publication_date") or p.get("date") or "")[:4]
    key = f"{p['id']}_{re.sub(r'[^A-Za-z0-9]', '', p['short'])}"
    au = p.get("authors") or []
    f = [f"  title = {{{esc(p['title'])}}}", f"  author = {{{' and '.join(esc(a) for a in au)}}}", f"  year = {{{year}}}"]
    typ = "article" if p.get("venue") else "misc"
    if p.get("venue"): f.append(f"  journal = {{{esc(p['venue'])}}}")
    if p.get("doi"): f.append(f"  doi = {{{p['doi']}}}")
    if p.get("arxiv"): f += [f"  eprint = {{{p['arxiv']}}}", "  archivePrefix = {arXiv}"]
    f.append(f"  url = {{{link(p)}}}")
    bib.append(f"@{typ}{{{key},\n" + ",\n".join(f) + "\n}\n")
    r = ["TY  - " + ("JOUR" if p.get("venue") else "GEN"), f"ID  - {key}", f"TI  - {p['title']}"] + [f"AU  - {a}" for a in au]
    if year: r.append(f"PY  - {year}")
    if p.get("venue"): r.append(f"JO  - {p['venue']}")
    if p.get("doi"): r.append(f"DO  - {p['doi']}")
    r += [f"UR  - {link(p)}", "ER  - ", ""]
    ris.append("\n".join(r))
(RP/"references.bib").write_text("\n".join(bib), encoding="utf-8")
(RP/"references.ris").write_text("\n".join(ris), encoding="utf-8")

# ---------- 待手动下载清单 ----------
man = json.loads((MD/"code_manifest.json").read_text()) if (MD/"code_manifest.json").exists() else []
o = ["# 待手动下载清单", "",
     "以下条目自动下载失败。下载后**按“保存为”一栏的文件名**放入对应目录,然后运行 `python3 scripts/fetch_papers.py` 与 `python3 scripts/build_indexes.py`,"
     "索引、校验值和可搜索文本会自动补齐(已有文件不会被重新下载或覆盖)。", "",
     f"## 论文({len(miss)} 篇)", "", "保存目录:`ref-paper/fulltext/`", "",
     "| 编号 | 题名 | 链接 | 保存为 | 自动下载失败原因 |", "|---|---|---|---|---|"]
for p in miss:
    reason = "; ".join(p.get("failures") or ["未知"]).replace("|", "/")
    reason = re.sub(r"https?://\S+", lambda m: m.group(0)[:60] + ("…" if len(m.group(0)) > 60 else ""), reason)
    o.append(f"| {p['id']} | {(p.get('title') or '(未取到题名)').replace('|', '/')} | {link(p)} | `{p['id']}_{p['short']}.pdf` | {reason[:260]} |")
cm = [m for m in man if m.get("status") != "snapshot"]
o += ["", f"## 源码仓库({len(cm)} 个)", "", "保存目录:`ref-code/<名称>/`(解包后的源码,不需要 `.git`)。放好后运行 `python3 scripts/build_indexes.py`。", "",
      "| 名称 | 仓库 | 自动获取失败原因 |", "|---|---|---|"]
for m in cm: o.append(f"| {m['name']} | {m['url']} | {m.get('failure','').replace('|','/')[:200]} |")
extra = MD/"manual_extra.md"
if extra.exists(): o += ["", extra.read_text(encoding="utf-8").rstrip()]
(RP/"待手动下载清单.md").write_text("\n".join(o) + "\n", encoding="utf-8")

# ---------- 源码索引 ----------
c = ["# 参考源码快照", "",
     "以下源码取自各仓库默认分支在取回日的提交,解包自 GitHub 源码归档,**不含 `.git` 历史**,未递归下载子模块,未编译或运行。"
     "默认分支快照不一定等于对应论文的实验版本。完整 SHA、归档 SHA256、字节数见[清单](../metadata/code_manifest.json)。", "",
     "已有的 ForgeKernel、ForgeStencil 克隆在 `ai4cfd/refcode/`,不在此重复保存。", ""]
for key, (lname, rep) in LINE.items():
    rows = [m for m in man if m.get("line") == key]
    if not rows: continue
    c += [f"## {lname}", "", "| 项目 | 仓库 | 固定提交 | 分支 / 提交日期 | 许可证文件 | 本地入口 | 备注 |", "|---|---|---|---|---|---|---|"]
    for m in rows:
        if m.get("status") == "snapshot" or (RC/m["name"]).is_dir():
            c.append(f"| {m['name']} | [{m['repo']}]({m['url']}) | `{(m.get('commit') or '手动放入')[:12]}` | {m.get('branch') or '?'} / {m.get('commit_date') or '未取到'} | {', '.join(m.get('license_files') or []) or '根目录未见'} | [{m['name']}]({m['name']}/) | {m.get('note','')} |")
        else:
            c.append(f"| {m['name']} | [{m['repo']}]({m['url']}) | — | — | — | 未取得,见[清单](../ref-paper/待手动下载清单.md) | {m.get('note','')} |")
    c.append("")
ex = MD/"code_not_fetched.md"
if ex.exists(): c += [ex.read_text(encoding="utf-8").rstrip(), ""]
(RC/"README.md").write_text("\n".join(c), encoding="utf-8")

# ---------- 校验清单(论文、报告、清单;源码以归档 SHA256 记录在 code_manifest) ----------
lines = []
for d in ("ref-paper/fulltext", "analysis", "metadata/agent_reports"):
    for p in sorted((ROOT/d).rglob("*")):
        if p.is_file(): lines.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT)}")
(MD/"SHA256SUMS").write_text("\n".join(lines) + "\n")
print(f"论文 {len(papers)}: 全文 {len(full)}, 仅元数据 {len(miss)}; 源码 {len(man)}: 快照 {len(man)-len(cm)}, 未取得 {len(cm)}")
