# -*- coding: utf-8 -*-
"""把 `AUDIT-S*.json` 合账 —— 未收口「脱节 / 落后 / 矛盾」审计的**汇总器**。

为什么有它：8 个分片各写各的，**「哪几类病、各多少条、哪些能闭」这个数必须由一处产生**。
⛔ 不许人肉数（本项目教训：「人手维护的数必然腐烂 ⇒ 写命令别写数字」）。

它同时**机械地验**作业单里那条硬规矩：
  凡 `verdict ∈ {stale, ok}` 的条目，必须有非空 `probe` 与 `probe_out`
  —— ⛔ 没有 probe 的判定只能写 `unverifiable`（「我没查出来」≠「它没问题」）。
  违规项**逐条列出**，⛔ 不静默通过。

用法:
    python -X utf8 scripts/audit_staleness_rollup.py [--dir docs/audit-staleness-20260925]
ASCII-only stdout.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import hashlib
import json
import pathlib
import sys

CLASSES = ["D%d" % i for i in range(1, 14)]
NEEDS_PROBE = {"stale", "ok"}


def _norm_class(v) -> list[str]:
    if v is None:
        return []
    if isinstance(v, str):
        v = [v]
    out = []
    for x in v:
        s = str(x).strip().upper()
        if s in CLASSES and s not in out:
            out.append(s)
    return out


def _sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12]


def _d6plus(rows: list[dict]) -> int:
    n = 0
    for r in rows:
        v = r.get("class")
        vs = v if isinstance(v, list) else [v]
        for x in vs:
            s = str(x)
            if s.startswith("D") and s[1:].isdigit() and int(s[1:]) >= 6:
                n += 1
    return n


def _fingerprint(src: pathlib.Path, trk: pathlib.Path) -> bool:
    """打印每片的【内容指纹】，并把「tracked 副本是否 = 工作副本」摆在明处。

    ⚠⚠ 为什么必须有这一段（2026-09-25 实伤）：我合账时读的是 `docs/audit-staleness-20260925/`
    里的 **tracked 副本**，而那批副本是我 `cp` 的一次**时点快照**。S4/S6/S7 三片的 §8 结果
    那时**已经躺在工作副本里**（合计 133 次命中），但没被拷进去 ⇒ 我读到的 D6–D13 = 0
    是**快照时点伪影**，而我还据此对三片下了「你们没做 §8」的错误诊断。
    ⇒ 判据：**⛔ 别用一次快照当合账输入**（准则：代理量当锚点会双向错）。
    """
    ok = True
    print("\n【指纹】片  tracked(sha8/bytes/mtime)        工作副本(sha8/bytes/mtime)       一致?  D1-D5  D6+")
    for i in range(1, 9):
        name = "AUDIT-S%d.json" % i
        f_t, f_s = trk / name, src / name
        if not f_t.exists() and not f_s.exists():
            continue
        def cell(p):
            if not p.exists():
                return ("--------", 0, "--:--:--"), []
            rows = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(rows, dict):
                rows = rows.get("rows", [])
            return (_sha(p), p.stat().st_size,
                    datetime.datetime.fromtimestamp(p.stat().st_mtime).strftime("%H:%M:%S")), rows
        (h1, s1, m1), r1 = cell(f_t)
        (h2, s2, m2), r2 = cell(f_s)
        same = h1 == h2
        ok = ok and same
        print("  S%-2d  %s/%7d/%s   %s/%7d/%s   %-4s  %-5d  %d"
              % (i, h1, s1, m1, h2, s2, m2, "✅" if same else "⚠️异", len(r1), _d6plus(r2)))
    if not ok:
        print("  ⇒ ⚠ **tracked 副本 ≠ 工作副本** ⇒ 合账必须读【工作副本】")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="docs/audit-staleness-20260925",
                    help="tracked 产物目录（耐久家）")
    ap.add_argument("--src", default="logs/tmp_handoff",
                    help="工作副本目录（分片真正写的地方）—— 合账读这里")
    ap.add_argument("--sync", action="store_true", help="把工作副本拷进 tracked 目录并逐字节复核")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    src, trk = pathlib.Path(a.src), pathlib.Path(a.dir)

    if a.sync:
        n = 0
        for f in sorted(src.glob("AUDIT-S*.json")) + sorted(src.glob("AUDIT-S*.md")):
            dst = trk / f.name
            data = f.read_bytes()
            dst.write_bytes(data)
            assert _sha(dst) == _sha(f), "同步后不一致: %s" % f.name
            n += 1
        print("已同步 %d 个文件（逐字节复核通过）" % n)

    _fingerprint(src, trk)

    per_shard: dict[str, list[dict]] = {}
    missing = []
    for i in range(1, 9):
        f = src / ("AUDIT-S%d.json" % i)
        if not f.exists():
            missing.append(i)
            continue
        rows = json.loads(f.read_text(encoding="utf-8"))
        if isinstance(rows, dict):
            rows = rows.get("rows", [])
        per_shard["S%d" % i] = rows

    allrows = [(s, r) for s, rs in sorted(per_shard.items()) for r in rs]
    print("=" * 74)
    print("未收口脱节审计 —— 合账（读工作副本 %d 片 / %d 条%s）"
          % (len(per_shard), len(allrows), ("；缺 %s" % missing) if missing else ""))
    print("=" * 74)

    print("\n【逐片】")
    for s, rs in sorted(per_shard.items()):
        vc = collections.Counter(str(r.get("verdict", "?")).lower() for r in rs)
        print("  %-4s %3d 条   stale %-3d ok %-3d unverifiable %-3d"
              % (s, len(rs), vc["stale"], vc["ok"], vc["unverifiable"]))

    # ⚠⚠ 口径闸：D6–D13 是**后追加**的分类。若只有一部分片做了那一遍，
    #   把它们与没做的片**加在一起**就是「混口径」——
    #   而 09-25 我正是这么干的（报了「D6–D13 全部 0」，其实是快照伪影）。
    #   ⇒ 判据：**把「已过 §8 的片」与「未过 §8 的片」分开数**，并显式警告。
    applied = [s for s, rs in sorted(per_shard.items()) if any(_d6plus([r]) for r in rs)]
    not_yet = [s for s, rs in sorted(per_shard.items()) if not any(_d6plus([r]) for r in rs)]
    print("\n【判类分布 D1–D13】（一条可命中多类；`none` = 我 probe 过、没发现脱节）")
    if not_yet and applied:
        print("  ⚠⚠ **口径不一致，下面这张表不能当全库结论**：")
        print("     已过 §8 的片 = %s ; 未过 §8 的片 = %s（它们记 0 ⛔ 不等于「没有」）"
              % (applied, not_yet))
    elif not applied:
        print("  ⚠⚠ **没有任何一片过 §8** ⇒ D6–D13 全 0 是「没查」不是「没有」")
    cc = collections.Counter()
    for _, r in allrows:
        cs = _norm_class(r.get("class"))
        if not cs:
            cc["none"] += 1
        for c in cs:
            cc[c] += 1
    for c in CLASSES:
        if cc[c]:
            print("  %-4s %3d%s" % (c, cc[c],
                                    "   ⚠ 只是**下界**（另 %d 片未过 §8）" % len(not_yet)
                                    if c in ("D6", "D7", "D8", "D9", "D10", "D11", "D12", "D13")
                                    and not_yet else ""))
    print("  %-4s %3d" % ("none", cc["none"]))

    print("\n【动作分布】")
    for k, v in collections.Counter(str(r.get("action", "?")).lower()
                                    for _, r in allrows).most_common():
        print("  %-14s %3d" % (k, v))

    print("\n【K 规则命中】")
    kc = collections.Counter()
    for _, r in allrows:
        for k in (r.get("k_rules") or []):
            kc[str(k)] += 1
    for k, v in kc.most_common():
        print("  %-5s %3d" % (k, v))

    print("\n【⚠ 硬规矩自查：判分却不带 probe 的条目（应为 0）】")
    bad = [(s, r) for s, r in allrows
           if str(r.get("verdict", "")).lower() in NEEDS_PROBE
           and not (str(r.get("probe", "")).strip() and str(r.get("probe_out", "")).strip())]
    for s, r in bad:
        print("  ⚠ %s id=%s verdict=%s probe=%r" % (s, r.get("id"), r.get("verdict"),
                                                    str(r.get("probe", ""))[:40]))
    print("  ⇒ 违规 %d 条" % len(bad))

    print("\n【建议 close 的（尚未过队长的第二道）】")
    closers = [(s, r) for s, r in allrows if str(r.get("action", "")).lower() == "close"]
    for s, r in closers:
        print("  [%s] %-6s K=%s · %s" % (s, r.get("id"), ",".join(r.get("k_rules") or []) or "-",
                                         str(r.get("evidence", ""))[:78]))
    print("  ⇒ close 候选 %d 条" % len(closers))

    print("\n【D12 —— 无判据 ⇒ 永不可闭（结构性根因；这是用户最想看的数之一）】")
    d12 = [(s, r) for s, r in allrows if "D12" in _norm_class(r.get("class"))]
    for s, r in d12:
        print("  [%s] %-6s %s" % (s, r.get("id"), str(r.get("why", ""))[:70]))
    print("  ⇒ D12 共 %d 条" % len(d12))

    print("\n【D7 —— 条目间矛盾（要求两条都报 id）】")
    d7 = [(s, r) for s, r in allrows if "D7" in _norm_class(r.get("class"))]
    for s, r in d7:
        print("  [%s] %-6s %s" % (s, r.get("id"), str(r.get("why", ""))[:70]))
    print("  ⇒ D7 共 %d 条" % len(d7))

    print("\n【unverifiable（⛔ 不是「没问题」，是「我没查出来」）】")
    un = [(s, r) for s, r in allrows if str(r.get("verdict", "")).lower() == "unverifiable"]
    for s, r in un:
        print("  [%s] %-6s %s" % (s, r.get("id"), str(r.get("why", ""))[:70]))
    print("  ⇒ unverifiable 共 %d 条" % len(un))

    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(
            {"per_shard": {s: len(v) for s, v in per_shard.items()},
             "class": dict(cc), "k_rules": dict(kc),
             "no_probe_violations": [[s, r.get("id")] for s, r in bad],
             "close_candidates": [[s, r.get("id")] for s, r in closers],
             "d12": [[s, r.get("id")] for s, r in d12],
             "d7": [[s, r.get("id")] for s, r in d7],
             "unverifiable": [[s, r.get("id")] for s, r in un]},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n(机读汇总已写 -> %s)" % a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
