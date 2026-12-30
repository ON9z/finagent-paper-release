# -*- coding: utf-8 -*-
"""Z175 · 写 §10.55：2026-11-02 的「yfix」（280 行训练目标）**只落在一条线**。

## 事实（本件现算，两两逐 id 比 `y_hard.jsonl`）
  · `magnet_corpus_v6_distract_20261030` vs `magnet_corpus_v6b_yfix_20261102`：
    **同一 1212 个 id · `tasks.jsonl` 完全相同 · `y_hard` 有 280 行不同**
  · 280 行的构成：**46** 行把 `{"schema": {...}}` 占位符换成具体值 · **10** 行改成 `{"tool": null}` ·
    **224** 行是答案形状/取值的规范化
  · 下游：`v7exp` / `v7full` / `v8len` / `v8proc` 的 1212 道基座行 **1212/1212 == 修前**（真拿到修复 0 行）；
    `v9dose_n0/n200` 是第三种状态：164 行 —— **但按类拆开，它拿全了 schema 46/46、
    拿了一部分 other 118/224，而 `{"tool": null}` 那一类 10 行一行都没拿到**
  ⇒ 六条下游线的训练目标里 `{"tool": null}` 合计出现 **0** 次；而评测面有 52 道 `no_tool` 题（§10.37）。

## 作用域（⛔ 不许越界）
本件只说明「**训练目标里没有这个字面**」，⛔ **不**说明「学生答不对 `no_tool` 题」——
学生侧在这 52 道上**还没有测过**（§10.54 测的是老师 `deepseek-flash`）。

## 闸
① 幂等 ② 两份语料的 id 集合相等 · tasks 逐行相等 · 差异行数 > 0
③ 差异三种构成之和 == 差异总数（⛔ 不许有漏桶）④ 下游四条线「== 修前」必须是 1212 且「真拿到修复」必须是 0
⑤ 每条下游线的三类继承之和 == 它的「真拿到修复」数（⛔ 不许有漏桶）
⑥ 写后：占位符 0 · 标题 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
ROOT = REPO / "logs" / "tmp" / "_mc4"
DIS = "magnet_corpus_v6_distract_20261030"
FIX = "magnet_corpus_v6b_yfix_20261102"
DOWN = ["mc4_corpus_v7exp_mixed_20261102", "mc4_corpus_v7full_mixed_20261102",
        "mc4_corpus_v8len_20261103", "mc4_corpus_v8proc_20261103"]
DOSE = ["mc4_corpus_v9dose_n0_20261103", "mc4_corpus_v9dose_n200_20261103"]
HEAD = "## §10.55 2026-11-02 的「yfix」（280 行训练目标）**只落在一条线**：v7 / v8 全臂仍是**修前**的答案"
LAST = "**可迁移的判据**：`temperature=0.0` 下**同一 prompt 同一模型**在 52 道里翻面 6 道（11.5%）——这正是「两条臂的差必须显著大于控制臂自身的翻面」这条闸存在的理由。"
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")


def load(name, fname):
    p = ROOT / name / fname
    return {json.loads(l)["id"]: json.loads(l)
            for l in p.read_text(encoding="utf-8").splitlines() if l.strip()}


def is_null(y):
    return isinstance(y, dict) and y.get("tool", "x") is None


def measure():
    dis, fix = load(DIS, "y_hard.jsonl"), load(FIX, "y_hard.jsonl")
    tdis, tfix = load(DIS, "tasks.jsonl"), load(FIX, "tasks.jsonl")
    assert set(dis) == set(fix), "两份语料 id 集合不等"
    diff = [k for k in dis if dis[k] != fix[k]]
    cs = [k for k in diff if isinstance(dis[k]["y_hard"], dict) and "schema" in dis[k]["y_hard"]]
    s_cs = set(cs)
    cn = [k for k in diff if k not in s_cs and is_null(fix[k]["y_hard"]) and not is_null(dis[k]["y_hard"])]
    s_cn = set(cn)
    co = [k for k in diff if k not in s_cs and k not in s_cn]
    assert len(cs) + len(cn) + len(co) == len(diff), "差异构成之和 != 总数（有漏桶）"
    down = {}
    for n in DOWN + DOSE:
        y = load(n, "y_hard.jsonl")
        common = [k for k in y if k in dis]

        def got(S):
            return sum(1 for k in S if k in y and y[k] == fix[k] and y[k] != dis[k])
        down[n] = {
            "rows": len(y), "common": len(common),
            "same_dis": sum(1 for k in common if y[k] == dis[k]),
            "same_fix": sum(1 for k in common if y[k] == fix[k]),
            "fixed": sum(1 for k in common if y[k] == fix[k] and y[k] != dis[k]),
            "g_schema": got(cs), "g_null": got(cn), "g_other": got(co),
            "null_in_target": sum(1 for r in y.values() if is_null(r["y_hard"])),
        }
    probe = ROOT / "z90_notool_exit_probe_20261103.json"
    return {"n": len(dis), "diff": len(diff), "c_schema": len(cs), "c_null": len(cn),
            "c_other": len(co), "tasks_same": tdis == tfix,
            "old_null": sum(1 for k in dis if is_null(dis[k]["y_hard"])),
            "new_null": sum(1 for k in fix if is_null(fix[k]["y_hard"])),
            "old_schema": sum(1 for k in dis if isinstance(dis[k]["y_hard"], dict) and "schema" in dis[k]["y_hard"]),
            "new_schema": sum(1 for k in fix if isinstance(fix[k]["y_hard"], dict) and "schema" in fix[k]["y_hard"]),
            "down": down,
            "ntool_eval": len(json.loads(probe.read_text(encoding="utf-8"))["rows"])}


def block(m, now: str) -> str:
    assert m["diff"] > 0, "两份语料没有差异 ⇒ 本节前提不成立"
    assert m["c_schema"] + m["c_null"] + m["c_other"] == m["diff"], "差异构成之和 != 总数（有漏桶）"
    assert m["tasks_same"], "两份的 tasks.jsonl 不同 ⇒ 不是「同一批题、只换了答案」"
    for n in DOWN:
        a = m["down"][n]
        assert a["common"] == m["n"] and a["same_dis"] == m["n"], \
            "%s 不是 1212/1212 全等修前 ⇒ 本节结论不成立" % n
        assert a["fixed"] == 0, "%s 真拿到了修复的行 %d ≠ 0 ⇒ 本节结论不成立" % (n, a["fixed"])
    for n in DOWN + DOSE:
        a = m["down"][n]
        assert a["g_schema"] + a["g_null"] + a["g_other"] == a["fixed"], \
            "%s 三类继承之和 %d != 真拿到修复 %d（漏桶）" % (n, a["g_schema"] + a["g_null"] + a["g_other"], a["fixed"])
    null_down = sum(m["down"][n]["null_in_target"] for n in DOWN)
    null_all = null_down + sum(m["down"][n]["null_in_target"] for n in DOSE)
    assert null_down == 0, "四条 v7/v8 线里有 tool:null 行 %d ⇒ 本节结论不成立" % null_down
    d0 = m["down"][DOSE[0]]
    assert d0["g_schema"] == m["c_schema"], \
        "v9dose 没拿全 schema（%d/%d）⇒ 本节那句「拿全了 schema」不成立" % (d0["g_schema"], m["c_schema"])
    assert d0["g_null"] == 0, \
        "v9dose 拿到了 null 修复 %d 行 ⇒ 本节那句「一行都没拿到」不成立" % d0["g_null"]

    rows = ["| 语料 | 行数 | == **修前** | == **修后** | 真拿到修复 | 其中 schema | null | other | 目标含 `tool:null` |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for n in DOWN + DOSE:
        a = m["down"][n]
        rows.append("| `%s` | %d | **%d** | %d | **%d** | %d/%d | %d/%d | %d/%d | %d |"
                    % (n, a["rows"], a["same_dis"], a["same_fix"], a["fixed"],
                       a["g_schema"], m["c_schema"], a["g_null"], m["c_null"],
                       a["g_other"], m["c_other"], a["null_in_target"]))
    table = "\n".join(rows)
    return (
        "\n" + HEAD + "\n\n"
        "**实测（%s 现算，两两逐 id 比 `y_hard.jsonl`）**：\n"
        "- `%s` 与 `%s` 是**同一批题**（`tasks.jsonl` 逐行相同），**%d** 个 id 全部对齐；\n"
        "  而**训练目标** `y_hard` 有 **%d 行**不同。\n"
        "- 这 %d 行的构成（三类之和 == 总数，⛔ 无漏桶）：\n"
        "  · **%d** 行把 `{\"schema\": {...}}` **占位符**换成具体值（修前 %d 行占位符 ⇒ 修后 %d 行）；\n"
        "  · **%d** 行改成 `{\"tool\": null}`（修前 %d 行 ⇒ 修后 %d 行）；\n"
        "  · **%d** 行是答案**形状/取值**的规范化（例：`{\"tool\": X}` → `{\"tool\": X, \"args\": {}}`；"
        "`{\"labels\": [...], \"expect\": Y}` → `{\"label\": Y}`）。\n\n"
        "**下游有没有继承这条修复**（这是本节的重点；「三类继承之和 == 真拿到修复」已逐行核过）：\n\n%s\n\n"
        "⚠ 读法：\n"
        "- `v7exp` / `v7full` / `v8len` / `v8proc` 的 1212 道基座行 **%d/%d 与修前逐行相同** ⇒ "
        "这四条线**真拿到修复的行 = %d**，三类**全部 0**。\n"
        "- `v9dose` 是**第三种状态**：**%d** 行修复，但拆开看 —— schema **%d/%d 拿全**、"
        "other **%d/%d**、**`{\"tool\": null}` 那一类 %d/%d 一行都没拿到**。\n"
        "- ⇒ 六条下游线的训练目标里 `{\"tool\": null}` 合计出现 **%d** 次（四条 v7/v8 线 **%d** 次），"
        "而评测面有 **%d** 道 `no_tool` 题（§10.37）。\n"
        "⚠ 连锁：§10.54 已量出**老师**在有出口说明时 %d/%d、无说明时 4/52 —— "
        "出口这一行的价值是量到的；而**学生这一侧从未被教过这个出口**。\n\n"
        "**⚠ 作用域（⛔ 不许越界）**：本件只说「**训练目标里没有这个字面**」，"
        "⛔ **不**说明「学生答不对那 %d 道」—— 学生侧在这批题上**还没有测过**（§10.54 测的是 `deepseek-flash`）。\n"
        "**处置**：⛔ 不改已在跑/已冻结的语料（改语料 ≡ 改训练步数）；**后续新臂一律从 `%s` 起建**，"
        "并在建语料时加两道闸：① `tool: null` 行数 == 该语料 no_tool 题数；"
        "② **三类修复的继承数要逐类登记**（本节正是靠逐类拆开才发现 v9dose「拿到 164 行」里 null 是 0）。\n"
        "⚠ 与准则 17 同族：**半个修复比没有修复更误导** —— 修了的那一支与没修的那一支现在**看起来一样正常**。\n"
        % (now, DIS, FIX, m["n"], m["diff"], m["diff"],
           m["c_schema"], m["old_schema"], m["new_schema"],
           m["c_null"], m["old_null"], m["new_null"], m["c_other"],
           table, m["n"], m["n"], m["down"][DOWN[0]]["fixed"],
           d0["fixed"], d0["g_schema"], m["c_schema"], d0["g_other"], m["c_other"], d0["g_null"], m["c_null"],
           null_all, null_down,
           m["ntool_eval"], m["ntool_eval"], m["ntool_eval"],
           m["ntool_eval"], FIX)
    )


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.55") for ln in t.split("\r\n")):            # 闸①
        print("✅ 已有 §10.55 ⇒ 幂等退出"); return 0
    tail = [ln for ln in t.split("\r\n") if ln != ""]
    if not tail or tail[-1] != LAST:
        print("⛔ 闸② 文末不是预期那一句：%r" % (tail[-1][:60] if tail else "<空稿>")); return 2
    m = measure()
    try:
        blk = block(m, now)                                                 # 闸②③④⑤
    except AssertionError as e:
        print("⛔ 闸 %s ⇒ 一个字不写" % e); return 2
    if PH.search(blk):
        print("⛔ 闸⑥ 块里有占位符残留"); return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.55")) != 1:
        print("⛔ 闸⑥ 标题不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸⑥ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑥ 增量不符"); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 写入 §10.55：%d → %d B（%+d）· 差异 %d 行（schema %d / null %d / 其他 %d）"
          % (len(b0), len(b1), len(b1) - len(b0), m["diff"], m["c_schema"], m["c_null"], m["c_other"]))
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        m = measure()
        b = block(m, "2026-11-03 19:05")
        print("差异 %d · schema %d · null %d · 其他 %d · 块 %d B · 占位符 %d"
              % (m["diff"], m["c_schema"], m["c_null"], m["c_other"],
                 len(b.encode("utf-8")), len(PH.findall(b))))
        print(b)
        sys.exit(0)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
