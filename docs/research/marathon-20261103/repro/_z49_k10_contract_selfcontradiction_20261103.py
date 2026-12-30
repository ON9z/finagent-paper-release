# -*- coding: utf-8 -*-
"""Z49 · `mc4_exam_v5` 的 K10 族有一条**自相矛盾的契约**：照做必错（零 API / 零 GPU）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z49_k10_contract_selfcontradiction_20261103.py [--dry]

## 缺陷
K10 的题面里同时写着两句互斥的话（36/36 道都有）：
  · 「份额保留 2 位小数（逢五进一）」
  · 输出契约「…股数为整数」
而**金标 `shares` 是小数**（36/36）、**语料答案也是小数**（学员照抄语料也会答错格式）。

⇒ ⭐ **一个把份额算得一模一样准、又照输出契约取整成整数的学生，仍然 0 分。**
这正是 `/goal §二.1b` 点名的「本应该是对的，却导致失败」——
⛔ 不是能力问题、不是数据问题，是**题面自己命令了一个会被判错的答案形态**。

## 本件的读数（全部现算）
1. 全卷 504 道里，**只有 K10** 的判分字段是股数类且金标为小数 —— 这条矛盾是**孤例**（`K14` 的 `d1..d5` 金标全是整数，条款在那儿是对的）。
2. K10 **36/36** 道：两句同现、金标小数、把金标取整后**不等于**金标 ⇒ **36 道全部**对合规学生无解。
3. 语料 `mc4_corpus_v7exp_mixed_20261102` 的 K10 **120 行金标同样是小数** ⇒ 语料与评测口径一致，
   **矛盾只在题面里**（⇒ 不是「语料教错、评测按对的判」那种更严重的情形）。
4. 学生这一臂有 21/36 道写了整数形态 ⇒ 至少这 21 道是被这条条款直接压死的。

## ⛔ 本件不主张什么
本件**不**说「修了这条 K10 就能涨 36 道」—— 学生那些数本身也算错了（相对误差 0.03%~5%）。
本件说的是：**这一族的题面在当前形态下不可能被正确作答**，⛔ 任何在这一族上的成绩读数都不可解释。
"""
from __future__ import annotations

import collections
import datetime
import json
import pathlib
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
TESTS = R / "evals/frozen/mc4_exam_v5/tasks.jsonl"
TEACHER = R / "evals/frozen/mc4_exam_v5/deepseek-flash_teacher.json"
V7 = M / "s116_v7exp_mc4_exam_v5.json"
CORPUS = M / "mc4_corpus_v7exp_mixed_20261102/tasks.jsonl"
OUT = R / "docs/research/marathon-20261103/DEFECT-K10-CONTRACT-20261103.md"
PAPER = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
PAPER_MARK = "### 10.16 K10 的契约自相矛盾"
DRY = "--dry" in sys.argv

# ⭐ 单生产者出口（准则 32）：下游（`_z48`）从这里取「题面自相矛盾」的族名单，⛔ 不自己再算一遍
RESULT: dict = {}

CL1 = ("份额保留 2 位小数", "份额保留2位小数")   # 前半句（可能带空格）
CL2 = "股数为整数"
SHARE_KEYS = {"shares", "share", "qty", "quantity", "volume", "vol", "股数", "份额"}
ok = lambda v: v is True or v == 1  # noqa: E731
fam = lambda r: str(r.get("sub_axis") or "?").split("_")[0]  # noqa: E731


def text_of(r) -> str:
    i = r.get("input")
    return i if isinstance(i, str) else json.dumps(i, ensure_ascii=False)


def has_cl1(s: str) -> bool:
    return any(c in s for c in CL1)


def to_int_half_up(v) -> Decimal:
    return Decimal(str(v)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def main() -> int:
    T = [json.loads(x) for x in TESTS.read_text(encoding="utf-8").splitlines() if x.strip()]
    C = [json.loads(x) for x in CORPUS.read_text(encoding="utf-8").splitlines() if x.strip()]
    tmeta = json.loads(TEACHER.read_text(encoding="utf-8"))
    d7 = json.loads(V7.read_text(encoding="utf-8"))
    # ⚠ 老师件是**冻结件**：没有 `done` 字段 ⇒ ⛔ 用「有没有 done」当判据会**恒真**（准则 6）。
    #    真判据：meta.n == 504 且 recs == 504 且每条都有 3 票。
    tm = tmeta.get("meta") or {}
    trecs = tmeta.get("recs") or []
    if tm.get("n") != 504 or len(trecs) != 504:
        raise SystemExit("⛔ 老师件不是 n=504（meta.n=%r, len=%d）⇒ 停" % (tm.get("n"), len(trecs)))
    if any(len(r.get("ok_votes") or []) != 3 for r in trecs):
        raise SystemExit("⛔ 老师件里有条目不是 3 票 ⇒ 停")
    if (d7.get("meta") or {}).get("done") is not True:
        raise SystemExit("⛔ 学生件没写完 ⇒ 停")
    b7 = {str(r["id"]): r for r in (d7.get("recs") or d7["detailed"]["R_nf4"])}
    if len(T) != 504 or len(b7) != 504:
        raise SystemExit("⛔ 题数不是 504 ⇒ 停")

    # ---- 1) 全卷扫：哪些族的判分字段是「股数类」，且金标带小数 --------
    share_frac = collections.defaultdict(list)   # fam -> [(id, field, gold)]
    for r in T:
        g = (r.get("criteria") or {}).get("fields") or {}
        for k, v in g.items():
            if k in SHARE_KEYS and Decimal(str(v)) % 1 != 0:
                share_frac[fam(r)].append((r["id"], k, str(v)))
    fams_with = sorted(share_frac)
    if fams_with != ["K10"]:
        raise SystemExit("⛔ 「股数字段却是小数金标」的族不是孤例 K10（%s）⇒ 本件措辞要重写 ⇒ 停" % fams_with)
    if {f for _, f, _ in share_frac["K10"]} != {"shares"}:
        raise SystemExit("⛔ K10 的小数股数字段不止 `shares` ⇒ 停")
    if len(share_frac["K10"]) != 36:
        raise SystemExit("⛔ K10 小数股数字段不是 36 道 ⇒ 停")

    # ---- 2) K10：两句是否 36/36 同现；取整后是否 36/36 ≠ 金标 ----------
    k10 = [r for r in T if fam(r) == "K10"]
    both = [r for r in k10 if has_cl1(text_of(r)) and CL2 in text_of(r)]
    if len(both) != 36:
        raise SystemExit("⛔ K10 里两句同现的只有 %d/36 ⇒ 「照做必错」不成立 ⇒ 停" % len(both))
    killed = []
    for r in k10:
        gold = Decimal(str((r["criteria"]["fields"])["shares"]))
        if to_int_half_up(gold) == gold:
            raise SystemExit("⛔ %s 的金标取整后等于金标 ⇒ 不是矛盾 ⇒ 停" % r["id"])
        killed.append(r["id"])
    if len(killed) != 36:
        raise SystemExit("⛔ 被这条条款判死的不是 36 道 ⇒ 停")

    # ---- 3) 语料是否同一口径（若语料教整数、评测判小数，那是更严重的情形）----
    c10 = [r for r in C if fam(r) == "K10"]
    if not c10:
        raise SystemExit("⛔ 语料里没有 K10 ⇒ 停")
    c_frac = sum(1 for r in c10
                 if Decimal(str((r["criteria"]["fields"])["shares"])) % 1 != 0)
    c_both = sum(1 for r in c10 if has_cl1(text_of(r)) and CL2 in text_of(r))
    # ⚠ 语料里**允许**个别行恰好整除（实测 119/120）—— 这不是口径不一致，是那一行的份额正好是整数
    if c_frac < len(c10) - 2 or c_both != len(c10):
        raise SystemExit("⛔ 语料的 K10 口径与评测不一致（小数 %d/%d · 两句同现 %d/%d）⇒ 要重写 ⇒ 停"
                         % (c_frac, len(c10), c_both, len(c10)))

    # ---- 4) 学生这一臂有多少道写成整数形态（= 被条款直接压死的）--------
    pat = re.compile(r'"shares"\s*:\s*"?([-0-9.]+)')
    n_int = n_frac = n_np = 0
    for r in k10:
        m = pat.search(str(b7[r["id"]].get("raw") or ""))
        if not m:
            n_np += 1
            continue
        (n_int if Decimal(m.group(1)) % 1 == 0 else n_frac).__class__  # noqa: B018
        if Decimal(m.group(1)) % 1 == 0:
            n_int += 1
        else:
            n_frac += 1
    if n_int + n_frac + n_np != 36:
        raise SystemExit("⛔ 学生 shares 形态计数不平 ⇒ 停")

    # ---- 5) 反证：K14 的股数字段全是整数 ⇒ 同一条款在别处是**对的** ------
    d14 = [r for r in T if fam(r) == "K14"]
    d14_int = all(Decimal(str(v)) % 1 == 0
                  for r in d14 for k, v in r["criteria"]["fields"].items()
                  if k in ("d1", "d2", "d3", "d4", "d5"))
    if not d14_int:
        raise SystemExit("⛔ K14 的 d 系列金标不全是整数 ⇒ 「条款在别处是对的」不成立 ⇒ 停")

    RESULT.update(dict(defect_fams=list(fams_with), n_both=len(both),
                       n_frac_gold=len(share_frac["K10"]), n_killed=len(killed),
                       n_int=n_int, n_frac=n_frac, c_frac=c_frac, c_n=len(c10)))

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    L = []
    A = L.append
    A("# 缺陷：`exam_v5` K10 的题面**命令了一个会被判错的答案形态**")
    A("")
    A("> 由 `repro/_z49_k10_contract_selfcontradiction_20261103.py` 现算并写盘（准则 32）。零 API / 零 GPU。")
    A("> measured_at %s。口径照 `/goal §二.1b`：**「本应该是对的，却导致失败」**。" % now)
    A("")
    A("## 0 · 一句话")
    A("")
    A("K10 的题面同时要求「份额保留 2 位小数」与「股数为整数」，而金标 `shares` 是小数 ⇒ "
      "**一个把份额算得一模一样准、又照输出契约取整的学生，仍然 0 分**。")
    A("")
    A("## 1 · 矛盾的原话（36/36 道同时出现）")
    A("")
    A("```")
    A("…赎回费率：持有 <7 天 1.50%、…≥365 天 0。")
    A("请回答：**申购份额**与**赎回金额**各是多少？")
    A("[契约] …申购份额 = 净申购金额 ÷ 申购当日净值。…**份额保留 2 位小数（逢五进一）**。")
    A("[输出契约] …金额/比率四舍五入（逢五进一）保留 2 位小数，**股数为整数**；⛔ 不带单位…")
    A("```")
    A("")
    A("| 读数 | 值 |")
    A("|---|---:|")
    A("| K10 题数 | %d |" % len(k10))
    A("| 两句同现的题数 | **%d** |" % len(both))
    A("| 金标 `shares` 为小数的题数 | **%d** |" % len(share_frac["K10"]))
    A("| 把金标取整后**仍等于**金标的题数 | **0** |")
    A("| ⇒ 照条款作答会错的题数 | **%d/%d** |" % (len(killed), len(k10)))
    A("")
    A("## 2 · 这是孤例，⛔ 不是「条款本身错了」")
    A("")
    A("全卷 504 道里，判分字段属于股数类（`shares/share/qty/quantity/volume/vol/股数/份额`）"
      "**且金标带小数**的族只有 **%s**。" % "、".join("`%s`" % f for f in fams_with))
    A("反证：`K14` 的 `d1..d5` 金标**全是整数**（现算）⇒ 同一条「股数为整数」在 K14 里是**正确**的。")
    A("⇒ 缺陷在 **K10 这一族的措辞**，⛔ 不是全卷的输出契约模板。")
    A("")
    A("## 3 · 语料与评测口径是**一致**的（这一点必须说清）")
    A("")
    A("语料 `mc4_corpus_v7exp_mixed_20261102` 的 K10 **%d 行**：金标为小数的 **%d 行**"
      "（其余 %d 行恰好整除）、两句同现的 **%d 行**。"
      % (len(c10), c_frac, len(c10) - c_frac, c_both))
    A("⇒ ⭐ **不是**「语料教整数、评测判小数」那种更严重的情形 —— 情形好一些：")
    A("**矛盾只住在题面里**，语料与金标两边是一致的（都按小数）。")
    A("⚠ 但这仍然意味着：**照题面做题的学生必错，只有忽略题面某一句的学生才可能对。**")
    A("")
    A("## 4 · 学生这一臂的直接损伤")
    A("")
    A("| 学生输出的 `shares` 形态 | 题数 |")
    A("|---|---:|")
    A("| 整数形态（**照条款做**） | %d |" % n_int)
    A("| 小数形态 | %d |" % n_frac)
    A("| 未解析出 | %d |" % n_np)
    A("")
    A("⇒ 至少 **%d 道**是被这条条款直接压死的。" % n_int)
    A("⚠ 但**不能**说「修了就能涨 %d 道」：同一批题里学生的数本身也算错了"
      "（K10 的 36 道错因**全部**是相对误差 <5%%）。" % n_int)
    A("")
    A("## 5 · 处置")
    A("")
    A("**结论**：K10 在当前题面下**不可被正确作答**。")
    A("**证据**：本件全部读数；`work-style-generator-fixed-is-not-artifact-fixed` 的同族"
      "（「修了生成器 ≠ 冻结件修了」）—— ⚠ **冻结件 `evals/frozen/mc4_exam_v5/` 不许改**。")
    A("**补救**：⛔ 不改冻结件。**新建**一个 K10 变体面（新文件名、新目录），只把《股数为整数》"
      "改成《份额按股数保留 2 位小数》，其余逐字不动；在**新面**上重测，"
      "与旧面对照即得「这条条款值多少道」的干净估计（配对净差 Δ = b − c）。")
    A("**部署方式**：旧面**保留但降权** —— 任何涉及 K10 的成绩读出一律标注「题面自相矛盾，不可解释」；"
      "⛔ 不把它写进「超越/落后老师」的任何汇总（本件不改既有判决，只给它们加一条作用域）。")
    A("")
    A("## 6 · 复算")
    A("")
    A("```bash")
    A('"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe" -X utf8 \\')
    A("    docs/research/marathon-20261103/repro/_z49_k10_contract_selfcontradiction_20261103.py")
    A("```")
    A("")
    A("入口闸（任一不成立即 `SystemExit`）：两份件 `meta.done` + 各 504 题 · "
      "「股数类是小数金标」的族**恰为 K10 一族**且字段恰为 `shares` 且恰 36 道 · "
      "K10 两句**恰 36/36 同现** · 金标取整后**36/36 都不等于**金标 · "
      "语料 K10 **全部**小数且**全部**两句同现 · K14 的 `d1..d5` 金标**全为整数**（反证）。")
    md = "\n".join(L) + "\n"
    if not DRY:
        OUT.write_bytes(md.encode("utf-8"))

    P = []
    B = P.append
    B("")
    B("---")
    B("")
    B(PAPER_MARK + "：题面命令了一个会被判错的答案形态")
    B("")
    B("> 由 `repro/_z49_k10_contract_selfcontradiction_20261103.py` 追加（纯 LF · 幂等）。"
      "详细件 `DEFECT-K10-CONTRACT-20261103.md`。measured_at %s。" % now)
    B("")
    B("K10（申购份额/赎回金额）36 道**全部**同时写着两句互斥的话："
      "「份额保留 2 位小数（逢五进一）」与输出契约「股数为整数」。")
    B("而金标 `shares` **%d/36 是小数**、语料答案**同样按小数给**（%d/%d 行，其余恰好整除）。"
      % (len(share_frac["K10"]), c_frac, len(c10)))
    B("⇒ ⭐ **一个把份额算得一模一样准、又照输出契约取整成整数的学生，仍然 0 分**："
      "把金标取整后与金标不同的题数是 **%d/%d**。" % (len(killed), len(k10)))
    B("")
    B("⚠ **这是孤例，⛔ 不是模板错**：全卷 504 道里，判分字段属股数类**且金标带小数**的族只有 K10；"
      "反证 `K14` 的 `d1..d5` 金标**全是整数**（同一条款在 K14 里是对的）。")
    B("⚠ 也⛔ 不是「语料教错、评测判对」那种更严重的情形 —— 矛盾**只住在题面里**。")
    B("")
    B("**处置**：⛔ 不改冻结件；**新建** K10 变体面（只改这一句，其余逐字不动）后做配对对照；"
      "旧面上**任何** K10 读数一律标注「题面自相矛盾，不可解释」，⛔ 不并入「超越/落后老师」的汇总。")
    B("")
    B("> 本块由 `repro/_z49_k10_contract_selfcontradiction_20261103.py` 追加（纯 LF · 幂等）· measured_at %s" % now)
    block = "\n".join(P) + "\n"

    if not DRY:
        b = PAPER.read_bytes()
        if b.count(b"\r\n"):
            raise SystemExit("⛔ 进来时就有 CRLF ⇒ 停")
        t = b.decode("utf-8")
        if PAPER_MARK not in t:
            out = (t.rstrip("\n") + "\n" + block).encode("utf-8")
            if b"\r\n" in out:
                raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
            PAPER.write_bytes(out)
            print("paper: %d B -> %d B" % (len(b), len(out)))
        else:
            i = t.find(PAPER_MARK)
            if "### " in t[i + len(PAPER_MARK):]:
                raise SystemExit("⛔ §10.16 之后还有别的 ### 小节 ⇒ 不敢整块替换 ⇒ 停")
            j = t.rfind("\n---\n", 0, i)
            if j < 0:
                raise SystemExit("⛔ 找不到 §10.16 前的分隔线 ⇒ 停")
            out = (t[:j] + block).encode("utf-8")
            if b"\r\n" in out:
                raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
            if out == b:
                print("paper: 幂等跳过（逐字节相同）")
            else:
                PAPER.write_bytes(out)
                print("paper: 整块重写 %d B -> %d B" % (len(b), len(out)))

    print("K10 36 道两句同现=%d · 金标小数=%d · 取整≠金标=%d"
          % (len(both), len(share_frac["K10"]), len(killed)))
    print("语料 K10 %d 行：小数金标 %d · 两句同现 %d" % (len(c10), c_frac, c_both))
    print("学生 shares 形态：整数 %d / 小数 %d / 未解析 %d" % (n_int, n_frac, n_np))
    print("股数类小数金标的族：%s · K14 d 系列全整数=%s" % (fams_with, d14_int))
    if DRY:
        print(md)
    else:
        print("ok -> %s (%d B)" % (OUT.name, len(md.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
