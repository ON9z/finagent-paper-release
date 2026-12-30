# -*- coding: utf-8 -*-
"""作者（附录 A）vs 盲编码者（CODER-ANSWERS.md）的逐条一致性。

⛔ 只读两份文件，⛔ 不改任何一份。
判据：
  · 主体比较 = **主族**（`M:Fx+Fy` 取 `Fx`）
  · 主口径 = 全部 40 条；副口径 = 剔除盲编码者标 `unsure=Y` 的条目（预注册在 CODER-PACKET §4）
  · κ 用 Cohen's κ（多类）。⚠ 解读时注意本仓已记的坑：
    「一致性系数在高通过率下会反向」—— 这里没有通过/失败轴，但仍须同时报**观测一致率**与**类别边缘分布**，
    ⛔ 不许只报一个 κ 就下「可信 / 不可信」。
"""
import json
import pathlib
import re
import sys
from collections import Counter, defaultdict

D = pathlib.Path(r"C:/Users/<USER>\finagent\docs\llm-lifecycle-paper-20261029")


def author_map():
    txt = (D / "FAILURE-MODES.md").read_text(encoding="utf-8")
    i = txt.index("## 附录 A")
    blk = txt[i:]
    m = re.search(r"```\n(.*?)```", blk, re.S)
    body = m.group(1)
    out = {}
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split("\t")
        if len(parts) != 2:
            raise SystemExit("!! 附录 A 行格式异常：%r" % line)
        fam, slug = parts[0].strip(), parts[1].strip()
        out[slug] = fam
    return out


def coder_rows():
    txt = (D / "CODER-ANSWERS.md").read_text(encoding="utf-8")
    rows = []
    for line in txt.splitlines():
        if not re.match(r"^\|\s*\d+\s*\|", line):
            continue
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) < 6:
            raise SystemExit("!! 答案行字段不足：%r" % line)
        num, fn, fam, why, conf, unsure = c[:6]
        rows.append(dict(num=int(num), slug=fn.replace("work-style-", "").replace(".md", ""),
                         file=fn, fam=fam, why=why, conf=conf, unsure=unsure))
    return rows


def primary(fam):
    if fam.startswith("M:"):
        return fam[2:].split("+")[0].strip()
    return fam


def kappa(pairs, labels):
    n = len(pairs)
    if n == 0:
        return float("nan")
    po = sum(1 for a, b in pairs if a == b) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in labels) / (n * n)
    return (po - pe) / (1 - pe) if pe != 1 else float("nan"), po, pe


def main():
    A = author_map()
    R = coder_rows()
    print("附录 A 条数 = %d · 答案行 = %d" % (len(A), len(R)))

    miss = [r["slug"] for r in R if r["slug"] not in A]
    if miss:
        print("⚠ 这 %d 个 slug 在附录 A 里找不到：%s" % (len(miss), ",".join(miss)))
    nums = [r["num"] for r in R]
    if nums != list(range(1, 41)):
        print("⚠ 编号不连续：%s" % nums)

    pairs, unsure_pairs = [], []
    detail = []
    for r in R:
        a = A.get(r["slug"])
        if a is None:
            continue
        pa, pc = primary(a), primary(r["fam"])
        detail.append((r["num"], r["slug"], pa, pc, a, r["fam"], r["unsure"]))
        pairs.append((pa, pc))
        if r["unsure"] != "Y":
            unsure_pairs.append((pa, pc))

    def report(name, ps):
        labels = sorted({x for p in ps for x in p})
        k, po, pe = kappa(ps, labels)
        print("\n[%s] n=%d" % (name, len(ps)))
        print("  观测一致 = %d/%d = %.1f%%" % (sum(1 for a, b in ps if a == b), len(ps), 100 * po))
        print("  期望一致 pe = %.3f · Cohen κ = %.3f" % (pe, k))
        conf = defaultdict(int)
        for a, b in ps:
            if a != b:
                conf[(a, b)] += 1
        print("  分歧对（作者→盲编码者）：" + ("、".join("%s→%s×%d" % (a, b, c)
                                            for (a, b), c in sorted(conf.items(), key=lambda x: -x[1])) or "无"))
        ca = Counter(a for a, _ in ps)
        cb = Counter(b for _, b in ps)
        print("  作者边缘分布：" + " ".join("%s=%d" % (k2, ca[k2]) for k2 in sorted(ca)))
        print("  盲者边缘分布：" + " ".join("%s=%d" % (k2, cb[k2]) for k2 in sorted(cb)))
        return k, po

    print("\n" + "=" * 70)
    k1, po1 = report("主口径：全部 40 条", pairs)
    k2, po2 = report("副口径：剔除 unsure=Y", unsure_pairs)

    print("\n" + "=" * 70)
    print("逐条（仅分歧）")
    for num, slug, pa, pc, ra, rc, un in detail:
        if pa != pc:
            print("  %02d %-52s 作者 %-4s(%s) | 盲者 %-4s(%s) unsure=%s"
                  % (num, slug, pa, ra, pc, rc, un))

    out = dict(n=len(pairs), po=po1, kappa=k1,
               n_clean=len(unsure_pairs), po_clean=po2, kappa_clean=k2,
               detail=[dict(**{k: v for k, v in zip(
                   ("num", "slug", "author_primary", "coder_primary",
                    "author_raw", "coder_raw", "coder_unsure"), d)}) for d in detail])
    (D / "AGREEMENT-20261030.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n→ 已写 AGREEMENT-20261030.json")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
