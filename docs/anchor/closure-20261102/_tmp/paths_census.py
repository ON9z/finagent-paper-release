# -*- coding: utf-8 -*-
# ⛔ SUPERSEDED（2026-11-02）：本文件的域展开已被 `scripts/_auto_path_census.py` **唯一实现**取代，
#    ⛔ 不要再跑它取数（两份实现会各自漂）；保留只为历史对照。
"""自动通路域普查：Claude 钩子 + 计划任务 + 其它入口（2026-11-02）。

⚠ 为什么要有这个：本线 23 条「仍成立」的证据都写成「.githooks 与 scheduler.py 内 0 命中 ⇒ 无自动通路」。
   那个域**不止这两个**。本脚本只做一件事：把「自动通路」这个域的**名字**列全（准则 24）。
⛔ 只读。
"""
from __future__ import annotations

import json
import pathlib
import sys

HOME = pathlib.Path(r"C:/Users/<USER>")
FILES = [
    HOME / ".claude/settings.json",
    HOME / "finagent/.claude/settings.json",
    HOME / "finagent/.claude/settings.local.json",
]
TASKS = pathlib.Path(r"C:/Users/<USER>/finagent/docs/anchor/closure-20261102/_tmp/finagent_tasks.json")


def hooks():
    print("=" * 78)
    print("① Claude 钩子（settings*.json）")
    print("=" * 78)
    total = 0
    for f in FILES:
        print(f"\n--- {f}")
        if not f.exists():
            print("    （文件不存在）")
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            print("    解析失败：", e)
            continue
        h = d.get("hooks") or {}
        if not h:
            print("    （无 hooks 键）")
            continue
        for ev, arr in h.items():
            n = sum(len(g.get("hooks", [])) for g in arr)
            total += n
            print(f"    {ev}: {len(arr)} 组 / {n} 个钩子")
            for g in arr:
                for hk in g.get("hooks", []):
                    print(f"       · {hk.get('type')} | {str(hk.get('command',''))[:130]}")
    print(f"\n⇒ Claude 钩子合计 {total} 个")


def tasks():
    print("\n" + "=" * 78)
    print("② Windows 计划任务（Get-ScheduledTask，⚠ 不是 schtasks）")
    print("=" * 78)
    d = json.loads(TASKS.read_text(encoding="utf-8", errors="replace"))
    if isinstance(d, dict):
        d = [d]
    ab = [t for t in d if not any(k in t["Name"] for k in ("Futures",))]
    print(f"FinAgent 相关 {len(d)} 个；其中**非期货线** {len(ab)} 个：")
    for t in sorted(ab, key=lambda x: x["Name"]):
        print(f"    [{t['State']:9s}] {t['Path']}{t['Name']:<28s} {t['Exec']} {t['Args'][:90]}")
    print(f"\n（期货线任务 {len(d)-len(ab)} 个未逐条列 —— 属独立线，与本表 77 条无关）")


def others():
    print("\n" + "=" * 78)
    print("③ 其它可能承载自动通路的入口（逐个存在性）")
    print("=" * 78)
    cands = [
        HOME / "finagent/.githooks/pre-commit",
        HOME / "finagent/.git/hooks/pre-commit",
        HOME / "finagent/src/agent/scheduler.py",
        HOME / "finagent/watchdog_hidden.vbs",
        HOME / "finagent/.github/workflows",
        HOME / "finagent/.gitlab-ci.yml",
        HOME / "finagent/Jenkinsfile",
        HOME / "AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Startup",
    ]
    for c in cands:
        print(f"    {'EXISTS ' if c.exists() else 'absent '} {c}")
    st = HOME / "AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Startup"
    if st.exists():
        for p in st.iterdir():
            print(f"       · 启动目录项：{p.name}")


if __name__ == "__main__":
    hooks()
    tasks()
    others()
    sys.exit(0)
