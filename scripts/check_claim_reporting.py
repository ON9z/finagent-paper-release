# -*- coding: utf-8 -*-
"""「并报义务」的**独立事后检查器**（账本 B1，17 条）。

## 它是什么 / 不是什么

* ✅ **是**：一个只读的事后检查器 —— 读**已经落盘的产物件**（JSON 摘要 / 判决件），
  逐条检查「判决该并报的四样」有没有缺，缺了就点名到 `文件:字段`。
* ⛔ **不是**：不是评判器、不进任何自动通路、不加钩子/告警/调度。
  ⛔ **不修改** `scripts/mc4_probe_eval.py`、⛔ **不碰** `evals/frozen/**` —— 与本文件零交集。

## 四条并报义务（每条都必须能红**也**能绿 —— 准则 6）

| # | 义务 | 判据（能变红的那一句） | 它治的账本条 |
|---|---|---|---|
| O1 | **分母是去重后题数** | 摘要里的 `n` **大于** `rows` 去重后的键数 ⇒ 红（行数被当成了题数） | `A146`（906 是行数不是题数） |
| O2 | **净差必须分族** | 存在 `total` 与 `per_fam` 时，算各族对净差的贡献；**单族占比 ≥ 0.5** 却没有任何「集中度」标记 ⇒ 红 | `A140`（+67 里 +63 来自一个族） |
| O3 | **p 值不得是字面 0** | 任何 `p` 字段恰好 `== 0.0` ⇒ 红（有限置换/抽样给不出精确 0） | `A140`（两个 p 存成字面 0.0） |
| O4 | **余量 / σ 必须并报** | 判决件里有「差异/超越/优于」类断言，却没有 `margin` 或 `sigma` 字段 ⇒ 红 | `A143`（三道闸余量不同档，判决行未强制写 margin/σ） |

⚠ **O2 的阈值 0.5 是【默认值】**，不是裁定的数。它是本文件自拟的；要上线必须另行裁定
  —— 这里只把它当「默认值」用，并在输出里**逐条打印用的是哪个阈值**。

## 已知的**查不出**（写在这里不是免责）

* 它只看**结构**（有没有这些字段 / 数对不对得上），⛔ **不懂语义**：
  一条把族内增益写成「整面增益」的句子，只要带了 `per_fam` 就会被放过。
* 它**读不到**「多重检验校正」是否做了 —— 只能查有没有 `p_adj` 字段。
  账本 `A159` 那类（未校正 + 有效样本只有 2 个 pair）**结构上看不出来**。
* 输入必须是本条认识的形状（见 `_SHAPES`）。⛔ 形状不认识的产物件，报 `unjudged`，⛔ 不报「通过」。

## 用法

    python -X utf8 scripts/check_claim_reporting.py --selftest          # 双向自证（含已知坏样本）
    python -X utf8 scripts/check_claim_reporting.py <file.json> [...]   # rc=0 全绿 / 1 有红 / 3 有判不了
    python -X utf8 scripts/check_claim_reporting.py --dir logs/tmp/_mc4 --glob '*summary*.json'
"""
from __future__ import annotations

import argparse
import glob as _glob
import json
import os
import sys

# O2 的默认阈值（⚠ 自拟，非裁定；见文件头）
FAMILY_SHARE_MAX = 0.5

DIFF_WORDS = ("超越", "优于", "好于", "胜", "高于", "低于", "净差", "净胜", "提升", "下降", "outperform")


def _rows_of(doc: dict):
    for k in ("rows", "items", "per_item", "records"):
        v = doc.get(k)
        if isinstance(v, list) and v:
            return v
    return None


def _dedup_key(row):
    """去重键：优先**题面**（判分目标），退到 id。

    ⚠ 账本 `A146`：「906 是行数不是题数」⇒ 键必须是**题**，⛔ 不是行。
      ⚠ 但只拿到 id 时无法分辨「同题多行」与「多题」，故 O1 在只有 id 时会降级为 `unjudged`
      —— ⛔ 不把它读成「通过」（准则 8：判不了就写判不了）。
    """
    if isinstance(row, dict):
        for k in ("question", "prompt", "q", "query", "text"):
            if isinstance(row.get(k), str) and row[k].strip():
                return ("q", row[k].strip())
        if row.get("id") is not None:
            return ("id", str(row["id"]))
    return ("raw", repr(row))


def _has_text_claim(doc: dict) -> bool:
    for k, v in doc.items():
        if isinstance(v, str) and any(w in v for w in DIFF_WORDS):
            return True
        if k in ("verdict", "conclusion", "claim") and isinstance(v, str) and v.strip():
            return True
    return False


def check_doc(path: str, doc: dict) -> list:
    """⇒ [(级别, 义务, 说明)]；级别 ∈ {'红','灰'}（灰 = 判不了）。"""
    out = []
    if not isinstance(doc, dict):
        return [("灰", "SHAPE", "顶层不是 dict ⇒ 形状不认识，⛔ 不判")]

    # ── O1：分母是去重后题数 ────────────────────────────────────────────
    rows = _rows_of(doc)
    n_declared = doc.get("n")
    if n_declared is None and isinstance(doc.get("total"), dict):
        n_declared = doc["total"].get("n")
    if rows is None or n_declared is None:
        out.append(("灰", "O1", "没有 rows 或没有 n ⇒ 分母查不了（⛔ 不等于通过）"))
    else:
        keys = [_dedup_key(r) for r in rows]
        n_dedup = len(set(keys))
        n_row = len(keys)
        if n_declared > n_dedup:
            # 只有 id 键时，同题多行与多题不可分辨 ⇒ 降级为灰（见 _dedup_key 注释）
            if all(k[0] == "id" for k in keys):
                out.append(("灰", "O1",
                            "n=%s > 去重 id 数=%d，但只有 id 键 ⇒ 分不清「同题多行」与「多题」"
                            % (n_declared, n_dedup)))
            else:
                out.append(("红", "O1",
                            "n=%s > 按题面去重后=%d（行 %d）⇒ 行数被当成了题数"
                            % (n_declared, n_dedup, n_row)))
        elif n_declared == n_dedup:
            out.append(("绿", "O1", "n=%s == 去重后 %d" % (n_declared, n_dedup)))
        else:
            out.append(("红", "O1", "n=%s < 去重后 %d ⇒ 分母与明细对不上" % (n_declared, n_dedup)))

    # ── O2：净差必须分族 ────────────────────────────────────────────────
    pf = doc.get("per_fam")
    if not isinstance(pf, dict) or not pf:
        out.append(("灰", "O2", "没有 per_fam ⇒ 分族查不了（⛔ 不等于通过）"))
    else:
        contrib = {}
        for fam, v in pf.items():
            if not isinstance(v, dict):
                contrib = {}
                break
            ok = v.get("ok")
            n = v.get("n")
            if not isinstance(ok, (int, float)) or not isinstance(n, (int, float)) or not n:
                contrib = {}
                break
            contrib[fam] = (float(ok), float(n))
        if not contrib:
            out.append(("灰", "O2", "per_fam 里缺 ok/n ⇒ 分族查不了"))
        else:
            # ⚠⚠ 2026-11-03 两次自伤，都被自证当场抓回（准则 5/6/10）：
            #   ① 第一版用「|对待总体率的偏差| 占比」⇒ 10 个族时最大一个只有 47%，
            #      到不了 50% ⇒ **在「一族独占」的真实形态上也不会红**。
            #   ② 改用「各族超额贡献占净差」后仍然恒灰 —— 因为 `Σ_f n_f·(rate_f − 总体率) ≡ 0`
            #      （总体率本来就是各族的加权平均）⇒ **在结构上永远算不出「一族独占」**。
            #   ⭐ 真因：账本 `A140` 说的是「+67 里 **+63 来自一个族**」—— 那个「+」是**对对照臂**的净差，
            #      ⛔ 不是对本面总体率的偏差 ⇒ **必须有基准（对照/老师）才谈得上集中度**。
            #   ⇒ 正解 = 先要基准；**没有基准 ⇒ 判不了（灰）**，而这本身就是 A140 的形态：
            #      判决件里不记基准，就无法证明「净差不是一族造的」。
            base = doc.get("baseline_ok_rate")
            if base is None and isinstance(doc.get("control"), dict):
                base = doc["control"].get("ok_rate")
            if base is None and isinstance(doc.get("teacher"), dict):
                base = doc["teacher"].get("ok_rate")
            if not isinstance(base, (int, float)):
                out.append(("灰", "O2",
                            "没有基准（baseline_ok_rate / control / teacher）⇒ **净差的族构成算不出**"
                            "（⚠ 这正是 A140 的形态：不记基准就证不了「净差不是一族造的」）"))
            else:
                excess = {f: n * (o / n - float(base)) for f, (o, n) in contrib.items()}
                tot_excess = sum(excess.values())
                if abs(tot_excess) < 1e-12:
                    out.append(("灰", "O2", "对基准的净差≈0 ⇒ 占比无定义"))
                else:
                    share = {f: v / tot_excess for f, v in excess.items()}
                    top_f, top_s = max(share.items(), key=lambda kv: abs(kv[1]))
                    marked = any(k in doc for k in
                                 ("family_concentration", "max_family_share", "one_family_note"))
                    # ⚠ 占比可以 >100%：那意味着这一族贡献得比净差本身还多，其余族在**反向抵消**。
                    #   ⛔ 别把它印成「-900%」那种读不出意思的数（准则 32 的同族：印出来的数必须自解释）。
                    txt = ("单族 %s 贡献净差 %.0f%%（阈值 %.0f%%）" % (top_f, top_s * 100, FAMILY_SHARE_MAX * 100)
                           if abs(top_s) <= 1.0 else
                           "单族 %s 的贡献是净差的 %.1f 倍（%s）⇒ 其余族在反向抵消（阈值 %.0f%%）"
                           % (top_f, abs(top_s), "同向" if top_s > 0 else "反向", FAMILY_SHARE_MAX * 100))
                    if abs(top_s) >= FAMILY_SHARE_MAX and not marked:
                        out.append(("红", "O2", txt + "，却没写集中度"))
                    else:
                        out.append(("绿", "O2", txt + ("（已写集中度）" if marked else "")))

    # ── O3：p 不得是字面 0 ──────────────────────────────────────────────
    ps = []

    def _walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("p", "p_value", "pval") and isinstance(v, (int, float)):
                    ps.append((k, v))
                else:
                    _walk(v)
        elif isinstance(o, list):
            for v in o:
                _walk(v)
    _walk(doc)
    if not ps:
        out.append(("灰", "O3", "没有 p 字段 ⇒ 查不了（⛔ 不等于通过）"))
    else:
        zeros = [k for k, v in ps if float(v) == 0.0]
        out.append(("红", "O3", "%d 处 p 恰好为字面 0.0" % len(zeros)) if zeros
                   else ("绿", "O3", "%d 处 p 均非字面 0" % len(ps)))

    # ── O4：余量 / σ 必须并报 ───────────────────────────────────────────
    claims = _has_text_claim(doc)
    have = any(k in doc for k in ("margin", "sigma", "margin_sigma", "delta_min", "se"))
    if not claims:
        out.append(("绿", "O4", "本件无「差异/超越」类断言 ⇒ 无需并报余量"))
    elif have:
        out.append(("绿", "O4", "有断言且有 margin/sigma 字段"))
    else:
        out.append(("红", "O4", "有「差异/超越」类断言，却没有 margin/sigma 字段"))

    return out


# ══════════════════════════════════════════════════════════════════════
# 双向自证：每条义务都必须被**已知坏样本**喂红，也必须被**已知好样本**喂绿
# ══════════════════════════════════════════════════════════════════════
def selftest() -> int:
    def rows(qs):
        return [{"id": "r%d" % i, "question": q} for i, q in enumerate(qs)]

    bad_o1 = {"n": 5, "rows": rows(["q1", "q1", "q2", "q2", "q3"]),
              "verdict": "学生更优", "margin": 1.0}
    o1_dup_q = {"n": 5, "rows": rows(["q1", "q1", "q2", "q2", "q3"])}
    good_o1 = {"n": 3, "rows": rows(["q1", "q2", "q3"])}
    grey_o1 = {"n": 5, "rows": [{"id": "a"}, {"id": "a"}, {"id": "b"}]}

    # ⚠ 已知坏样本必须复刻 A140 的**真实形态**：「对基准的净差**几乎全来自一族**」。
    #   基准 0.20；K01 = 0（把净差全拉负），其余 10 族 = 0.21（各只 +0.01）
    _pf = {"K01": {"n": 36, "ok": 0}}
    _pf.update({"K%02d" % i: {"n": 36, "ok": 8} for i in range(2, 12)})
    bad_o2 = {"n": 396, "total": {"n": 396, "ok": 80},
              "baseline_ok_rate": 0.20, "per_fam": _pf}
    good_o2 = dict(bad_o2, family_concentration="K01 贡献绝大多数净差")
    grey_o2 = {"n": 396, "total": {"n": 396, "ok": 80}, "per_fam": _pf}   # 无基准
    bad_o3 = {"n": 1, "rows": rows(["q1"]), "p": 0.0, "margin": 0.5}
    good_o3 = {"n": 1, "rows": rows(["q1"]), "p": 0.320281, "margin": 0.5}
    bad_o4 = {"n": 1, "rows": rows(["q1"]), "verdict": "学生超越老师"}
    good_o4 = {"n": 1, "rows": rows(["q1"]), "verdict": "学生超越老师", "sigma": 0.3}

    cases = [
        ("O1", "同题重复 5 行写成 n=5", bad_o1, "红"),
        ("O1", "去重后仍是 5", o1_dup_q, None),
        ("O1", "3 题 3 行", good_o1, "绿"),
        ("O1", "只有 id 键 ⇒ 判不了", grey_o1, "灰"),
        ("O2", "K01 独占净差且未标记", bad_o2, "红"),
        ("O2", "同件但写了集中度", good_o2, "绿"),
        ("O2", "同件但没有基准 ⇒ 判不了", grey_o2, "灰"),
        ("O3", "p 字面 0.0", bad_o3, "红"),
        ("O3", "p=0.320281", good_o3, "绿"),
        ("O4", "有断言无 margin/sigma", bad_o4, "红"),
        ("O4", "有断言有 sigma", good_o4, "绿"),
    ]
    bad = 0
    for want, name, doc, expect in cases:
        res = check_doc("<selftest>", doc)
        got = {lvl for lvl, ob, _ in res if ob == want}
        if expect is None:
            continue
        ok = expect in got
        bad += 0 if ok else 1
        line = next((m for lvl, ob, m in res if ob == want), "")
        print("  %-4s %-28s 期望 %-2s 实得 %-18s %s  %s"
              % (want, name, expect, "/".join(sorted(got)) or "-",
                 "OK" if ok else "⛔FAIL", line[:90]))
    assert sum(1 for _l, _n, _d, e in cases if e == "红") >= 4, "已知坏样本太少"
    print("✓ 通过：每条义务各有已知坏样本变红、已知好样本变绿"
          if bad == 0 else "⛔ 失败 %d 条" % bad)
    return 0 if bad == 0 else 1


def _files(a) -> list:
    if a.dir:
        return sorted(_glob.glob(os.path.join(a.dir, a.glob)))
    return a.files


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--dir", default="")
    ap.add_argument("--glob", dest="glob", default="*.json")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", action="store_true", help="输出机器可读结果")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    files = _files(a)
    if not files:
        print("⛔ 没有输入文件")
        return 3

    agg, n_red, n_grey = {}, 0, 0
    for p in files:
        try:
            doc = json.loads(open(p, encoding="utf-8").read())
        except Exception as e:
            agg[p] = [("灰", "SHAPE", "读不了：%s" % e)]
            n_grey += 1
            continue
        res = check_doc(p, doc)
        agg[p] = res
        n_red += sum(1 for lvl, _, _ in res if lvl == "红")
        n_grey += sum(1 for lvl, _, _ in res if lvl == "灰")

    if a.json:
        print(json.dumps(agg, ensure_ascii=False, indent=1))
    else:
        for p, res in agg.items():
            print("─" * 78)
            print(os.path.basename(p))
            for lvl, ob, msg in res:
                mark = {"红": "⛔", "绿": "✓", "灰": "？"}[lvl]
                print("   %s %-3s %s" % (mark, ob, msg))
        print("─" * 78)
        print("共 %d 件 · 红 %d 条 · 判不了 %d 条（⚠ 判不了 ⛔ 不等于通过）" % (len(files), n_red, n_grey))
    return 0 if n_red == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
