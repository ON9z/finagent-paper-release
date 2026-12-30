# -*- coding: utf-8 -*-
"""Z174 · 写 §10.54：`no_tool` 出口契约的因果探针 —— **判不了**（第三条闸红在控制臂）。

## 事实（本件 `measure()` 从逐题 `rows` 现算，⛔ 不照抄报告里的数）
`z90_notool_exit_probe_20261103.json`（2026-11-03 18:05:56）：
  · 52 道 `no_tool` 题 × 3 臂（C1 现状 / C2 同 C1 重跑 / T 加一行出口契约）
  · C1 = C2 = **4/52**（7.7%）· T = **52/52**（100%）· Δ = **0.923**
  · 配对 **T对C错 45 / C对T错 0**；两边都对 7 · 两边都错 0
  · **控制臂自身翻面 6 道**（预注册地板 ≤ 3）⇒ 按预注册 §3 判「判不了」

## 为什么不是「成立」
预注册三条闸是**合取**：① Δ ≥ 0.50（✓）② 净配对 ≥ 10（✓ 45）③ 控制臂翻面 ≤ 3（✗ 6）。
⚠ 第三条红的是**控制臂**，不是处理臂 —— 所以它是「噪声地板没量准」，⛔ 不是「效应不存在」。

## 后验分解（⚠ 明确标为后验，⛔ 不改变判决）
6 道翻面题上 **T 6/6 全对**；46 道控制臂两次一致的题上，控制臂对 **1** 道、T 对 **46** 道。
⚠ 这是**看过后验**的条件化，⛔ 不许拿它把「判不了」改写成「成立」；要改判必须**新开一次预注册**
（≥3 条控制臂去量每题的翻面率）。

## 闸
① 幂等 ② 预注册 sha16 == e2dbbba540a3d54c ③ `rows` 重算必须与 JSON 自报的 `per_pool` 逐池相等
④ 判决必须由本件按预注册三条闸自己算出来（⛔ 不抄 JSON 的 `verdict` 字符串）
⑤ 写后：占位符 0 · 新标题 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
MC4 = REPO / "logs" / "tmp" / "_mc4"
J = MC4 / "z90_notool_exit_probe_20261103.json"
PREREG = REPO / "docs" / "research" / "marathon-20261103" / "PREREG-NOTOOL-EXIT-CONTRACT-20261103.md"
PREREG_SHA16 = "e2dbbba540a3d54c"
HEAD = "## §10.54 `no_tool` 出口契约的因果探针：**判不了** —— 第三条闸红在**控制臂**（翻面数 > 3）"
LAST = "⚠ 两条都补不上 ⇒ 本节就停在**未测**并照「未测」登记，⛔ 不许把「0/17」读成「0 个命中」。"
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")


def measure():
    d = json.loads(J.read_text(encoding="utf-8"))
    rows = d["rows"]
    n = len(rows)
    c1 = sum(1 for r in rows if r["c1"])
    c2 = sum(1 for r in rows if r["c2"])
    t = sum(1 for r in rows if r["t"])
    flips = [r for r in rows if r["c1"] != r["c2"]]
    stable = [r for r in rows if r["c1"] == r["c2"]]
    pools = {}
    for r in rows:
        p = pools.setdefault(r["pool"], [0, 0, 0, 0])
        p[0] += 1; p[1] += bool(r["c1"]); p[2] += bool(r["c2"]); p[3] += bool(r["t"])
    delta = t / n - (c1 / n + c2 / n) / 2
    return {"d": d, "n": n, "c1": c1, "c2": c2, "t": t, "delta": delta,
            "flips": flips, "stable": stable, "pools": pools,
            "t_on_flips": sum(1 for r in flips if r["t"]),
            "t_on_stable": sum(1 for r in stable if r["t"]),
            "c_on_stable": sum(1 for r in stable if r["c1"]),
            "sha": hashlib.sha256(PREREG.read_bytes()).hexdigest()[:16]}


def verdict_of(m):
    """按预注册 §3 三条闸自己算（⛔ 不抄 JSON 的 verdict 字符串）。"""
    g1 = m["delta"] >= 0.50
    g2 = (m["d"]["n_T对C错"] - m["d"]["n_C对T错"]) >= 10
    g3 = len(m["flips"]) <= 3
    if g1 and g2 and g3:
        return "成立", g1, g2, g3
    if m["delta"] < 0.20:
        return "不成立", g1, g2, g3
    return "判不了", g1, g2, g3


def block(m, now: str) -> str:
    d = m["d"]
    assert m["sha"] == PREREG_SHA16, "预注册 sha 不符 ⇒ ⛔ 口径被换过"
    assert m["n"] == 52, "题数不是 52"
    v, g1, g2, g3 = verdict_of(m)
    assert v == "判不了", "预注册三条闸给出的判决已不是「判不了」(%s) ⇒ 本节标题不成立" % v
    assert not g3, "控制臂翻面 ≤3 ⇒ 第三条闸不红，本件的前提变了"
    tbl = ["| 池 | n | C1 对 | C2 对 | T 对 |", "|---|---:|---:|---:|---:|"]
    for k in sorted(m["pools"]):
        a = m["pools"][k]
        tbl.append("| `%s` | %d | %d | %d | %d |" % (k, a[0], a[1], a[2], a[3]))
    table = "\n".join(tbl)
    ids = "、".join("`%s`" % r["id"] for r in m["flips"])
    return (
        "\n" + HEAD + "\n\n"
        "**预注册（`PREREG-NOTOOL-EXIT-CONTRACT-20261103.md`，sha16 `%s`，写于 15:0x · 跑前）**："
        "三条闸**合取** —— ① Δ ≥ 0.50；② `T对C错 − C对T错` ≥ 10；③ **控制臂自身翻面 ≤ 3**（噪声地板）。\n"
        "**实测（%s 现算，run_at %s，`max_tokens` = %d）**：\n\n"
        "| 臂 | 对 | 说明 |\n|---|---:|---|\n"
        "| C1 现状 | **%d / %d** | 题面没有 `no_tool_contract` 键 |\n"
        "| C2 同 C1 重跑 | **%d / %d** | ⭐ 噪声地板：`temperature=0` ⛔ 不是确定性 |\n"
        "| T 加一行出口 | **%d / %d** | 只多一行 `{\"tool\": null}` 的出口说明 |\n\n"
        "Δ = %.3f（= %.4f − (%.4f + %.4f)/2）· 逐题配对 **T对C错 %d / C对T错 %d** · 两边都对 %d · 两边都错 %d。\n\n"
        "**逐条过闸**：① Δ = %.3f ≥ 0.50 **✅**；② 净配对 %d − %d = %d ≥ 10 **✅**；③ 控制臂翻面 **%d > 3 ✗**。\n"
        "**判决：判不了。** ⚠ **红的是第三条，而且红在【控制臂】不是【处理臂】** —— "
        "所以它说的是「噪声地板没量准」，⛔ 不是「效应不存在」。\n\n"
        "**那 %d 道翻面题（逐题点名）**：%s —— ⚠ 这 %d 道上 **T 全对（%d/%d）**。\n\n"
        "**⚠ 分池（预注册 §4 第 1 条：⛔ 不许合并成一个数）**：\n\n%s\n\n"
        "**⚠ 后验分解（明确标为后验 · ⛔ 不改变上面的判决）**：在控制臂两次**一致**的那 %d 道题上，"
        "控制臂对 **%d** 道、T 对 **%d** 道；翻面那 %d 道上 T 对 %d 道。\n"
        "⚠ 这是**看过结果之后**的条件化选择，⛔ 不许拿它把「判不了」改写成「成立」——"
        "要改判只能**新开一次预注册**（例：≥3 条控制臂去量每题的翻面率，把噪声地板量准）。\n\n"
        "**作用域**：① 本探针只动了**题面那一行**，⛔ 不改任何冻结件（T 臂是内存浅拷贝）；"
        "② 分母固定为这 52 道，⛔ 不许剔题；③ 测的是**这个部署**的 `deepseek-flash`。\n"
        "**可迁移的判据**：`temperature=0.0` 下**同一 prompt 同一模型**在 52 道里翻面 %d 道（%.1f%%）——"
        "这正是「两条臂的差必须显著大于控制臂自身的翻面」这条闸存在的理由。\n"
        % (PREREG_SHA16, now, d.get("when", "?"), d.get("max_tokens", 0),
           m["c1"], m["n"], m["c2"], m["n"], m["t"], m["n"],
           m["delta"], m["t"] / m["n"], m["c1"] / m["n"], m["c2"] / m["n"],
           d["n_T对C错"], d["n_C对T错"], d["both_right"], d["both_wrong"],
           m["delta"], d["n_T对C错"], d["n_C对T错"], d["n_T对C错"] - d["n_C对T错"], len(m["flips"]),
           len(m["flips"]), ids, len(m["flips"]), m["t_on_flips"], len(m["flips"]),
           table,
           len(m["stable"]), m["c_on_stable"], m["t_on_stable"], len(m["flips"]), m["t_on_flips"],
           len(m["flips"]), 100.0 * len(m["flips"]) / m["n"])
    )


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    if any(ln.startswith("## §10.54") for ln in lines):                      # 闸①
        print("✅ 已有 §10.54 ⇒ 幂等退出"); return 0
    tail = [ln for ln in lines if ln != ""]
    if not tail or tail[-1] != LAST:
        print("⛔ 闸② 文末不是预期那一句：%r" % (tail[-1][:60] if tail else "<空稿>")); return 2
    m = measure()
    for k, a in m["pools"].items():                                          # 闸③
        b = m["d"]["per_pool"][k]
        if [a[0], a[1], a[2], a[3]] != [b["n"], b["c1"], b["c2"], b["t"]]:
            print("⛔ 闸③ 池 %s 重算 %s ≠ JSON 自报 %s" % (k, a, b)); return 2
    try:
        blk = block(m, now)                                                 # 闸④
    except AssertionError as e:
        print("⛔ 闸④ %s ⇒ 一个字不写" % e); return 2
    if PH.search(blk):
        print("⛔ 闸⑤ 块里有占位符残留"); return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.54")) != 1:
        print("⛔ 闸⑤ 标题不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸⑤ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑤ 增量不符"); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 写入 §10.54：%d → %d B（%+d）· 判决 %s · 翻面 %d"
          % (len(b0), len(b1), len(b1) - len(b0), verdict_of(m)[0], len(m["flips"])))
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        m = measure()
        b = block(m, "2026-11-03 18:45")
        print("判决 %s · Δ=%.3f · 翻面 %d · 稳定题 %d（控制臂对 %d / T 对 %d）· 块 %d B · 占位符 %d"
              % (verdict_of(m)[0], m["delta"], len(m["flips"]), len(m["stable"]),
                 m["c_on_stable"], m["t_on_stable"], len(b.encode("utf-8")), len(PH.findall(b))))
        sys.exit(0)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
