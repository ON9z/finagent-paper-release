# -*- coding: utf-8 -*-
"""第 3 层（试卷）的**难度 / 区分度**代理量 —— 逐题算，⛔ 不抽样。

## 为什么要有它
`docs/audit-20261023/exam-anatomy-audit.md` §4⑨ 说顾问的「60 题锚 / r≥0.85」在这张卷上**放不下**，
并给了**替代规格**：先用**跨臂通过率**当难度、用**点二列相关**当区分度，挑一批候选再说。
本件就是那个替代规格的**实现**（顾问 Q5 已裁：⛔ 不做 IRT/2PL —— 30 个臂是同一个学生的实例，
`N_examinee ≥ 200` 才可识别）。

## ⚠ 口径（⛔ 事后不许改）
· 事实的最小单位 = **一道题**（`detailed[*].id`）。
· 判据的匹配单位 = **同一个 (paper, 臂集) 里的一道题** —— ⛔ 不跨卷、⛔ 不跨考场（解码条件不同的臂不许混）。
· 读数来源 = 产物里的 `detailed[arm]`（`{id,type,ok,why}`），**逐题**。
· ⭐ **默认按 `ok`（= lenient 口径）**；但 **2026-10-23 00:3x 实测订正**：我原先在这行写「strict 无法在这里重算」
  —— ⛔ **那是错的**。通过行的 `why` 逐字长这样：
  `工具与参数都对（命中 args_any 之一: {'industry': '食品饮料'}）`
  ⇒ **命中值是逐题落盘的**。实测 **11 个产物 / 2,181 个通过行，2,181（100.00%）都能解析出 industry**。
  ⇒ `--caliber strict` 用 `industry == slots.sw` 重算，**是精确的，不是估计**（需 `--corpus` 取 slots）。
  ⚠ 而 §4⑩ 已实测 **240/240 题都能「照抄题面」通过** ⇒ lenient 的 p 会被**系统性顶到 1**，
  ⇒ lenient 会给出「绝大多数题没有区分度」——**那是读数，不是故障**；而 `META.caliber` 声明**主判是 strict**，
  所以**判决用 strict，lenient 只作敏感性读数**。

## 两条必须遵守的规矩
1. ⭐ **零方差的题（全体臂都对 / 全体都错）上 r 无定义** ⇒ ⛔ 不许把 r 记成 0 或 1，**单列一桶并报数**。
2. ⭐ **分母双向夹逼**：各桶之和 == 题数；逐簇之和 == 题数。

跑法： python -X utf8 scripts/_item_difficulty_20261023.py [--paper ruler3] [--json]
       python -X utf8 scripts/_item_difficulty_20261023.py --selftest
退出码：0 = 算完且分母自洽；3 = 断言问题；4 = 没有可用的臂。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[1]
RUNS = REPO / "logs" / "tmp" / "_mc4" / "_ruler_runs"
# ⚠ 与 `_exam_band_judge_20261023.py` **同一条正则**（同一批产物、同一套命名）
NAME_RE = re.compile(r"^s(\d+)_([a-z0-9]+)_arms_(L\d+)\.json$")
# ⭐ strict 口径的**唯一**原料：通过行的 why 把命中的 args_any 原样写出来了。
#   实测 2,181/2,181 行可解析（2026-10-23 00:3x）—— 若哪天格式变了，这里会返回 None 并被 `_check` 抓到。
HIT_RE = re.compile(r"命中 args_any 之一: \{'industry': '([^']+)'\}")


def _hit_industry(row) -> str | None:
    """从一行 `{id,ok,why}` 里取回该臂**实际写下的 industry**（取不到 ⇒ None，⛔ 不猜）。"""
    m = HIT_RE.search(str(row.get("why") or ""))
    return m.group(1) if m else None


def load_arms(root: pathlib.Path, paper: str):
    """→ (items, arms) 其中 arms = {arm_label: {item_id: ok}}，只收**同卷**的 L 臂。

    ⚠ 考场指纹（与判决器同一口径）：`decoding|max_new_tokens|provider` 不一致的臂**拒绝**。
    """
    items, arms, refused = {}, {}, []
    venues = {}
    for p in sorted(root.glob("*.json")):
        m = NAME_RE.match(p.name)
        if not m or m.group(2) != paper:
            continue
        try:
            j = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        venue = "|".join(str(j.get(k)) for k in ("decoding", "max_new_tokens", "provider"))
        det = j.get("detailed") or {}
        got = False
        for arm_name, rows in det.items():
            if not isinstance(rows, list):
                continue
            got = True
            # ⚠ 标签必须带 **seed**：不带的话四个 seed 的同名臂会互相覆盖（我第一版就漏了 ⇒ 16 个臂只剩 4 个）
            label = "%s|%s|%s" % (m.group(1), m.group(3), arm_name)
            # ⭐ 每行 → (ok, 命中/实得的 industry)。industry 只在**通过行**里可靠（失败行的 why 形态不一）；
            #    strict 只需要「通过且 industry==sw」，失败行本来就 strict=False ⇒ 空缺不影响判决。
            arms[label] = {r["id"]: (bool(r.get("ok")), _hit_industry(r))
                           for r in rows if "id" in r}
            venues[label] = venue
            for r in rows:
                if "id" in r:
                    items.setdefault(r["id"], {"type": r.get("type")})
        if not got:
            refused.append("%s：没有 detailed" % p.name)
    vset = {v for v in venues.values()}
    if len(vset) > 1:
        # ⛔ 不猜：混了考场就整体判不了（与判决器同一条规矩）
        return {}, {}, ["⛔ 考场不一致：%s ⇒ 不许把这些臂放进同一张分析" % sorted(vset)]
    return items, arms, refused


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None            # ⭐ 零方差 ⇒ **无定义**，⛔ 不是 0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sxx * syy) ** 0.5


def measure(items, arms, sw=None):
    """→ 逐题读数 + 桶计数。⭐ 零方差的题单列，⛔ 不进 r 的总体。

    `sw` 给了 ⇒ 按 **strict**（`industry == slots.sw`）判；⛔ 不给 ⇒ lenient（原行为）。
    """
    strict = sw is not None
    labels = sorted(arms)

    def _ok(label, iid):
        v = arms[label].get(iid)
        if v is None:
            return None
        ok, ind = v
        if not strict:
            return ok
        # strict = 工具与参数都对 **且** 写的是申万一级正式名
        return bool(ok) and ind is not None and ind == sw.get(iid)

    totals = {a: sum(1 for iid in arms[a] if _ok(a, iid)) for a in labels}
    rows = []
    for iid in sorted(items):
        vec = [_ok(a, iid) for a in labels]
        have = [(v, totals[a]) for v, a in zip(vec, labels) if v is not None]
        if not have:
            continue
        ok = [1.0 if v else 0.0 for v, _ in have]
        k = int(sum(ok))
        p = k / len(ok)
        r = pearson(ok, [t for _, t in have])
        # ⚠ 分桶**必须按「有几票分歧」而不是按 p 的绝对阈值** —— 否则换了臂数（n=11 → n=9），
        #   p=1/11=0.091 落进「≤0.1」、p=1/9=0.111 落进「0.1–0.9」，同一道题会**跨桶搬家**，
        #   于是「换正交镜」的两次读数根本不是同一把尺子（实测：n=11 得 61 题、n=9 得 100 题）。
        # ⭐ 再分「弱分歧」（只有 1 票反对）与「强分歧」：k=n-1 或 1 时，r_pb 只由**那一个臂**决定，
        #   它把 r 抬到 0.9 也不说明这题有区分度 —— 实测：k=n-1 的 76 道题里 r 分布极窄。
        if k == len(ok):
            band = "全员过"
        elif k == 0:
            band = "全员错"
        elif k == 1 or k == len(ok) - 1:
            band = "弱分歧"
        else:
            band = "强分歧"
        rows.append({"id": iid, "type": items[iid].get("type"), "n_arms": len(have),
                     "k_ok": k, "p": p, "r_pb": r, "band": band})
    return rows, labels, totals


def _check(rows, items, arms, rows_lenient=None):
    """⭐ 双向夹逼（准则 05）。"""
    bad = []
    # ⭐ strict ⊆ lenient：同一道题，strict 的通过数**不可能**大于 lenient 的。
    #    这条是**单向**的（lenient ≥ strict），所以它只在「strict 算多了」时红 —— 正是最容易犯的错法。
    if rows_lenient is not None:
        le = {r["id"]: r["k_ok"] for r in rows_lenient}
        over = [(r["id"], r["k_ok"], le.get(r["id"])) for r in rows
                if le.get(r["id"]) is not None and r["k_ok"] > le[r["id"]]]
        if over:
            bad.append("strict 通过数 > lenient：%d 题（例 %s）" % (len(over), over[:3]))
    bands = {}
    for r in rows:
        bands[r["band"]] = bands.get(r["band"], 0) + 1
    if sum(bands.values()) != len(rows):
        bad.append("分桶之和 %d ≠ 题数 %d" % (sum(bands.values()), len(rows)))
    # 零方差 ⇒ r 必须是 None（⛔ 不许是 0）
    liars = [r["id"] for r in rows if r["band"] in ("全员过", "全员错") and r["r_pb"] is not None]
    if liars:
        bad.append("零方差却算出 r：%d 题（例 %s）" % (len(liars), liars[:3]))
    # 有方差的题，r 必须有定义（除非臂数 <3）
    lost = [r["id"] for r in rows if r["band"] in ("强分歧", "弱分歧")
            and r["r_pb"] is None and r["n_arms"] >= 3]
    if lost:
        bad.append("有方差却算不出 r：%d 题（例 %s）" % (len(lost), lost[:3]))
    if len(rows) != len(items):
        bad.append("逐题行数 %d ≠ 题数 %d" % (len(rows), len(items)))
    if not arms:
        bad.append("没有臂")
    return bad


def load_clusters(corpus: pathlib.Path):
    """id → slots.industry（⚠ 只读 tasks.jsonl，⛔ 不碰 y_hard / 金标）"""
    out = {}
    p = corpus / "tasks.jsonl"
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        j = json.loads(line)
        out[j["id"]] = (j.get("slots") or {}).get("industry") or "?"
    return out


def load_sw(corpus: pathlib.Path):
    """id → slots.sw（**strict 口径的唯一金标**）。⚠ 缺 sw 的题**不补默认值**，返回 None 并计数。"""
    out, missing = {}, []
    p = corpus / "tasks.jsonl"
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        j = json.loads(line)
        sw = (j.get("slots") or {}).get("sw")
        if sw:
            out[j["id"]] = sw
        else:
            missing.append(j.get("id"))
    if missing:
        # ⚠ 这批题在 strict 上**一律判为不通过**。后果分两种，⛔ 别混：
        #   · 对 **R**（max−min）无偏 —— 缺 sw 的题对所有臂都失败 ⇒ 不改变极差；
        #   · 对 **总分**有偏（系统性低估）⇒ ⛔ 不能拿 strict 的总分去跨卷比。
        # ⭐ 实测（2026-10-23 00:5x）：`hard_ruler_v1` 缺 132 题 · `hard_ruler_v2` 缺 108 题 · **`v3` 缺 0**。
        print("⚠ %d 题没有 slots.sw（strict 上判为不通过；⚠ 只对 R 无偏，对**总分**是低估）：%s"
              % (len(missing), missing[:5]))
    return out


def report(rows, labels, totals, items, bad, verbose=True, clusters=None, caliber="lenient"):
    if verbose:
        print("臂 = %d 个：%s" % (len(labels), ", ".join(labels)))
        print("逐题 = %d 行（题数 %d）" % (len(rows), len(items)))
        tot = sorted(totals.items(), key=lambda kv: -kv[1])
        # ⚠ 标签必须跟着口径走：2026-10-23 00:4x 前这里写死「lenient」，而加了 --caliber strict 之后
        #   它会把 strict 的数**标成 lenient**（值搬了、标签没搬）—— 正是最容易骗过自己的错法。
        print("臂总分（⚠ %s 口径）：" % caliber + " · ".join("%s=%d" % (k, v) for k, v in tot))
        bands = {}
        for r in rows:
            bands[r["band"]] = bands.get(r["band"], 0) + 1
        print("\n难度分布（分母 = %d 题；⭐ 分桶按「有几票分歧」，⛔ 不按 p 的绝对阈值）：" % len(rows))
        for b in ("全员过", "弱分歧", "强分歧", "全员错"):
            if b in bands:
                print("  %-6s %3d 题" % (b, bands[b]))
        mid = [r for r in rows if r["band"] == "强分歧"]
        print("  （参考）p=1 %d · 0.9≤p<1 %d · 0.1≤p≤0.9 %d · p<0.1 %d"
              % (sum(1 for r in rows if r["p"] == 1),
                 sum(1 for r in rows if 0.9 <= r["p"] < 1),
                 sum(1 for r in rows if 0.1 <= r["p"] < 0.9),
                 sum(1 for r in rows if r["p"] < 0.1)))
        print("\n⭐ 有信息量的题（0 < 通过数 < 臂数）= **%d** 题" % len(mid))
        if clusters is not None:
            # ⭐ §4⑨ 的续算：把「语料补丁要修的 3 个簇」剔掉之后还剩多少
            PATCH = ("餐饮", "玻璃", "包装")
            for r in rows:
                r["cluster"] = clusters.get(r["id"], "?")
            cut = [r for r in mid if r["cluster"] not in PATCH]
            tot = sum(1 for r in rows if r["cluster"] not in PATCH)
            print("   ⚠ 逐簇（分母 = 该簇题数；⚠ 未打补丁前）：")
            byc = {}
            for r in rows:
                b = byc.setdefault(r["cluster"], {"n": 0, "mid": 0, "hi": 0})
                b["n"] += 1
                if r["band"] == "强分歧":
                    b["mid"] += 1
                    if r["r_pb"] is not None and r["r_pb"] >= 0.85:
                        b["hi"] += 1
            for k in sorted(byc, key=lambda k: -byc[k]["mid"]):
                b = byc[k]
                if b["mid"]:
                    print("      %-6s 有信息量 %2d/%2d · 其中 r≥0.85 %2d" % (k, b["mid"], b["n"], b["hi"]))
            print("   ⭐ 剔掉补丁三簇（%s）后：分母 %d 题 · 有信息量 **%d** 题 · r≥0.85 **%d** 题"
                  % ("/".join(PATCH), tot, len(cut),
                     sum(1 for r in cut if r["r_pb"] is not None and r["r_pb"] >= 0.85)))
        if mid:
            rs = sorted((r["r_pb"] for r in mid if r["r_pb"] is not None), reverse=True)
            print("   其中 r_pb 已定义 %d 题：最大 %.3f · 中位 %.3f · 最小 %.3f"
                  % (len(rs), rs[0], rs[len(rs) // 2], rs[-1]))
            for th in (0.5, 0.3, 0.0):
                print("   r_pb ≥ %.1f 的 = %d 题" % (th, sum(1 for x in rs if x >= th)))
            print("   ⚠ 顾问规格 r ≥ 0.85 的 = %d 题" % sum(1 for x in rs if x >= 0.85))
    if bad:
        print("\n⛔ 断言问题（rc=3）：")
        for b in bad:
            print("  - " + b)
        return 3
    return 0


def selftest() -> int:
    cases = []
    # 4 个臂，总分 **5 / 4 / 3 / 2**（⚠ 必须互不相同，否则总分零方差 ⇒ r 全体无定义 —— 我第一版就写错了这个）
    #   i1/i5/i6 = 只有强臂对 · i2 = 全体对 · i4 = 全体错 · i3 = 交叉 · i7 = 只有弱臂对
    # ⭐ 值 = (ok, 实际写下的 industry)。此处让**每个通过都写正式名** ⇒ 本夹具上 lenient == strict，
    #    于是 ①–⑦ 的断言与改口径前**逐位相同**（口径切换本身由 ⑧ 单独喂靶）。
    _T = {
        "L0|A":  {"i1": True,  "i2": True, "i3": True,  "i4": False, "i5": True,  "i6": True,  "i7": False},
        "L16|A": {"i1": True,  "i2": True, "i3": False, "i4": False, "i5": True,  "i6": True,  "i7": False},
        "L31|A": {"i1": False, "i2": True, "i3": True,  "i4": False, "i5": False, "i6": False, "i7": True},
        "L48|A": {"i1": False, "i2": True, "i3": False, "i4": False, "i5": False, "i6": False, "i7": True},
    }
    SW = {k: "SW_" + k for k in ("i1", "i2", "i3", "i4", "i5", "i6", "i7")}
    arms = {a: {k: (v, SW[k] if v else None) for k, v in d.items()} for a, d in _T.items()}
    items = {k: {"type": "t"} for k in ("i1", "i2", "i3", "i4", "i5", "i6", "i7")}
    rows, labels, totals = measure(items, arms)
    bad = _check(rows, items, arms, rows_lenient=measure(items, arms, sw=SW)[0])
    d = {r["id"]: r for r in rows}
    cases.append(("① 分母自洽", not bad, str(bad)))
    cases.append(("② 全体对的题 ⇒ r **无定义**（⛔ 不是 0）", d["i2"]["r_pb"] is None, "r=%s" % d["i2"]["r_pb"]))
    cases.append(("③ 全体错的题 ⇒ r **无定义**", d["i4"]["r_pb"] is None, "r=%s" % d["i4"]["r_pb"]))
    cases.append(("④ 只有强臂对 ⇒ r > 0", d["i1"]["r_pb"] is not None and d["i1"]["r_pb"] > 0,
                  "r=%.3f" % (d["i1"]["r_pb"] if d["i1"]["r_pb"] is not None else float("nan"))))
    cases.append(("⑤ 只有弱臂对 ⇒ r < 0", d["i7"]["r_pb"] is not None and d["i7"]["r_pb"] < 0,
                  "r=%.3f" % (d["i7"]["r_pb"] if d["i7"]["r_pb"] is not None else float("nan"))))
    cases.append(("⑥ 臂总分必须互不相同（否则 r 全体无定义 —— 喂靶前提）",
                  len(set(totals.values())) == len(totals), str(sorted(totals.values()))))

    # ⑥ 喂靶：把「零方差 ⇒ None」改坏成 0，判据必须红
    rows2 = json.loads(json.dumps(rows))
    for r in rows2:
        if r["r_pb"] is None:
            r["r_pb"] = 0.0
    bad2 = _check(rows2, items, arms)
    cases.append(("⑦ 喂靶：把无定义写成 0 ⇒ 断言必须红", bool(bad2), str(bad2)[:80]))

    # ── ⑧ 口径切换：**所有臂都「回显口语名」** ⇒ lenient 全过、strict 全错。这一条证明开关真的接线了。
    #    （准则 09：量「它真的出现在输出里了吗」，⛔ 不是「我写了这个分支」。）
    it8 = {k: {"type": "t"} for k in ("j1", "j2", "j3")}
    SW8 = {k: "正式_" + k for k in it8}
    arms8 = {a: {k: (True, "口语_" + k) for k in it8} for a in ("L0|B", "L16|B", "L31|B")}
    r_le, _, t_le = measure(it8, arms8)
    r_st, _, t_st = measure(it8, arms8, sw=SW8)
    cases.append(("⑧ 口径切换：回显口语名 ⇒ lenient 全员过、strict 全员错",
                  all(r["band"] == "全员过" for r in r_le)
                  and all(r["band"] == "全员错" for r in r_st)
                  and set(t_le.values()) == {3} and set(t_st.values()) == {0},
                  "lenient=%s / strict=%s" % (sorted(set(t_le.values())), sorted(set(t_st.values())))))
    cases.append(("⑧b 该夹具上双向夹逼**不该**误报", not _check(r_st, it8, arms8, rows_lenient=r_le),
                  str(_check(r_st, it8, arms8, rows_lenient=r_le))[:80]))

    # ── ⑨ 喂靶（准则 10）：把 strict 的通过数伪造成**大于** lenient ⇒ 夹逼必须红
    r_bad = [dict(r, k_ok=2) for r in r_st]
    r_len = [dict(r, k_ok=1) for r in r_st]
    bad9 = _check(r_bad, it8, arms8, rows_lenient=r_len)
    cases.append(("⑨ 喂靶：strict 通过数 > lenient ⇒ 夹逼必须红", bool(bad9), str(bad9)[:80]))

    bad = [c for c in cases if not c[1]]
    for name, ok, why in cases:
        print("%s %s   %s" % ("✅" if ok else "⛔", name, why))
    print("\n# 自测结果：%d/%d 通过" % (len(cases) - len(bad), len(cases)))
    return 0 if not bad else 3


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--paper", default="ruler3")
    ap.add_argument("--root", default=str(RUNS))
    ap.add_argument("--corpus", default="", help="给了就连 slots.industry，做 §4⑨ 的续算")
    ap.add_argument("--drop", default="", help="正则：丢掉臂标签命中的臂（⭐ 用来做「换正交镜」的稳健性复算）")
    ap.add_argument("--caliber", default="lenient", choices=("lenient", "strict"),
                    help="strict = 工具与参数都对 **且** industry == slots.sw（META 声明的主判；需 --corpus）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    items, arms, refused = load_arms(pathlib.Path(a.root), a.paper)
    for r in refused:
        print("⛔ " + r)
    if a.drop:
        import re as _re
        keep = {k: v for k, v in arms.items() if not _re.search(a.drop, k)}
        print("⚠ --drop %r：丢掉 %d 个臂，剩 %d 个" % (a.drop, len(arms) - len(keep), len(keep)))
        arms = keep
    if not arms:
        print("⛔ 没有可用的臂 ⇒ 判不了（rc=4）")
        return 4
    if a.caliber == "strict" and not a.corpus:
        print("⛔ --caliber strict 需要 --corpus（strict = industry == slots.sw）⇒ 判不了（rc=3）")
        return 3
    sw = load_sw(pathlib.Path(a.corpus)) if a.caliber == "strict" else None
    rows, labels, totals = measure(items, arms, sw=sw)
    le_rows = measure(items, arms)[0] if sw is not None else None
    bad = _check(rows, items, arms, rows_lenient=le_rows)
    cl = load_clusters(pathlib.Path(a.corpus)) if a.corpus else None
    if a.caliber == "strict":
        print("⭐ 口径 = **strict**（industry == slots.sw）；lenient 仅作夹逼上界")
    rc = report(rows, labels, totals, items, bad, verbose=not a.json, clusters=cl,
                caliber=a.caliber)
    if a.json:
        print(json.dumps({"paper": a.paper, "caliber": a.caliber, "rows": rows, "rc": rc},
                         ensure_ascii=False))
    return rc


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
