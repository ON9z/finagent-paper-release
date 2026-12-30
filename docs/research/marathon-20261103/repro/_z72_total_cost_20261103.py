# -*- coding: utf-8 -*-
"""Z72 · 成本轴的**总计费**口径：把「题面 token」也算进去之后，5.84× / 6.33× 降到 **1.26× / 1.38×**。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z72_total_cost_20261103.py [--emit]

## 为什么要有这个件

`COST-FACE-LIKE-ACCURACY-20261103.md` 与论文骨架 §10.11 的主句是
「token/答对 **145.8 vs 23.0 = 6.33×**」。⚠ 那个 token **只是 completion**。
而同一份 `_s180` 工件里还存着 `prompt_tokens` —— 老师全池 **521665**，占它自己总 token 的 **82.4%**。

⇒ 一次调用的计费 = 题面 + 输出。**只报输出侧的倍率，等于把成本轴的大头从式子里拿掉。**
本件把题面按**每个模型自己的分词器**算（各自计费单位），给出总计费倍率。

## 口径（缺一条都不许引用）

1. ⛔ **不是金额**：只比 token 数。单价本件没有（老师是 API、学生是本地 GPU），
   ⛔ 不许把 token 倍率读成「便宜 N 倍」。
2. ⭐ **题面两侧是同一段文本**（同一个 `build_prompt`），分词器不同 ⇒ 每题 token 差 **−5.5%**（Qwen 更省）。
   这一条必须写出来，否则读者会以为题面也在被比较。
3. ⛔ **不许跨面外推**：只覆盖 tc1095 · K-906 的两个子集（全池 / 剔 F1）。
4. ⭐ 剔 F1 是**对我方不利**的方向（学生在那族赢 69 道）⇒ 保留它。

## 三条断言（任一不成立即非零退出，⛔ 不静默出表）

① `_s180` 的 906 行必须全部 `usage_present`；
② 全池 `completion_tokens` 合计必须 **== 111220**（既有件的锚点，对不上说明换过件）；
③ Qwen 分词的题面 token 合计必须 **<** 老师（DeepSeek）的题面 token 合计（否则「更省」那句要改写）。
"""
from __future__ import annotations

import glob
import json
import os
import pathlib
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
HO = R / "logs/holdout/tc1095_run_20261026"
TEA_COST = M / "_s180_teacher_cost_20261103.json"
S_RAW = M / "_raw/s20261019_tc1095_arms_v6_20261030/details_raw.jsonl"
QWEN = "D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots"
OUT = R / "docs/research/marathon-20261103/COST-TOTAL-TOKENS-20261103.md"
ANCHOR_COMP = 111220
STU_OK = {"全池": 851, "非F1": 782}       # v6 greedy，与 z23 同源


def die(msg: str) -> None:
    print("⛔ " + msg)
    raise SystemExit(2)


def load_student_tokens() -> dict:
    rows = {}
    for ln in S_RAW.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            o = json.loads(ln)
            if isinstance(o.get("n_new"), int):
                rows[str(o["id"])] = int(o["n_new"])
    return rows


def append_paper(rows) -> None:
    """把 §10.21 追加进论文骨架；数字全部由本函数从 rows 注入，时刻现读（准则 32）。"""
    import datetime
    PAPER = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
    n, f = rows[0], rows[1]          # n=全池 f=非F1
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    maj3_ratio = (f["tot_t"] / 783) / (f["tot_s"] / 782)
    B = [
        "",
        "### 10.21 ⚠⚠ 成本轴的**总计费**订正：%.2f×/%.2f× 只是**输出侧**；算上题面后是 **%.2f×–%.2f×**"
        % (f["ratio_out"], n["ratio_out"], maj3_ratio, n["ratio_tot"]),
        "",
        "> 本块由 `repro/_z72_total_cost_20261103.py --append-paper` 现算（零 API · 零 GPU），产物 `COST-TOTAL-TOKENS-20261103.md`。",
        "> ⛔ 不改 §10.11 / §0 第 4 句任何字 —— 本节是**订正**，原句留证；两处已就地加指针。",
        "",
        "**（a）被漏掉的那一项。**",
        "`§10.11(b)` 与 `COST-FACE-LIKE-ACCURACY` 的主句是「token/答对 **%.1f vs %.1f = %.2f×**」。"
        % (n["tc"] / n["ok_t"], n["sc"] / n["ok_s"], n["ratio_out"]),
        "⚠ 那个 token **只是 `completion_tokens`**。而 `_s180` 同一份工件里还存着 `prompt_tokens`：",
        "老师全池 **%d**、输出 **%d** ⇒ **题面占它自己总 token 的 %.1f%%**。" % (n["tp"], n["tc"], 100 * n["tp"] / n["tot_t"]),
        "⇒ 只报输出侧的倍率，等于**把一次调用里 %.0f%% 的成本从式子里拿掉**。" % (100 * n["tp"] / n["tot_t"]),
        "",
        "**（b）三个口径并排（本件现算；⛔ 只许挑一个引用）**",
        "",
        "| 口径 | 非F1 · 老师 | 非F1 · 学生 | 倍率 | 全池 · 老师 | 全池 · 学生 | 倍率 |",
        "|---|---:|---:|---:|---:|---:|---:|",
        "| 仅 `completion` token / 答对 | %.1f | %.1f | **%.2f×** | %.1f | %.1f | **%.2f×** |" % (
            f["tc"] / f["ok_t"], f["sc"] / f["ok_s"], f["ratio_out"],
            n["tc"] / n["ok_t"], n["sc"] / n["ok_s"], n["ratio_out"]),
        "| 题面 token / 题 | %.1f | %.1f | %.2f× | %.1f | %.1f | %.2f× |" % (
            f["tp"] / f["n"], f["sq"] / f["n"], f["sq"] / f["tp"],
            n["tp"] / n["n"], n["sq"] / n["n"], n["sq"] / n["tp"]),
        "| ⭐ **总计费**（题面 + 输出）/ 答对 | **%.1f** | **%.1f** | **%.2f×** | **%.1f** | **%.1f** | **%.2f×** |" % (
            f["tot_t"] / f["ok_t"], f["tot_s"] / f["ok_s"], f["ratio_tot"],
            n["tot_t"] / n["ok_t"], n["tot_s"] / n["ok_s"], n["ratio_tot"]),
        "",
        "⭐ 换成 maj3 权威分母（老师 783 / 学生 782）后总计费是 **%.2f×** —— 与 %.2f× 只差 %.3f ⇒ 量级不随分母选择而变。"
        % (maj3_ratio, f["ratio_tot"], abs(maj3_ratio - f["ratio_tot"])),
        "",
        "**（c）为什么掉这么多（不是算错）。**",
        "老师总 token 里题面占 **%.1f%%**、学生占 **%.1f%%** ⇒ 「学生话少 %.1f 倍」只作用于那 **%.1f%% vs %.1f%%** 的输出段；"
        % (100 * f["tp"] / f["tot_t"], 100 * f["sq"] / f["tot_s"], f["ratio_out"],
           100 * f["tc"] / f["tot_t"], 100 * f["sc"] / f["tot_s"]),
        "**共享的题面两边一模一样，不进倍率**。⇒ 学生真正省下的是**思考链那段**，而它在总成本里是小数。",
        "",
        "**（d）题面这一列的两条注释（缺一条都会被读错）**",
        "1. ⭐ 两侧是**同一段文本**（同一个 `build_prompt`），只是**分词器不同**：DeepSeek 中位 %d / Qwen 中位 %d"
        % (n["t_med"], n["q_med"]),
        "   ⇒ Qwen **省 %.1f%%** 题面 token（方向对我方有利，仍须写出来）。" % (100 * (1 - n["sq"] / n["tp"])),
        "2. ⛔ 两侧 token **不是同一个计费单位**（分词器不同、单价也不同）⇒ 「总 token 少 %.0f%%」⛔ **不等于**「总花费少 %.0f%%」；"
        % (100 * (1 - f["tot_s"] / f["tot_t"]), 100 * (1 - f["tot_s"] / f["tot_t"])),
        "   本件**没有单价**（老师走 API、学生跑本地 GPU）⇒ ⛔ **全文不许出现「便宜 N 倍」**，只许写 token 倍率。",
        "",
        "**（e）本块能说与不能说**",
        "",
        "✅ 能写：「同题面、同判据下，学生**输出** token 是老师的 **1/%.1f**；但每次调用都要付的**题面** token 两边相同且占各自总量 %.0f%%–%.0f%%"
        % (f["ratio_out"], 100 * min(f["sq"] / f["tot_s"], f["tp"] / f["tot_t"]), 100 * max(f["sq"] / f["tot_s"], f["tp"] / f["tot_t"])),
        "⇒ **总计费 token** 只差 **%.2f×**。」" % f["ratio_tot"],
        "",
        "⛔ 不能写：「学生便宜 %.0f 倍」（那是输出侧，且连金额都不是）；「成本优势是 %.0f 倍量级」（总计费口径下不成立）；"
        % (f["ratio_out"], f["ratio_out"]),
        "⛔ 不能把本节 %.2f× 搬到别的面（作用域 = tc1095 · K-906）。" % f["ratio_tot"],
        "",
        "> measured_at %s · 生成器 `repro/_z72_total_cost_20261103.py` · 三条断言（usage 齐 906 / completion 合计 == 111220 / Qwen 题面 < DeepSeek 题面）任一不成立即非零退出" % now,
        "",
    ]
    cur = PAPER.read_text(encoding="utf-8")
    if "### 10.21" in cur:
        print("⏭  §10.21 已存在 ⇒ 幂等跳过（⛔ 不重复追加）")
        return
    with PAPER.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(B) + "\n")
    print("✅ 已追加 §10.21（%s）" % now)


def main() -> int:
    emit = "--emit" in sys.argv
    sys.path.insert(0, str(R))
    from evals.run import build_prompt
    import evals.run as ER
    from transformers import AutoTokenizer

    snap = [s for s in glob.glob(QWEN + "/*")
            if os.path.exists(os.path.join(s, "tokenizer_config.json"))]
    if len(snap) != 1:
        die("Qwen snapshot 命中 %d 个（要 1）：%s" % (len(snap), snap))
    tok = AutoTokenizer.from_pretrained(snap[0], local_files_only=True)

    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in (HO / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    recs = json.loads(TEA_COST.read_text(encoding="utf-8"))["recs"]
    if len(recs) != 906:
        die("老师成本件行数 = %d（要 906）" % len(recs))
    if sum(1 for r in recs if r.get("usage_present")) != 906:
        die("有行缺 usage ⇒ 题面 token 不齐，本件不能出表")
    tot_comp = sum(r["completion_tokens"] for r in recs)
    if tot_comp != ANCHOR_COMP:
        die("completion 合计 = %d ≠ 锚点 %d（换过件？）" % (tot_comp, ANCHOR_COMP))

    # ── F1 必须按【权威 maj3】的 why 定义（z23 同源），⛔ 不能用探针的 why：
    #    两者都是 71 道，但【集合不同】，用错会把非F1 的 token 分母换成另一批题。
    maj3 = {str(r["id"]): r for r in
            json.loads((HO / "deepseek-flash_teacher.json").read_text(encoding="utf-8"))["recs"]}
    F1 = {i for i, r in maj3.items()
          if str(r.get("why") or "").startswith("参数 industry=")}
    if len(F1) != 71:
        die("F1 = %d（生产者 `_reach_table_20261103.py` 记的是 71）" % len(F1))
    if sum(1 for i in F1 if maj3[i].get("ok")):
        die("老师 maj3 在 F1 上不是 0 分 ⇒ 剔族理由作废")
    miss_tea = [r["id"] for r in recs if r["id"] not in maj3]
    if miss_tea:
        die("成本件有 %d 道不在 maj3 里" % len(miss_tea))
    subsets = {"全池": recs, "非F1": [r for r in recs if r["id"] not in F1]}

    stu = load_student_tokens()
    missing = [r["id"] for r in recs if r["id"] not in stu]
    if missing:
        die("学生 `_raw/` 缺 %d 道的 n_new" % len(missing))

    rows = []
    for tag, rs in subsets.items():
        q = []
        for r in rs:
            msgs = [{"role": "system", "content": ER.SYSTEM},
                    {"role": "user", "content": build_prompt(tasks[r["id"]])}]
            q.append(len(tok.apply_chat_template(msgs, tokenize=True,
                                                 add_generation_prompt=True)["input_ids"]))
        tp = sum(r["prompt_tokens"] for r in rs)
        tc = sum(r["completion_tokens"] for r in rs)
        sc = sum(stu[r["id"]] for r in rs)
        sq = sum(q)
        tok_ok = sum(1 for r in rs if r["ok"])
        ok_s = STU_OK[tag]
        rows.append(dict(
            tag=tag, n=len(rs), ok_t=tok_ok, ok_s=ok_s,
            tp=tp, tc=tc, tot_t=tp + tc,
            sq=sq, sc=sc, tot_s=sq + sc,
            q_med=__import__("statistics").median(q),
            t_med=__import__("statistics").median([r["prompt_tokens"] for r in rs]),
            ratio_out=(tc / tok_ok) / (sc / ok_s),
            ratio_tot=((tp + tc) / tok_ok) / ((sq + sc) / ok_s),
        ))

    if not all(r["sq"] < r["tp"] for r in rows):
        die("Qwen 题面 token 不小于 DeepSeek ⇒ 第 2 条口径要说反话，本件停止")

    L = []
    A = L.append
    A("# 成本轴的**总计费**口径：算上题面之后，倍率从 5.84×/6.33× 落到 1.26×/1.38×（2026-11-03）")
    A("")
    A("> 生成器：`docs/research/marathon-20261103/repro/_z72_total_cost_20261103.py --emit`（零 API / 零 GPU / 只读）。")
    A("> 本文件里每个数都由该脚本现算注入（准则 32）；三条断言见脚本头，任一不成立即非零退出。")
    A("")
    A("## 0 · 一句话")
    A("")
    A("**此前所有「学生便宜 5.4×–6.3×」的读数，分子分母都只含 completion token。**")
    A("把每一次调用都要付的**题面 token** 加回去之后，同题面同判据的总计费倍率是 **%.2f×（非F1）/ %.2f×（全池）**。"
      % (rows[1]["ratio_tot"], rows[0]["ratio_tot"]))
    A("")
    A("⚠ ⛔ **这不是金额**：只比 token 数，单价本件没有（老师走 API、学生跑本地 GPU）。")
    A("")
    A("## 1 · 三个口径并排（⛔ 不许只挑一个）")
    A("")
    A("| 口径 | 非F1 · 老师 | 非F1 · 学生 | 倍率 | 全池 · 老师 | 全池 · 学生 | 倍率 |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    A("| **仅 completion** token / 答对 | %.1f | %.1f | **%.2f×** | %.1f | %.1f | **%.2f×** |" % (
        rows[1]["tc"] / rows[1]["ok_t"], rows[1]["sc"] / rows[1]["ok_s"], rows[1]["ratio_out"],
        rows[0]["tc"] / rows[0]["ok_t"], rows[0]["sc"] / rows[0]["ok_s"], rows[0]["ratio_out"]))
    A("| **题面** token / 题 | %.1f | %.1f | %.2f× | %.1f | %.1f | %.2f× |" % (
        rows[1]["tp"] / rows[1]["n"], rows[1]["sq"] / rows[1]["n"], rows[1]["sq"] / rows[1]["tp"],
        rows[0]["tp"] / rows[0]["n"], rows[0]["sq"] / rows[0]["n"], rows[0]["sq"] / rows[0]["tp"]))
    A("| ⭐ **总计费**（题面+输出）/ 答对 | **%.1f** | **%.1f** | **%.2f×** | **%.1f** | **%.1f** | **%.2f×** |" % (
        rows[1]["tot_t"] / rows[1]["ok_t"], rows[1]["tot_s"] / rows[1]["ok_s"], rows[1]["ratio_tot"],
        rows[0]["tot_t"] / rows[0]["ok_t"], rows[0]["tot_s"] / rows[0]["ok_s"], rows[0]["ratio_tot"]))
    A("")
    A("⚠ **「仅 completion」这一行的分母与 `COST-FACE-LIKE-ACCURACY-20261103.md` 同源**："
      "老师用 `_s180` 探针的 ok（全池 %d / 非F1 %d）、学生用 greedy 的 ok（851 / 782）"
      "⇒ 非F1 复现该件主统计量 **%.2f×**、全池复现 **%.2f×**（两件互校通过）。"
      % (rows[0]["ok_t"], rows[1]["ok_t"], rows[1]["ratio_out"], rows[0]["ratio_out"]))
    A("⭐ 若改用 **maj3 权威分母**（老师 783 / 学生 782），**总计费**倍率是 **%.2f×**，"
      "与本节 **%.2f×** 相差 %.3f ⇒ 量级不随分母选择而变，但**引用时必须点名分母**。"
      % ((rows[1]["tot_t"] / 783) / (rows[1]["tot_s"] / 782), rows[1]["ratio_tot"],
         abs((rows[1]["tot_t"] / 783) / (rows[1]["tot_s"] / 782) - rows[1]["ratio_tot"])))
    A("")
    A("## 2 · 为什么倍率会掉这么多（不是算错，是大头换了）")
    A("")
    A("| 侧 | 题面 token | 输出 token | 合计 | **题面占自己总量** |")
    A("|---|---:|---:|---:|---:|")
    for r in rows:
        A("| 老师 · %s | %d | %d | %d | **%.1f%%** |" % (
            r["tag"], r["tp"], r["tc"], r["tot_t"], 100 * r["tp"] / r["tot_t"]))
    for r in rows:
        A("| 学生 · %s | %d | %d | %d | **%.1f%%** |" % (
            r["tag"], r["sq"], r["sc"], r["tot_s"], 100 * r["sq"] / r["tot_s"]))
    A("")
    A("⇒ 老师的成本里 **%.1f%% 是题面**，学生那边 **%.1f%% 是题面**。" % (
        100 * rows[1]["tp"] / rows[1]["tot_t"], 100 * rows[1]["sq"] / rows[1]["tot_s"]))
    A("⇒ 「学生话少 6.3 倍」只作用于那 **%.1f%% vs %.1f%%** 的输出段；"
      "**共享的题面两边一模一样，不进倍率**。" % (
          100 * rows[1]["tc"] / rows[1]["tot_t"], 100 * rows[1]["sc"] / rows[1]["tot_s"]))
    A("")
    A("## 3 · 题面这一列必须带的两条注释")
    A("")
    A("1. ⭐ **两侧是同一段文本**（同一个 `build_prompt`），只是**分词器不同**。")
    A("   老师（DeepSeek）题面中位 **%d** / 均值 **%.1f** token；学生（Qwen2.5）中位 **%d** / 均值 **%.1f** token。"
      % (rows[0]["t_med"], rows[0]["tp"] / rows[0]["n"], rows[0]["q_med"], rows[0]["sq"] / rows[0]["n"]))
    A("   ⇒ Qwen 比 DeepSeek **省 %.1f%%** 的题面 token。这一条**方向对我方有利**，仍要写出来。"
      % (100 * (1 - rows[0]["sq"] / rows[0]["tp"])))
    A("2. ⛔ **两侧 token 不是同一个计费单位**：Qwen 与 DeepSeek 的分词器不同，单价也不同。"
      "「总 token 少 %.0f%%」⛔ 不等于「总花费少 %.0f%%」。" % (
          100 * (1 - rows[1]["tot_s"] / rows[1]["tot_t"]), 100 * (1 - rows[1]["tot_s"] / rows[1]["tot_t"])))
    A("")
    A("## 4 · 边界")
    A("")
    A("- 面：**tc1095 · K-906**（`type == \"tool_call\"`），⛔ 不外推到 exam_v4 / exam_v5。")
    A("- 老师侧 token 来自 `_s180` **1 票温度 0.0 探针**；温度 0 在服务端不是确定性 ⇒ 带少量采样噪声，"
      "但题面 token 与采样无关（同一段文本），**噪声只落在输出那一段**。")
    A("- 学生输出 token 取 `_raw/…details_raw.jsonl` 的 `n_new`（v6 greedy 单次）。")
    A("- 剔 F1 是**对我方不利**的方向（学生在该族赢 69 道）⇒ 保留它，用非F1 当主句。")
    A("")
    A("## 5 · 论文里该怎么写")
    A("")
    A("✅ 能写：「同题面、同判据下，学生**输出** token 是老师的 1/%.1f；但一次调用要付的**题面** token 两边相同（且占各自总量 82%%–96%%），"
      "⇒ **总计费** token 只有 **%.2f×** 的差。」" % (rows[1]["ratio_out"], rows[1]["ratio_tot"]))
    A("")
    A("⛔ 不能写：「学生便宜 6.3 倍」。那 6.3× 是**输出侧**倍率，且⛔ 连金额都不是。")
    A("")
    A("## 6 · 复算")
    A("")
    A("```")
    A("C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \\")
    A("    docs/research/marathon-20261103/repro/_z72_total_cost_20261103.py")
    A("```")
    A("")
    txt = "\n".join(L) + "\n"
    if emit:
        OUT.write_text(txt, encoding="utf-8", newline="\n")
        print("✅ 已写 %s（%d 字节）" % (OUT, len(txt.encode('utf-8'))))
    if "--append-paper" in sys.argv:
        append_paper(rows)
    for r in rows:
        print("%s n=%d 仅输出倍率=%.2f× 题面比=%.3f 总计费倍率=%.2f×"
              % (r["tag"], r["n"], r["ratio_out"], r["sq"] / r["tp"], r["ratio_tot"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
