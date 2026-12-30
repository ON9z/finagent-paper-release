# -*- coding: utf-8 -*-
"""⭐⭐ 匿名化事实 → LLM 状态判断 → ⚠ 一次性留出段评价（⛔ 不改 prompt 再测）。

## 严格按 `docs/futures-cup-llm-design-20261007.md` 的四条纪律实现
1. ⛔ **LLM 不做信号** —— 只做**状态标签**，⚠ 且只在**三档**里选
2. ⛔ **评价一次性** —— 判据**预先注册在此文件里**，⛔ 跑完不改 prompt 再测
3. ⭐⭐ **匿名化**（⚠ 防"LLM 记得这段历史"）：⛔ 不给日期、⛔ 不给品种名、⭐ 数值用相对量纲
4. ⭐ **经验落盘** —— 每次判断写 jsonl（含 prompt 版本），⚠ 20 交易日后可回填结果

## ⭐ 预注册判据（⚠ 写死，⛔ 测完不改）
- **LLM 的状态标签** ∈ {`trend`, `range`, `stress`}（⚠ 三档，⛔ 不让它自由发挥）
- **姿态映射**（⛔ 也写死，⚠ 不让 LLM 给手数/价格）：
  - `trend`  ⇒ 用 `perf` 权重（追强）
  - `range`  ⇒ 用 `invvol` 权重（风险平价）
  - `stress` ⇒ **杠杆 × 0.5**（⚠ 降险，⛔ 不清仓）
- **机械基线**（⭐ 同一天同一套族收益，只换状态判据）：
  - 机械版：近 60 日基准波动 > 过去 ~500 日的**中位** ⇒ `stress`，否则 `range`
- ⭐ **胜负判据**：留出段 **Calmar**（⚠ 与前面所有实验同一把尺子）
  ⇒ LLM **Calmar > 机械 Calmar + 0.10** 才算"有增量"（⚠ 阈值预先写死）

## 用法
    python -X utf8 scripts/futures_cup_llm_regime.py --dry-run     # ⭐ 只看事实表，不调 API
    python -X utf8 scripts/futures_cup_llm_regime.py              # 真调（⚠ 花 API 额度）
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import pathlib
import re
import sqlite3
import sys
import urllib.request
from collections import defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
GAPS = ROOT / "logs" / "futures_cup_gap_flags.csv"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
LOG = ROOT / "logs" / "futures_cup_llm_regime.jsonl"
BASE_FAMS = ["mom_12_1", "mom_3_1", "rev_5", "oi_chg", "vol_z", "atr_pct", "brk_20"]
PROMPT_VERSION = "v1-20261007"          # ⚠ 改动即新实验，⛔ 不与本次混算

SYSTEM = """你是一个期货市场的状态分类器。只输出一行 JSON，不要任何推理过程、不要解释。
可选状态（三选一）：trend（趋势延续）· range（区间震荡）· stress（压力/普跌）。
判断只依据给你的数字。你必须直接给出 JSON，不要写思考步骤。"""

USER_TMPL = """匿名期货市场统计（已去日期与品种名）。字段：近5日/近20日涨跌幅、波动分位(0~1)、
持仓量5日变化率；市场级为上涨占比与离散度。

T-0：
{payload}

直接输出 JSON（不要推理，不要多余文字）：
{{"state":"trend|range|stress","conf":0.0-1.0,"why":"<=20字"}}"""


def build():
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    gaps: dict[str, set] = {}
    if GAPS.exists():
        for r in csv.DictReader(open(GAPS, encoding="utf-8")):
            gaps.setdefault(r["symbol"], set()).add(r["trade_date"])
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, high, low, close, volume, close_oi "
        "FROM futures_daily WHERE trade_date>='2019-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = {}
    for sym, d, hi, lo, cl, vol, oi in rows:
        if cl is None or sym.lower() in deny:
            continue
        S.setdefault(sym, []).append((d, hi, lo, cl, vol, oi))

    # 族收益（⚠ 与先前实验同一口径：日频、取前 5、等权、吃次日）
    fwd: dict[tuple, float] = {}
    for sym, s in S.items():
        for i in range(len(s) - 1):
            c0, c1 = s[i][3], s[i + 1][3]
            if c0 and c1:
                fwd[(sym, s[i][0])] = c1 / c0 - 1.0
    fams = BASE_FAMS + ["inv_" + f for f in BASE_FAMS]
    sel_by: dict[str, dict[str, tuple]] = {f: {} for f in fams}
    ret_by: dict[str, dict[str, float]] = {f: {} for f in fams}
    # ⚠⚠ 2026-10-07 自查修掉的一个 bug（照实记）：
    #   第一版把 `tmp` 写在**品种循环内部** ⇒ 每个品种的「当日集合」只有**它自己**一个成员
    #   ⇒ 下面 `len(l2) < 8` 的闸把**所有**日都跳过 ⇒ 实测 `days = 0`、各族 0 天 ✓
    #   ⭐ 正解：`tmp` **跨品种累积**（⚠ 横截面本来就要跨品种才算）✓
    tmp: dict[str, list] = defaultdict(list)
    for sym, s in S.items():
        if len(s) < 260:
            continue
        cl = [x[3] for x in s]
        hi = [x[1] for x in s]
        vol = [x[4] for x in s]
        oi = [x[5] for x in s]
        trs = []
        for i, x in enumerate(s):
            h, l, c = x[1], x[2], x[3]
            trs.append(abs(h - l) if (h is not None and l is not None)
                       else (abs(c - cl[i - 1]) if i else 0.0))
        for i in range(260, len(s) - 1):
            d = s[i][0]
            if d in gaps.get(sym, set()):
                continue
            atr = sum(trs[i - 19:i + 1]) / 20.0 / cl[i] if cl[i] else 0.0
            v20 = [v for v in vol[i - 20:i] if v]
            vz = ((vol[i] - sum(v20) / len(v20)) / (sorted(v20)[len(v20) // 2] or 1)
                  if vol[i] and v20 else 0.0)
            base = {
                "mom_12_1": cl[i] / cl[i - 252] - 1.0 if cl[i - 252] else 0.0,
                "mom_3_1": cl[i - 21] / cl[i - 63] - 1.0 if cl[i - 63] else 0.0,
                "rev_5": -(cl[i] / cl[i - 5] - 1.0) if cl[i - 5] else 0.0,
                "oi_chg": (oi[i] / oi[i - 5] - 1.0) if (oi[i] and oi[i - 5]) else 0.0,
                "vol_z": vz,
                "atr_pct": -atr,
                "brk_20": 1.0 if cl[i] > max(hi[i - 20:i]) else 0.0,
            }
            for f, v in base.items():
                tmp[f].append((v, sym, d))
                tmp["inv_" + f].append((-v, sym, d))
        for f, lst in tmp.items():
            byd: dict[str, list] = defaultdict(list)
            for v, sy, d in lst:
                byd[d].append((v, sy))
            for d, l2 in byd.items():
                if len(l2) < 8:
                    continue
                l2.sort(reverse=True)
                sel = tuple(sy for _v, sy in l2[:5])
                rs = [fwd[(sy, d)] for sy in sel if (sy, d) in fwd]
                if rs:
                    sel_by[f][d] = sel
                    ret_by[f][d] = sum(rs) / len(rs)
    days = sorted({d for f in fams for d in ret_by[f]})
    byd2: dict[str, list] = defaultdict(list)
    for (sy, d), r in fwd.items():
        byd2[d].append(r)
    bench = {d: sum(rs) / len(rs) for d, rs in byd2.items()}
    return S, days, sel_by, ret_by, bench


def fact_sheet(S, days, bench, k, idx_map):
    """⭐ 匿名化事实表（⛔ 无日期、⛔ 无品种名、⭐ 相对量纲）。

    ⚠⚠ 2026-10-07 第一次真跑的教训（照实记）：
      第一版把 **87 个品种逐个**塞进 prompt ⇒ **3,882 prompt tokens**，
      而 `max_tokens=200` **全被 reasoning 吃光** ⇒ 实测 **27/28 次 `content` 为空**、
      `finish_reason=length` ⇒ ⛔ 那次的"LLM 无增量"结论**是无效测量**（⚠ 不是 LLM 不行）✓
    ⭐ 修法：**分档汇总**（按 20 日涨跌排序后 4 档报范围）+ 提高 token 预算 ✓
    """
    d = days[k]
    rows = []
    for sym, s in S.items():
        ds = [x for x in s if x[0] <= d]
        if len(ds) < 70 or ds[-1][0] != d:
            continue
        cl = [x[3] for x in ds]
        oi = [x[5] for x in ds]
        trs = []
        for x in ds[-60:]:
            h, l, c = x[1], x[2], x[3]
            if h is not None and l is not None and c:
                trs.append(abs(h - l) / c)
        if len(trs) < 30 or not cl[-21] or not cl[-6]:
            continue
        pct = sum(1 for x in trs if x <= trs[-1]) / len(trs)
        rows.append({
            "r5": cl[-1] / cl[-6] - 1.0,
            "r20": cl[-1] / cl[-21] - 1.0,
            "volpct": pct,
            "doi5": (oi[-1] / oi[-6] - 1.0) if (oi[-1] and oi[-6]) else 0.0,
        })
    if not rows:
        return {}, []
    rows.sort(key=lambda r: r["r20"])
    n = len(rows)
    q = max(1, n // 4)

    def agg(seg):
        m = lambda key: sum(x[key] for x in seg) / len(seg)      # noqa: E731
        return {"近5日": round(m("r5"), 3), "近20日": round(m("r20"), 3),
                "波动分位": round(m("volpct"), 2), "持仓5日": round(m("doi5"), 3)}

    head = {
        "品种数": n,
        "上涨占比(20日)": round(sum(1 for r in rows if r["r20"] > 0) / n, 2),
        "离散度(20日)": round(math.sqrt(sum((r["r20"] - sum(y["r20"] for y in rows) / n) ** 2
                                          for r in rows) / n), 4),
        "平均波动分位": round(sum(r["volpct"] for r in rows) / n, 2),
    }
    bands = [{"档": "最弱25%", **agg(rows[:q])},
             {"档": "次弱25%", **agg(rows[q:2 * q])},
             {"档": "次强25%", **agg(rows[2 * q:3 * q])},
             {"档": "最强25%", **agg(rows[3 * q:])}]
    return head, bands


def ask_deepseek(payload: str, key: str):
    """⚠ 只接受 `finish_reason == "stop"` 的回答。

    ⚠⚠ 2026-10-07 实测教训（照实记，⭐ 这是本器第二处被自己的数据抓到的错）：
      `max_tokens=200` 时 **reasoning 吃光预算** ⇒ `content` 为空、`finish_reason=length`
      ⇒ ⛔ 而我的正则**从被截断的 reasoning 里捞出一个 `{"state":"stress"}`** ⇒
         ⭐ 那是个**假答案**（⚠ 27/28 判成 None，1 个是捞来的）✓
      ⭐ 修法：① 提高预算 ② **显式要求 `stop`** ⇒ ⛔ 截断的回答一律当**无效** ✓
    """
    body = {"model": "deepseek-flash",
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": USER_TMPL.format(payload=payload)}],
            "max_tokens": 4000}
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    if ch.get("finish_reason") != "stop":
        return None                       # ⛔ 截断 ⇒ 无效（⚠ 不许从 reasoning 里捞）
    txt = (ch["message"].get("content") or "").strip()
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
    except Exception:                                          # noqa: BLE001
        return None
    st = str(obj.get("state", "")).lower()
    return st if st in ("trend", "range", "stress") else None


def mechanical_state(days, bench, k):
    ds = days[max(0, k - 60):k]
    bv = [bench[d] for d in ds if d in bench]
    if len(bv) < 20:
        return "range"
    mu = sum(bv) / len(bv)
    sd = math.sqrt(sum((x - mu) ** 2 for x in bv) / (len(bv) - 1)) or 1.0
    allsd = []
    for j in range(max(0, k - 500), k, 60):
        seg = [bench[d] for d in days[j:j + 60] if d in bench]
        if len(seg) > 10:
            m2 = sum(seg) / len(seg)
            allsd.append(math.sqrt(sum((x - m2) ** 2 for x in seg) / (len(seg) - 1)))
    med = sorted(allsd)[len(allsd) // 2] if allsd else sd
    return "stress" if sd > med else "range"


def perf_w(stats, fams, topk, up):
    sc = sorted(((stats(f, up)[0] / stats(f, up)[1] if stats(f, up)[1] > 0 else 0.0, f)
                 for f in fams), reverse=True)
    top = [f for s, f in sc[:topk] if s > 0]
    return {f: 1.0 / len(top) for f in top} if top else {}


def run(days, ret_by, sel_by, bench, lo, hi, states, fams, rebal, look, topk, cost_bps):
    def stats(f, up):
        ds = days[max(0, up - look):up]
        rs = [ret_by[f][d] for d in ds if d in ret_by[f]]
        if len(rs) < 30:
            return 0.0, 0.0
        mu = sum(rs) / len(rs)
        sd = math.sqrt(sum((x - mu) ** 2 for x in rs) / (len(rs) - 1))
        return mu, sd

    def iv_w(up):
        iv = {f: 1.0 / stats(f, up)[1] for f in fams if stats(f, up)[1] > 0}
        tot = sum(iv.values()) or 1.0
        return {f: v / tot for f, v in iv.items()}

    w, lev, holding, nav, peak, maxdd = {}, 1.0, {}, 1.0, 1.0, 0.0
    dr, turns = [], []
    for k in range(lo, hi):
        d = days[k]
        if (k - lo) % rebal == 0:
            st = states.get(d) or mechanical_state(days, bench, k)
            if st == "trend":
                w, lev = perf_w(stats, fams, topk, k), 1.0
            elif st == "range":
                w, lev = iv_w(k), 1.0
            else:                                   # stress
                w, lev = iv_w(k), 0.5
            if not w:
                w = {}
        if not w:
            dr.append(0.0)
            continue
        r = sum(wt * ret_by[f].get(d, 0.0) for f, wt in w.items()) * lev
        target = set()
        for f in w:
            target |= set(sel_by[f].get(d, ()))
        entering = {x for x in target if x not in holding}
        turn = len(entering) / 5.0
        cost = turn * (cost_bps / 10000.0)
        dr.append(r - cost)
        turns.append(turn)
        for x in list(holding):
            holding[x] -= 1
            if holding[x] <= 0:
                del holding[x]
        for x in entering:
            holding[x] = 5
        nav *= (1.0 + r - cost)
        peak = max(peak, nav)
        maxdd = max(maxdd, 1.0 - nav / peak)
    yrs = len(dr) / 250.0
    ann = nav ** (1.0 / max(yrs, 0.1)) - 1.0
    mu = sum(dr) / max(len(dr), 1)
    sd = math.sqrt(sum((x - mu) ** 2 for x in dr) / max(len(dr) - 1, 1))
    return {"ann": ann, "maxdd": maxdd, "calmar": ann / maxdd if maxdd > 0 else 0.0,
            "t": mu / (sd / math.sqrt(len(dr))) if sd > 0 else 0.0,
            "turn": sum(turns) / max(len(turns), 1)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--rebal", type=int, default=20)
    ap.add_argument("--look", type=int, default=120)
    ap.add_argument("--topk", type=int, default=3)
    ap.add_argument("--cost-bps", type=float, default=1.0)
    ap.add_argument("--train-end", default="2024-06-30")
    ap.add_argument("--max-calls", type=int, default=40)
    a = ap.parse_args()

    S, days, sel_by, ret_by, bench = build()
    fams = BASE_FAMS + ["inv_" + f for f in BASE_FAMS]
    idx_map = {sym: i + 1 for i, sym in enumerate(sorted(S))}
    i_tr = next((i for i, d in enumerate(days) if d > a.train_end), len(days))
    print("⭐ LLM 状态判断 vs 机械判据（⚠ 匿名化 · 一次性留出段 · prompt %s）" % PROMPT_VERSION)
    print("═" * 80)
    print("  留出段 %s → %s（%d 日）· 重估每 %d 日 · 成本 %.1f bp/边"
          % (days[i_tr], days[-1], len(days) - i_tr, a.rebal, a.cost_bps))

    # ⭐ 只在留出段取样（⚠ 训练段不调 LLM ⇒ 省额度且防污染）
    sample = list(range(i_tr, len(days) - 1, a.rebal))[:a.max_calls]
    states: dict[str, str] = {}
    if a.dry_run:
        for k in sample[:3]:
            head, rows = fact_sheet(S, days, bench, k, idx_map)
            print("\n  ── 事实表样本（⚠ 已匿名）──")
            print("     市场:", head)
            for r in rows[:5]:
                print("     ", r)
        print("\n  ⚠ --dry-run ⇒ ⛔ 未调 API。真跑请去掉该参数。")
        return 0

    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("⛔ 无 API key")
        return 2
    ok = 0
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        for j, k in enumerate(sample):
            head, rows = fact_sheet(S, days, bench, k, idx_map)
            payload = json.dumps({"市场": head, "分档": rows}, ensure_ascii=False)
            st = None
            try:
                st = ask_deepseek(payload, key)
            except Exception as e:                             # noqa: BLE001
                print("  ⚠ 第 %d 次调用失败：%s" % (j + 1, str(e)[:80]))
            if st:
                states[days[k]] = st
                ok += 1
            f.write(json.dumps({"prompt_version": PROMPT_VERSION, "date": days[k],
                                "fact_hash": hashlib.sha256(payload.encode()).hexdigest()[:12],
                                "llm_state": st,
                                "mech_state": mechanical_state(days, bench, k)},
                               ensure_ascii=False) + "\n")
            if (j + 1) % 10 == 0:
                print("  … %d/%d 次" % (j + 1, len(sample)))
    print("  ✅ 有效判断 %d / %d · 落盘 logs/%s" % (ok, len(sample), LOG.name))
    print()

    mech = run(days, ret_by, sel_by, bench, i_tr, len(days), {}, fams,
               a.rebal, a.look, a.topk, a.cost_bps)
    llm = run(days, ret_by, sel_by, bench, i_tr, len(days), states, fams,
              a.rebal, a.look, a.topk, a.cost_bps)
    print("  %-14s %10s %10s %9s %8s" % ("判据", "年化", "最大回撤", "Calmar", "t"))
    print("  " + "─" * 56)
    for lab, r in (("机械基线", mech), ("⭐ LLM", llm)):
        print("  %-14s %+9.2f%% %9.2f%% %+8.2f %+7.2f"
              % (lab, r["ann"] * 100, r["maxdd"] * 100, r["calmar"], r["t"]))
    print()
    d_cal = llm["calmar"] - mech["calmar"]
    print("  ⭐ 预注册判据：LLM Calmar > 机械 + **0.10** ⇒ 才算有增量")
    print("     实测 ΔCalmar = %+.2f ⇒ %s"
          % (d_cal, "✅ 有增量" if d_cal > 0.10 else "⛔ **未达增量阈值**"))
    print()
    print("  ⛔ 边界（照实，⚠ 无论正负都成立）：")
    print("     ① LLM 看到的**只有匿名数字** ⇒ ⭐ 它读文本的优势（新闻/宏观）**用不上**")
    print("     ② 单次会话 ⇒ ⚠ **不是**「长期实操」⇒ 只搭了积累容器，⛔ 没积累到东西")
    print("     ③ 状态标签的**后验判据是我定的** ⇒ ⚠ 换判据结论可能不同")
    print("     ④ ⛔ 本结果**不能**推广为「LLM 能不能做期货」 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
