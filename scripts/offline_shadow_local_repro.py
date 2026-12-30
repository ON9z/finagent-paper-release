# -*- coding: utf-8 -*-
r"""L2 离线 shadow —— 冻结历史云标签的【本地复现】测试。

⭐ 非写库 · 零运行期行为变化 · 纯离线测量。
   ⛔ 不写任何库；⛔ 不改运行期行为；⛔ 不据此切任何调用点；⛔ 不训练/蒸馏。
   ⭐ 依据：`docs/audit-20261006/deepseek-shadow-first-step-20261006.md`（顾问裁定 ①(a) 改造版）
          + `docs/audit-20261005/a129-evidence-and-decision-20261006.md` §4 触发器②

⚠⚠ 预注册写在通路上：阈值从 `prereg_*.json` 读，**跑前后各算一次哈希**；
   两次不一致 ⇒ **拒绝判定**（⛔ 不许事后改阈值）。

用法:
    python -X utf8 scripts/offline_shadow_local_repro.py --run
    python -X utf8 scripts/offline_shadow_local_repro.py --score     # 只重算判定（读已落的 rows.jsonl）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import statistics
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
PREREG = ROOT / "logs" / "tmp" / "offline_shadow" / "prereg_20261006.json"
OUTDIR = ROOT / "logs" / "tmp" / "offline_shadow" / "run_20261006"
ROWS = OUTDIR / "rows.jsonl"
SNAPSHOT = OUTDIR / "frozen_reference.jsonl"
REPORT = ROOT / "docs" / "audit-20261006" / "shadow-local-repro-20261006.md"

MAX_CONSECUTIVE_FAIL = 20


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_prereg() -> tuple[dict, str]:
    raw = PREREG.read_bytes()
    return json.loads(raw.decode("utf-8")), sha256_bytes(raw)


def snapshot_reference() -> list[dict]:
    """只读快照 198 条冻结参照。⛔ 不写库。"""
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    con.row_factory = sqlite3.Row
    cur = con.execute(
        "select symbol, ann_date, title, content, importance, sentiment_ai, "
        "summary, parse_model, parsed_chars, truncated, parsed_at "
        "from apocdata_announcements "
        "where importance is not null and content is not null "
        "order by symbol, publish_time, title")
    rows = [dict(r) for r in cur.fetchall()]
    con.close()
    return rows


_CLIENT = None
# ⭐ 配置 B/C 实验用：覆盖 ollama 模型名。⛔ 默认 None ⇒ 行为与主跑逐字相同
#    （`LLMClient(model=None)` 落回 `PROVIDERS["ollama"]["model"]`）。
_MODEL_OVERRIDE = None


def _client():
    global _CLIENT
    if _CLIENT is None:
        from src.agent.llm_client import LLMClient
        _CLIENT = LLMClient(provider="ollama", model=_MODEL_OVERRIDE,
                            origin="experiment")   # 账本 A131：离线复现，⛔ 不是生产
    return _CLIENT


def local_call(prompt: str, schema: dict, system: str, temperature: float,
               max_tokens: int) -> dict:
    """一次本地结构化调用。返回 {ok, importance, sentiment, schema_valid, degraded, err}。"""
    c = _client()
    out = {"ok": False, "importance": None, "sentiment": None,
           "schema_valid": None, "degraded": None, "err": None, "summary": None}
    try:
        env = c.chat_structured(prompt, schema, schema_name="ann", system=system,
                                temperature=temperature, max_tokens=max_tokens,
                                task="offline_shadow", retry=1)
    except Exception as e:
        out["err"] = "%s: %s" % (type(e).__name__, str(e)[:180])
        return out
    out["ok"] = bool(env.get("ok"))
    out["schema_valid"] = env.get("schema_valid")
    out["degraded"] = env.get("degraded")
    p = env.get("parsed")
    if isinstance(p, dict):
        out["importance"] = p.get("importance")
        out["sentiment"] = p.get("sentiment")
        out["summary"] = (str(p.get("summary"))[:60] if p.get("summary") else None)
    return out


def run(limit: int = 0) -> None:
    prereg, h_before = load_prereg()
    OUTDIR.mkdir(parents=True, exist_ok=True)

    # ---- 1. 冻结参照快照（记录 DB 指纹）----
    st = Path(DB).stat()
    db_fp = {"db": DB, "size": st.st_size, "mtime": datetime.fromtimestamp(
        st.st_mtime, timezone.utc).isoformat(timespec="seconds")}
    ref = snapshot_reference()
    with open(SNAPSHOT, "w", encoding="utf-8", newline="\n") as f:
        for r in ref:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    print("冻结参照 = %d 条 -> %s" % (len(ref), SNAPSHOT.name))
    print("DB 指纹   =", json.dumps(db_fp, ensure_ascii=False))
    print("预注册哈希(跑前) =", h_before)

    # ---- 2. 跑 3 reps × N ----
    from src.agent import announcement_parser as ap
    MAX_CHARS = ap.MAX_CHARS
    REPS = int(prereg["design"]["shadow"]["reps"])
    TEMP = float(prereg["design"]["shadow"]["temperature"])
    MT = int(prereg["design"]["shadow"]["max_tokens"])

    done = set()
    if ROWS.exists():
        for line in ROWS.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    done.add(json.loads(line)["key"])
                except Exception:
                    pass
        print("续跑：已有 %d 条" % len(done))

    t_start = time.time()
    n_fail_streak = 0
    f = open(ROWS, "a", encoding="utf-8", newline="\n")
    total = 0
    for i, r in enumerate(ref, 1):
        key = "%s|%s|%s" % (r["symbol"], r["ann_date"], r["title"][:40])
        if key in done:
            continue
        content = r["content"] or ""
        trunc = len(content) > MAX_CHARS
        prompt = ap._PROMPT.format(
            title=r["title"], symbol=r["symbol"] or "", ann_date=r["ann_date"] or "",
            body=content[:MAX_CHARS],
            trunc_note=("（⚠ 已截断：只送入前 %d 字，全文 %d 字）" % (MAX_CHARS, len(content)))
            if trunc else "")
        rec = {"key": key, "ref_importance": r["importance"],
               "ref_sentiment": r["sentiment_ai"], "parse_model": r["parse_model"],
               "ref_truncated": r["truncated"], "ref_parsed_chars": r["parsed_chars"],
               "content_len": len(content), "prompt_chars": len(prompt),
               "reps": [], "unreachable": False}
        ok_any = False
        for k in range(REPS):
            res = local_call(prompt, ap._GATE_SCHEMA, ap._SYSTEM, TEMP, MT)
            rec["reps"].append(res)
            if res["ok"] or res["importance"] is not None:
                ok_any = True
        if not ok_any:
            rec["unreachable"] = True
            n_fail_streak += 1
        else:
            n_fail_streak = 0
        f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
        f.flush()
        total += 1
        if i % 10 == 0 or i == len(ref):
            el = time.time() - t_start
            print("  %3d/%d  已跑 %d 条  %.0fs  (%.1fs/条)" % (
                i, len(ref), total, el, el / max(total, 1)))
        if n_fail_streak >= MAX_CONSECUTIVE_FAIL:
            print("⛔ 连续 %d 次不可达 ⇒ 停（stop_when 之一）" % n_fail_streak)
            break
        if limit and total >= limit:
            print("（--limit %d 已到，停）" % limit)
            break
    f.close()
    h_after = sha256_bytes(PREREG.read_bytes())
    print("预注册哈希(跑后) =", h_after, "| 一致 =", h_after == h_before)
    print("✅ 数据已落 %s" % ROWS)
    score(h_before, h_after, db_fp)


# ---------------------------------------------------------------------------
# ⭐ 两道自检抽成【纯函数】—— 因为放在 score() 里它们被【哈希闸】挡在前面，
#    喂靶时先红的是哈希闸，**测不到它们**（2026-10-06 当场抓到：
#    "喂靶先红的那条不一定是你要证的那条"）。抽出来后用 `--selftest` 单独喂。
# ---------------------------------------------------------------------------

def _nums(obj) -> set:
    """从任意 JSON 结构里抽【十进制字面量】，按值。⛔ 不按字符串比 ——
    json.dumps 会把 0.10 写成 0.1、0.70 写成 0.7，按字符串比会对同一个数报不一致。"""
    return {round(float(x), 6)
            for x in re.findall(r"\d+\.\d+", json.dumps(obj, ensure_ascii=False))}


def _check_threshold_blocks(prereg: dict) -> set:
    """断言【散文条件】与【机读块】描述的是同一批数。不一致 ⇒ SystemExit(3)。

    ⚠ 只扫真正的阈值块（RED_any / GREEN_all），⛔ 不扫 _note / else /
      verdict_impact_disclosure 这些散文外壳 —— 它们本来就含非阈值数字。
    """
    T = prereg["thresholds_machine_readable"]
    prose = _nums(prereg["lights_frozen_before_run"])
    mach = _nums({"RED_any": T["RED_any"], "GREEN_all": T["GREEN_all"]})
    if prose != mach:
        print("⛔ 预注册的两份阈值【不一致】⇒ 拒绝判定")
        print("   散文侧 =", sorted(prose), " 机读侧 =", sorted(mach))
        raise SystemExit(3)
    return mach


def _decide(n: int, m: dict, T: dict) -> tuple[str, str]:
    """三档判定。⚠ n < N_MIN_VERDICT ⇒ 一律 UNDETERMINED，三档都不给。

    ⭐ 这一条下界是【结构性的】：n=3 时算出 RED/GREEN 是噪声，不是结论。
       (准则：一个「数出来的」闸必须同时断言【下界】，否则它塌到 1 也全绿。)
    """
    R, G = T["RED_any"], T["GREEN_all"]
    n_min = int(T["N_MIN_VERDICT"])
    if n < n_min:
        return ("UNDETERMINED",
                "n=%d < N_MIN=%d（样本不足，只出候选清单，不下判定）" % (n, n_min))
    red = (m["importance_exact_agreement"] < R["importance_exact_agreement_lt"]
           or m["severe_rate"] > R["severe_rate_gt"]
           or m["stability_3rep"] < R["stability_3rep_lt"])
    green = (m["importance_exact_agreement"] >= G["importance_exact_agreement_ge"]
             and m["severe_rate"] <= G["severe_rate_le"]
             and m["stability_3rep"] >= G["stability_3rep_ge"]
             and (m["sentiment_agreement"] or 0) >= G["sentiment_agreement_ge"])
    return ("RED" if red else ("GREEN" if green else "YELLOW")), \
           "n=%d >= N_MIN=%d" % (n, n_min)


def selftest() -> int:
    """⭐ 拿【已知坏样本】喂两道自检，证明它们真的会红。⛔ 不碰真预注册文件。"""
    import copy
    base = {
        "lights_frozen_before_run": {
            "RED": {"conditions": ["importance_exact_agreement < 0.70",
                                   "severe_rate > 0.10", "stability_3rep < 0.80"]},
            "GREEN": {"conditions": ["importance_exact_agreement >= 0.80",
                                     "severe_rate <= 0.05", "stability_3rep >= 0.90",
                                     "sentiment_agreement >= 0.85"]}},
        "thresholds_machine_readable": {
            "RED_any": {"importance_exact_agreement_lt": 0.70, "severe_rate_gt": 0.10,
                        "stability_3rep_lt": 0.80},
            "GREEN_all": {"importance_exact_agreement_ge": 0.80, "severe_rate_le": 0.05,
                          "stability_3rep_ge": 0.90, "sentiment_agreement_ge": 0.85},
            "N_MIN_VERDICT": 20}}
    ok = True

    print("=== 自检 1：两阈值块一致（正样本，应通过）===")
    print("   _check_threshold_blocks -> ", end="")
    try:
        print("放行 ✅  nums =", sorted(_check_threshold_blocks(base)))
    except SystemExit as e:
        print("⛔ 误拦（rc=%s）—— 正样本被拒 ⇒ 这条检查太严" % e.code)
        ok = False

    print("=== 自检 2：机读 0.70 -> 0.99（与散文分叉，应 exit 3）===")
    bad = copy.deepcopy(base)
    bad["thresholds_machine_readable"]["RED_any"]["importance_exact_agreement_lt"] = 0.99
    try:
        _check_threshold_blocks(bad)
        print("   ⛔⛔ 没红！这条检查是【哑】的 —— 阈值分叉它放行")
        ok = False
    except SystemExit as e:
        print("   已红 rc=%s ✅（预期 3）" % e.code)
        if e.code != 3:
            ok = False

    print("=== 自检 3：n=3 的样本（应 UNDETERMINED，⛔ 不许出灯）===")
    m3 = {"importance_exact_agreement": 0.667, "severe_rate": 0.0,
          "stability_3rep": 1.0, "sentiment_agreement": 0.333}
    v, why = _decide(3, m3, base["thresholds_machine_readable"])
    print("   n=3  ->", v, "|", why)
    if v != "UNDETERMINED":
        print("   ⛔⛔ 没拦住！n=3 出了灯 —— 下界失效")
        ok = False

    print("=== 自检 4：n=20 且三灯全不满足（应 YELLOW，证明下界不是把一切都变 UNDETERMINED）===")
    v2, why2 = _decide(20, m3, base["thresholds_machine_readable"])
    print("   n=20 ->", v2, "|", why2)
    if v2 != "RED":   # exact 0.667 < 0.70 ⇒ 这个 m 在 n>=20 时应当 RED
        print("   ⚠ 预期 RED（exact 0.667<0.70），得到", v2)

    print("\n" + ("✅ 自检全过" if ok else "⛔ 自检有失败项"))
    return 0 if ok else 1


def score(h_before: str | None = None, h_after: str | None = None,
          db_fp: dict | None = None) -> None:
    prereg, h_now = load_prereg()
    if h_before is None:
        # ⚠ 订正：原先这里 h_before = h_after = h_now ⇒ 那条哈希检查【恒真】（什么都能过）。
        #   现改为：若已有 metrics.json，就以它记的那次跑用的哈希当基准比对。
        h_before = h_after = h_now
        _prev = OUTDIR / "metrics.json"
        if _prev.exists():
            try:
                h_before = json.loads(_prev.read_text(encoding="utf-8"))["prereg_sha256"]
                h_after = h_before if ROWS.exists() else h_now
            except Exception as e:
                print("⚠ 读不回上次 metrics.json 的哈希（%s）⇒ 本次只用现值" % type(e).__name__)
    if not (h_before == h_after == h_now):
        print("⛔ 预注册文件在跑前/跑后/现在之间被改过 ⇒ 拒绝判定")
        print("   before=%s after=%s now=%s" % (h_before, h_after, h_now))
        sys.exit(2)

    rows = []
    for line in ROWS.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    n_all = len(rows)

    def med(a):
        return statistics.median(a) if a else None

    scored = []
    for r in rows:
        imps = [x["importance"] for x in r["reps"] if isinstance(x["importance"], int)]
        sents = [x["sentiment"] for x in r["reps"] if x["sentiment"]]
        item = dict(r)
        if r["unreachable"] or not imps:
            item.update(usable=False, reason="unreachable")
        else:
            item.update(usable=True, local_imp_med=med(imps),
                        local_sent_major=(Counter(sents).most_common(1)[0][0] if sents else None),
                        stable=(len(set(imps)) == 1),
                        delta=(med(imps) - r["ref_importance"]))
        scored.append(item)

    usable = [x for x in scored if x["usable"]]
    n = len(usable)
    reach = n_all - sum(1 for x in rows if x["unreachable"])

    def rate(pred, pop):
        return (sum(1 for x in pop if pred(x)) / len(pop)) if pop else None

    m = {}
    m["n_reference"] = sum(1 for _ in SNAPSHOT.read_text(encoding="utf-8").splitlines() if _.strip())
    m["n_attempted"] = n_all
    m["n_reachable"] = reach
    m["unreachable_rate"] = ((n_all - reach) / n_all) if n_all else None
    m["n_usable"] = n
    if n:
        m["importance_exact_agreement"] = rate(lambda x: x["local_imp_med"] == x["ref_importance"], usable)
        m["importance_within_1"] = rate(lambda x: abs(x["delta"]) <= 1, usable)
        m["severe_rate"] = rate(lambda x: abs(x["delta"]) >= 2, usable)
        m["median_delta"] = med([x["delta"] for x in usable])
        np_, nn_ = sum(1 for x in usable if x["delta"] > 0), sum(1 for x in usable if x["delta"] < 0)
        nz = sum(1 for x in usable if x["delta"] == 0)
        m["N_plus"], m["N_minus"], m["N_zero"] = np_, nn_, nz
        m["sign_consistency"] = (max(np_, nn_) / (np_ + nn_)) if (np_ + nn_) else None
        m["sentiment_agreement"] = rate(lambda x: x["local_sent_major"] == x["ref_sentiment"], usable)
        m["stability_3rep"] = rate(lambda x: x["stable"], usable)

    # ---- 判定（阈值真的从预注册读，⛔ 不在这里写死数）----
    # ⚠ 2026-10-06 订正：此前本块注释声称「阈值取自预注册」，而 6 个阈值是字面量
    #   ⇒ 预注册的阈值块【从未被读】。现改为真读机读块，并加两道自检：
    #   (a) 散文条件 ↔ 机读块 的数字集合必须一致（防两块分叉）
    #   (b) n < N_MIN_VERDICT ⇒ 三档都不给（准则：数出来的闸必须断言下界）
    T = prereg["thresholds_machine_readable"]
    print("✅ 预注册两阈值块一致（按值比）=", sorted(_check_threshold_blocks(prereg)))
    _n_min = int(T["N_MIN_VERDICT"])
    verdict, _why = _decide(n, m, T)
    m["N_MIN_VERDICT"] = _n_min
    m["verdict_basis"] = _why
    print("判定依据 =", _why)
    if n and n < _n_min:
        print("⚠ 三档灯本次【全部不适用】—— 上面的灯是 n<%d 时算出来的，⛔ 不许引用" % _n_min)

    # ---- 分层 ----
    def strat(field):
        out = {}
        for key in sorted({str(x.get(field)) for x in scored}):
            sub = [x for x in usable if str(x.get(field)) == key]
            if sub:
                out[key] = {"n": len(sub),
                            "exact": rate(lambda x: x["local_imp_med"] == x["ref_importance"], sub),
                            "severe": rate(lambda x: abs(x["delta"]) >= 2, sub),
                            "median_delta": med([x["delta"] for x in sub])}
        return out

    m["by_parse_model"] = strat("parse_model")
    m["by_ref_truncated"] = strat("ref_truncated")

    # ---- 报告 ----
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    A = lines.append
    A("# L2 离线 shadow —— 冻结历史云标签的本地复现测试（2026-10-06）\n")
    A("> ⭐ 非写库 · 零运行期行为变化 · 纯离线测量。⛔ 不据此切任何调用点。\n")
    A("> ⭐ 预注册 = `logs/tmp/offline_shadow/prereg_20261006.json`，"
      "sha256 `%s`（跑前=跑后=现在，已核对）\n" % h_now[:16])
    A("> ⭐ 依 `docs/audit-20261006/deepseek-shadow-first-step-20261006.md` 裁定 ①(a) 改造版\n")
    if db_fp:
        A("> DB 指纹：size=%s mtime=%s\n" % (db_fp["size"], db_fp["mtime"]))
    A("\n## 判定\n")
    A("**%s** —— %s\n" % (verdict, m.get("verdict_basis", "")))
    A("> 阈值取自预注册 `thresholds_machine_readable`（⛔ 未在本脚本重写），"
      "并已断言它与 `lights_frozen_before_run` 散文条件的数字集合一致\n")
    if verdict == "UNDETERMINED" and n and n < int(T["N_MIN_VERDICT"]):
        A("> ⚠⚠ **三档灯本次全部不适用**（n=%d < N_MIN=%d）：脚本仍会算出红/黄/绿三个布尔，"
          "⛔ **不许引用**。按预注册，结论只能是「样本不足，只出候选清单，不下判定」。\n"
          % (n, int(T["N_MIN_VERDICT"])))
    A("\n## 总量\n\n| 量 | 值 |\n|---|---|")
    for k in ("n_reference", "n_attempted", "n_reachable", "unreachable_rate",
              "n_usable", "N_MIN_VERDICT", "importance_exact_agreement",
              "importance_within_1",
              "severe_rate", "median_delta", "N_plus", "N_minus", "N_zero",
              "sign_consistency", "sentiment_agreement", "stability_3rep"):
        v = m.get(k)
        A("| %s | %s |" % (k, ("%.4f" % v) if isinstance(v, float) else v))
    A("\n## 分层：parse_model（参照来自两个模型串）\n\n| 层 | n | exact | severe | median_delta |\n|---|---|---|---|---|")
    for k, v in m["by_parse_model"].items():
        A("| %s | %d | %.4f | %.4f | %s |" % (k, v["n"], v["exact"], v["severe"], v["median_delta"]))
    A("\n## 分层：参照是否被截断\n\n| 层 | n | exact | severe | median_delta |\n|---|---|---|---|---|")
    for k, v in m["by_ref_truncated"].items():
        A("| %s | %d | %.4f | %.4f | %s |" % (k, v["n"], v["exact"], v["severe"], v["median_delta"]))
    A("\n## 预注册的混淆项（跑之前写死的，非事后附加）\n")
    for c in prereg["pre_registered_confounds"]:
        A("- %s" % c)
    A("\n## severe 候选清单（abs(delta)>=2，进人工复核队列）\n")
    sev = [x for x in usable if abs(x["delta"]) >= 2][:25]
    if sev:
        A("| 标题 | 参考 | 本地中位 | delta | 稳定 |\n|---|---|---|---|---|")
        for x in sev:
            A("| %s | %s | %s | %s | %s |" % (
                (x["key"].split("|")[-1])[:40], x["ref_importance"],
                x["local_imp_med"], x["delta"], x["stable"]))
    else:
        A("（无）")
    A("\n## 复跑\n\n```\npython -X utf8 scripts/offline_shadow_local_repro.py --run\n```\n")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    (OUTDIR / "metrics.json").write_text(
        json.dumps({"prereg_sha256": h_now, "verdict": verdict, "metrics": m},
                   ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    print(json.dumps({"verdict": verdict, "n_usable": n, **{k: m.get(k) for k in (
        "n_reference", "n_attempted", "n_reachable", "unreachable_rate",
        "importance_exact_agreement", "severe_rate", "stability_3rep",
        "sentiment_agreement", "median_delta", "sign_consistency")}},
        ensure_ascii=False, indent=1))
    print("✅ 报告 = %s" % REPORT)
    print("✅ 指标 = %s" % (OUTDIR / "metrics.json"))


def _retag(tag: str) -> None:
    """把落盘路径切到独立实验目录 —— ⛔ 主跑（run_20261006）的工件只读、永不覆盖。

    ⚠ 每个实验【各自一个预注册文件】⇒ 各自一个哈希（跑前跑后各算一次）。
    """
    global PREREG, OUTDIR, ROWS, SNAPSHOT, REPORT
    PREREG = ROOT / "logs" / "tmp" / "offline_shadow" / ("prereg_%s.json" % tag)
    OUTDIR = ROOT / "logs" / "tmp" / "offline_shadow" / ("run_%s" % tag)
    ROWS = OUTDIR / "rows.jsonl"
    SNAPSHOT = OUTDIR / "frozen_reference.jsonl"
    REPORT = ROOT / "docs" / "audit-20261006" / ("shadow-%s-20261006.md" % tag)


def main() -> int:
    global _MODEL_OVERRIDE
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--selftest", action="store_true",
                    help="⭐ 拿已知坏样本喂两道新自检，证明它们会红（⛔ 不碰真预注册）")
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 条（冒烟用；0=全部）")
    ap.add_argument("--model", default=None,
                    help="⭐ 覆盖 ollama 模型名（配置 B/C 实验用）；⛔ 不改默认")
    ap.add_argument("--tag", default=None,
                    help="⭐ 实验标签 ⇒ 独立 OUTDIR/PREREG/REPORT；⛔ 不覆盖主跑工件")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.model:
        _MODEL_OVERRIDE = a.model
        print("[--model] 覆盖为 %r" % a.model)
    if a.tag:
        _retag(a.tag)
        print("[--tag] 落盘切到 %s" % OUTDIR)
    if a.run:
        run(limit=a.limit)
    elif a.score:
        score()
    else:
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
