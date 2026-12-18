#!/usr/bin/env python3
"""按 metadata/paper_seeds.csv 取元数据与全文。可重复运行:已有 PDF 跳过。
来源:arXiv API/PDF、Crossref、OpenAlex(开放获取位置)。请求不带任何个人信息。"""
import csv, hashlib, json, re, subprocess, sys, time, xml.etree.ElementTree as ET
from pathlib import Path
import requests
ROOT = Path(__file__).resolve().parents[1]
FT, TX, MD = ROOT/"ref-paper/fulltext", ROOT/"ref-paper/text", ROOT/"metadata"
UA = {"User-Agent": "literature-review-fetch/1.0"}
S = requests.Session(); S.headers.update(UA)
STATUS = MD/"paper_status.json"
status = json.loads(STATUS.read_text()) if STATUS.exists() else {}
def get(url, tries=4, **kw):
    err = None
    for i in range(tries):
        try:
            r = S.get(url, timeout=60, **kw)
            if r.status_code in (429, 503):
                err = f"HTTP {r.status_code}"; time.sleep(8*(i+1)); continue
            return r, None
        except Exception as e:
            err = type(e).__name__; time.sleep(4*(i+1))
    return None, err
def save_pdf(url, dest):
    r, err = get(url, allow_redirects=True)
    if r is None: return False, err
    if r.status_code != 200: return False, f"HTTP {r.status_code}"
    if not r.content.startswith(b"%PDF"): return False, "返回内容不是 PDF(可能是登录/落地页)"
    dest.write_bytes(r.content); return True, None
seeds = list(csv.DictReader(open(MD/"paper_seeds.csv", encoding="utf-8")))
only = set(sys.argv[1:])
# arXiv 元数据批量
ids = [s["arxiv"] for s in seeds if s["arxiv"]]
ameta = {}
for i in range(0, len(ids), 40):
    r, err = get("http://export.arxiv.org/api/query?max_results=100&id_list=" + ",".join(ids[i:i+40]))
    if r is None or r.status_code != 200: print("arXiv API 失败", err or r.status_code); continue
    ns = {"a": "http://www.w3.org/2005/Atom"}
    for e in ET.fromstring(r.text).findall("a:entry", ns):
        full = e.find("a:id", ns).text.rsplit("/abs/", 1)[-1]
        m = re.match(r"(.+?)(v\d+)$", full)
        ameta[m.group(1)] = {"version": m.group(2), "title": " ".join(e.find("a:title", ns).text.split()),
            "authors": [a.find("a:name", ns).text for a in e.findall("a:author", ns)],
            "published": e.find("a:published", ns).text[:10], "updated": e.find("a:updated", ns).text[:10]}
    time.sleep(4)
(MD/"arxiv_metadata.json").write_text(json.dumps(ameta, ensure_ascii=False, indent=1))
for s in seeds:
    pid = s["id"]
    if only and pid not in only: continue
    st = status.get(pid, {}); st.update(id=pid, line=s["line"], short=s["short"], arxiv=s["arxiv"], doi=s["doi"], note=s["note"])
    dest = FT/f"{pid}_{s['short']}.pdf"
    fails = []
    if s["arxiv"] and s["arxiv"] in ameta:
        st.update(title=ameta[s["arxiv"]]["title"], authors=ameta[s["arxiv"]]["authors"],
                  date=ameta[s["arxiv"]]["published"], arxiv_version=ameta[s["arxiv"]]["version"])
    if s["doi"] and not st.get("crossref_checked"):
        r, err = get("https://api.crossref.org/works/" + s["doi"])
        if r is not None and r.status_code == 200:
            m = r.json()["message"]
            (MD/"crossref").mkdir(exist_ok=True); (MD/"crossref"/f"{pid}.json").write_text(json.dumps(m, ensure_ascii=False))
            st["crossref_checked"] = True
            st.setdefault("title", (m.get("title") or [""])[0])
            st.setdefault("authors", [f"{a.get('family','')}, {a.get('given','')}" for a in m.get("author", [])])
            st["venue"] = (m.get("container-title") or [""])[0]
            dp = (m.get("published") or m.get("issued") or {}).get("date-parts", [[None]])[0]
            st["publication_date"] = "-".join(str(x) for x in dp if x)
        else: fails.append(f"Crossref: {err or r.status_code}")
        time.sleep(1)
    if not dest.exists():
        ok = False
        if s["arxiv"]:
            ok, err = save_pdf("https://arxiv.org/pdf/" + s["arxiv"], dest)
            if ok: st["pdf_source"] = "https://arxiv.org/pdf/" + s["arxiv"] + st.get("arxiv_version", "")
            else: fails.append(f"arXiv PDF: {err}")
            time.sleep(4)
        if not ok and s["doi"]:
            r, err = get("https://api.openalex.org/works/doi:" + s["doi"])
            cands = []
            if r is not None and r.status_code == 200:
                w = r.json()
                for loc in [w.get("best_oa_location")] + (w.get("locations") or []):
                    if loc and loc.get("pdf_url") and loc["pdf_url"] not in cands: cands.append(loc["pdf_url"])
                st["oa_status"] = (w.get("open_access") or {}).get("oa_status")
            else: fails.append(f"OpenAlex: {err or r.status_code}")
            for u in cands[:4]:
                ok, err = save_pdf(u, dest)
                if ok: st["pdf_source"] = u; break
                fails.append(f"{u}: {err}")
            if not cands and r is not None and r.status_code == 200: fails.append("OpenAlex 未给出开放获取 PDF 位置")
            time.sleep(1)
    if dest.exists():
        b = dest.read_bytes()
        st.update(status="fulltext", local_pdf=f"ref-paper/fulltext/{dest.name}", bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
        txt = TX/f"{pid}_{s['short']}.txt"
        if not txt.exists(): subprocess.run(["pdftotext", "-layout", str(dest), str(txt)], capture_output=True)
        try: st["pages"] = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(dest)], capture_output=True, text=True).stdout).group(1))
        except Exception: pass
        st.pop("failures", None)
    else:
        st.update(status="metadata_only", failures=fails)
    status[pid] = st
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=1))
    print(pid, st["status"], "; ".join(fails)[:160], flush=True)
