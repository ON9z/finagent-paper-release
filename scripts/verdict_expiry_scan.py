# -*- coding: utf-8 -*-
"""G-6 扫描件：判决有效期到了没有 —— **只报，不改任何判决**。

用户 2026-10-18 批准逐字：「所有因子判决加 12 个月有效期，到期重判」。
写入侧是 `factor_registry.record_verdict()` → `docs/verdict-expiry.jsonl`（append-only）。

═══ 它**不**做什么 ═══
⛔ 不自动重判、⛔ 不改 `state`、⛔ 不写库。到期只意味着「该重跑一次判决」。
⚠ 本仓的判决闸是用户签名的冻结件 ⇒ 「谁有权重判」不是本脚本能回答的。

═══ 三类 + 一类，⛔ 不许合并成一个数 ═══
  · `EXPIRED`    —— `expires_at < 今天`
  · `DUE_SOON`   —— `今天 <= expires_at <= 今天 + 90 天`
  · `ACTIVE`     —— 其余
  · `NO_RECORD`  —— **在登记簿里、但有效期日志里没有**（= 老判决，G-6 生效前落的）
    ⚠ 这一类**不是**「已过期」，也**不是**「已核过」—— 它是「本机制不管它」。
    ⚠ 必须与 EXPIRED 分开报：混在一起会让「老判决多」看起来像「大面积过期」。

用法：
  python -X utf8 scripts/verdict_expiry_scan.py
  python -X utf8 scripts/verdict_expiry_scan.py --selftest
  python -X utf8 scripts/verdict_expiry_scan.py --strict   # 有 EXPIRED ⇒ rc=1
  python -X utf8 scripts/verdict_expiry_scan.py --asof 2026-10-18

⚠ 2026-11-04 实测：`NO_RECORD` 那一轴要读 `src.agent.factor_registry`，**两个先决条件**：
  ① 仓根在 `sys.path` 上（旧版只写了上面那行用法 ⇒ `sys.path[0]` 是 `scripts/`
     ⇒ `ModuleNotFoundError: No module named 'src'`）—— **已在本件补上**；
  ② 解释器要**装了 pandas**（本仓 = Python **3.11**；3.14 会 `No module named 'pandas'`）。
  ⇒ 读不到时本件打「⚠ 读登记簿失败（…）⇒ 本项 NO_RECORD 不可判」，⛔ 那不是「没有老判决」。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from datetime import date, timedelta

ROOT = pathlib.Path(__file__).resolve().parent.parent
# ⚠ 按上面那行用法跑时 `sys.path[0]` 是 `scripts/`，⛔ 不是仓根 ⇒ `import src...` 直接失败，
#   而失败被下面 catch 成「本项 NO_RECORD 不可判」—— **看起来像正常降级**（准则：没跑 ≠ 通过）。
#   ⇒ 补仓根。⛔ 这不是新守卫，只是让原来写下的那行用法真的能跑。
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
DEFAULT_LOG = ROOT / "docs" / "verdict-expiry.jsonl"
SOON_DAYS = 90


def classify(asof: date, expires_at: date, soon_days: int = SOON_DAYS) -> str:
    """纯函数。⚠ 边界写死在两处：`<` 与 `<=`，⛔ 不要换着用。"""
    if expires_at < asof:
        return "EXPIRED"
    if expires_at <= asof + timedelta(days=soon_days):
        return "DUE_SOON"
    return "ACTIVE"


def load(log_path: pathlib.Path) -> tuple[dict[str, dict], int]:
    """读日志，**每个 factor 取最后一条**（append-only ⇒ 后写的覆盖前写的）。

    Returns: (latest_by_factor, n_bad_lines)
    """
    latest: dict[str, dict] = {}
    bad = 0
    if not log_path.exists():
        return latest, bad
    with log_path.open(encoding="utf-8") as f:
        for ln in f:
            if not ln.strip():
                continue
            try:
                rec = json.loads(ln)
                rec["_expires_at_date"] = date.fromisoformat(rec["expires_at"])
                rec["factor"]          # 缺字段即坏行
            except (json.JSONDecodeError, KeyError, ValueError):
                bad += 1
                continue
            latest[rec["factor"]] = rec
    return latest, bad


def _registry_factors() -> list[str]:
    """登记簿里的因子清单（⚠ 只读）。import 失败 ⇒ 返回空并**明说**，⛔ 不假装全覆盖。"""
    try:
        from src.agent import factor_registry as fr
        return sorted(fr.states().keys())
    except Exception as e:
        print(f"⚠ 读登记簿失败（{type(e).__name__}: {e}）⇒ 本项 NO_RECORD 不可判", flush=True)
        return []


def run(asof: date, log_path: pathlib.Path, strict: bool) -> int:
    latest, bad = load(log_path)
    rows = []
    for f, rec in latest.items():
        rows.append((f, rec["verdict"], rec["judged_on"], rec["expires_at"],
                     classify(asof, rec["_expires_at_date"])))
    rows.sort(key=lambda x: (x[4] != "EXPIRED", x[4] != "DUE_SOON", x[3]))

    print(f"as-of {asof.isoformat()} · 日志 {log_path.as_posix()} · 记录 {len(latest)} 个因子"
          f" · 坏行 {bad}")
    if not log_path.exists():
        print("⚠ 日志不存在 ⇒ 尚未有任何判决带有效期（G-6 只对新判决生效）")

    counts = {"EXPIRED": 0, "DUE_SOON": 0, "ACTIVE": 0}
    for f, vd, judged, exp, st in rows:
        counts[st] += 1
        if st != "ACTIVE":
            left = (date.fromisoformat(exp) - asof).days
            print(f"  [{st:8s}] {f:<24} verdict={vd:<7} judged={judged} expires={exp}"
                  f" ({left:+d} 天)")

    reg = _registry_factors()
    no_rec = [f for f in reg if f not in latest] if reg else []
    print(f"\n有有效期记录 {len(latest)} · EXPIRED {counts['EXPIRED']} · "
          f"DUE_SOON {counts['DUE_SOON']} · ACTIVE {counts['ACTIVE']}")
    if reg:
        print(f"登记簿 {len(reg)} 个因子 · 其中 NO_RECORD {len(no_rec)}（= G-6 生效前的老判决，"
              f"⛔ 不等于已过期、⛔ 也不等于已核过）")
    print("⛔ 本件不改任何判决；到期只表示「该重跑一次」——重判权限不在本脚本。")
    return 1 if (strict and counts["EXPIRED"]) else 0


def selftest() -> int:
    """两个方向都喂（准则 18）：既要有红，也要有不红。"""
    import tempfile
    asof = date(2026, 10, 18)
    cases = [
        (date(2026, 10, 17), "EXPIRED"),      # 昨天到期
        (date(2026, 10, 18), "DUE_SOON"),     # 今天到期（⚠ 不是 EXPIRED）
        (date(2027, 1, 15), "DUE_SOON"),      # 2026-10-18 + 89 天
        (date(2027, 1, 17), "ACTIVE"),        # + 91 天
        (date(2027, 10, 18), "ACTIVE"),
    ]
    bad = 0
    for exp, want in cases:
        got = classify(asof, exp)
        ok = got == want
        print(f"  [{'PASS' if ok else 'FAIL'}] expires={exp} ⇒ {got:9s} 期望 {want}")
        bad += 0 if ok else 1

    # 坏行与「最后一条覆盖」必须各自可测
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "log.jsonl"
        p.write_text("\n".join([
            json.dumps({"factor": "x", "verdict": "FAIL", "judged_on": "2025-01-01",
                        "expires_at": "2026-01-01", "state": "dead", "who": "t"}),
            "not json at all",
            json.dumps({"factor": "x", "verdict": "PASS", "judged_on": "2026-09-01",
                        "expires_at": "2027-09-01", "state": "observing", "who": "t"}),
        ]) + "\n", encoding="utf-8")
        latest, nbad = load(p)
        ok = (nbad == 1 and latest["x"]["verdict"] == "PASS"
              and classify(asof, latest["x"]["_expires_at_date"]) == "ACTIVE")
        print(f"  [{'PASS' if ok else 'FAIL'}] 坏行计数={nbad} · 同因子取最后一条 ⇒ "
              f"{latest.get('x', {}).get('verdict')} / {classify(asof, latest['x']['_expires_at_date']) if 'x' in latest else 'N/A'}")
        bad += 0 if ok else 1

    # 入口条件：日志不存在 ⇒ 空 + 0 坏行（⛔ 不是抛异常、也⛔ 不是全绿）
    with tempfile.TemporaryDirectory() as d:
        latest, nbad = load(pathlib.Path(d) / "missing.jsonl")
        ok = (latest == {} and nbad == 0)
        print(f"  [{'PASS' if ok else 'FAIL'}] 日志不存在 ⇒ 空表（⛔ 不是崩、也⛔ 不是通过）")
        bad += 0 if ok else 1

    total = len(cases) + 2
    print(f"SELFTEST {'PASS' if bad == 0 else 'FAIL'}（{total - bad}/{total}）")
    return 0 if bad == 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--asof", default=None)
    ap.add_argument("--log", default=None)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    asof = date.fromisoformat(a.asof) if a.asof else date.today()
    return run(asof, pathlib.Path(a.log) if a.log else DEFAULT_LOG, a.strict)


if __name__ == "__main__":
    sys.exit(main())
