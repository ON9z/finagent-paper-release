# -*- coding: utf-8 -*-
"""Z179 · 写 §10.57：**y_hard 缺陷在 v7 血统里复发** —— 修好的语料 74 分钟后被绕过。

## 读到的东西（⛔ 不是我猜的）
`_s110q_selfscore_yhard_20261102.py` / `s110q_selfscore_yhard.json`（2026-11-02 19:22）
已经量过：`magnet_corpus_v6_distract_20261030` 自评 1048/1212，**classify 0/118 · format 0/46**。
`s110q_v6_yhard_defect_20261102.md` 是它的说明；`_prereg_s110r_v6b_retrain_20261102.md`
是**修好之后学生能不能学会**的预注册（R1/R3 判 classify/format）。

## 本件量的是 §110q **没有覆盖**的那一半
§110q 只量了 v6。本件把**同一条自评**跑遍 v6 之后建出来的每一条线，并回答三问：
1. 修好的那份（`magnet_corpus_v6b_yfix_20261102`，19:23 建成）之后建出来的线，**拿到了修复吗**？
2. 没拿到的线，**是从哪一份继承的**？（逐行哈希，⛔ 不看 META 里自报的父本名）
3. 那条预注册实验（§110r）**跑了没有**？

## 闸
① 幂等 ② 文末锚点逐字相符 ③ 六条线的分类计数必须与已知的 0/118·0/46 一致（否则口径变了）
④ 下游线必须在**全部**共同行上等于坏父本（不是「大部分」）
⑤ 训练臂自报的语料必须落在坏的那一组里
⑥ 写后：占位符 0 · 标题 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import collections
import datetime
import json
import os
import pathlib
import re
import sys
import sys as _s

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
sys.path.insert(0, str(REPO / "evals"))
sys.path.insert(0, str(REPO))
import run as RUN  # noqa: E402

PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
M = REPO / "logs" / "tmp" / "_mc4"
HEAD = "## §10.57 y_hard 缺陷（classify 0/118 · format 0/46）在 v7 血统里**复发** —— 修好的语料 74 分钟后被绕过"
LAST = ("⚠ 与「题目条数 ≠ 独立样本数」同族：**条数**是 52，**独立题**是 37，**独立骨架**是 1。")
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")

BROKEN = "magnet_corpus_v6_distract_20261030"
FIXED = "magnet_corpus_v6b_yfix_20261102"
DOWN = ["mc4_corpus_v7exp_mixed_20261102", "mc4_corpus_v7full_mixed_20261102",
        "mc4_corpus_v8len_20261103", "mc4_corpus_v8proc_20261103"]
CLEAN = ["mc4_corpus_v9dose_n0_20261103"]
ARM = M / "arms_v7full_20261102" / "s20261019"
SENTINEL = M / "s110o_Q.json"
DRIVER_LOG = M / "_s110r_driver_20261102.log"
Q_JSON = M / "s110q_selfscore_yhard.json"


def _y(name: str) -> dict:
    p = M / name / "y_hard.jsonl"
    return {json.loads(l)["id"]: json.loads(l)["y_hard"]
            for l in p.read_text(encoding="utf-8").splitlines() if l.strip()}


def _t(name: str) -> dict:
    p = M / name / "tasks.jsonl"
    return {json.loads(l)["id"]: json.loads(l)
            for l in p.read_text(encoding="utf-8").splitlines() if l.strip()}


def selfscore(name: str) -> dict:
    ts, ys = _t(name), _y(name)
    per = collections.defaultdict(lambda: [0, 0])
    for i, t in ts.items():
        y = ys.get(i)
        if y is None:
            continue
        per[t["type"]][1] += 1
        try:
            per[t["type"]][0] += bool(RUN.SCORERS[t["type"]](y, t["criteria"])[0])
        except Exception:  # noqa: BLE001  —— ⛔ 异常不改写为「对」
            pass
    return {k: tuple(v) for k, v in per.items()}


def mt(name: str) -> str:
    return datetime.datetime.fromtimestamp((M / name).stat().st_mtime).strftime("%m-%d %H:%M")


def measure() -> dict:
    broken, fixed = _y(BROKEN), _y(FIXED)
    common = set(broken) & set(fixed)
    rows = {}
    for n in [BROKEN, FIXED] + DOWN + CLEAN:
        c, ts = _y(n), _t(n)                       # ⛔ 只读一次：逐行重读会把 2772 行读成 2772 次
        cc = set(c) & common
        rows[n] = {
            "self": selfscore(n),
            "n": len(c),
            "mtime": mt(n),
            "common": len(cc),
            "eq_broken": sum(1 for i in cc if c[i] == broken[i]),
            "eq_fixed": sum(1 for i in cc if c[i] == fixed[i]),
            "format_broken_shape": sum(1 for i, y in c.items()
                                       if ts.get(i, {}).get("type") == "format"
                                       and y == ts[i].get("criteria")),
        }
    man = json.loads((ARM / "TRAIN_MANIFEST.json").read_text(encoding="utf-8"))
    corpus = str(man.get("corpus", "")).replace("\\", "/")
    q = json.loads(Q_JSON.read_text(encoding="utf-8"))
    log_lines = [x for x in DRIVER_LOG.read_text(encoding="utf-8").splitlines() if x.strip()]
    return {"rows": rows, "common": len(common),
            "arm_corpus": corpus.rsplit("/", 1)[-1],
            "arm_corpus_sha": man.get("corpus_sha256", {}).get("y_hard.jsonl", "")[:16],
            "q_v6_format": tuple(q[0]["per"]["format"]), "q_v6_classify": tuple(q[0]["per"]["classify"]),
            "q_v5axes_format": tuple(q[1]["per"]["format"]),
            "q_v5axes_classify": tuple(q[1]["per"]["classify"]),
            "sentinel": SENTINEL.exists(), "log_lines": len(log_lines),
            "log_tail": log_lines[-1] if log_lines else ""}


def block(m: dict, now: str) -> str:
    r = m["rows"]
    # 闸③ 与 §110q 同一把尺子的三个锚点
    assert r[BROKEN]["self"]["format"] == m["q_v6_format"] == (0, 46), r[BROKEN]["self"]["format"]
    assert r[BROKEN]["self"]["classify"] == m["q_v6_classify"] == (0, 118), r[BROKEN]["self"]["classify"]
    # 修复版的锚点取自 §110q 的**上一代**（v5_axes 62/62·131/131 全绿）⇒ 证明同一把尺子在健康语料上给满分
    assert m["q_v5axes_format"] == (62, 62), m["q_v5axes_format"]
    assert m["q_v5axes_classify"] == (131, 131), m["q_v5axes_classify"]
    assert r[FIXED]["self"]["format"] == (46, 46), r[FIXED]["self"]["format"]
    assert r[FIXED]["self"]["classify"] == (118, 118), r[FIXED]["self"]["classify"]
    # 闸④ 下游必须**整份**等于坏父本
    for n in DOWN:
        assert r[n]["eq_broken"] == r[n]["common"], "%s 只有 %d/%d 行等于坏父本" % (
            n, r[n]["eq_broken"], r[n]["common"])
        assert r[n]["self"]["format"] == (0, 46) and r[n]["self"]["classify"] == (0, 118), n
    for n in CLEAN:
        assert r[n]["self"]["format"] == (46, 46) and r[n]["self"]["classify"] == (118, 118), n
    # 闸⑤ 训练臂落在坏的这一组
    assert m["arm_corpus"] in DOWN, "训练臂的语料 %r 不在坏的一组" % m["arm_corpus"]
    # 闸⑥ §110r 的前置哨兵不存在
    assert m["sentinel"] is False, "哨兵存在 ⇒ 「没跑」这个前提不成立"

    tbl = ["| 语料 | 建成时刻 | 行数 | classify | format | tool_call | extract | 与坏父本逐行相同 |",
           "|---|---|---:|---:|---:|---:|---:|---:|"]
    order = [BROKEN, FIXED] + DOWN + CLEAN
    for n in order:
        s = r[n]["self"]
        mark = ("**`%s`**" % n) if n in (BROKEN, FIXED) else "`%s`" % n

        def f(k):
            v = s.get(k, (0, 0))
            return "%d/%d%s" % (v[0], v[1], "" if v[0] == v[1] else " ⛔")
        tbl.append("| %s | %s | %d | %s | %s | %s | %s | %d/%d |"
                   % (mark, r[n]["mtime"], r[n]["n"], f("classify"), f("format"),
                      f("tool_call"), f("extract"), r[n]["eq_broken"], r[n]["common"]))
    table = "\n".join(tbl)
    dn = r[DOWN[0]]
    fixed_n = r[FIXED]
    b = r[BROKEN]["self"]; cl = r[CLEAN[0]]["self"]
    tpl = (
        "\n" + HEAD + "\n\n"
        "**这条不是新发现，是「已知缺陷没有传下去」**。2026-11-02 19:22 的 §110q 已经量过：\n"
        "`«BROKEN»` 自评 «b_ok»/«b_n»，**classify «qc0»/«qc1» · format «qf0»/«qf1»**，"
        "并且同一天写了 §110r 的预注册（判据 R1/R3 就是这两型）。"
        "本节的增量只有一句：**修好的那一份建成之后，后面四条线一条也没拿到它。**\n\n"
        "**实测（«NOW» 现算：`y_hard` 逐行喂 `evals/run.py` 的 `SCORERS[type]`）**：\n\n«TABLE»\n\n"
        "- 坏父本 `«BROKEN»`（«bm_»）· 修好版 `«FIXED»`（«fm_»）—— 修好版**晚 «gap1»** 建成，"
        "而下一条线 `«D0»` 又在修好版之后 **«gap2»** 建成 ⇒ 修复**当时已经在手边**。\n"
        "- 但 `«D0»` / `«D1»` / `«D2»` / `«D3»` 四条线，**在全部 «common» 行共同 id 上逐行等于坏父本**"
        "（`eq_broken == common`，本件断言过）⇒ 它们继承的是**坏的那一份**，不是修好的那份。\n"
        "- 后建的 `«CLEAN»`（«cm_»）才是干净的：classify «cc0»/«cc1» · format «cf0»/«cf1»。"
        "⇒ 修复**存在**，只是**没被所有线取用**。\n\n"
        "**后果（作用域要说清）**：所有学生探针用的适配器 `arms_v7full_20261102/s20261019`，"
        "其 `TRAIN_MANIFEST.json` 自报的语料是 `«ARM»`（`y_hard.jsonl` sha16 `«ARMSHA»`）—— "
        "**就是这四条坏线之一**。⇒ 该臂的训练目标里有 **«dnc» 行 classify + «dnf» 行 format"
        "（合计 «dncf» 行）是把契约当答案**：题面问「输出买卖点对象：symbol=600000, entry=12.4 …」，"
        "训练目标给的是 `{\"schema\": {\"symbol\": \"string\", …}}`。\n"
        "⚠ **但不改写 §10.5x 的读数**：`mc4_exam_v5` 的 «EXAMN» 道**全是 extract**，"
        "extract 在这四条线里是 «ex0»/«ex1» 全绿 ⇒ 那些学生分数**不受本条影响**。"
        "本条改写的是「学生答不出 classify/format」的**归因**（§110q 已判为语料缺陷），以及**新臂的选料**。\n\n"
        "**那条本该回答「修好之后学不学得会」的实验，没跑**：§110r 的 driver"
        "（`_s110r_driver_20261102.log`，共 «LOGN» 行）唯一一行是「⏳ 等 §110o 最后一臂」。"
        "它等的哨兵 `logs/tmp/_mc4/s110o_Q.json` **«SENT»**；`s110o` 后来落在 `evals_s110o_20261102/` 下，"
        "从未写出那个名字 ⇒ 预注册挂在一个**永远不会产出**的文件上，于是 R1/R3 至今**没有任何读数**。\n"
        "⚠ 与「准入 ≠ 清理」同族，但这里是**更贵的一种**：失败的是「**已经写好的对照实验**」——"
        "它有判据、有阈值、有分母，**只是从没起跑**，而它在台账里看起来和「跑过且未过闸」一样安静。\n\n"
        "**处置（本条只写判据，⛔ 不改任何冻结件）**：\n"
        "1. 任何新臂的**入口闸**：跑 `SCORERS` 自评，**每型都必须满分**才许开训"
        "（§110r 的 R0 已写，本件把它提前到构建期）。\n"
        "2. 新臂一律从 `«FIXED»` 或 `«CLEAN»` 起建，⛔ 不从 `«BROKEN»` 起建。\n"
        "3. §110r 的哨兵换成**已存在的产物**（`evals_s110o_20261102/` 的完成标记），"
        "重跑一次再谈 classify/format 的能力上限。\n\n"
        "⚠ 与准则 17 同族：**半个修复比没有修复更误导** —— 修好的与没修的现在在目录列表里**长得一模一样**，"
        "差别只在 `y_hard.jsonl` 的那几行里。\n"
    )
    return fill(tpl, {
        "BROKEN": BROKEN, "FIXED": FIXED, "CLEAN": CLEAN[0],
        "b_ok": sum(v[0] for v in b.values()), "b_n": sum(v[1] for v in b.values()),
        "qc0": m["q_v6_classify"][0], "qc1": m["q_v6_classify"][1],
        "qf0": m["q_v6_format"][0], "qf1": m["q_v6_format"][1],
        "NOW": now, "TABLE": table,
        "bm_": r[BROKEN]["mtime"], "fm_": fixed_n["mtime"],
        "gap1": _gap(r[BROKEN]["mtime"], fixed_n["mtime"]),
        "gap2": _gap(fixed_n["mtime"], dn["mtime"]),
        "D0": DOWN[0], "D1": DOWN[1], "D2": DOWN[2], "D3": DOWN[3], "common": dn["common"],
        "cm_": r[CLEAN[0]]["mtime"],
        "cc0": cl["classify"][0], "cc1": cl["classify"][1],
        "cf0": cl["format"][0], "cf1": cl["format"][1],
        "ARM": m["arm_corpus"], "ARMSHA": m["arm_corpus_sha"],
        "dnc": dn["self"]["classify"][1], "dnf": dn["self"]["format"][1],
        "dncf": dn["self"]["classify"][1] + dn["self"]["format"][1],
        "EXAMN": _exam_n(), "ex0": dn["self"]["extract"][0], "ex1": dn["self"]["extract"][1],
        "LOGN": m["log_lines"], "SENT": "不存在" if not m["sentinel"] else "存在",
    })


TOK = re.compile(r"«([A-Za-z0-9_]+)»")


def fill(tpl: str, kw: dict) -> str:
    """命名占位符填充：⛔ 不用 %-格式化（错位一次就写成别的数）。"""
    seen = set()

    def sub(m):
        k = m.group(1)
        if k not in kw:
            raise KeyError("未提供占位符 %r" % k)
        seen.add(k)
        return str(kw[k])
    out = TOK.sub(sub, tpl)
    left = TOK.findall(out)
    assert not left, "填充后仍有占位符 %s" % left
    unused = set(kw) - seen
    assert not unused, "提供了但没用上的键 %s" % unused
    return out


def _gap(a: str, b: str) -> str:
    """两个 'MM-DD HH:MM' 相隔多久。⛔ 不手写这个数。"""
    fmt = "%Y-%m-%d %H:%M"
    ya = datetime.datetime.strptime("2026-" + a, fmt)
    yb = datetime.datetime.strptime("2026-" + b, fmt)
    mins = abs(int((yb - ya).total_seconds() // 60))
    if mins < 120:
        return "%d 分钟" % mins
    return "%d 天 %d 小时 %d 分" % (mins // 1440, mins % 1440 // 60, mins % 60)


def _exam_n() -> int:
    p = REPO / "evals" / "frozen" / "mc4_exam_v5" / "tasks.jsonl"
    return sum(1 for l in p.read_text(encoding="utf-8").splitlines() if l.strip())


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.57") for ln in t.split("\r\n")):          # 闸①
        print("✅ 已有 §10.57 ⇒ 幂等退出"); return 0
    tail = [ln for ln in t.split("\r\n") if ln != ""]
    if not tail or tail[-1] != LAST:                                      # 闸②
        print("⛔ 闸② 文末不是预期那一句：%r" % (tail[-1][:60] if tail else "<空稿>")); return 2
    m = measure()
    try:
        blk = block(m, now)                                               # 闸③④⑤⑥
    except AssertionError as e:
        print("⛔ 闸 %s ⇒ 一个字不写" % e); return 2
    if PH.search(blk):
        print("⛔ 闸⑥ 块里有占位符残留"); return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.57")) != 1:
        print("⛔ 闸⑥ 标题不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸⑥ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑥ 增量不符"); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 写入 §10.57：%d → %d B（%+d）" % (len(b0), len(b1), len(b1) - len(b0)))
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        m = measure()
        b = block(m, "2026-11-03 19:40")
        print("块 %d B · 占位符 %d" % (len(b.encode("utf-8")), len(PH.findall(b))))
        print(b)
        sys.exit(0)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
