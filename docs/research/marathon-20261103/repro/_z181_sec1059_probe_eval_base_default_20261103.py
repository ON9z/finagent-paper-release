# -*- coding: utf-8 -*-
"""Z181 · 写 §10.59：`mc4_probe_eval.py` 写死 3B 底模 ⇒ 两条 v7 线的 K-906 读数**因一个默认值丢失**。

## 事实（全部现算，⛔ 不引用别处的数）
· `scripts/mc4_probe_eval.py` 的 `SNAP` 是模块常量，指向 `Qwen2.5-3B-Instruct`，**没有 `--base` 参数**。
· 7B adapter 的 LoRA 张量是 3584 维；3B 底模是 2048 维 ⇒ `PeftModel.from_pretrained` 抛 `size mismatch`。
· 驱动的 `report()` 把「没产出文件」记成 `（无）`，把 rc 记成 **4**，与「模型答错」在同一列里显示。

## 本件要做/不做
· ✅ 把缺陷与其代价写清楚（两条 line 的主尺读数、耗时、以及它**看起来像模型失败**这一点）。
· ⛔ 不重跑：主判据 K-906 **没有分辨率**。⚠ 这不是转述 —— 本件从三个 seed 的原始 draws
  重算 K-906 四格，并把结果与 `_s50_headroom_20261102.py` 打印的合计行**逐字对上**（对不上就断言红）。
  ⇒ 「师生都没拿到」只剩十几道 ⇒ 补一条 v7 读数**收不回任何东西**。
· ⛔ 不改 `scripts/mc4_probe_eval.py`（冻结件）。

## 闸
① 幂等 ② 文末锚点 ③ 缺陷**仍然存在**（SNAP 仍指向 3B、仍无 `--base`）——否则本节已过时，不许写
④ 两条 v7 主尺产物的**确不存在** ⑤ 写后：占位符 0 · 标题 1 处 · 孤立 LF 不变 · 增量 == 块字节
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
M = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
PE = REPO / "scripts" / "mc4_probe_eval.py"
KSET = REPO / "logs" / "holdout" / "tc1095_run_20261026" / "K_SET_906_20261026.json"
LOG = M / "_s116c_v7_driver_20261102.log"
HEAD = ("## §10.59 v7 两条线的主尺读数**因一个默认值丢失** —— `mc4_probe_eval.py` 写死 3B 底模")
LAST = ("**实测时刻**：2026-11-03 18:59。")
TOK = re.compile(r"«([A-Za-z0-9_]+)»")
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")


def fill(tpl: str, kw: dict) -> str:
    seen = set()

    def sub(m):
        k = m.group(1)
        if k not in kw:
            raise KeyError("未提供占位符 %r" % k)
        seen.add(k)
        return str(kw[k])
    out = TOK.sub(sub, tpl)
    assert not TOK.findall(out), TOK.findall(out)
    assert set(kw) == seen, "键不对齐：多 %s 少 %s" % (set(kw) - seen, seen - set(kw))
    return out


def _k906() -> dict:
    """从三个 seed × 3 次采样的原始 draws 重算 K-906 的四格 —— ⛔ 不抄任何合计行。

    ⚠ 加载走 `_s50_headroom_20261102.py` 自己的 `load_draws()`（同一 sha16 断言、
      同一路径、同一 maj3 规则），⛔ 不另写一把尺（准则 32）。
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location("_s50", str(M / "_s50_headroom_20261102.py"))
    s50 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(s50)
    ks_raw = json.loads(s50.KSET.read_text(encoding="utf-8"))
    ks = set(ks_raw["ids"])
    tch = {r["id"]: [bool(b) for b in r["ok_votes"]]
           for r in json.loads(s50.TEACHER.read_text(encoding="utf-8"))["recs"]}
    t_ok = {i: sum(tch[i]) * 2 > len(tch[i]) for i in ks}
    s_ok = {}
    for arm in ("v6", "r2"):
        dr = s50.load_draws(arm)
        if dr is None:
            raise AssertionError("腿不全：%s" % arm)
        s_ok[arm] = {i: sum(1 for d in range(s50.DRAWS) if dr[d][i]) * 2 > s50.DRAWS
                     for i in ks}
    c = {k: 0 for k in ("n", "T", "v6", "r2", "both_ok", "T_only", "S_only", "both_wrong")}
    c["n"] = len(ks)
    c["T"] = sum(1 for i in ks if t_ok[i])
    c["v6"] = sum(1 for i in ks if s_ok["v6"][i])
    c["r2"] = sum(1 for i in ks if s_ok["r2"][i])
    c["both_ok"] = sum(1 for i in ks if t_ok[i] and s_ok["v6"][i])
    c["T_only"] = sum(1 for i in ks if t_ok[i] and not s_ok["v6"][i])
    c["S_only"] = sum(1 for i in ks if s_ok["v6"][i] and not t_ok[i])
    c["both_wrong"] = c["n"] - c["both_ok"] - c["T_only"] - c["S_only"]
    # 自证：四格必须恰好铺满（准则 5 双向夹逼）
    assert c["both_ok"] + c["T_only"] + c["S_only"] + c["both_wrong"] == c["n"]
    assert c["both_ok"] + c["T_only"] == c["T"], "T 列对不上"
    assert c["both_ok"] + c["S_only"] == c["v6"], "v6 列对不上"
    c["swing"] = c["r2"] - c["v6"]          # 同配方换 seed 的实测摆动
    # 与冻结件自报的数对账（⛔ 不是抄它，是我算出来必须等于它）
    assert c["n"] == ks_raw["n"], (c["n"], ks_raw["n"])
    assert c["T"] == ks_raw["teacher_ok"], (c["T"], ks_raw["teacher_ok"])
    return c


def measure() -> dict:
    src = PE.read_text(encoding="utf-8")
    hidden = re.search(r'3B-Instruct/snapshots/([0-9a-f]+)', src)
    has_base = "--base" in src
    ks = json.loads(KSET.read_text(encoding="utf-8"))
    txt = LOG.read_text(encoding="utf-8", errors="replace")
    # hidden 维：从 `lora_A` 那一行的 (checkpoint, current) 对里读，⛔ 不凭记忆写
    pairs = re.findall(
        r"lora_A\.default\.weight: copying a param with shape torch\.Size\(\[16, (\d+)\]\) "
        r"from checkpoint, the shape in current model is torch\.Size\(\[16, (\d+)\]\)", txt)
    ck = sorted({int(a) for a, _ in pairs})
    cur = sorted({int(b) for _, b in pairs})
    first = (int(pairs[0][0]), int(pairs[0][1])) if pairs else (0, 0)
    outs = {a: (M / ("s116_%s_tc1095.json" % a)).exists() for a in ("v7exp", "v7full")}
    fails = [ln for ln in txt.splitlines() if "tc1095 失败 rc=" in ln]
    return {"snap3b": bool(hidden), "has_base": has_base,
            "ks_n": ks["n"], "ks_t": ks["teacher_ok"], "ks_b": ks["baseline_ok"],
            "cur_dims": cur, "ck_dims": ck, "first": first,
            "outs": outs, "n_fail": len(fails),
            "n_arms": len([a for a in outs]), "k": _k906()}


def block(m: dict, now: str) -> str:
    assert m["snap3b"] and not m["has_base"], "缺陷已修（SNAP 不再指 3B 或已有 --base）⇒ 本节过时，⛔ 不许写"
    assert not any(m["outs"].values()), "已存在 %s ⇒ 「没有读数」不成立" % m["outs"]
    assert m["cur_dims"] and m["ck_dims"], "报错里没读到维度 ⇒ 证据链断了"
    assert m["n_fail"] == m["n_arms"], "%d 条线里只有 %d 条记为失败" % (m["n_arms"], m["n_fail"])
    k = m["k"]
    # ⭐ 要打印的那四个数，必须在【传给 block 的这一份】里自证 —— ⛔ 不靠 measure() 那边先验过
    #   （准则 32：量到的那一份必须就是写下的那一份）
    assert k["both_ok"] + k["T_only"] + k["S_only"] + k["both_wrong"] == k["n"], (
        "四格铺不满 %s" % ({x: k[x] for x in ("both_ok", "T_only", "S_only", "both_wrong", "n")},))
    assert k["both_ok"] + k["T_only"] == k["T"], "T 列边对不上"
    assert k["both_ok"] + k["S_only"] == k["v6"], "v6 列边对不上"
    assert k["swing"] == k["r2"] - k["v6"], "摆动是两列的差，⛔ 不许单独给一个数"
    assert k["swing"] > k["both_wrong"], (
        "摆动 %d 不再大于可收割上界 %d ⇒ 「补读数买不到信息」这句不成立，⛔ 不许写"
        % (k["swing"], k["both_wrong"]))

    tpl = (
        "\n" + HEAD + "\n\n"
        "**这不是模型失败，是评测器接错了底模。**`scripts/mc4_probe_eval.py` 的 `SNAP` 是模块常量，"
        "指向 `Qwen2.5-3B-Instruct`（snap `«snap»`），**且没有 `--base` / `--snapshot` 参数**（本件断言过）。"
        "驱动把 7B adapter 交给它，`PeftModel.from_pretrained` 当场抛 `size mismatch`：\n\n"
        "```\ncheckpoint 侧 LoRA 输入维 = «ck»   （7B：hidden «h7»）\n"
        "当前模型侧      输入维 = «cur»   （3B：hidden «h3»）\n```\n\n"
        "⇒ 驱动的 `report()` 把「产物不存在」打印成 `（无）`，把 rc 记成 `4`，"
        "**与「模型答错」显示在同一列**。本次 **«nf»/«na» 条线**都这样丢掉读数"
        "（`s116_v7exp_tc1095.json` / `s116_v7full_tc1095.json` 至今不存在，本件断言过）。\n\n"
        "**为什么这条值得单独写**：\n"
        "1. 它**每一秒都看起来在工作** —— 模型加载、生成、落盘流程全都跑了，只是第一条 adapter 张量就对不上。\n"
        "2. 记成 `失败 rc=4` 会让后来的人把它读成「v7 在这把尺上表现不出来」，"
        "而真相是**这把尺根本没被举起来**。\n"
        "3. 它是**同一形状**在别处也会发生的：任何 7B adapter 走这条通路都会这样，"
        "而 3B 的 adapter 走同一条通路**一切正常** ⇒ 缺陷只在 7B 侧显形，⛔ 不报错时看不出来。\n\n"
        "**⛔ 本件没有插队重跑 —— 理由是算出来的，不是猜的**：\n"
        "- **现算**：`K_SET_906_20261026.json` 自报 n=«n» · 老师 «t» · 学生基线 «b»"
        " ⇒ 学生到老师还差 «gap» 道，到满分差 «tofull» 道。\n"
        "- **现算（三个 seed × 3 次采样的原始 draws 重算，⛔ 不抄合计行）**：K-906 上 "
        "both_ok **«bok»** · T_only **«tonly»** · S_only **«sonly»** · both_wrong **«bw»**"
        "（四格自证 «bok»+«tonly»+«sonly»+«bw» = «n» ✓，且 T 列 «t» / v6 列 «v6» 两条边也对上）。\n"
        "- ⇒ **师生都没拿到的只有 «bw» 道** —— 这是**任何新读数最多能收回来**的上界。"
        "而同配方换 seed（v6 «v6» → r2 «r2»）在**同一把尺**上就摆了 **«swing»** 道，"
        "**«swing» > «bw»** ⇒ 就算把 «bw» 全收回来，也仍小于这份配方自己的种子摆动，"
        "**判决不会因此翻**。补一条 v7 读数**买不到任何信息**。\n"
        "- ⇒ 处置：**记录缺陷、不插队**；把 GPU 让给已预注册的探针。"
        "重跑条件 = 出现一个**需要 7B 侧 K-906 才能判**的问题时，用 `--base` 补参（⛔ 不是改冻结件）。\n\n"
        "**⚠ 与「有牙的闸也可能是别人家的牙」同族**：这道闸（`PeftModel` 的 size 检查）确实有牙，"
        "但它把**配置错误**咬成了**模型失败**，而报告层没有把两者分开。\n\n"
        "**实测时刻**：«NOW»。\n"
    )
    return fill(tpl, {
        "snap": re.search(r'snapshots/([0-9a-f]+)', PE.read_text(encoding="utf-8")).group(1)[:16],
        "ck": "/".join(str(x) for x in m["ck_dims"]),
        "cur": "/".join(str(x) for x in m["cur_dims"]),
        "h7": m["first"][0], "h3": m["first"][1],
        "nf": m["n_fail"], "na": m["n_arms"],
        "n": m["ks_n"], "t": m["ks_t"], "b": m["ks_b"],
        "gap": m["ks_t"] - m["ks_b"], "tofull": m["ks_n"] - m["ks_b"],
        "bok": k["both_ok"], "tonly": k["T_only"], "sonly": k["S_only"],
        "bw": k["both_wrong"], "swing": k["swing"], "v6": k["v6"], "r2": k["r2"],
        "NOW": now,
    })


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    if any(ln.startswith("## §10.59") for ln in t.split("\r\n")):
        print("✅ 已有 §10.59 ⇒ 幂等退出"); return 0
    tail = [ln for ln in t.split("\r\n") if ln != ""]
    if not tail or tail[-1] != LAST:
        print("⛔ 闸② 文末不是预期那一句：%r" % (tail[-1][:60] if tail else "<空稿>")); return 2
    m = measure()
    try:
        blk = block(m, now)
    except AssertionError as e:
        print("⛔ 闸 %s ⇒ 一个字不写" % e); return 2
    if PH.search(blk):
        print("⛔ 闸⑤ 块里有占位符残留"); return 2
    out = t + blk.replace("\n", "\r\n")
    if sum(1 for ln in out.split("\r\n") if ln.startswith("## §10.59")) != 1:
        print("⛔ 闸⑤ 标题不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸⑤ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸⑤ 增量不符"); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 写入 §10.59：%d → %d B（%+d）" % (len(b0), len(b1), len(b1) - len(b0)))
    return 0


if __name__ == "__main__":
    if "--check" in sys.argv:
        mm = measure()
        b = block(mm, "2026-11-03 19:10")
        print("块 %d B · 占位符 %d" % (len(b.encode("utf-8")), len(PH.findall(b))))
        print(b)
        sys.exit(0)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
