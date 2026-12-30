# -*- coding: utf-8 -*-
"""§35 分桶判据 —— 把两份评估件按冻结分桶切，逐桶打出 b / c / net 与分母。

⛔ 本工具只读评估件与冻结件，不改任何东西。
⭐ 每个桶**必须同时打出分母**（准则：计数闸必须断言下界）。
⭐ 自带 5 例喂靶（--selftest），其中 4 例是已知坏样本，必须红。

用法:
    python -X utf8 scripts/_s35_bucket_verdict_20261027.py --selftest
    python -X utf8 scripts/_s35_bucket_verdict_20261027.py \
        --arm <处理件.json> --base <对照件.json> \
        [--split logs/tmp/_mc4/FROZEN_V3_RULE_SPLIT_20261027.json] \
        [--ks logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json]
"""
import argparse
import hashlib
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_SPLIT = REPO / "logs/tmp/_mc4/FROZEN_V3_RULE_SPLIT_20261027.json"
DEFAULT_KS = REPO / "logs/holdout/tc1095_run_20261026/K_SET_906_20261026.json"


def load(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def one_arm(doc, path):
    """取唯一那条臂的 {(id): ok}。多于一条臂 ⇒ 判不了（⛔ 不猜）。"""
    arms = doc.get("detailed")
    if not isinstance(arms, dict) or not arms:
        raise ValueError("%s: 没有 detailed 字典" % path)
    if len(arms) != 1:
        raise ValueError("%s: detailed 有 %d 条臂 %r —— 本工具只接受单臂件" % (path, len(arms), list(arms)))
    name = list(arms)[0]
    recs = arms[name]
    out = {}
    dup = 0
    for r in recs:
        i = r.get("id")
        if i in out:
            dup += 1
        out[i] = bool(r.get("ok"))
    return name, out, len(recs), dup


def ruler_identity(base_doc, base_path, arm_doc, arm_path, base_ids, arm_ids):
    """「同一把尺」的判据。返回 (problems, notes)。problems 非空 ⇒ 判不了。

    ⚠ **主判据是 id 集直接比对，⛔ 不是 `sub_ids_sha256`**（准则 16：能直接量就别用代理）。
      原因：生产者 `_eval_magnet_arm.py:192-197` **只在传了 `--ids` 时才写**这个字段。
      2026-10-27 02:49 的 A/A 件没有它（`sub_ids_sha256=None`），而基件有 ⇒
      若拿它当闸，就会把「生产者没记」读成「两边题集不同」，**在真正要出判决时把闸焊死**。
    ⭐ 但已记录的 sha **两边都有时必须相等**；只有一边有 ⇒ 记一条 note，改用直接量。
    """
    bad, notes = [], []

    # ① 解码预算 / 解码方式：两边都必须在，且相同
    for k in ("max_new_tokens", "decoding"):
        va, vb = arm_doc.get(k), base_doc.get(k)
        if va is None or vb is None:
            bad.append("%s 有一边没记（arm=%r base=%r）⇒ 判不了" % (k, va, vb))
        elif va != vb:
            bad.append("%s 不同：arm=%r base=%r" % (k, va, vb))

    # ② id 集逐题相同（直接量）
    sa, sb = set(arm_ids), set(base_ids)
    if not sa or not sb:
        bad.append("id 集为空（arm=%d base=%d）⇒ 判不了" % (len(sa), len(sb)))
    else:
        if sa != sb:
            bad.append("id 集不同：只在 arm %d 道 · 只在 base %d 道"
                       % (len(sa - sb), len(sb - sa)))
        # ③ 条数自洽：detailed 条数必须等于该件自报的 corpus_n（若记了）
        for doc, nm, ids, path in ((arm_doc, "arm", arm_ids, arm_path),
                                    (base_doc, "base", base_ids, base_path)):
            cn = doc.get("corpus_n")
            if cn is not None and cn != len(ids):
                bad.append("%s: detailed 条数 %d ≠ 自报 corpus_n %r" % (nm, len(ids), cn))
            if cn is None:
                notes.append("%s 没记 corpus_n ⇒ 条数只能与另一边界对齐" % nm)

    # ④ sha：两边都有 ⇒ 必须相等；只有一边有 ⇒ 记 note（⛔ 不当成判不了）
    ha, hb = arm_doc.get("sub_ids_sha256"), base_doc.get("sub_ids_sha256")
    if ha and hb:
        if ha != hb:
            bad.append("sub_ids_sha256 不同：arm=%s… base=%s…" % (ha[:12], hb[:12]))
    elif bool(ha) != bool(hb):
        notes.append("sub_ids_sha256 只有一边记了（arm=%s base=%s）⇒ 以 id 集直接比对为准"
                     % ("有" if ha else "无", "有" if hb else "无"))

    # ⑤ 基件若记了 ids_file，用它复算 sha —— 验证「我的复算配方 == 它的配方」
    bf = base_doc.get("ids_file")
    if bf and hb:
        try:
            _f = [x.strip() for x in pathlib.Path(bf).read_text(encoding="utf-8").splitlines() if x.strip()]
            _h = hashlib.sha256("\n".join(_f).encode()).hexdigest()
            if _h != hb:
                bad.append("用基件自己的 ids_file 复算 sha 不等（%s… vs %s…）⇒ 复算配方不同"
                           % (_h[:12], hb[:12]))
            elif set(_f) != sb:
                bad.append("基件 ids_file 的题集与它 detailed 的题集不同（对称差 %d）"
                           % len(set(_f) ^ sb))
            else:
                notes.append("基件的 ids_file 复算 sha 与记录一致，且题集 == detailed 题集")
        except OSError as exc:
            notes.append("基件的 ids_file 读不到（%s）⇒ 跳过该项复算" % exc)
    return bad, notes


def compute(base_ok, arm_ok, groups, K):
    """逐桶算 b / c / net。返回 {桶: {...}} 以及整体。"""
    ids = sorted(set(base_ok) & set(arm_ok))
    if set(base_ok) != set(arm_ok):
        raise ValueError("两份件的 id 集不同: 只在 base %d / 只在 arm %d"
                         % (len(set(base_ok) - set(arm_ok)), len(set(arm_ok) - set(base_ok))))

    def stat(sub):
        b = c = bo = ao = 0
        for i in sub:
            x, y = base_ok[i], arm_ok[i]
            bo += x
            ao += y
            if not x and y:
                b += 1
            if x and not y:
                c += 1
        return {"n": len(sub), "base_ok": bo, "arm_ok": ao, "b_fixed": b, "c_broke": c, "net": b - c}

    res = {}
    for g, gids in groups.items():
        res[g] = stat([i for i in gids if i in base_ok])
    res["ALL"] = stat(ids)
    res["K"] = stat([i for i in ids if i in K])
    return res


def render(res, title):
    lines = [title, ""]
    lines.append("| 桶 | n | 基线对 | 处理后对 | b 修好 | c 弄坏 | net |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for g, s in res.items():
        lines.append("| `%s` | %d | %d | %d | %d | %d | **%+d** |"
                     % (g, s["n"], s["base_ok"], s["arm_ok"], s["b_fixed"], s["c_broke"], s["net"]))
    lines.append("")
    lines.append("⚠ 分母口径：每行 `n` = 该桶在**两份件里都有**的题数；`K` 行只统计 K 集内的题。")
    return "\n".join(lines)


def p1_verdict(res):
    """P1 的两条否证。⛔ 返回 (判不了 | 否证 | 未否证, 说明)。

    ⚠ 队列里的每一道**本来就是失败题** ⇒ n 就是该队列的可修上限 ⇒ 净修复率 = net / n。
    ⛔ 不拿 net / (全部 1095) —— 那会被队列大小稀释，两队列就不可比了。
    """
    need = ("C1_industry_name", "C3_symbol_value", "C5_other")
    miss = [g for g in need if g not in res]
    if miss:
        return "⛔ 判不了", "缺队列 %r（冻结件里没有 cohorts.ids？）" % miss
    c1, c3, c5 = res["C1_industry_name"], res["C3_symbol_value"], res["C5_other"]
    n_cmp = c3["n"] + c5["n"]
    if c1["n"] == 0 or n_cmp == 0:
        return "⛔ 判不了", "C1.n=%d / (C3∪C5).n=%d —— 分母为 0，比率无定义" % (c1["n"], n_cmp)
    r1 = c1["net"] / float(c1["n"])
    r_cmp = (c3["net"] + c5["net"]) / float(n_cmp)
    if c1["net"] == 0:
        return "否证", "② C1 的净修复 = 0（%d 条里一条没修好），且别的队列也无法补救" % c1["n"]
    if r1 < r_cmp:
        return "否证", "① C1 净修复率 %.1f%% < C3∪C5 的 %.1f%%" % (100 * r1, 100 * r_cmp)
    return "未否证", "C1 净修复率 %.1f%% ≥ C3∪C5 的 %.1f%%，且 C1 净修复 ≠ 0" % (100 * r1, 100 * r_cmp)


def p1_line(res):
    v, why = p1_verdict(res)
    # ⚠ 把两条分支都打成一行，⛔ 不只在「否证」时才打印 —— 否则通过时看不见分母。
    c1 = res.get("C1_industry_name") or {"n": 0, "net": 0, "b_fixed": 0, "c_broke": 0}
    c3 = res.get("C3_symbol_value") or {"n": 0, "net": 0, "b_fixed": 0, "c_broke": 0}
    c5 = res.get("C5_other") or {"n": 0, "net": 0, "b_fixed": 0, "c_broke": 0}
    return ("  ⭐ P1：C1 net=%+d/%d（修 %d / 坏 %d） · C3∪C5 net=%+d/%d（修 %d / 坏 %d）\n"
            "       ⇒ **%s** —— %s"
            % (c1["net"], c1["n"], c1["b_fixed"], c1["c_broke"],
               c3["net"] + c5["net"], c3["n"] + c5["n"],
               c3["b_fixed"] + c5["b_fixed"], c3["c_broke"] + c5["c_broke"], v, why))


def selftest():
    """5 例喂靶：1 例正常（净 0）+ 4 例注入已知效应/已知坏件，必须各自被抓住。"""
    cases = []
    ids = ["t%03d" % i for i in range(20)]
    groups = {"G1": ids[:5], "G2": ids[5:15], "G3": ids[15:]}
    K = set(ids[:12])
    base = {i: bool(int(i[1:]) % 2) for i in ids}

    # 1) 自己对自己 ⇒ 每桶 b=c=net=0
    r = compute(base, dict(base), groups, K)
    cases.append(("自己对自己", all(s["b_fixed"] == 0 and s["c_broke"] == 0 and s["net"] == 0
                                    for s in r.values())))

    # 2) 把 G1 里两个原本错的改成对 ⇒ G1 net 必须是 +2，别的桶 0
    arm = dict(base)
    wrong = [i for i in groups["G1"] if not base[i]][:2]
    for i in wrong:
        arm[i] = True
    r = compute(base, arm, groups, K)
    cases.append(("G1 修好 2 道 ⇒ G1.net=+2 其它=0",
                  r["G1"]["net"] == 2 and r["G2"]["net"] == 0 and r["G3"]["net"] == 0
                  and r["G1"]["b_fixed"] == 2 and r["G1"]["c_broke"] == 0))

    # 3) 把 G2 里一个原本对的弄坏 ⇒ G2 net = -1，且 c_broke=1
    arm = dict(base)
    right = [i for i in groups["G2"] if base[i]][:1]
    for i in right:
        arm[i] = False
    r = compute(base, arm, groups, K)
    cases.append(("G2 弄坏 1 道 ⇒ G2.net=-1", r["G2"]["net"] == -1 and r["G2"]["c_broke"] == 1))

    # 4) id 集不一致（坏件）⇒ 必须抛
    bad = dict(base)
    bad.pop(ids[0])
    try:
        compute(base, bad, groups, K)
        cases.append(("id 集不一致必须被判不了", False))
    except ValueError:
        cases.append(("id 集不一致必须被判不了", True))

    # 5) 解码预算不同（坏件）⇒ 必须报红
    d1 = {"sub_ids_sha256": "a" * 64, "max_new_tokens": 4096, "decoding": "greedy(do_sample=False)",
          "corpus_n": 3}
    d2 = dict(d1, max_new_tokens=256)
    cases.append(("max_new 不同必须被判不了",
                  len(ruler_identity(d1, "x", d2, "y", ids[:3], ids[:3])[0]) > 0))

    # ---- 尺子判据的喂靶（4 例；⭐ 第 2 例是这次实伤的形状） ----
    id3 = ids[:3]

    # (a) sha 两边都有且相同、id 集相同 ⇒ 绿
    da = dict(d1)
    ok_bad, ok_notes = ruler_identity(d1, "x", da, "y", id3, id3)
    cases.append(("尺子: 两边都有 sha 且相等 ⇒ 绿", not ok_bad))

    # (b) ⭐ 一边没记 sha（生产者的真实形状）、但 id 集逐题相同 ⇒ 必须**绿**（⛔ 不许焊死闸）
    dn = dict(d1)
    dn.pop("sub_ids_sha256")
    bad_n, notes_n = ruler_identity(d1, "x", dn, "y", id3, id3)
    cases.append(("尺子: 一边没记 sha 但 id 集相同 ⇒ 绿（且留 note）",
                  (not bad_n) and any("只有一边" in s for s in notes_n)))

    # (c) 没记 sha **且** id 集不同 ⇒ 必须红（⛔ 不能因为缺 sha 就跳过题集比对）
    bad_diff, _ = ruler_identity(d1, "x", dn, "y", ["t999"] + ids[1:3], id3)
    cases.append(("尺子: 缺 sha 且 id 集不同 ⇒ 红", len(bad_diff) > 0))

    # (d) sha 两边都有但不等 ⇒ 必须红
    dz = dict(d1, sub_ids_sha256="b" * 64)
    cases.append(("尺子: sha 都有但不等 ⇒ 红",
                  len(ruler_identity(d1, "x", dz, "y", id3, id3)[0]) > 0))

    # ---- P1 判决的喂靶（⛔ 4 例，其中 3 例必须判「否证/判不了」） ----
    # 队列成员**本来就全是失败题** ⇒ n 就是可修上限；所以下面每个 base 都把这些 id 设成 False。
    def _mk(c1_ids, c3_ids, c5_ids, arm_true=()):
        b, ar = {}, {}
        for i in list(c1_ids) + list(c3_ids) + list(c5_ids):
            b[i] = False
            ar[i] = i in set(arm_true)
        return b, ar, {"C1_industry_name": list(c1_ids), "C3_symbol_value": list(c3_ids),
                       "C5_other": list(c5_ids)}

    c1_ids = ["c%02d" % i for i in range(10)]
    c3_ids = ["s%02d" % i for i in range(4)]
    c5_ids = ["x%02d" % i for i in range(2)]

    # (a) C1 修好一半、C3∪C5 一道没修 ⇒ 未否证
    b, ar, g = _mk(c1_ids, c3_ids, c5_ids, arm_true=c1_ids[:5])
    cases.append(("P1: C1 修 5/10、C3∪C5 修 0 ⇒ 未否证",
                  p1_verdict(compute(b, ar, g, set()))[0] == "未否证"))
    # (b) C1 一道没修（但 C3∪C5 修了）⇒ 必须走「净修复=0」那条否证
    b, ar, g = _mk(c1_ids, c3_ids, c5_ids, arm_true=c3_ids)
    cases.append(("P1: C1 净=0 而 C3 修满 ⇒ 必须否证",
                  p1_verdict(compute(b, ar, g, set()))[0] == "否证"))
    # (c) C1 修 1/10（10%）而 C3∪C5 修 3/6（50%）⇒ 必须走「率更低」那条否证
    b, ar, g = _mk(c1_ids, c3_ids, c5_ids, arm_true=c1_ids[:1] + c3_ids[:3])
    cases.append(("P1: C1 率 10% < C3∪C5 率 50% ⇒ 必须否证",
                  p1_verdict(compute(b, ar, g, set()))[0] == "否证"))
    # (d) 队列缺 C5（坏件）⇒ 判不了，⛔ 不许当成「未否证」放过去
    b, ar, g = _mk(c1_ids, c3_ids, [])
    g.pop("C5_other")
    cases.append(("P1: 队列不全 ⇒ 判不了（⛔ 不是未否证）",
                  p1_verdict(compute(b, ar, g, set()))[0] == "⛔ 判不了"))

    ok = 0
    for name, good in cases:
        ok += good
        print("  %s %-40s" % ("✅" if good else "⛔", name))
    print("selftest: %d/%d" % (ok, len(cases)))
    return ok == len(cases)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm")
    ap.add_argument("--base")
    ap.add_argument("--split", default=str(DEFAULT_SPLIT))
    ap.add_argument("--ks", default=str(DEFAULT_KS))
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return 0 if selftest() else 1

    if not a.arm or not a.base:
        print("⛔ 必须同时给 --arm 与 --base（本工具没有默认件）")
        return 2

    arm_doc, base_doc = load(a.arm), load(a.base)
    name_a, arm_ok, n_a, dup_a = one_arm(arm_doc, a.arm)
    name_b, base_ok, n_b, dup_b = one_arm(base_doc, a.base)
    bad, notes = ruler_identity(base_doc, a.base, arm_doc, a.arm,
                                list(base_ok), list(arm_ok))

    # 条数自洽：detailed 条数 = 臂自报 n
    for doc, nm, got, path in ((arm_doc, name_a, n_a, a.arm), (base_doc, name_b, n_b, a.base)):
        said = (doc.get("arms") or {}).get(nm, {}).get("n")
        if isinstance(said, int) and said != got:
            bad.append("%s: detailed 条数 %d ≠ 臂自报 n %d" % (path, got, said))
    if dup_a or dup_b:
        bad.append("有重复 id（arm=%d base=%d）" % (dup_a, dup_b))

    if bad:
        print("⛔ 判不了 —— 两份件不是同一把尺：")
        for x in bad:
            print("   ·", x)
        return 2
    for x in notes:
        print("  ⚠ 尺子备注：%s" % x)

    # ⚠ 自比告警必须排在**任何判决行之前** —— 否则读者先看到「P2 未否证」再看告警，
    #   而那行判决在自比下**构造上恒真**（准则 06）。02:5x 实测过这个顺序问题。
    self_same = (arm_ok == base_ok)
    if self_same:
        print("  ⚠⚠ 两份件**逐题相同** ⇒ 自比 / A-A 冒烟："
              "下面所有净数与 P1/P2 判决**不携带信息**（⛔ 别当结论）。")

    split = load(a.split)
    K = set(load(a.ks)["ids"])
    groups = {k: [i for i in v["ids"]] for k, v in split["buckets"].items() if v.get("ids")}
    cohorts = {k: list(v) for k, v in (split.get("cohorts", {}).get("ids") or {}).items()}

    res = compute(base_ok, arm_ok, groups, K)
    print(render(res, "## §35 分桶判据 · 处理臂 `%s`（%s） vs 对照臂 `%s`（%s）"
                 % (name_a, pathlib.Path(a.arm).name, name_b, pathlib.Path(a.base).name)))
    print("")
    print("-- 关键行 --")
    print("  整体 net = %+d / n=%d" % (res["ALL"]["net"], res["ALL"]["n"]))
    print("  K 内 net = %+d / n=%d" % (res["K"]["net"], res["K"]["n"]))
    s4 = res.get("S4_scope_but_tool")
    if s4:
        if self_same:
            verdict = "⛔ 不判（自比，构造上恒为 0）"
        else:
            verdict = "否证（≥2 ⇒ P2 被推翻）" if s4["net"] >= 2 else "未否证（P2 站住）"
        print("  ⭐ P2 的 S4 桶 net = %+d / n=%d ⇒ %s" % (s4["net"], s4["n"], verdict))

    # ---------- P1：按基线失败机制分队列 ----------
    print("")
    if not cohorts:
        print("  ⛔ P1 判不了 —— 冻结件里没有 cohorts.ids")
    else:
        cres = compute(base_ok, arm_ok, cohorts, K)
        # ⭐ 队列里每道题**本来就该是失败题** ⇒ 基线对必须是 0。
        # 若某行 base_ok > 0，说明队列定义破了（或冻结件被改过）⇒ 判不了，⛔ 不许照常出数。
        dirty = {g: s["base_ok"] for g, s in cres.items()
                 if g not in ("ALL", "K") and s["base_ok"] != 0}
        if dirty:
            print("  ⛔ 队列定义破了 —— 这些队列里出现基线已对的题: %r" % dirty)
            return 2
        print(render(cres, "### 按**基线失败机制**分队列（P1 的落点）"))
        print("")
        if self_same:
            print("  ⭐ P1：⛔ 不判 —— 两份件逐题相同（自比），「C1 净修复=0」是构造必然。")
        else:
            print(p1_line(cres))
    return 0


if __name__ == "__main__":
    sys.exit(main())
