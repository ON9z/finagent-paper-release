# -*- coding: utf-8 -*-
"""PEAD 残项收口 · **步 9 = 闭行审计**（顾问 Q4 第 9 步）。**只读、不拦、不接任何钩子。**

顾问计划的闭行硬门（逐字）：
  「若 D-5 对账残差非 0，或 Q3d 输出 not_computable，或任一 hash 变化但无新运行编号，
    则**不许闭行**。」
以及闭行判据：
  ① 五条缺陷一条未修（D-1/D-2/D-5/D-6/D-7）要么做完要么单独立项；
  ② 外部复核四项错位检查（Q3a/Q3b/Q3c/Q3d）全有完成或明确缺料。

⚠ 本脚本的 **rc 只表示「审计执行成功」**，⛔ **不表示「可闭行」**。
   verdict 写在产物 JSON 的 `closure_verdict` 里，由三个硬门条件**推导**（⛔ 不硬编码）。
   ⚠ 而「关格」本身**归用户**（授权边界：做事可、关记录不可）。

⚠ 输入来源（⛔ 不重复测量已有工件）：
   · 三个冻结件 + 报告 md 的基线 = docs/pead-residual-20261004/freeze-baseline.json
   · D-5 残差 = docs/pead-residual-20261004/check_d5_attribution.json 的 C_residual
   · 各项状态 = docs/pead-residual-20261004/residual-registry.json
   · Q3d 通路实测 = docs/pead-residual-20261004/q3d_probe_20261004.json（2026-10-04 现场跑）

用法:
    python -X utf8 scripts/pead_check_closure.py              # 审计
    python -X utf8 scripts/pead_check_closure.py --selftest   # 喂靶：证明 verdict 双向都会变
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "docs" / "pead-residual-20261004"
FREEZE = DIR / "freeze-baseline.json"
D5 = DIR / "check_d5_attribution.json"
REG = DIR / "residual-registry.json"
PROBE = DIR / "q3d_probe_20261004.json"
OUT = DIR / "check_closure_audit.json"

# 闭行判据 ① 的五条缺陷（逐字来自顾问计划；⛔ 不进登记表的不算）
DEFECT_IDS = ["D-1", "D-2", "D-5", "D-6", "D-7"]
# 闭行判据 ② 的四项外部复核
REVIEW_IDS = ["Q3a", "Q3b", "Q3c", "Q3d"]
# ①/② 里「算完成」的状态终值
DONE_STATES = {"done", "ruled_no_change", "ruled_no_impact"}
# ⚠ ② 的满足集合【比 ① 宽】—— 顾问计划 line 118 / line 222 逐字：「② 全有完成**或明确缺料**」
#   ⛔ 我第一版把 ① 的集合复用给 ② ⇒ Q3d 判红（假红）。判据 ①/② 的满足条件本来就不同。
SATISFIED_2 = DONE_STATES | {"not_computable"}
# ⚠ 而计划 line 105 逐字说「not_computable ⇒ 闭行判据②**未**满足」——**与 line 118/222 相反**。
#   ⭐ 本脚本【不选边】：两条都算进产物字段；终局 verdict 走 line 131 的硬门（与这个分歧无关）。

FAILS: list[str] = []


def check(name: str, got, want) -> None:
    ok = got == want
    print("  [%s] %-58s %s" % ("OK" if ok else "!!", name, got))
    if not ok:
        FAILS.append("%s: got=%r want=%r" % (name, got, want))


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def verdict(d5_residual, q3d_status, frozen_hashes_ok: bool) -> str:
    """闭行硬门（逐字）⇒ 三条件任一命中即 blocked。⛔ 别改成读常量。"""
    hits = []
    if d5_residual != 0:
        hits.append("D-5 残差非 0（=%s）" % d5_residual)
    if q3d_status == "not_computable":
        hits.append("Q3d = not_computable")
    if not frozen_hashes_ok:
        hits.append("冻结件 hash 变了且无新运行编号")
    return "closable" if not hits else "blocked", hits


def load(p: pathlib.Path):
    if not p.exists():
        print("⛔ 缺输入 %s" % p)
        sys.exit(2)
    return json.loads(p.read_text(encoding="utf-8"))


def selftest() -> int:
    """⭐ 喂靶：verdict 必须在【两个方向】上都变（否则它是恒真的）。"""
    print("=" * 78)
    print("S. --selftest：拿已知好/坏输入喂 verdict()，证明它不是恒真")
    print("=" * 78)
    cases = [
        ("Q3d=done · 残差 0 · hash 未变", 0, "done", True, "closable"),
        ("Q3d=not_computable（当前实况）", 0, "not_computable", True, "blocked"),
        ("D-5 残差 = 42", 42, "done", True, "blocked"),
        ("冻结件 hash 变了", 0, "done", False, "blocked"),
        ("三条件全命中", 42, "not_computable", False, "blocked"),
    ]
    bad = 0
    for name, r, q, h, want in cases:
        got, hits = verdict(r, q, h)
        ok = got == want
        bad += 0 if ok else 1
        print("  [%s] %-34s ⇒ %-9s %s" % ("OK" if ok else "!!", name, got,
                                           ("hits=%s" % hits) if hits else ""))
    print("\n  ⭐ 双向都变 = %s（closable 与 blocked 都出现过）" % (bad == 0))
    print("  ⭐ 若只出现 blocked ⇒ verdict 恒真 ⇒ 本审计无效")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    print("=" * 78)
    print("A. 四个 hash 现场复算（⛔ 不信记录，重算字节）")
    print("=" * 78)
    base = load(FREEZE)
    frozen_ok = True
    rows = {}
    for rel, spec in base["files"].items():
        b = (ROOT / rel).read_bytes()
        if spec["policy"] == "forbidden_to_touch":
            ok = (sha16(b) == spec["sha256_16"]) and (len(b) == spec["bytes"])
            frozen_ok &= ok
            print("  [%s] %-36s %s %7d  (policy=%s)"
                  % ("OK" if ok else "!!", rel, sha16(b), len(b), spec["policy"]))
            if not ok:
                FAILS.append("冻结件被动: %s" % rel)
        else:  # append_only ⇒ 只证【前缀未动】
            n = spec["bytes"]
            pre = sha16(b[:n])
            ok = (pre == spec["sha256_16"]) and (len(b) >= n)
            print("  [%s] %-36s 前缀sha=%s (%d→%d)  (policy=%s)"
                  % ("OK" if ok else "!!", rel, pre, n, len(b), spec["policy"]))
            if not ok:
                FAILS.append("append_only 文件的前缀被动: %s" % rel)
        rows[rel] = {"sha256_16": sha16(b), "bytes": len(b)}
    check("三个冻结件全未动（硬门条件③）", bool(frozen_ok), True)

    print("\n" + "=" * 78)
    print("B. 闭行判据 ① —— 五条缺陷是否都有落点")
    print("=" * 78)
    reg = load(REG)
    by_id = {it["id"]: it for it in reg["items"]}
    for i in DEFECT_IDS:
        it = by_id.get(i)
        st = it["status"] if it else "⛔ 不在登记表"
        print("  %-5s %-18s %s" % (i, st, "✓" if st in DONE_STATES else "✗"))
        if st not in DONE_STATES:
            FAILS.append("缺陷 %s 未完成: %s" % (i, st))
    c1 = all(by_id.get(i, {}).get("status") in DONE_STATES for i in DEFECT_IDS)
    check("① 五条缺陷全有完成落点", c1, True)

    print("\n" + "=" * 78)
    print("C. 闭行判据 ② —— 四项外部复核是否都有「完成 or 明确缺料」")
    print("=" * 78)
    for i in REVIEW_IDS:
        it = by_id.get(i)
        st = it["status"] if it else "⛔ 不在登记表"
        # ⚠ 明确缺料必须【带原因】才算数（顾问 line 105 逐字：「unknown 必须有缺料原因」）
        reason = (it or {}).get("note") or (it or {}).get("evidence") or ""
        flag = "✓" if st in DONE_STATES else ("✓缺料(带原因)" if (st == "not_computable" and reason)
                                              else "✗")
        print("  %-5s %-18s %s" % (i, st, flag))
        if st == "not_computable" and not reason:
            FAILS.append("② %s = not_computable 但【没写缺料原因】" % i)
    c2 = all(by_id.get(i, {}).get("status") in SATISFIED_2 for i in REVIEW_IDS)
    c2_by105 = all(by_id.get(i, {}).get("status") in DONE_STATES for i in REVIEW_IDS)
    check("② 四项全有「完成 或 明确缺料」（= 计划 line 118/222 口径）", c2, True)
    print("  ⚠ 顾问计划【两处相反】：line 118/222 说 ②=完成或明确缺料 ⇒ 本行判 %s；"
          "line 105 说 not_computable ⇒ ②未满足 ⇒ 该口径下判 %s" % (c2, c2_by105))
    print("  ⚠ 本脚本⛔不选边：两条都进产物；终局 verdict 走 line 131 硬门，与该分歧无关")
    q3d_status = by_id.get("Q3d", {}).get("status", "⛔ 缺")

    print("\n" + "=" * 78)
    print("D. Q3d 的实测依据（通路 × 粒度；⚠ 硬门条件②的输入）")
    print("=" * 78)
    pr = load(PROBE)
    routes = pr["routes"]
    print("  通路数 = %d" % len(routes))
    for r in routes:
        print("   %-28s n=%-6s 粒度=%-10s %s"
              % (r["id"], r.get("n"), r.get("granularity"), r["status"]))
    meas = [r for r in routes if r["status"] == "measured"]
    unver = [r for r in routes if r["status"] != "measured"]
    check("通路数 >= 5（下界断言，⛔ 防塌）", len(routes) >= 5, True)
    check("实测通路数 >= 4（下界断言）", len(meas) >= 4, True)
    # ⚠ 作用域限定（2026-10-04 · 顾问 `deepseek-pead-anchor-r249-20261004.md:117` 选【②】）：本断言覆盖的
    #   【只是本脚本读取的那组通路】(`PROBE["routes"]`)。原标签「实测通路【全部】只到日」是**无作用域的全称
    #   写法** ⇒ 全局已不成立（东财 `display_time` 带毫秒粒度，⚠ **刻意**放在 `routes` 键之外 ⇒ 原标签是
    #   **静默为真**，见 `q3d_probe_20261004.json` 的 `routes_addendum_20261004b`）。
    #   ⛔ 谓词与 rc **一字未动**；改【不变式】（= 把新通路写进 `routes`，选【①】）属判据问题 ⇒ 归用户。
    check("在本脚本读取的通路集合内，实测通路只到日",
          all(r["granularity"] == "date_only" for r in meas), True)
    print("  ⚠ 未核通路 = %s" % [r["id"] for r in unver])
    print("  ⚠ 规则路 = %s（%s）" % (pr["rule_route"]["status"], pr["rule_route"]["conclusion"]))
    # ⚠ 上两行读的是**基线键** `rule_route`，而它**已被订正**：`rule_route_addendum_20261004c`
    #   逐字写着「⛔ 订正本节原结论『规则前提未成立 ⇒ 方案 B 不可用』。一手规则【存在】且【支持】该命题」
    #   （源 = 上交所官方问答，引自律监管指南）。⇒ 若只印基线键，就是把**已作废的结论**当现状读。
    #   ⛔ 本块只【附加披露】：⛔ 不动基线键、⛔ 不动任何 check/FAILS/verdict/payload。
    #   ⚠ 是否**采纳规则口径**（⇒ Q3d 可算 ⇒ 硬门松动）属【改判据/关记录】⇒ **归用户**（顾问裁 (c)：维持 not_computable）。
    _addc = pr.get("rule_route_addendum_20261004c") or {}
    if _addc:
        print("     ⛔ 上一行【已被订正】：addendum status=%s · %s"
              % (_addc.get("status"), (_addc.get("finding") or "")[:60] + "…"))
        print("     ⚠ 成因：%s" % (_addc.get("flip_vs_prior") or "")[:80] + "…")
    print("  ⚠ 假独立说明 = %s" % pr["false_independence_note"][:60] + "…")

    print("\n" + "=" * 78)
    print("E. 硬门判定（三条件逐条；⛔ verdict 由 verdict() 推导）")
    print("=" * 78)
    d5 = load(D5)
    residual = d5["C_residual"]
    print("  条件① D-5 对账残差        = %s" % residual)
    print("  条件② Q3d 状态            = %s" % q3d_status)
    print("  条件③ 冻结件 hash 未变     = %s" % frozen_ok)
    v, hits = verdict(residual, q3d_status, frozen_ok)
    print("  ⇒ closure_verdict = %s" % v)
    for h in hits:
        print("     ⛔ 阻塞：%s" % h)

    payload = {
        "_script": "scripts/pead_check_closure.py",
        "_kind": "read_only_closure_audit",
        "_source_script_sha16": sha16(pathlib.Path(__file__).read_bytes()),
        "A_hashes": rows,
        "A_frozen_hashes_ok": bool(frozen_ok),
        "B_defect_status": {i: by_id.get(i, {}).get("status") for i in DEFECT_IDS},
        "B_criterion1_ok": bool(c1),
        "C_review_status": {i: by_id.get(i, {}).get("status") for i in REVIEW_IDS},
        "C_criterion2_ok_by_line118_222": bool(c2),
        "C_criterion2_ok_by_line105": bool(c2_by105),
        "C_criterion2_conflict": ("顾问计划 line 118/222（②=完成或明确缺料）与 line 105"
                                  "（not_computable ⇒ ②未满足）相反；⛔ 本脚本不选边"),
        "D_q3d_routes": [{"id": r["id"], "n": r.get("n"), "granularity": r.get("granularity"),
                          "status": r["status"]} for r in routes],
        "D_q3d_rule_route": pr["rule_route"]["status"],
        "D_q3d_conclusion": pr["conclusion"],
        "E_d5_residual": residual,
        "E_q3d_status": q3d_status,
        "closure_verdict": v,
        "closure_blocked_by": hits,
        "checks_failed": FAILS,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n  产物: %s" % OUT)
    print("\n%s" % ("✅ 审计执行成功 · rc=0（⚠ 不代表可闭行：verdict=%s）" % v
                    if not FAILS else "⛔ 审计判据失败: %s" % FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    raise SystemExit(main())
