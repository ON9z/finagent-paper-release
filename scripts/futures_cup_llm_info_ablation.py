# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 第四次削减测试 —— ⚠ 堵上「信息集不同」这个更根本的混淆。

## 我发现的更深一层问题（⚠ 比"动作空间"更根本）

前三次对照里：**机械规则只看 2 个市场级数字**（`breadth`、`volrel`），
而 ⭐ **LLM 看的是完整的四档明细表**（每档的近5日/近20日/波动分位/持仓）。
⇒ ⛔ 所以「LLM 多 +0.06」可能是 **① 判断更好**，也可能是 **② 信息更多** ✓
⚠ 不堵这个，我前面所有"LLM 有增量"的说法都**站不住** ✓

## 本器做**两个**更严的对照（⚠ 都在训练段选，⛔ 留出段只看一次）

### 对照 A：**同等信息集**的机械规则
⭐ 让机械规则**也能读四档明细**（⚠ 用**可解释**的派生量：档间价差 / 同向性 / 离散度）
⇒ 网格从 16 扩到几十个组合，**在训练段选**，冻结后看留出段

### 对照 B：**信息受限**的 LLM
⭐ 给 LLM 一个**只含 3 个数字**的 prompt（⚠ 与机械规则的信息量相当）
⇒ ⚠ 若"信息受限的 LLM"**掉到机械水平** ⇒ ⭐ **增量来自信息**，⛔ 不来自判断 ✓
⇒ ⚠ 若它**仍高** ⇒ ⭐ **判断**确实有贡献 ✓

⚠ 两个对照都要**在训练段选**（prompt 版本 / 规则），⛔ 不许看留出段调 ✓
"""
from __future__ import annotations

import collections
import itertools
import json
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
import futures_cup_llm_regime as L                                    # noqa: E402

LOG = ROOT / "logs" / "futures_cup_llm_regime.jsonl"
LOG_B = ROOT / "logs" / "futures_cup_llm_limited.jsonl"


# ─────────────── 对照 A：同等信息集的机械规则 ───────────────
def band_feats(S, days, bench, k, idx_map):
    """⭐ 只用 k 之前的数据算四档派生量（⛔ 无前视）"""
    d = days[k]
    rows = []
    for sym, s in S.items():
        ds = [x for x in s if x[0] <= d]
        if len(ds) < 70 or ds[-1][0] != d:
            continue
        cl = [x[3] for x in ds]
        if not cl[-21] or not cl[-6]:
            continue
        rows.append(cl[-1] / cl[-21] - 1.0)
    if len(rows) < 20:
        return None
    rows.sort()
    q = max(1, len(rows) // 4)
    weak = sum(rows[:q]) / q
    strong = sum(rows[-q:]) / q
    allm = sum(rows) / len(rows)
    disp = (sum((x - allm) ** 2 for x in rows) / len(rows)) ** 0.5
    ds2 = [bench[x] for x in days[max(0, k - 60):k] if x in bench]
    breadth = sum(1 for x in ds2 if x > 0) / max(len(ds2), 1)
    return {"spread": strong - weak, "allm": allm, "disp": disp, "breadth": breadth}


def make_states_band(S, days, bench, lo, hi, rule, idx_map):
    """⚠ rule = (spread_min, allm_min, breadth_min) 三阈值 ⇒ trend"""
    s_min, a_min, b_min = rule
    out = {}
    for k in range(lo, hi):
        f = band_feats(S, days, bench, k, idx_map)
        if not f:
            out[days[k]] = "range"
            continue
        if f["spread"] >= s_min and f["allm"] >= a_min and f["breadth"] >= b_min:
            out[days[k]] = "trend"
        else:
            # ⚠ 其余沿用原两档判据（⚠ 保证只有 trend 那条是新变量）
            out[days[k]] = L.mechanical_state(days, bench, k)
    return out


# ─────────────── 对照 B：信息受限的 LLM ───────────────
SYS_B = """你是期货市场状态分类器。只输出一行 JSON，不要推理。
三选一：trend（趋势延续）· range（区间震荡）· stress（压力/普跌）。"""
TMPL_B = """匿名期货市场三个数字：上涨占比 {breadth}；相对波动 {volrel}；近60日累计 {mom}。
直接输出 JSON（不要推理）：{{"state":"trend|range|stress"}}"""


def ask_limited(payload: dict, key: str):
    import re
    import urllib.request
    body = {"model": "deepseek-flash",
            "messages": [{"role": "system", "content": SYS_B},
                         {"role": "user", "content": TMPL_B.format(**payload)}],
            "max_tokens": 4000}
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    if ch.get("finish_reason") != "stop":
        return None
    m = re.search(r"\{.*?\}", ch["message"].get("content") or "", re.S)
    if not m:
        return None
    try:
        st = str(json.loads(m.group(0)).get("state", "")).lower()
    except Exception:                                          # noqa: BLE001
        return None
    return st if st in ("trend", "range", "stress") else None


def main() -> int:
    S, days, sel_by, ret_by, bench = L.build()
    fams = L.BASE_FAMS + ["inv_" + f for f in L.BASE_FAMS]
    idx_map = {sym: i + 1 for i, sym in enumerate(sorted(S))}
    i_tr = next((i for i, d in enumerate(days) if d > "2024-06-30"), len(days))
    sample_tr = list(range(20, i_tr, 20))
    sample_ho = list(range(i_tr, len(days) - 1, 20))

    print("⭐ 第四次削减测试 —— ⚠ 堵「信息集不同」这个更根本的混淆")
    print("═" * 82)
    print("  训练段 %s→%s ｜ 留出段 %s→%s" % (days[0], days[i_tr - 1], days[i_tr], days[-1]))
    print()

    # ═══ 对照 A ═══
    print("  ── 对照 A：**同等信息集**的机械规则（⚠ 也能读四档明细）──")
    grid = list(itertools.product([0.0, 0.02, 0.04],          # spread 阈值
                                  [-0.02, 0.0, 0.02],          # allm 阈值
                                  [0.45, 0.50, 0.55]))         # breadth 阈值
    rows = []
    for rule in grid:
        st = make_states_band(S, days, bench, 0, i_tr, rule, idx_map)
        r = L.run(days, ret_by, sel_by, bench, 0, i_tr, st, fams, 20, 120, 3, 1.0)
        n_tr = sum(1 for k in sample_tr if st.get(days[k]) == "trend")
        rows.append((r["calmar"], rule, n_tr))
    rows.sort(reverse=True)
    for cal, rule, n_tr in rows[:4]:
        print("     训练 Calmar %+.2f  rule=(spread≥%.2f, allm≥%+.2f, breadth≥%.2f)  trend %d 次"
              % (cal, rule[0], rule[1], rule[2], n_tr))
    best_cal, best_rule, best_n = rows[0]
    stA = make_states_band(S, days, bench, i_tr, len(days), best_rule, idx_map)
    nA = sum(1 for k in sample_ho if stA.get(days[k]) == "trend")
    rA = L.run(days, ret_by, sel_by, bench, i_tr, len(days), stA, fams, 20, 120, 3, 1.0)
    print("     ⭐ 选中（训练段最优）：rule=(%.2f, %+.2f, %.2f) · 留出段 trend %d 次 ·"
          " 留出 Calmar **%+.2f**" % (best_rule[0], best_rule[1], best_rule[2], nA, rA["calmar"]))
    print()

    # ═══ 对照 B ═══
    print("  ── 对照 B：**信息受限**的 LLM（⚠ 只给 3 个数字，与机械信息量相当）──")
    env = {}
    try:
        import re
        env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                              (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    except Exception:                                          # noqa: BLE001
        pass
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    statesB: dict[str, str] = {}
    if LOG_B.exists():
        for line in LOG_B.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if r.get("state"):
                    statesB[r["date"]] = r["state"]
    todo_tr = [k for k in sample_tr if days[k] not in statesB]
    todo_ho = [k for k in sample_ho if days[k] not in statesB]
    print("     待调：训练段 %d 个 · 留出段 %d 个（⚠ 训练段也要调 ⇒ 同期对齐）"
          % (len(todo_tr), len(todo_ho)))
    if key and (todo_tr or todo_ho):
        LOG_B.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_B, "a", encoding="utf-8") as f:
            for k in todo_tr + todo_ho:
                ds = days[max(0, k - 60):k]
                bv = [bench[x] for x in ds if x in bench]
                if len(bv) < 20:
                    continue
                up = sum(1 for x in bv if x > 0) / len(bv)
                mu = sum(bv) / len(bv)
                sd = (sum((x - mu) ** 2 for x in bv) / (len(bv) - 1)) ** 0.5 or 1e-9
                allsd = []
                for j in range(max(0, k - 500), k, 60):
                    seg = [bench[x] for x in days[j:j + 60] if x in bench]
                    if len(seg) > 10:
                        m2 = sum(seg) / len(seg)
                        allsd.append((sum((x - m2) ** 2 for x in seg) / (len(seg) - 1)) ** 0.5)
                med = sorted(allsd)[len(allsd) // 2] if allsd else sd
                mom = 1.0
                for x in bv:
                    mom *= (1.0 + x)
                st = None
                try:
                    st = ask_limited({"breadth": round(up, 3),
                                      "volrel": round(sd / med if med else 1.0, 3),
                                      "mom": round(mom - 1.0, 4)}, key)
                except Exception as e:                         # noqa: BLE001
                    print("       ⚠ 调用失败 %s" % str(e)[:60])
                f.write(json.dumps({"date": days[k], "state": st}, ensure_ascii=False) + "\n")
                if st:
                    statesB[days[k]] = st
        print("     ✅ 有效 %d 个（训练 %d · 留出 %d）"
              % (len(statesB), sum(1 for k in sample_tr if days[k] in statesB),
                 sum(1 for k in sample_ho if days[k] in statesB)))
    rB = L.run(days, ret_by, sel_by, bench, i_tr, len(days), statesB, fams, 20, 120, 3, 1.0)
    nB = sum(1 for k in sample_ho if statesB.get(days[k]) == "trend")
    print("     ⭐ 信息受限 LLM：留出段 trend %d 次 · 留出 Calmar **%+.2f**" % (nB, rB["calmar"]))
    print()

    # ═══ 汇总 ═══
    llm_states = {}
    if LOG.exists():
        for line in LOG.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if r.get("llm_state"):
                    llm_states[r["date"]] = r["llm_state"]
    rFull = L.run(days, ret_by, sel_by, bench, i_tr, len(days), llm_states, fams, 20, 120, 3, 1.0)
    st2 = {days[k]: L.mechanical_state(days, bench, k) for k in range(i_tr, len(days))}
    r2 = L.run(days, ret_by, sel_by, bench, i_tr, len(days), st2, fams, 20, 120, 3, 1.0)

    print("  ═══ 留出段汇总（⚠ 全部在训练段选，⛔ 留出段只看一次）═══")
    print("     %-30s %10s %9s %8s" % ("判据", "年化", "回撤", "Calmar"))
    print("     " + "─" * 62)
    for lab, r in (("机械·两档（信息最少）", r2),
                   ("机械·三档（前次同等努力）", None),
                   ("⭐ 机械·三档（**同等信息集**）", rA),
                   ("⭐ LLM（信息受限：3 个数）", rB),
                   ("⭐ LLM（完整四档明细）", rFull)):
        if r is None:
            continue
        print("     %-30s %+9.2f%% %8.2f%% %+7.2f"
              % (lab, r["ann"] * 100, r["maxdd"] * 100, r["calmar"]))
    print()
    print("  ⭐⭐ 判据（⚠ 预注册 |Δ| < 0.05 视为相当）：")
    print("     ① 同等**信息集**的机械 vs 完整 LLM：Δ = %+.2f ⇒ %s"
          % (rFull["calmar"] - rA["calmar"],
             "⛔ **相当 ⇒ 增量来自信息，不来自判断**"
             if abs(rFull["calmar"] - rA["calmar"]) < 0.05 else
             "✅ **判断仍有增量**"))
    print("     ② 信息**受限**的 LLM vs 机械（同信息量）：Δ = %+.2f ⇒ %s"
          % (rB["calmar"] - r2["calmar"],
             "⛔ 相当 ⇒ 判断无增量" if abs(rB["calmar"] - r2["calmar"]) < 0.05
             else "✅ 判断有增量"))
    print()
    print("  ⚠ 三条边界：① prompt 版本只有 1~2 个（⛔ 不是「充分搜索」）")
    print("     ② 样本仅 %d 个决策点 ③ trend 触发次数未严格对齐"
          % len(sample_ho))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
