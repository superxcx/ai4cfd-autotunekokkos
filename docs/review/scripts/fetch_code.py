#!/usr/bin/env python3
"""按 metadata/code_seeds.csv 取各仓库默认分支当前提交的源码归档,解包到 ref-code/<name>/(不含 .git)。
已存在的目录跳过,不覆盖已用于报告的固定快照。超过上限的归档只记录元数据。"""
import csv, hashlib, io, json, re, subprocess, sys, tarfile, time
from datetime import date
from pathlib import Path
import requests
ROOT = Path(__file__).resolve().parents[1]
RC, MD = ROOT/"ref-code", ROOT/"metadata"
CAP = 250*1024*1024
S = requests.Session(); S.headers.update({"User-Agent": "literature-review-fetch/1.0"})
MAN = MD/"code_manifest.json"
man = {m["name"]: m for m in json.loads(MAN.read_text())} if MAN.exists() else {}
only = set(sys.argv[1:])
for s in csv.DictReader(open(MD/"code_seeds.csv", encoding="utf-8")):
    name, repo = s["name"], s["repo"]
    if only and name not in only: continue
    dest = RC/name
    if dest.exists() and man.get(name, {}).get("status") == "snapshot": print(name, "已存在,跳过"); continue
    # repo 可写成 owner/name(GitHub),或完整 GitLab 地址,可加 @分支
    ref = "HEAD"
    if "@" in repo: repo, ref = repo.split("@", 1)
    gitlab = repo.startswith("https://")
    m = {"name": name, "line": s["line"], "repo": repo.split("//")[-1].split("/", 1)[-1] if gitlab else repo,
         "url": repo if gitlab else f"https://github.com/{repo}", "note": s["note"], "retrieved": str(date.today())}
    try:
        out = subprocess.run(["git", "ls-remote", "--symref", m["url"], ref], capture_output=True, text=True, timeout=180,
                             env={"GIT_TERMINAL_PROMPT": "0", "PATH": "/usr/bin:/bin"})
        if out.returncode != 0: raise RuntimeError("git ls-remote 失败: " + out.stderr.strip()[:120])
        br = re.search(r"ref: refs/heads/(\S+)\s+HEAD", out.stdout); sha = re.search(r"^([0-9a-f]{40})\s", out.stdout, re.M)
        if not sha: raise RuntimeError(f"未找到引用 {ref}")
        m["branch"], m["commit"] = (br.group(1) if br else (ref if ref != "HEAD" else None)), sha.group(1)
        try:
            r = S.get(f"{m['url']}/{'-/' if gitlab else ''}commit/{m['commit']}.patch", timeout=60)
            d = re.search(r"^Date: (.+)$", r.text, re.M) if r.status_code == 200 else None
            m["commit_date"] = d.group(1) if d else None
        except Exception: m["commit_date"] = None
        m["archive_url"] = (f"{m['url']}/-/archive/{m['commit']}/archive.tar.gz" if gitlab
                            else f"https://codeload.github.com/{repo}/tar.gz/{m['commit']}")
        buf, h, n = io.BytesIO(), hashlib.sha256(), 0
        with S.get(m["archive_url"], stream=True, timeout=300) as r:
            if r.status_code != 200: raise RuntimeError(f"归档 HTTP {r.status_code}")
            for chunk in r.iter_content(1 << 20):
                n += len(chunk)
                if n > CAP: raise RuntimeError(f"归档超过 {CAP>>20} MB 上限,只记录元数据")
                buf.write(chunk); h.update(chunk)
        m["archive_sha256"], m["bytes"] = h.hexdigest(), n
        buf.seek(0); dest.mkdir(parents=True, exist_ok=True); skipped = 0
        with tarfile.open(fileobj=buf, mode="r:gz") as tf:
            for ti in tf:
                parts = ti.name.split("/", 1)
                if len(parts) < 2 or not parts[1]: continue
                ti.name = parts[1]
                if ti.issym() or ti.islnk():
                    if ti.linkname.startswith("/") or ".." in ti.linkname.split("/"): skipped += 1; continue
                try: tf.extract(ti, dest, filter="data")
                except Exception: skipped += 1
        m["skipped_entries"] = skipped
        lic = [p.name for p in dest.iterdir() if re.match(r"(?i)(licen[cs]e|copying|notice)", p.name)]
        m["license_files"] = sorted(lic)
        m["status"] = "snapshot"
    except Exception as e:
        m["status"] = "metadata_only"; m["failure"] = str(e)[:200]
    man[name] = m
    MAN.write_text(json.dumps(list(man.values()), ensure_ascii=False, indent=1))
    print(name, m["status"], m.get("commit", "")[:12], m.get("bytes"), m.get("failure", ""), flush=True)
    time.sleep(2)
