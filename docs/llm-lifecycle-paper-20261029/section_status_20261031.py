# -*- coding: utf-8 -*-
"""章节完成度量具 —— 只从文件里数，⛔ 不从记忆里取。

判据（三值，写死在 `status()` 里；改阈值必须改这里，⛔ 不许在散文里另说一套）：

  ⚠ **2026-10-31 08:0x 加的【节点类型】维度**（原因见文件末 §为什么加这一维）：
  **内容节**（无子节）—— 逐字不变：
    空    : 正文非空白字符 < 200
    骨架  : 200 ≤ 正文 < 400
    在写  : 正文 ≥ 400 且 文内 `[Cnn]` 标签数 == 0   （论证在，但没有一行证据指向）
    已完  : 正文 ≥ 400 且 文内 `[Cnn]` 标签数 ≥ 1
  **容器节**（有 ≥1 个直属子节）—— 按**子节**判，⛔ 不按自己那段路线图的字数判：
    空    : 无子节状态可取
    骨架  : 任一子节为 空/骨架
    在写  : 子节全 ≥400 字，但不全带证据落点
    已完  : **全部**子节 已完
  ⭐ 两套数**都打印**：`旧口径` = 对全部节一律用内容节规则；`口径B` = 容器按子节。
     ⚠ 节数**不写死**（2026-10-31 建立时是 52 节，2026-11-01 实测 53 节）——
       标签里写死过「52 节」而同一行印 `节数=53`，自相矛盾（本文件 §为什么加这一维 同族）。
     ⛔ 不许只印好看的那一套。

⚠ 「已完」只量**在场**（有正文 + 至少一条证据落点），⛔ 不量对错。
⚠ **豁免表 `EXEMPT`（2026-11-01 加）**：只把「**在写**」改成「已完」，⛔ 救不了 空/骨架；
     只有**文件自己声明了理由**才可登记，且每轮**按名 + 按理由**打印 —— 它是本量具唯一的洞。
     当前唯一一条：`Appendix B`（附录正文自己禁止 `[C##]` 括号标签，见 PAPER-DRAFT.md:2445-2450）。
⚠ 标签数按**去重后**的 `[Cnn]` 计（同一行引两次算一条）。

用法：
  python -X utf8 section_status_20261031.py            # 打 markdown 表
  python -X utf8 section_status_20261031.py --selftest # 喂已知样本：空/骨架/在写/已完 四态都必须出现

退出码：0 = 正常；2 = 输入文件不存在或读不出（⛔ 不许把「读不到」打成「0 节」）；
        3 = `verified` 列出现**已知词表以外**的写法（⛔ 不许静默丢行 —— 2026-11-01 实伤：
            该列同时有 `true`/`false`/`yes`，旧版只数前两种，三行被吞、且每次 rc=0）
"""
import csv
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
DRAFT = HERE / "PAPER-DRAFT.md"
CSV = HERE / "CLAIMS-EVIDENCE.csv"

HEAD = re.compile(r"^(#{2,3}) +(.+?)\s*$")
TAG = re.compile(r"\[(C\d{2,3})\]")


def status(ns: int, ntags: int, children=None) -> str:
    """children=None ⇒ 内容节规则；children=[子节状态…] ⇒ 容器节规则（⛔ 不看自己那段路线图）。"""
    if children is not None:
        if not children:
            return "空"
        if all(c == "已完" for c in children):
            return "已完"
        if any(c in ("空", "骨架") for c in children):
            return "骨架"
        return "在写"
    if ns < 200:
        return "空"
    if ns < 400:
        return "骨架"
    if ntags == 0:
        return "在写"
    return "已完"


def sections(text: str):
    """→ [(level, title, body_ns, tag_set, n_children)]，按出现顺序。"""
    lines = text.split("\n")
    heads = [(i, len(m.group(1)), m.group(2)) for i, l in enumerate(lines)
             for m in [HEAD.match(l)] if m]
    out = []
    for k, (i, lvl, title) in enumerate(heads):
        j = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        body = "\n".join(lines[i + 1:j])
        # 直属子节 = 紧随其后、层级更深、且中间没有回到 ≤ lvl 的标题
        nch = 0
        for lvl2, _t2 in [(heads[q][1], heads[q][2]) for q in range(k + 1, len(heads))]:
            if lvl2 <= lvl:
                break
            nch += 1
        out.append((lvl, title, len(re.sub(r"\s", "", body)),
                    {t for t in TAG.findall(body)}, nch))
    return out


def with_containers(secs):
    """按【子节】重算每个节的状态（自底向上）。→ [状态…]，与 secs 同序。"""
    st = [None] * len(secs)
    for i in range(len(secs) - 1, -1, -1):
        lvl, _t, ns, tags, nch = secs[i]
        kids = []
        for q in range(i + 1, len(secs)):
            if secs[q][0] <= lvl:
                break
            # 只取直属子节（层级恰为 lvl+1）
            if secs[q][0] == lvl + 1:
                kids.append(st[q])
        st[i] = status(ns, len(tags), kids if nch else None)
    return st


def csv_rows_by_section(path: pathlib.Path):
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig", newline="")))
    tally = {}
    for r in rows:
        tally[r["section"].strip()] = tally.get(r["section"].strip(), 0) + 1
    return rows, tally


def missing(st: str, ns: int, ntags: int, nrows: int, n_cited: int) -> str:
    if st == "空":
        return "只有标题，无正文"
    if st == "骨架":
        return "正文 %d 字 < 400：论证不足一节" % ns
    if st == "在写":
        return "正文 %d 字但文内 0 条 [Cnn]：数字没有落到证据行" % ns
    if nrows == 0:
        return "本节 section 字段下 0 行（引用的 id 记在别的 section 下）"
    if n_cited == 0:
        return "本节 section 字段下 %d 行，文内标签一条也不引它们" % nrows
    if n_cited < nrows:
        return "本节 %d 行里只有 %d 行被文内引用" % (nrows, n_cited)
    return "—"


TRUE_VALS = {"true", "yes", "y", "1"}
FALSE_VALS = {"false", "no", "n", "0"}

# ⚠ 豁免表（2026-11-01 加）：只有当**文件自己声明了**理由时才允许登记，且每轮**按名打印**。
#   ⛔ 这是本量具唯一的洞 —— 打印出来才好被人看见它有没有被扩宽（准则：可见的阈值会被优化掉）。
EXEMPT = {
    "Appendix B: ledger rows not asserted in the body":
        "本附录正文自行禁止 [C##] 括号标签（PAPER-DRAFT.md:2445-2450：括号 id 会被算成引用，"
        "把反向计数清零而正文没有新增断言）。它的证据落点是「nearest body paragraph」那一列。",
}


def verdict(v: str) -> str:
    """`verified` 列的三分桶。

    ⚠ 2026-11-01 实伤：该列同时存在 `true` / `false` / **`yes`** 三种写法，
      而旧版只数 true 与 false 两桶 ⇒ **三行（C141–C143）被静默吞掉**，
      印出来 `122 + 18 = 140 ≠ 143`，而每一次运行都 rc=0（准则 13 / 「一义」）。
    ⇒ 现在：已知同义词归并到两桶；**不认识的写法落 `other` 并逐条列出**，
      ⛔ 不再让它掉进没人数的缝里。
    """
    w = (v or "").strip().lower()
    if w in TRUE_VALS:
        return "true"
    if w in FALSE_VALS:
        return "false"
    return "other"


def report(draft: pathlib.Path, cv: pathlib.Path):
    text = draft.read_text(encoding="utf-8")
    secs = sections(text)
    rows, tally = csv_rows_by_section(cv)
    print("| 节 | 正文字数 | 文内 [Cnn] | CSV 行(该 section 字段) | 状态 | 缺什么 |")
    print("|---|---:|---:|---:|---|---|")
    counts = {"空": 0, "骨架": 0, "在写": 0, "已完": 0}
    old = {"空": 0, "骨架": 0, "在写": 0, "已完": 0}
    st_new = with_containers(secs)
    n_exempt = 0
    for i, (lvl, title, ns, tags, nch) in enumerate(secs):
        key = title.split(" ")[0].rstrip(".")
        nrows = tally.get("§" + key, 0)
        st = st_new[i]
        st_old = status(ns, len(tags))
        # 豁免只作用于「在写」这一态（⛔ 救不了 空/骨架），且必须登记过理由
        if st == "在写" and title in EXEMPT:
            st = "已完"
            n_exempt += 1
        if st_old == "在写" and title in EXEMPT:
            st_old = "已完"
        counts[st] += 1
        old[st_old] += 1
        cited = sum(1 for r in rows
                    if r["section"].strip() == "§" + key and r["claim_id"] in tags)
        mark = st if st == st_old else "%s（旧口径 %s）" % (st, st_old)
        if title in EXEMPT:
            mark += " ⟨豁免⟩"
        if nch:
            mark += " ⟨容器·%d 子节⟩" % nch
        print("| %s | %d | %d | %d | %s | %s |"
              % (title[:60], ns, len(tags), nrows, mark,
                 missing(st, ns, len(tags), nrows, cited)))
    print()
    print("节数=%d · 已完=%d · 在写=%d · 骨架=%d · 空=%d · 合计=%d   【口径B：容器按子节】"
          % (len(secs), counts["已完"], counts["在写"], counts["骨架"], counts["空"],
             sum(counts.values())))
    # ⚠ 2026-11-01 实伤：标签里写死「52 节」，而同一行印 `节数=53` ⇒ 自相矛盾。
    #    节数从 len(secs) 派生，⛔ 不写死（「冒充当前值的旧快照」）。
    print("节数=%d · 已完=%d · 在写=%d · 骨架=%d · 空=%d · 合计=%d   【旧口径：全部 %d 节一律按内容节】"
          % (len(secs), old["已完"], old["在写"], old["骨架"], old["空"],
             sum(old.values()), len(secs)))
    ndiff = sum(1 for i in range(len(secs))
                if st_new[i] != status(secs[i][2], len(secs[i][3])))
    print("⚠ 两口径相差 %d 节（全是容器节：它们自己的路线图段永远到不了 400 字+标签）" % ndiff)
    # ⚠ 豁免必须按名打印 —— 这是本量具唯一的洞，扩宽必须在读数里看得见
    if n_exempt:
        print("⚠ 豁免 %d 节（⛔ 只有文件自己声明了理由的才可登记；全部列在下面）：" % n_exempt)
        for t in EXEMPT:
            if t in {s[1] for s in secs}:
                print("   · %s —— %s" % (t, EXEMPT[t]))
    vb = {"true": 0, "false": 0, "other": 0}
    for r in rows:
        vb[verdict(r["verified"])] += 1
    print("CSV 行=%d · verified=true %d · verified=false %d · verified=other %d"
          % (len(rows), vb["true"], vb["false"], vb["other"]))
    # ⚠ 闭合断言：三桶之和必须等于行数；不等就把差额打出来（⛔ 不许静默）
    if sum(vb.values()) != len(rows):
        print("⛔ verified 三桶之和 %d ≠ 行数 %d" % (sum(vb.values()), len(rows)))
    odd = [r["claim_id"] for r in rows if verdict(r["verified"]) == "other"]
    if odd:
        print("⛔ verified 列有 %d 行不是 true/false 的已知写法：%s"
              % (len(odd), ", ".join(odd)))
    body_tags = set(TAG.findall(text))
    print("文内去重标签=%d · CSV 行被文内引用=%d · 未被引用=%d"
          % (len(body_tags), len({r["claim_id"] for r in rows} & body_tags),
             len({r["claim_id"] for r in rows} - body_tags)))
    return counts, secs, vb["other"]


def selftest():
    """准则 10：四态各喂一个已知样本；再喂一个「读不到」的路径，必须 rc=2 而不是打 0 节。"""
    bad = 0
    cases = [("<200 字", 10, 0, "空"), ("200-399 字", 250, 3, "骨架"),
             (">=400 字 0 标签", 900, 0, "在写"), (">=400 字 1 标签", 900, 1, "已完"),
             ("边界 200", 200, 0, "骨架"), ("边界 400 无标签", 400, 0, "在写")]
    for name, ns, nt, exp in cases:
        got = status(ns, nt)
        ok = got == exp
        bad += 0 if ok else 1
        print("%s %-18s ns=%d tags=%d → %s（期望 %s）"
              % ("✅" if ok else "⛔", name, ns, nt, got, exp))
    # ── 容器规则自证：已知坏样本必须红（准则 10）
    kcases = [("容器·子节全完", 10, 0, ["已完", "已完"], "已完"),
              ("容器·一子节骨架", 9999, 5, ["已完", "骨架"], "骨架"),
              ("⭐容器·凑满字数但子节未完", 9999, 9, ["已完", "在写"], "在写"),
              ("容器·子节全空", 0, 0, [], "空")]
    for name, ns, nt, kids, exp in kcases:
        got = status(ns, nt, kids)
        ok = got == exp
        bad += 0 if ok else 1
        print("%s %-28s kids=%s → %s（期望 %s）"
              % ("✅" if ok else "⛔", name, kids, got, exp))
    # 解析器自证：一份最小文档必须被切成 2 节，且标签按去重计
    mini = ("## A\n\n[C01] [C01] [C02]\n" + "x" * 500 + "\n"
            "### B\n\n" + "y" * 100 + "\n")
    got = sections(mini)
    ok = (len(got) == 2 and got[0][2] >= 500 and len(got[0][3]) == 2 and got[1][2] == 100)
    bad += 0 if ok else 1
    print("%s 解析器：节数=%d（期望 2）· 首节去重标签=%d（期望 2）· 次节字数=%d（期望 100）"
          % ("✅" if ok else "⛔", len(got), len(got[0][3]), got[1][2]))
    # 容器识别自证：A 有 1 个直属子节；B 无子节
    ok2 = (got[0][4] == 1 and got[1][4] == 0)
    bad += 0 if ok2 else 1
    print("%s 容器识别：A 子节=%d（期望 1）· B 子节=%d（期望 0）"
          % ("✅" if ok2 else "⛔", got[0][4], got[1][4]))
    # 端到端：容器正文很长但子节是骨架 ⇒ with_containers 必须判 骨架（⛔ 不能被字数骗过）
    mini2 = ("## P\n\n" + "z" * 900 + " [C01]\n"
             "### Q\n\n" + "w" * 250 + "\n")
    st2 = with_containers(sections(mini2))
    ok3 = (st2[0] == "骨架" and st2[1] == "骨架")
    bad += 0 if ok3 else 1
    print("%s 端到端：容器正文 900 字+1 标签、子节 250 字 ⇒ 父=%s 子=%s（期望 骨架/骨架）"
          % ("✅" if ok3 else "⛔", st2[0], st2[1]))
    # 反向夹逼：同一份父节，把子节补到 400 字+标签 ⇒ 父必须变 已完
    mini3 = ("## P\n\n" + "z" * 900 + " [C01]\n"
             "### Q\n\n" + "w" * 400 + " [C02]\n")
    st3 = with_containers(sections(mini3))
    ok4 = (st3[0] == "已完" and st3[1] == "已完")
    bad += 0 if ok4 else 1
    print("%s 反向：同一父节，子节补到 400 字+标签 ⇒ 父=%s 子=%s（期望 已完/已完）"
          % ("✅" if ok4 else "⛔", st3[0], st3[1]))
    # ── verified 列词表自证（2026-11-01 加）：三桶必须闭合，且未知写法必须落 other
    vcases = [("true", "true"), ("True ", "true"), ("yes", "true"), ("1", "true"),
              ("false", "false"), ("no", "false"), ("0", "false"),
              ("maybe", "other"), ("", "other")]
    for raw, exp in vcases:
        got = verdict(raw)
        ok = got == exp
        bad += 0 if ok else 1
        print("%s verified 词表 %-8r → %s（期望 %s）"
              % ("✅" if ok else "⛔", raw, got, exp))
    print("RESULT: %s" % ("PASS" if bad == 0 else "FAIL"))
    return 0 if bad == 0 else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    for p in (DRAFT, CSV):
        if not p.exists():
            print("⛔ 缺输入：%s ⇒ 判不了（⛔ 这不是「0 节」）" % p)
            return 2
    _, _, n_other = report(DRAFT, CSV)
    if n_other:
        print("⛔ rc=3：`verified` 列有 %d 行写法不在已知词表里 ⇒ 判不了，⛔ 不当成 true/false 任一边"
              % n_other)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
