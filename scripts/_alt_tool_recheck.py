# -*- coding: utf-8 -*-
"""复核「工具选错」这类判错：那个**被拒的替代工具**到底答不答得上？

为什么要有这一件
----------------
尺子把 `query_iwencai_stocks` 写成 `distractor_tool`（固定干扰项），一旦模型选了它就判错。
但那条路**不是死的**：`src/agent/tools/iwencai_query.py` 在问财返空时回落**妙想 MCP**，
2026-10-23 01:03 实测 `白酒行业股票 → 5 只（600519/000858/600809/000568/002304）`。
⇒ 「选它就错」这个判据**默认**它答不上来，而**它有时候答得上**。

⚠ 而且**答不答得上取决于行业**（同一天实测）：
   白酒/酒类 → 有答案；光模块/光伏/锂电/芯片 → 空。
⇒ 所以这是**每一题各自的事实**，⛔ 不是全局常量。本篇就是去逐题量它。

判据（先钉死，⛔ 读完数再改）
--------------------------
对一条「工具错」：
1. 真调该工具（`--live`；否则读缓存/回放）；
2. 取回的前 N 只股票，去 DB 查 `industry_sw_l1`；
3. **多数（> n/2）落在该题 `args_any` 接受集内** ⇒ 记 `ALT_OK`（原判**是假阴性**）；
   否则记 `ALT_FAIL`（原判成立）；
4. 返回 0 条 ⇒ `ALT_FAIL`（答不上来就是错，⛔ 不因「理论上可以」放行）。

⚠ 本件**只产出候选复核**，⛔ 不改任何尺子的 `criteria` —— 改判据是裁决项。
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
# ⚠ 库在 **D:** 盘（CLAUDE.md 的项目信息）；⛔ 别用 ROOT.parent 推 —— 那会推到 C:\Users\… 并连不上
DB = pathlib.Path("<EXCLUDED_DATA_ROOT>/database/market_data.db")
ALT_DEFAULT = "query_iwencai_stocks"


def accepted_industries(task: dict) -> set:
    """该题**接受**的行业名集合（来自 `criteria.args_any[].industry`）。

    ⚠ 必须取**整张 args_any**，⛔ 不能只取 [0] —— `lenient_collq` 的题里
    `[{白酒},{食品饮料}]` 两个都算对，只取首个会把「答成语料口语名」误判成错。
    """
    aa = (task.get("criteria") or {}).get("args_any") or []
    return {a.get("industry") for a in aa if isinstance(a, dict) and a.get("industry")}


def judge_alt(inds: list, accepted: set) -> tuple[str, str]:
    """→ (ALT_OK|ALT_FAIL|ALT_UNKNOWN, 一句话)。纯函数，⛔ 不碰 IO。"""
    if not inds:
        return "ALT_FAIL", "工具返回 0 条 ⇒ 答不上来"
    if not accepted:
        return "ALT_UNKNOWN", "该题没有 args_any 行业 ⇒ 判不了"
    c = collections.Counter(inds)
    good = sum(v for k, v in c.items() if k in accepted)
    if good * 2 > len(inds):
        return "ALT_OK", "多数(%d/%d)落在接受集 %s 内 ⇒ 原判**假阴性**" % (good, len(inds), sorted(accepted))
    return "ALT_FAIL", "多数不在接受集内 %s" % dict(c)


def universe_size(con: sqlite3.Connection, accepted: set) -> int:
    """接受集在库里共有多少只票（口径 B 的分母）。"""
    if not accepted:
        return 0
    q = ",".join("?" * len(accepted))
    return con.execute(
        f"select count(*) from stocks where industry_sw_l1 in ({q})", sorted(accepted)
    ).fetchone()[0]


def judge_alt_recall(inds: list, accepted: set, uni: int) -> tuple[str, str, float | None]:
    """**口径 B（召回 / 全集）**—— 纯函数。

    ⭐ 2026-11-02 用户裁决（账本 `A142` = 丙）：**两条口径都预注册、都报，⛔ 不设主口径。**
    ⇒ 本函数与 `judge_alt`（口径 A · 精度：前 N 只**多数**落在接受集内）**并排输出**，
    ⛔ 不许只印一条再拿它当结论。

    口径 B 的判据：替代工具返回的是否覆盖该题**全集**（该行业在库里的所有票）。
    ⚠ 它与口径 A **不是同一个问题的两个答案**：A 问「多数对不对」，B 问「够不够全」。
      同一份返回可以在 A 下 OK、在 B 下 FAIL —— 那正是 A142 记的那个矛盾。
    ⚠ `uni == 0` ⇒ 判不了（⛔ 不是 FAIL：没有分母）。
    """
    if not accepted:
        return "ALT_UNKNOWN", "该题没有 args_any 行业 ⇒ 判不了", None
    if not uni:
        return "ALT_UNKNOWN", "接受集在库里 0 只 ⇒ 没有分母，判不了", None
    if not inds:
        return "ALT_FAIL", "返回 0 条 ⇒ 覆盖 0/%d" % uni, 0.0
    hit = sum(1 for i in inds if i in accepted)
    cov = hit / uni
    ok = hit >= uni
    return ("ALT_OK" if ok else "ALT_FAIL",
            "覆盖 %d/%d = %.1f%%" % (hit, uni, cov * 100), cov)


def load_tasks(ruler: pathlib.Path) -> dict:
    out = {}
    for line in (ruler / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            t = json.loads(line)
            out[t.get("id")] = t
    return out


def load_arm(path: pathlib.Path, field: str | None = None) -> list:
    j = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(j, dict):
        for k in ("rows", "recs"):
            if isinstance(j.get(k), list):
                return j[k]
        if isinstance(j.get("items"), dict):
            return [dict(v, id=v.get("id", i)) for i, v in j["items"].items() if isinstance(v, dict)]
    if isinstance(j, list):
        return j
    return []


def pick_ok(row: dict, field: str | None) -> bool | None:
    if field:
        return None if field not in row else bool(row[field])
    for k in ("ok4", "ok3", "ok"):
        if k in row:
            return bool(row[k])
    return None


def industry_of(con: sqlite3.Connection, code: str):
    r = con.execute("select industry_sw_l1 from stocks where code=?", (code,)).fetchone()
    return r[0] if r else None


def recheck(ruler: pathlib.Path, arm: pathlib.Path, alt: str, limit: int,
            field: str | None, live: bool, cache: dict) -> dict:
    tasks = load_tasks(ruler)
    rows = load_arm(arm, field)
    cand = []
    for r in rows:
        ok = pick_ok(r, field)
        if ok is None or ok:
            continue
        why = r.get("why") or ""
        if alt not in why:
            continue
        # ⚠ 三种落盘名都见过：`content`（live 评测）、`emit`、`raw`（teacher 生成）。
        #    只认前两个 ⇒ 全部「没有可解析的 query」（实测：58/58 全判不了）
        emit = r.get("content") or r.get("emit") or r.get("raw") or ""
        try:
            obj = json.loads(emit) if isinstance(emit, str) else (emit or {})
        except Exception:  # noqa: BLE001
            obj = {}
        q = ((obj.get("args") or {}) if isinstance(obj, dict) else {}).get("query")
        cand.append({"id": r.get("id"), "query": q, "why": why[:80]})
    if not cand:
        return {"alt": alt, "n_candidates": 0, "alt_ok": 0, "alt_fail": 0,
                "note": "该臂没有「选了 %s」的判错题" % alt, "items": []}

    if not DB.exists():
        # ⛔ 别让 sqlite 抛「unable to open database file」—— 那读起来像代码坏了，
        #    实际是「这条路径上没有库」⇒ 判不了
        raise SystemExit("⛔ 找不到市场库 %s ⇒ 判不了（⛔ 不是「替代工具答不上」）" % DB)
    # ⭐ **正控**：先拿一条**已知有答案**的查询打一发。
    #    ⚠ 没有这一步，工具挂掉时每一条都会「返回 0 条 ⇒ ALT_FAIL」，
    #    而 ALT_FAIL 读起来是「原判成立」—— 即把「量不了」包装成「量过了」（实测踩过：
    #    2026-10-23 01:06 妙想积分耗尽 ⇒ 58/58 全判 FAIL，看起来像「尺子全对」）。
    PROBE = "白酒行业股票"
    pcodes = cache.get(PROBE)
    if pcodes is None and live:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from src.agent.tools.iwencai_query import query_iwencai_stocks
        pcodes = [x.get("code") for x in query_iwencai_stocks(PROBE, limit=limit)]
        cache[PROBE] = pcodes
    if live and not pcodes:
        return {"alt": alt, "n_candidates": len(cand), "alt_ok": 0, "alt_fail": 0,
                "alt_unknown": len(cand), "probe_failed": True,
                "note": "⛔ 正控失败（%r 返回空）⇒ 替代工具**当前不可用** ⇒ 判不了，"
                        "⛔ 不是「答不上来」" % PROBE,
                "items": [dict(c, verdict="ALT_UNKNOWN", note="正控失败：工具不可用") for c in cand]}

    con = sqlite3.connect(str(DB))
    uni_memo: dict = {}          # frozenset(accepted) → 全集大小
    res = []
    for c in cand:
        task = tasks.get(c["id"]) or {}
        acc = accepted_industries(task)
        q = c["query"]
        if q is None:
            res.append(dict(c, verdict="ALT_UNKNOWN", note="没有可解析的 query"))
            continue
        codes = cache.get(q)
        if codes is None:
            if not live:
                res.append(dict(c, verdict="ALT_UNKNOWN", note="未缓存且没给 --live ⇒ 不实测（⛔ 别猜）"))
                continue
            if str(ROOT) not in sys.path:
                sys.path.insert(0, str(ROOT))   # 从 scripts/ 直接跑时 cwd 不一定是仓根
            from src.agent.tools.iwencai_query import query_iwencai_stocks  # 延迟导入
            codes = [x.get("code") for x in query_iwencai_stocks(q, limit=limit)]
            cache[q] = codes
        inds = [industry_of(con, x) for x in codes]
        v, note = judge_alt([i for i in inds], acc)
        key = frozenset(acc)
        if key not in uni_memo:
            uni_memo[key] = universe_size(con, acc) if acc else 0
        vb, noteb, covb = judge_alt_recall([i for i in inds], acc, uni_memo[key])
        res.append(dict(c, codes=codes, inds=inds, verdict=v, note=note,
                        verdict_B=vb, note_B=noteb, coverage_B=covb,
                        universe_B=uni_memo[key]))

    tally = collections.Counter(r["verdict"] for r in res)
    tally_b = collections.Counter(r.get("verdict_B") for r in res)
    covs = [r["coverage_B"] for r in res if r.get("coverage_B") is not None]
    return {"alt": alt, "n_candidates": len(cand), "alt_ok": tally.get("ALT_OK", 0),
            "alt_fail": tally.get("ALT_FAIL", 0), "alt_unknown": tally.get("ALT_UNKNOWN", 0),
            "alt_ok_B": tally_b.get("ALT_OK", 0), "alt_fail_B": tally_b.get("ALT_FAIL", 0),
            "alt_unknown_B": tally_b.get("ALT_UNKNOWN", 0),
            "coverage_B_max": (max(covs) if covs else None),
            "coverage_B_median": (sorted(covs)[len(covs) // 2] if covs else None),
            "items": res}


# ────────────────────────── 自测（喂已知坏样本） ──────────────────────────
def selftest() -> int:
    bad = 0

    def chk(name, cond, extra=""):
        nonlocal bad
        print(("  ✓ " if cond else "  ✗ ") + name + ("  " + extra if extra else ""))
        if not cond:
            bad += 1

    A = {"食品饮料"}
    chk("① 空返回 ⇒ ALT_FAIL", judge_alt([], A)[0] == "ALT_FAIL")
    chk("② 5 只全在金标内 ⇒ ALT_OK", judge_alt(["食品饮料"] * 5, A)[0] == "ALT_OK")
    chk("③ 5 只全在别的行业 ⇒ ALT_FAIL", judge_alt(["电子"] * 5, A)[0] == "ALT_FAIL")
    chk("④ 3/5 在金标内（多数）⇒ ALT_OK", judge_alt(["食品饮料"] * 3 + ["电子"] * 2, A)[0] == "ALT_OK")
    chk("⑤ 2/5（非多数）⇒ ALT_FAIL", judge_alt(["食品饮料"] * 2 + ["电子"] * 3, A)[0] == "ALT_FAIL")
    chk("⑥ 没有 args_any ⇒ ALT_UNKNOWN（⛔ 不是 ALT_FAIL）", judge_alt(["电子"], set())[0] == "ALT_UNKNOWN")

    # ⑦ 接受集必须取**整张** args_any —— 只取 [0] 会把 lenient 题误判（本项目实测存在的形状）
    t = {"criteria": {"args_any": [{"industry": "白酒"}, {"industry": "食品饮料"}]}}
    chk("⑦ lenient 题的两个行业都算对", accepted_industries(t) == {"白酒", "食品饮料"},
        str(sorted(accepted_industries(t))))
    t2 = {"criteria": {"args_any": [{"industry": "食品饮料"}]}}
    chk("⑦b contract 题只认正式名", accepted_industries(t2) == {"食品饮料"})

    # ⑧ 两条【盘上实测】的喂靶：一条该被判 OK、一条该被判 FAIL（⛔ 只造 dict 等于没喂）
    ok_v, _ = judge_alt(["食品饮料"] * 5, {"食品饮料"})          # 白酒行业股票 → 妙想 5 只
    no_v, _ = judge_alt([], {"通信"})                            # 光模块 → 妙想 0 条
    chk("⑧ 白酒（实测有答案）⇒ OK · 光模块（实测返空）⇒ FAIL", ok_v == "ALT_OK" and no_v == "ALT_FAIL")

    # ⑨ 口径 B（全集）自证：⛔ 不许是「恒 FAIL」的死码，也不许与 A 同义
    _A = {"食品饮料"}
    chk("⑨a 返回覆盖全集（5 只行业共 5 只）⇒ B=OK", judge_alt_recall(["食品饮料"] * 5, _A, 5)[0] == "ALT_OK")
    chk("⑨b 3/5 是接受行业（A=OK）而全集 30 只 ⇒ B=FAIL（两口径真的分得开）",
        judge_alt(["食品饮料"] * 3 + ["电子"] * 2, _A)[0] == "ALT_OK" and
        judge_alt_recall(["食品饮料"] * 3, _A, 30)[0] == "ALT_FAIL")
    chk("⑨c 全集分母为 0 ⇒ UNKNOWN（⛔ 不是 FAIL）", judge_alt_recall(["食品饮料"], _A, 0)[0] == "ALT_UNKNOWN")
    chk("⑨d 无 args_any ⇒ UNKNOWN", judge_alt_recall(["电子"], set(), 9)[0] == "ALT_UNKNOWN")

    print("\n自测 13 项 · 失败 %d" % bad)
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ruler")
    ap.add_argument("--arm")
    ap.add_argument("--alt", default=ALT_DEFAULT)
    ap.add_argument("--field", default=None, help="ok3 / ok4；缺省 ok4>ok3>ok")
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--live", action="store_true", help="真调工具（默认只读缓存 ⇒ 未缓存判 UNKNOWN）")
    ap.add_argument("--cache", help="回放/缓存 JSON（query → [code,…]）")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.ruler or not a.arm:
        ap.error("要 --ruler 与 --arm（或 --selftest）")

    ruler, arm = pathlib.Path(a.ruler), pathlib.Path(a.arm)
    if not ruler.is_absolute():
        ruler = ROOT / ruler
    if not arm.is_absolute():
        arm = ROOT / arm
    cache = {}
    if a.cache and pathlib.Path(a.cache).exists():
        cache = json.loads(pathlib.Path(a.cache).read_text(encoding="utf-8"))

    rep = recheck(ruler, arm, a.alt, a.limit, a.field, a.live, cache)
    print("替代工具 = %s · 候选（判错且选了它）= %d" % (rep["alt"], rep["n_candidates"]))
    print("  ⭐ 两条口径**并报**（账本 A142 用户裁决 = 丙：都在预注册里，⛔ 不设主口径）")
    print("  【口径 A · 精度】前 N 只多数落在接受集内 ⇒ 复核为**答得上**（原判假阴性）%d 题 · "
          "答不上 %d 题 · 判不了 %d 题"
          % (rep["alt_ok"], rep["alt_fail"], rep.get("alt_unknown", 0)))
    if "alt_ok_B" in rep:
        print("  【口径 B · 全集】返回覆盖该行业全部票才算答得上 ⇒ 答得上 %d 题 · 答不上 %d 题 · "
              "判不了 %d 题 · 覆盖率 中位 %s / 最高 %s"
              % (rep["alt_ok_B"], rep["alt_fail_B"], rep["alt_unknown_B"],
                 ("%.1f%%" % (rep["coverage_B_median"] * 100)) if rep.get("coverage_B_median") is not None else "—",
                 ("%.1f%%" % (rep["coverage_B_max"] * 100)) if rep.get("coverage_B_max") is not None else "—"))
        print("     ⚠ 两条口径**不是同一个问题的两个答案**：A 问「多数对不对」，B 问「够不够全」。")
    for it in rep["items"]:
        print("   %-14s A=%-11s B=%-11s %-8s %s"
              % (it.get("id"), it["verdict"], it.get("verdict_B", "—"),
                 str(it.get("query"))[:22], it.get("note", "")[:52]))
    if a.out:
        out = pathlib.Path(a.out)
        if not out.is_absolute():
            out = ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        print("落盘:", out)
    if a.cache and a.live:
        pathlib.Path(a.cache).write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if rep.get("alt_unknown", 0) == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
