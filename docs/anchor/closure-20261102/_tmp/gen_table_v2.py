# -*- coding: utf-8 -*-
"""77 行桶表 v2 —— 按 team-lead 三条硬要求重生成。

要求：① 脚本从账本生成，每行带「所属表分栏数」+「三标签是否齐全」；② 桶只有三个取值
（已收口／已挂起／上报），其余单列 UNBUCKETED 并计数；③ 三桶之和 + UNBUCKETED == 当场重读的 open 数。
"""
from __future__ import annotations

import importlib.util
import pathlib
import re
import subprocess

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"
PROG = ROOT / "docs" / "anchor" / "closure-20261102" / "PROGRESS.md"
TMP = ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp"
PY = "C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe"

spec = importlib.util.spec_from_file_location("bs", ROOT / "scripts" / "backlog_status.py")
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)
d = bs.parse()
S = subprocess.run(["date", "+%Y-%m-%d %H:%M:%S"], capture_output=True, text=True).stdout.strip()

allitems = [it for sec in d["sections"] for it in sec["items"]]
tc = bs.three_state_counts(allitems)
OPEN_N = tc["open"]
print("CLAMP_BASE open =", OPEN_N, "|", tc)

lines = LEDGER.read_text(encoding="utf-8").split("\n")

# ⚠ 用 bs 自己的 helpers 复刻 parse() 的取格逻辑（⛔ 不另写一套：「状态列是哪一格」由它自己定）
by_key: dict[tuple[str, str], list[tuple[int, int, int | None]]] = {}
hdr_status_idx, hdr_n = None, None
in_a_block = False
for li, line in enumerate(lines):
    if not line.startswith("|"):
        if not line.strip():
            in_a_block = False
        continue
    cells = bs._cells(line)
    if not cells:
        continue
    is_hdr_first = cells[0] in bs._HDR_FIRST
    next_sep = li + 1 < len(lines) and bs._is_sep(bs._cells(lines[li + 1]))
    if is_hdr_first or next_sep:
        hdr_status_idx = bs._header_status_col(cells)
        hdr_n = len(cells)
        if is_hdr_first:
            continue
    if in_a_block:
        m = re.match(r"^(✅|⏳|⛔|🚧)?\s*~{0,2}\*?\*?([A-Z]\d+)\*?\*?~{0,2}", cells[0])
        if not m:
            continue
    elif re.match(r"^#?[A-Z]?\d+$", bs._clean(cells[0])):
        m = re.match(r"^#?[A-Z]?\d+$", bs._clean(cells[0]))
    else:
        continue
    si, src = bs._status_index(cells, hdr_status_idx, hdr_n)
    if not (0 <= si < len(cells)):
        continue
    st_c = bs._clean(cells[si])
    id_c = bs._clean(cells[0]).strip("*")
    by_key.setdefault((id_c, st_c), []).append((li + 1, len(cells), hdr_n))

PRE = ("前提", "卡点", "阻塞", "卡在", "要等", "依赖", "受制于")
WHO = ("归用户", "归你", "等你", "待裁", "归 team-lead", "归主会话", "谁能解", "用户裁", "主会话")
CRI = ("判据", "可复跑", "完成条件", "停止条件", "做完判据", "验收")
SENT = re.compile(r"[^。；\n]{6,200}[。；]")
SENT_Q = re.compile(r"「[^」]{6,140}？」")
MARK = "本线三段式声明"
BOILER = "两次改判据"


def counts(st: str) -> tuple[int, int, int]:
    sents = [x.strip() for x in SENT.findall(st) if BOILER not in x]
    return (sum(any(k in x for k in PRE) for x in sents),
            sum(any(k in x for k in WHO) for x in sents),
            sum(any(k in x for k in CRI) for x in sents))


rows, unb, tally = [], [], {"已收口": 0, "已挂起": 0, "上报": 0}
anomalies = []
for it in allitems:
    if bs._is_third_state(it) or it["done"]:
        continue
    st = it["status"]
    hits = by_key.get((it["id"], bs._clean(st)), [])
    ln, ncell, hdrn = hits[0] if len(hits) == 1 else (None, None, None)
    if len(hits) != 1:
        anomalies.append((it["id"], "状态格无法唯一定位", len(hits)))
    if hdrn is not None and ncell is not None and ncell != hdrn:
        anomalies.append((it["id"], "分栏数≠表头", f"{ncell} vs {hdrn}"))

    p, w, c = counts(st)
    labels = "齐" if (p and w and c) else f"缺({','.join(k for k, v in (('前提', p), ('谁能解', w), ('判据', c)) if not v)})"
    mine = MARK in st
    q = re.search(rf"可复制短句[^。\n]{{0,80}}?{re.escape(it['id'])}：[^。\n]{{4,140}}？", st)
    if q:
        bucket, ev = "上报", f"可复制短句「{q.group(0)[:90]}」"
    elif p and w and c:
        bucket, ev = "已挂起", "前提/谁能解/判据 三句齐"
    else:
        bucket = "UNBUCKETED"
        ev = f"缺三标签且无可复制短句（P={p} W={w} C={c}；本笔标记={'有' if mine else '无'}）"
    tally[bucket] = tally.get(bucket, 0) + 1
    if bucket == "UNBUCKETED":
        unb.append((it["id"], ev))
    rows.append((it["id"], bucket, labels, hdrn, ncell, ev))

# 逐笔自证：b1..b5 txt 的字节数 + 在账本里的逐字命中次数
ledger_text = LEDGER.read_text(encoding="utf-8")
proof = []
for f in sorted(TMP.glob("b[1-5]_*.txt")):
    t = f.read_text(encoding="utf-8").replace("\r\n", "\n")
    body = t[:-1] if t.endswith("\n") else t
    n = ledger_text.count(body)
    proof.append((f.name, len(body.encode()), n))

assert sum(tally.values()) == OPEN_N, (tally, OPEN_N)

out = [f"## 桶表 v2（{S} 生成，脚本 `_tmp/gen_table_v2.py`；⚠ 上一版作废）", "",
       "⭐ 按 team-lead 三条硬要求重做：① 脚本从账本现生成；② 桶只有三值 + UNBUCKETED；③ 总数夹逼。",
       "",
       f"- **夹逼基准（当场重读）**：`three_state_counts()` ⇒ open = **{OPEN_N}** · total = {tc['total']} · done = {tc['done']} · 第三态 = {tc['unknown_no_status_cell']} · closure_ok = {tc['closure_ok']}",
       f"- **三桶之和 + UNBUCKETED = {tally.get('已收口',0)+tally.get('已挂起',0)+tally.get('上报',0)} + {tally.get('UNBUCKETED',0)} = {sum(tally.values())} == {OPEN_N}** ✓（脚本内 `assert`，不成立会非零退出）",
       f"- 桶分布：已收口 {tally.get('已收口',0)} · 已挂起 {tally.get('已挂起',0)} · 上报 {tally.get('上报',0)} · UNBUCKETED {tally.get('UNBUCKETED',0)}",
       f"- 结构性异常（分栏数≠表头 / 状态格定位不唯一）：**{len(anomalies)}** 条" + ("" if not anomalies else " ⇒ " + "; ".join(f"{a}:{b}:{c}" for a, b, c in anomalies)),
       "", "| # | id | 桶 | 三标签 | 表头分栏 | 本行分栏 | 依据 |", "|---|---|---|---|---|---|---|"]
for i, (id_, b_, lab, hn, nc, ev) in enumerate(rows, 1):
    out.append(f"| {i} | {id_} | {b_} | {lab} | {hn} | {nc} | {ev} |")

out += ["", "### UNBUCKETED 明细（⛔ 不静默归到最近的桶）", ""]
if unb:
    for id_, ev in unb:
        out.append(f"- **{id_}** — {ev}")
else:
    out.append("- （无）")

out += ["", "### 逐笔自证（delta = 字节数 + 1；命中次数必须 = 1）", "",
        "| txt | 正文字节 | 账本内逐字命中次数 |", "|---|---|---|"]
for n_, b_, c_ in proof:
    out.append(f"| {n_} | {b_} | {c_} |")
bad = [p for p in proof if p[2] != 1]
out += ["", f"- 共 {len(proof)} 个 txt；命中次数 ≠ 1 的：**{len(bad)}** 个" + ("" if not bad else " ⇒ " + str(bad)), ""]

chunk = "\n".join(out) + "\n"
with open(PROG, "a", encoding="utf-8", newline="") as f:
    f.write(chunk)

print("WROTE", len(chunk.encode()), "bytes")
print("TALLY", tally, "SUM", sum(tally.values()), "OPEN", OPEN_N)
print("ANOMALIES", len(anomalies), anomalies[:5])
print("UNBUCKETED", unb)
print("PROOF bad", bad)
print("STAMP", S)
raise SystemExit(0 if not bad and sum(tally.values()) == OPEN_N else 1)
