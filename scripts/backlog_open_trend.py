# -*- coding: utf-8 -*-
"""量「未收口」的历史趋势 —— 用【同一个口径】（backlog_status.parse）跑历史快照。

⛔ 不改任何被跟踪的文件：全部落到 logs/tmp/（gitignore）。
⭐ 口径同一性：monkeypatch bs.BACKLOG 指向历史副本，parse() 里两处读（:267 / :392）
   都走这个常量 ⇒ 与今天跑的是【同一个函数】。
"""
import subprocess
import pathlib
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
sys.path.insert(0, str(ROOT))
TMP = ROOT / "logs" / "tmp"
REL = "docs/backlog-master-20260917.md"

import scripts.backlog_status as bs  # noqa: E402


def sh(*a):
    return subprocess.run(a, cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


revs = sh("git", "log", "--format=%H|%ad|%s", "--date=format:%Y-%m-%d %H:%M",
          "--reverse", "--", REL).strip().splitlines()
print("该文件的提交数 =", len(revs))
if len(revs) < 2:
    sys.exit("⛔ 历史不足")

# 取：第一笔 + 均匀抽样（最多 25 个点）+ 最后一笔
picks = []
if len(revs) <= 25:
    picks = list(range(len(revs)))
else:
    step = (len(revs) - 1) / 24.0
    picks = sorted({int(round(i * step)) for i in range(25)} | {0, len(revs) - 1})

rows = []
for i in picks:
    sha, ts, subj = revs[i].split("|", 2)
    blob = subprocess.run(["git", "show", "%s:%s" % (sha, REL)], cwd=str(ROOT),
                          capture_output=True).stdout
    p = TMP / ("_hist_%s.md" % sha[:10])
    p.write_bytes(blob)
    bs.BACKLOG = p
    d = bs.parse()
    rows.append((ts, sha[:8], d.get("total"), d.get("open"), len(blob), subj[:40]))
    print("  %s %s  total=%-4s open=%-4s  %8d B  %s" % rows[-1])

bs.BACKLOG = ROOT / REL
d = bs.parse()
print()
print("✅ 现 HEAD 复量（应为 571/134）: total=%s open=%s" % (d.get("total"), d.get("open")))
