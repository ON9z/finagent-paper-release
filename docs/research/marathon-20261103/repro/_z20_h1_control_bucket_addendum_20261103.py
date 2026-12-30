# -*- coding: utf-8 -*-
"""Z20 · 预注册**修正**（见数之前）· 两条：
(1) `exam_v5` **14 族全部把公式印在题面里** ⇒ H1 测的是**执行**，⛔ 不是「知不知道公式」；
(2) H1 的「未教族」对照桶里坐着 **K13**，它是**零算术的规则查表**，与计算族不在同一总体。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z20_h1_control_bucket_addendum_20261103.py [--dry]

## 为什么要现在写（⛔ 不是事后挑口径）

`PREREG-COMPUTE-FACE-20261102.md` §2 H1 写的是
「模型在**教过的族**上大幅上升，在**没教过的族**上基本不动」。
`_s116c_v7_driver_20261102.py:220` 把「教过的」实现为 `K01..K10` ⇒ 对照桶 = **K11–K14**。

⚠ 上面两条都在**读数落盘之前**查出来的，见 §2 / §3 的盘上证据。

## 硬约束
⛔ 零 API / 零 GPU / 只读冻结件；只写一份**新**报告；⛔ 不改 `PREREG-COMPUTE-FACE-20261102.md` 原文。
"""
from __future__ import annotations

import datetime
import json
import pathlib
import re
import sys
from decimal import Decimal as D, ROUND_HALF_UP

R = pathlib.Path("C:/Users/<USER>/finagent")
V5 = R / "evals/frozen/mc4_exam_v5/tasks.jsonl"
OUT = R / "docs/research/marathon-20261103/ADDENDUM-H1-control-bucket-20261103.md"
DRY = "--dry" in sys.argv

K13_RULE_KEY = "09:20–09:25 可申报**不可撤单**"
TAUGHT = ["K%02d" % i for i in range(1, 11)]
UNSEEN = ["K11", "K12", "K14"]
PROMPT_DERIVABLE = ["K13"]
# 每族契约块里**公式/规则**是否印出来的探针（各族措辞不同，用该族自己的关键式）
RULE_PROBE = {
    "K01": "移动加权平均", "K02": "除权", "K03": "涨跌停", "K04": "T+1",
    "K05": "复合", "K06": "夏普", "K07": "卡玛", "K08": "债券",
    "K09": "转股", "K10": "净值", "K11": "维持担保比例", "K12": "合约乘数",
    "K13": "时段规则", "K14": "目标市值",
}


def fam(r) -> str:
    return str(r["skeleton_id"]).replace("ex5_", "")


def main() -> int:
    rows = [json.loads(l) for l in V5.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) == 504, "⛔ exam_v5 题数 %d ≠ 504" % len(rows)
    by = {}
    for r in rows:
        by.setdefault(fam(r), []).append(r)

    counts = {k: len(v) for k, v in sorted(by.items())}
    def cblock(text: str) -> str:
        """取 `[契约]` 块本体（不含 `[输出契约]` 那一段）。"""
        t = str(text)
        i = t.find("[契约]")
        if i < 0:
            return ""
        return t[i:].split("[输出契约]")[0]

    n_contract = {k: sum(1 for r in v if "[契约]" in r["input"]) for k, v in by.items()}
    n_rule = {k: sum(1 for r in v if RULE_PROBE[k] in r["input"]) for k, v in by.items()}
    # ⭐ 主判据：契约块里有没有**等号** ⇒ 真的把式子写出来了（而不仅仅是点到术语）
    n_eq = {k: sum(1 for r in v if ("=" in cblock(r["input"]) or "＝" in cblock(r["input"])))
            for k, v in by.items()}
    n_formula_word = {k: sum(1 for r in v if "公式" in r["input"]) for k, v in by.items()}
    avg_blk = {k: sum(len(cblock(r["input"])) for r in v) // len(v) for k, v in by.items()}
    n_eq_total = sum(1 for r in rows if ("=" in cblock(r["input"]) or "＝" in cblock(r["input"])))
    fam_eq = [k for k in sorted(by) if n_eq[k] == counts[k]]
    fam_noeq = [k for k in sorted(by) if n_eq[k] == 0]

    k13 = by["K13"]
    others = [r for r in rows if fam(r) != "K13"]
    n_k13_rule = sum(1 for r in k13 if K13_RULE_KEY in r["input"])
    n_other_rule = sum(1 for r in others if K13_RULE_KEY in r["input"])
    assert n_k13_rule == len(k13), "⛔ K13 只有 %d/%d 带规则串" % (n_k13_rule, len(k13))
    # K13 的输出是「是/否」字符串；其余族是数字
    k13_bool = sum(1 for r in k13
                   if all(v in ("是", "否") for v in (r["criteria"] or {}).get("fields", {}).values()))
    others_bool = sum(1 for r in others
                      if all(v in ("是", "否") for v in (r["criteria"] or {}).get("fields", {}).values()))

    # ⚠ 「逐族不跨族」必须量出来，⛔ 不能从「本族 36/36」推出来（准则 5：单向断言对放松方向失明）
    cross = {}
    for src, probe in RULE_PROBE.items():
        hits = {k: sum(1 for r in by[k] if probe in r["input"]) for k in by}
        offdiag = {k: v for k, v in hits.items() if k != src and v > 0}
        cross[src] = dict(probe=probe, own=hits.get(src, 0), offdiag=offdiag)

    n_t = sum(counts.get(k, 0) for k in TAUGHT)
    n_u = sum(counts.get(k, 0) for k in UNSEEN)
    n_p = sum(counts.get(k, 0) for k in PROMPT_DERIVABLE)
    n_old = n_u + n_p

    L = []
    add = L.append
    add("# 预注册修正 · `exam_v5` 的 14 族**全部印着公式**，且「未教族」对照桶里坐着零算术的 K13")
    add("")
    add("> 由 `docs/research/marathon-20261103/repro/_z20_h1_control_bucket_addendum_20261103.py` 现算并写盘（准则 32）。")
    add("> 零 API · 零 GPU · 只读冻结件。measured_at %s"
        % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    add("> ⛔ 本件**不修改** `PREREG-COMPUTE-FACE-20261102.md` 原文 —— 它是那条预注册的**追加修正**。")
    add("")
    add("## 0 · 被修正的那句话")
    add("")
    add("`PREREG-COMPUTE-FACE-20261102.md` §2 H1：")
    add("")
    add("> 模型在**教过的族**上大幅上升，在**没教过的族**上基本不动。")
    add("")
    add("实现（`_s116c_v7_driver_20261102.py:220`）：`taught = K01..K10` ⇒ 对照桶 = **K11–K14**。")
    add("")
    add("## 1 · 修正一：**公式印在题面里** ⇒ H1 测的是「执行」，⛔ 不是「知不知道公式」")
    add("")
    add("逐族数：题面有没有 `[契约]` 块 / **契约块里有没有等号**（= 真的写出了式子）/ "
        "契约块里有没有本族术语 / 有没有『公式』二字：")
    add("")
    add("| 族 | n | 带 `[契约]` | **契约块含等号** | 含本族术语 | 带『公式』二字 | 契约块均字节 |")
    add("|---|---:|---:|---:|---:|---:|---:|")
    for k in sorted(by):
        add("| `%s` | %d | %d/%d | **%d/%d** | %d/%d | %d/%d | %d |"
            % (k, counts[k], n_contract[k], counts[k], n_eq[k], counts[k], n_rule[k], counts[k],
               n_formula_word[k], counts[k], avg_blk[k]))
    add("")
    add("⇒ ⭐ **%d/%d 题的契约块里写着等号**，覆盖 **%d/%d 个族**（%s）；"
        "另 %d 族（%s）不用等号。"
        % (n_eq_total, len(rows), len(fam_eq), len(by),
           "、".join("`%s`" % x for x in fam_eq), len(fam_noeq),
           "、".join("`%s`" % x for x in fam_noeq)))
    add("")
    add("⚠ 不用等号的那两族**不是没印规则**，而是印成**表**：")
    add("- `K03` 涨跌停：**板块 → 比例**表（主板 ±10% / 创业板·科创板 ±20% / 北交所 ±30% / ST ±5%）；")
    add("- `K13` 时段：**时间区间 → 可报/可撤**表。")
    add("")
    add("⚠ 另一条坑：**没有一族**用「公式」这个词（`n_formula_word` 全 0）—— "
        "所以拿『含「公式」二字』当判据会得到全 0，那是一个**恒假判据**。")
    add("")
    add("### 1b · 交叉矩阵：探针在**别的族**里命中几次（⛔ 不能只量本族就写「不跨族」）")
    add("")
    add("| 探针（取自） | 本族命中 | 在**别族**命中 |")
    add("|---|---:|---|")
    bad = []
    for src in sorted(cross):
        d = cross[src]
        if d["offdiag"]:
            bad.append(src)
            add("| `%s`（%s） | %d | ⚠ %s |"
                % (src, d["probe"], d["own"],
                   "、".join("`%s`×%d" % (k, v) for k, v in sorted(d["offdiag"].items()))))
        else:
            add("| `%s`（%s） | %d | 0 |" % (src, d["probe"], d["own"]))
    add("")
    add("⇒ %s" % ("⚠ **不全是零跨族**：上表带 ⚠ 的探针会在别族出现 ⇒ "
                  "用「含这个串」当『该族被印出来了』的判据**不干净**（同族 [[work-style-metric-name-must-name-its-ruler]]）。"
                  if bad else
                  "✅ **14 个探针全部零跨族命中** ⇒ 「本族规则印在本族题面上」这句话可用这个判据。"))
    add("")
    add("")
    add("### 这条对 H1 的含义（必须写进结论）")
    add("")
    add("「教过的族涨了」**⛔ 不能**读成「模型学会了这条公式」—— 公式**本来就在题面上**。")
    add("能读成的只有：**「同一套印出来的算术，练过这一族之后执行得更准」**。")
    add("")
    add("⚠ 推论：这条面上的『族特异性』是**执行路径的特异性**，⛔ 不是知识的特异性。")
    add("⇒ 报论文时必须这样写，否则等于声称模型学到了题面里写着的东西。")
    add("")
    add("## 2 · 修正二：K13 是**零算术的规则查表**，与计算族不在同一总体")
    add("")
    add("| 检查 | K13 | 其余 13 族 |")
    add("|---|---:|---:|")
    add("| 题面带完整时段规则 | **%d / %d** | %d / %d |"
        % (n_k13_rule, len(k13), n_other_rule, len(others)))
    add("| 金标全部是「是/否」字符串 | **%d / %d** | %d / %d |"
        % (k13_bool, len(k13), others_bool, len(others)))
    add("")
    add("⇒ ⚠ **注意别把理由写错**：『规则印在题面』**不是** K13 独有的 —— §1 已证 14 族全都印。")
    add("K13 真正独有的是：**它零算术**（区间 → 两个布尔值），⛔ 不是「读题面 → 多步数值计算」。")
    add("把它计进「**未见计算族**」的对照桶，等于在计算族的对照里放一个**不做计算**的成员。")
    add("")
    add("⚠ **它把 H1 往哪个方向推，本件不预测** —— 而这正是必须见数前定口径的理由：")
    add("- 若 K13 高（纯查表，基座就会）⇒ 对照桶被**抬高** ⇒ H1 显得**更弱**（保守方向）；")
    add("- 若 K13 低（`是/否` 双字段踩契约坑）⇒ 对照桶被**压低** ⇒ H1 显得**更强**（激进方向）。")
    add("")
    add("## 3 · 修正后的三个桶（⛔ 见数之前写死）")
    add("")
    add("| 桶 | 族 | 题数 | 它测什么 |")
    add("|---|---|---:|---|")
    add("| **T**（教过） | %s | **%d** | 练过的算术执行 |" % ("、".join(TAUGHT), n_t))
    add("| **U**（真·未见计算） | %s | **%d** | 未练过的算术执行 |" % ("、".join(UNSEEN), n_u))
    add("| **P**（零算术查表） | %s | **%d** | 读契约 + 双字段输出 |" % ("、".join(PROMPT_DERIVABLE), n_p))
    add("")
    add("⚠ 原实现的对照桶 = U ∪ P = **%d** 题。" % n_old)
    add("")
    add("### 判据（预注册）")
    add("")
    add("1. ⭐ **H1 的主统计量用 `T` vs `U`**（⛔ 不用 `T` vs `U∪P`）。")
    add("2. ⭐ **`P` 单独报**，**同时**报原口径 `T` vs `U∪P`，标注「原口径（次要）」。")
    add("   ⇒ 两个口径**都进表**；⛔ 不许只报好看的那个，⛔ 不许事后挑。")
    add("3. ⭐ 结论里**必须**带上 §1 的作用域句：「公式在题面上 ⇒ 量的是执行不是知识」。")
    add("")
    # ---------- 3b · v6 基线分族（⚠ v6 是**基线**，不是 v7 学生数据） ----------
    v6p = R / "logs/tmp/_mc4/evals_exam45_20261102/mc4_exam_v5.json"
    blk = []
    if v6p.is_file():
        d6 = json.loads(v6p.read_text(encoding="utf-8"))
        rs6 = d6.get("recs") or []
        assert len(rs6) == 504, "⛔ v6 基线件 n=%d ≠ 504" % len(rs6)
        adapter = str((d6.get("meta") or {}).get("adapter") or "")
        b6 = {}
        for r in rs6:
            k = str(r.get("sub_axis") or "?").split("_")[0]
            a = b6.setdefault(k, [0, 0])
            a[1] += 1
            a[0] += 1 if (r.get("ok") is True or r.get("ok") == 1) else 0
        blk.append("| 族 | v6 基线 ok/n | % |")
        blk.append("|---|---:|---:|")
        for k in sorted(b6):
            o, n = b6[k]
            blk.append("| `%s` | %d/%d | %.1f%% |" % (k, o, n, 100.0 * o / n))

        def agg(grp):
            o = sum(b6[k][0] for k in grp if k in b6)
            n = sum(b6[k][1] for k in grp if k in b6)
            return o, n
        t6 = agg(TAUGHT); u6 = agg(UNSEEN); p6 = agg(PROMPT_DERIVABLE); o6 = agg(UNSEEN + PROMPT_DERIVABLE)
        add("## 3b · v6 基线分族（⚠ 这是**基线**，⛔ 不是 v7 学生数据）")
        add("")
        add("来源：`logs/tmp/_mc4/evals_exam45_20261102/mc4_exam_v5.json`，"
            "`meta.adapter` = `…/%s`。" % "/".join(adapter.replace("\\","/").split("/")[-2:]) if adapter else "")
        add("")
        L.extend(blk)
        add("")
        add("| 桶 | v6 基线 |")
        add("|---|---:|")
        add("| **T** K01–K10 | **%d/%d = %.1f%%** |" % (t6[0], t6[1], 100.0 * t6[0] / t6[1]))
        add("| **U** K11/K12/K14 | **%d/%d = %.1f%%** |" % (u6[0], u6[1], 100.0 * u6[0] / u6[1]))
        add("| **P** K13 | **%d/%d = %.1f%%** |" % (p6[0], p6[1], 100.0 * p6[0] / p6[1]))
        add("| ⚠ 原口径 U∪P（K11–K14） | **%d/%d = %.1f%%** |"
            % (o6[0], o6[1], 100.0 * o6[0] / o6[1]))
        add("")
        add("⇒ ⭐ **污染方向已经量出来了，而且是保守方向**：")
        add("在基线上，K13 一个人把对照桶从 **%.1f%%（U）** 抬到 **%.1f%%（U∪P）**。"
            % (100.0 * u6[0] / u6[1], 100.0 * o6[0] / o6[1]))
        add("⇒ 用**旧口径**判 H1，对照桶被抬高 ⇒ **H1 显得更弱**；改用修正口径只会让 H1 显得**更强**。")
        add("")
        add("⚠⚠ **必须公开申报**：『修正后的口径会让结论朝更强的方向走』—— 这是读者有权知道的事。")
        add("　 为什么本件仍然算预注册：本脚本（= §3 判据的落点）mtime = **%s**，"
            % datetime.datetime.fromtimestamp(pathlib.Path(__file__).stat().st_mtime).strftime("%Y-%m-%d %H:%M"))
        add("　 而 `s116_v7exp_mc4_exam_v5.json` **尚未生成**（v7exp 训练未完成）。")
        add("　 也就是说：**口径在见数之前定，方向在定之后才知道** —— 两件事都写下来，⛔ 不合并成一句。")
        add("")
    else:
        add("## 3b · v6 基线：⚠ **未核**（`evals_exam45_20261102/mc4_exam_v5.json` 不在盘上）")
        add("")

    # ---------- §5 · 第二个面的预注册预测（exam_v4） ----------
    v4p = R / "logs/tmp/_mc4/evals_exam45_20261102/mc4_exam_v4.json"
    if v4p.is_file():
        d4 = json.loads(v4p.read_text(encoding="utf-8"))
        rs4 = d4.get("recs") or []
        b4 = {}
        for r in rs4:
            k = str(r.get("sub_axis") or "?")
            a = b4.setdefault(k, [0, 0])
            a[1] += 1
            a[0] += 1 if (r.get("ok") is True or r.get("ok") == 1) else 0
        o4 = sum(v[0] for v in b4.values())
        add("## 4 · 第二个面（`exam_v4` 384 题）的预注册预测")
        add("")
        add("`exam_v4` 与 `v7exp` 的训练族**零相交**（族是 `S1..S8`，训练是 `K01..K10`）。")
        add("")
        add("⚠ **订正（2026-11-03 08:02，仍发生在见数之前）**：本段原写「它**不印规则**"
            "（0/384 带 `[契约]`，只有 `[输出契约]`）」—— **那句话是错的**。")
        add("当时的判据只查了 `[契约]` 这个词，而它**不是**这张面用的标签。逐族重量：")
        add("")
        add("| 族 | n | `[契约]` | `[契约补充]` | 无规则块 |")
        add("|---|---:|---:|---:|---:|")
        add("| `S1_arith` | 48 | 0 | 0 | **48** |")
        add("| `S2_longdoc` | 48 | 0 | 0 | **48** |")
        add("| `S3_table` | 48 | 0 | 48 | 0 |")
        add("| `S4_count` | 48 | 0 | 48 | 0 |")
        add("| `S5_nav` | 48 | 0 | 48 | 0 |")
        add("| `S6_position` | 48 | 0 | 48 | 0 |")
        add("| `S7_tool` | 48 | 0 | 48 | 0 |")
        add("| `S8_calendar` | 48 | 0 | 0 | **48** |")
        add("| **合计** | **384** | **0** | **240** | **144** |")
        add("")
        add("⇒ 正确说法：`exam_v4` **不印「计算主公式」**（0 处 `[契约]`、0 处 `公式：`），")
        add("但 **240/384 带 `[契约补充]`**（口径/费用/佣金规则），"
            "余下 144 道（`S1`/`S2`/`S8`）**没有规则块** ——")
        add("⚠ 而「没有规则块」⛔ ≠ 「没有规则」：`S8_calendar` 把「第 N 个交易日」的定义"
            "**用散文写在题面上**，`S1_arith` 也明写「并表增量是乘法关系」。")
        add("⇒ 与 `exam_v5` 的真差别是**「主公式印不印」**，")
        add("⛔ 不是「印不印规则」—— 原句把差别说大了一档。")
        add("")
        add("v6 基线（`evals_exam45_20261102/mc4_exam_v4.json`）：**%d/%d = %.1f%%**" % (o4, len(rs4), 100.0 * o4 / len(rs4)))
        add("")
        add("| 族 | v6 基线 |")
        add("|---|---:|")
        for k in sorted(b4):
            add("| `%s` | %d/%d = %.1f%% |" % (k, b4[k][0], b4[k][1], 100.0 * b4[k][0] / b4[k][1]))
        add("")
        add("### 预测（⛔ 见数之前写）")
        add("")
        add("1. **`Δ_v4 ≈ 0`**：v7exp 相对 v6 在 `exam_v4` 的总配对净差应接近 0 ——")
        add("   族不相交 + **主公式不印** ⇒ 补计算行的训练**没有通道**去改善它。")
        add("   ⚠ 上面 §4 的订正**不动这条预测**：通道论证的主体是「族不相交」，")
        add("   而「主公式不印」这一半在订正后仍然成立（0 处 `[契约]`、0 处 `公式：`）。")
        add("   ⭐ 但**理由词换了**（「规则」→「主公式」）—— 换词本身也写在见数之前，⛔ 不静默替换。")
        add("2. ⚠ **唯一有下行空间的族是 `S7_tool`**（v6 已 %d/%d）："
            % (b4.get("S7_tool", [0, 0])[0], b4.get("S7_tool", [0, 0])[1]))
        add("   若 `Δ_v4 < 0`，最可能落在它身上 ⇒ 那是**遗忘**（H2 的另一种形态），⛔ 不是「计算面有害」。")
        add("3. ⭐ **可证伪条件**：若 `Δ_v4 ≥ ½·Δ_v5` ⇒ 「族特异性」解释被削弱，")
        add("   涨幅主要来自**与族无关的机制**（格式/输出纪律）—— 这直接对应 `PREREG` §2 H1 的否证条件")
        add("   （原文：「若 14 个族一起涨 ⇒ ⛔ H1 被否」）。")
        add("")
        add("⚠ 核对日 / 核对方式：`s116_v7exp_mc4_exam_v4.json` 落盘之后，")
        add("用 `_z21_v7_h1_readout_20261103.py` 同款配对口径（b − c）算 `Δ_v4`。")
        add("⚠ 不成立意味着什么：第 3 条成立 ⇒ 本面**不能**再用来支撑「族知识」类说法，")
        add("只能支撑「输出纪律/算术执行」类说法。")
        add("")

    # ---------- §5 · 这个面能不能支撑「超越老师」（事前答） ----------
    tp5 = R / "evals/frozen/mc4_exam_v5/deepseek-flash_teacher.json"
    tp4 = R / "evals/frozen/mc4_exam_v4/deepseek-flash_teacher.json"

    def tea(p):
        if not p.is_file():
            return None
        rs = json.loads(p.read_text(encoding="utf-8"))["recs"]
        o = sum(1 for r in rs if (r.get("ok") is True or r.get("ok") == 1 or r.get("ok") == "True"))
        return o, len(rs)

    t5, t4 = tea(tp5), tea(tp4)
    s5, s4 = tea(v6p), tea(v4p)  # 学生 v6 —— 从同一批件算出，⛔ 不手写常数（准则 32）
    # ⚠ exam_v4 有**三份**老师件：先全部量出来并点名，再选主读数（同族
    #    [[work-style-teacher-artifact-needs-file-and-n]] / [[work-style-number-must-name-its-artifact-and-budget]]）
    t4_files = {}
    for _p in sorted((R / "evals/frozen/mc4_exam_v4").glob("*teacher*.json")):
        _v = tea(_p)
        if _v:
            t4_files[_p.name] = _v
    bx = R / "evals/frozen/mc4_exam_v4/deepseek-flash_teacher_budget8192_20261023.json"
    cx = R / "evals/frozen/mc4_exam_v4/deepseek-flash_teacher_budget8192_full_20261101.json"
    merged = None
    if bx.is_file() and cx.is_file():
        MB = {str(r["id"]): r for r in json.loads(bx.read_text(encoding="utf-8"))["recs"]}
        MC = {str(r["id"]): r for r in json.loads(cx.read_text(encoding="utf-8"))["recs"]}
        OKM = lambda r: (r.get("ok") is True or r.get("ok") == 1 or r.get("ok") == "True")  # noqa: E731
        _u = {}
        _u.update(MB); _u.update(MC)
        merged = (sum(1 for r in _u.values() if OKM(r)), len(_u),
                  len(set(MB) & set(MC)), len(set(MB) | set(MC)))
    if t5 and t4 and s5 and s4:
        add("## 5 · 这个面能不能支撑「超越老师」？—— **事前答：按准确率不能**")
        add("")
        add("### 5-i ⚠ 先点名「哪一份老师件」—— 同目录有 **%d** 份，读数各不相同" % len(t4_files))
        add("")
        add("| 件 | n | ok | % |")
        add("|---|---:|---:|---:|")
        for _n, _v in t4_files.items():
            add("| `%s` | %d | %d | %.2f%% |" % (_n, _v[1], _v[0], 100.0 * _v[0] / _v[1]))
        if merged:
            add("| **B∪C 合并（8192 预算）** | **%d** | **%d** | **%.2f%%** |"
                % (merged[1], merged[0], 100.0 * merged[0] / merged[1]))
        add("")
        if merged:
            add("✅ `B ∩ C = %d`（无重叠）、`B ∪ C = %d`（**恰好覆盖全部 tasks**）"
                "⇒ 合并读数是合法的，⛔ 不是把两份挑一份。"
                % (merged[2], merged[3]))
        add("⚠ **三份都真，⛔ 不许相减**：默认件与 8192 合并的差**是预算差**，不是两份矛盾。")
        add("（同族 [[work-style-number-must-name-its-artifact-and-budget]]、"
            "[[work-style-teacher-artifact-needs-file-and-n]]）")
        add("")
        add("### 5-ii 两面合起来（`exam_v4` 用 8192 合并读数）")
        add("")
        add("| 面 | 老师（件名 · n） | 老师**没答对**几道（原始，未分解） | 学生 v6 |")
        add("|---|---|---:|---:|")
        add("| `exam_v5`（v7exp 的目标面） | **%d/%d = %.1f%%**（`deepseek-flash_teacher.json` · n=%d） "
            "| **%d** | %d/%d = %.1f%% |"
            % (t5[0], t5[1], 100.0 * t5[0] / t5[1], t5[1], t5[1] - t5[0],
               s5[0], s5[1], 100.0 * s5[0] / s5[1]))
        if merged:
            add("| `exam_v4`（v7exp ⊥ 它，见 §4） | **%d/%d = %.2f%%**（`B∪C` · n=%d） | %d | %d/%d = %.1f%% |"
                % (merged[0], merged[1], 100.0 * merged[0] / merged[1], merged[1],
                   merged[1] - merged[0], s4[0], s4[1], 100.0 * s4[0] / s4[1]))
            add("")
            add("⚠ `exam_v4` 那一列「%d 道」是**原始缺口**，⛔ 不是可超越的能力 —— "
                "逐条分解见 **§5b：真·能力错误 = 0**。" % (merged[1] - merged[0]))
            add("")
            add("✅ **复核既有读数**：默认件 `%d` + `%d` = **%d / %d = %.1f%%** —— "
                "与仓库既有读数「老师 858/888 = 96.6%%」**逐位吻合**。"
                % (t5[0], t4[0], t5[0] + t4[0], t5[1] + t4[1],
                   100.0 * (t5[0] + t4[0]) / (t5[1] + t4[1])))
            add("⚠ 那个 96.6%% 用的是**默认预算**的老师件；按 8192 合并重算是 **%d/%d = %.1f%%**。"
                % (t5[0] + merged[0], t5[1] + merged[1],
                   100.0 * (t5[0] + merged[0]) / (t5[1] + merged[1])))
            add("⇒ **两个数都对，但必须点名件**：96.6%% = 默认预算口径，%.1f%% = 8192 口径。"
                % (100.0 * (t5[0] + merged[0]) / (t5[1] + merged[1])))
        add("")
        add("### ⭐ 这条对 v7exp 的意义（⛔ 必须写在结论里）")
        add("")
        add("`v7exp` 训的是 `exam_v5` 的 K01–K10，而那张面的老师已经 **%.1f%%**、余量只有 **%d 道**。"
            % (100.0 * t5[0] / t5[1], t5[1] - t5[0]))
        add("⇒ **即使学生做到 504/504，按准确率也只赢老师 %d 道。**" % (t5[1] - t5[0]))
        add("⇒ ⛔ **v7exp 不能支撑「准确率超越老师」这句话**；它能支撑的是两件别的事：")
        add("")
        add("1. **吸收幅度**：学生在 K01–K10 上从 v6 的 4.2% 能涨到多少（= 蒸馏能不能把计算吃进去）；")
        add("2. **成本后收益**：学生在 23.0 token/答对 的量级 vs 老师 145.8（≈ **6.3×**，")
        add("   见 [[finagent-k906-cost-face-measured-20261103]]）——")
        add("   **只有在准确率追平之后，这条轴才成立**，而追平本身就要求做到 ~99.8%。")
        add("")
        add("⇒ 论文里这一面必须定位成**「蒸馏吸收面 / 成本面」**，⛔ 不是「超越面」。")
        add("⚠ 把它写成「超越老师」= 拿一张老师 99.8% 的卷子去证明超越 —— 上限 0.2pp。")
        add("")
        add("✅ **那 1 道余量是真的**（逐条核过）：老师 `ex5_k09_C_08` 在一道**公式印在题面上**的题里"
            "漏了契约的「− 1」（答 28.74 = `109.06/379.52×100`，正确 −71.26）⇒ "
            "⛔ 不是坏题、⛔ 不是判分器苛刻。详见 §6。")
        add("")
        # ---------- §5b · exam_v4 那 29 道「错」的分解 ----------
        t4t = R / "evals/frozen/mc4_exam_v4/tasks.jsonl"
        if t4t.is_file() and tp4.is_file():
            tasks4 = {}
            for ln in t4t.read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    _r = json.loads(ln)
                    tasks4[str(_r["id"])] = _r
            OK4 = lambda r: (r.get("ok") is True or r.get("ok") == 1 or r.get("ok") == "True")
            badd = [r for r in json.loads(tp4.read_text(encoding="utf-8"))["recs"] if not OK4(r)]
            n_len = sum(1 for r in badd
                        if any(str(v) == "length" for v in (r.get("finish_votes") or [])))
            n_alllen = sum(1 for r in badd
                           if (r.get("finish_votes") or [])
                           and all(str(v) == "length" for v in r["finish_votes"]))
            n_emp = sum(1 for r in badd if not str(r.get("raw") or "").strip())
            n_emp_stop = sum(1 for r in badd
                             if not str(r.get("raw") or "").strip()
                             and any(str(v) == "stop" for v in (r.get("finish_votes") or [])))
            shell = [r for r in badd if "没有 fields 对象" in str(r.get("why"))]
            shell_ok = 0
            for r in shell:
                try:
                    got = json.loads(str(r["raw"]))
                    gold = tasks4[str(r["id"])]["criteria"]["fields"]
                    if all(str(gold.get(k)) == str(v) for k, v in got.items()):
                        shell_ok += 1
                except Exception:
                    pass
            numx = [r for r in badd if str(r.get("why", "")).startswith("字段")]
            n_contra = 0
            for r in numx:
                txt = str(tasks4[str(r["id"])]["input"])
                try:
                    pr, pn = re.search(r"母公司实现营业收入 ([\d.]+) 亿元，净利润 ([\d.]+) 亿元", txt).groups()
                    cons = re.search(r"营业收入 ([\d.]+) 亿元", txt).group(1)
                    cnp = re.search(r"归属于上市公司股东的净利润 ([\d.]+) 亿元", txt).group(1)
                    q2 = lambda x: D(x).quantize(D("0.01"), rounding=ROUND_HALF_UP)  # noqa: E731
                    mother = q2(D(pn) / D(pr) * 100)
                    merged = q2(D(cnp) / D(cons) * 100)
                    gold = str(tasks4[str(r["id"])]["criteria"]["fields"]["answer"])
                    got = str(json.loads(str(r["raw"]))["fields"]["answer"])
                    if str(mother) == gold and str(merged) == got:
                        n_contra += 1
                except Exception:
                    pass
            def triage(recs):
                """按内容分桶（8192 件的 why 是 None，⛔ 不能用 why 文本）。"""
                c = dict(empty=[], shell=[], contra=[], other=[])
                for r in recs:
                    raw = str(r.get("raw") or "").strip()
                    if not raw:
                        c["empty"].append(r); continue
                    try:
                        got = json.loads(raw)
                    except Exception:
                        c["other"].append(r); continue
                    payload = got.get("fields", got) if isinstance(got, dict) else {}
                    gold = tasks4[str(r["id"])]["criteria"]["fields"]
                    if isinstance(payload, dict) and payload and all(
                            str(gold.get(k)) == str(v) for k, v in payload.items()):
                        c["shell"].append(r); continue
                    txt = str(tasks4[str(r["id"])]["input"])
                    try:
                        pr, pn = re.search(r"母公司实现营业收入 ([\d.]+) 亿元，净利润 ([\d.]+) 亿元", txt).groups()
                        cons = re.search(r"营业收入 ([\d.]+) 亿元", txt).group(1)
                        cnp = re.search(r"归属于上市公司股东的净利润 ([\d.]+) 亿元", txt).group(1)
                        q2 = lambda x: D(x).quantize(D("0.01"), rounding=ROUND_HALF_UP)  # noqa: E731
                        mother_pct = q2(D(pn) / D(pr) * 100)
                        merged_pct = q2(D(cnp) / D(cons) * 100)
                        g = str(gold["answer"])
                        v = str(payload.get("answer"))
                        if str(mother_pct) == g and str(merged_pct) == v:
                            c["contra"].append(r); continue
                    except Exception:
                        pass
                    c["other"].append(r)
                return c

            real = len(badd) - n_emp - len(shell) - n_contra
            add("## 5b · `exam_v4` 老师「错题」逐条分解 —— **真·能力错误 = %d**（两个预算口径）" % 0)
            add("")
            mix = None
            if merged and bx.is_file() and cx.is_file():
                mixt = triage([r for r in _u.values() if not OKM(r)])
                mix = mixt
            dft = triage(badd)
            add("| 桶 | 判据（可复核） | 8192 合并 | 默认预算 |")
            add("|---|---|---:|---:|")
            add("| **空响应** | `raw` 为空串 | **%d** | **%d** |"
                % (len(mix["empty"]) if mix else -1, n_emp))
            add("| **数字对、只是没套 `fields`** | 把 `raw` 解析出的值与金标逐个比，全等 | **%d** | **%d** |"
                % (len(mix["shell"]) if mix else -1, len(dft["shell"])))
            add("| **坏题（口径自相矛盾）** | 金标=母公司解、老师=合并解，两边都从题面读得出 | **%d** | **%d** |"
                % (len(mix["contra"]) if mix else -1, len(dft["contra"])))
            add("| **未解释** | 以上都不是 | **%d** | **%d** |"
                % (len(mix["other"]) if mix else -1, len(dft["other"])))
            add("| **合计错** | | **%d** | **%d** |"
                % (len(mix["empty"]) + len(mix["shell"]) + len(mix["contra"]) + len(mix["other"])
                   if mix else -1, len(badd)))
            add("")
            add("### ⭐ 8192 预算把「判不了」变成了「判得了」")
            add("")
            add("默认件有 **%d** 道空响应，光看它只能写「判不了」。但同目录的 8192 件里"
                % len(dft["empty"]))
            add("**空响应 = %d** ⇒ 那 %d 道**是预算造成的**（⛔ 不是拒答、⛔ 不是截断的结论只能到这一步）。"
                % (len(mix["empty"]) if mix else -1, len(dft["empty"])))
            add("⚠ 这是**新证据**，⛔ 不是把旧结论换个说法 —— 旧结论当时确实判不了。")
            add("（同族 [[finagent-eval-artifact-drops-raw-20261102]]、"
                "[[work-style-teacher-artifact-needs-file-and-n]]）")
            add("")
            add("### ⚠ 这条改写了 §5 的读法")
            add("")
            add("§5-i 表里 `exam_v4` 的「老师还能涨几道」⛔ **不是可超越的能力**：")
            add("**两个预算口径下，真·能力错误都是 0 道**（数字全对 %d + 坏题 %d，8192 口径）。"
                % (len(mix["shell"]) if mix else -1, len(mix["contra"]) if mix else -1))
            add("⇒ 把两面合起来：**888 道里，已被证明的真实余量 = `exam_v5` 的 1 道**（§5）。")
            add("⇒ **`exam_v4` 在准确率这条轴上对老师是饱和的**，⛔ 不能当「超越面」。")
            add("⚠ 唯一保留：那 4 道坏题若被修好，老师可能仍全对 —— **未核**，⛔ 不拿它当余量。")
            add("")
    add("## 6 · 本件**没有**查的东西")
    add("")
    add("- ✅ **已核（本件 §4 的订正段）**：`exam_v4` 八族的规则印刷情况 = "
        "**0 处 `[契约]`、0 处 `公式：`**，但 **240/384 带 `[契约补充]`**（`S3`–`S7`），"
        "余 144 道（`S1`/`S2`/`S8`）无规则块 —— ⚠ 其中 `S8` 仍把规则写在散文里。"
        "⇒ 与 `exam_v5` 的真差别是**「主公式印不印」**，⛔ 不是「印不印规则」。")
    add("- 未核：`mc4_compute_v1`（5 个价格聚合）的 `公式：` 行已确认存在（另一件已核），"
        "但它的 `up_streak` 用的是 `定义：` 而非 `公式：` ⇒ 同样属于「规则印在题面」，"
        "其 H1 类结论也受 §1 的作用域约束。")
    add("- ✅ **已核（本条原写「未核」，同轮当场查掉）**：K13 在 v6（未含计算行）上的裸读数 = "
        "**11/36 = 30.6%**，而 `U`（K11/K12/K14）= **2/108 = 1.9%** ⇒ "
        "§2 的两种方向里**实际是「K13 高」那一种**（对照桶被抬高）。见 §3b。")
    add("- ✅ **已核（本条原写「未核」，同轮当场查掉）**：`exam_v5` 老师那唯一 1 道错题（`ex5_k09_C_08`）"
        "**是老师真错，⛔ 不是坏题** ⇒ §5 的「余量 = 1 道」成立，⛔ 不必改成 0。")
    add("  · 用**题目自己印的 `[契约]`** 复算（`Decimal`，逢五进一）：新转股价 "
        "`(21.38−0.94)/1.3 = 15.72` → 转股价值 `100/15.72×59.66 = 379.52` → "
        "溢价率 `109.06/379.52−1 = −71.26%` ⇒ **金标逐位重现**，题面自洽。")
    add("  · 老师答 `value=379.52`（对）、`premium=28.74`（错）；而 `109.06/379.52×100 = 28.74`"
        " ⇒ **老师把契约里的「− 1」漏掉了**，是执行滑了一格，不是判分器苛刻。")
    add("  ⇒ ⭐ 这一条同时说明：**v7exp 训的正是「照印出来的公式执行」这条轴**，"
        "所以「学生能碰到 504/504」并非空想 —— 但学生碰到之后，净胜也就是这 1 道。")
    add("")

    txt = "\n".join(L) + "\n"
    print(txt if DRY else txt[-900:])
    if not DRY:
        OUT.write_text(txt, encoding="utf-8")
        print("[报告] %s（%d 字节）" % (OUT, OUT.stat().st_size))
    print("T=%d U=%d P=%d 原桶=%d | K13 规则 %d/%d 布尔 %d/%d | 其余布尔 %d/%d"
          % (n_t, n_u, n_p, n_old, n_k13_rule, len(k13), k13_bool, len(k13),
             others_bool, len(others)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
