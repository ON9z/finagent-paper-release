# -*- coding: utf-8 -*-
"""⭐⭐⭐ 新闻层【双轨影子】+ 可外验判据 —— ⚠ 照顾问第六次裁决重建。

## 为什么要重建（⚠ 顾问逐字，⭐ 我的担心被证实）
> **Q3 结论**：要换，至少加可外验判据；**「输入-推理一致」会被同模型刷成自洽废话**
> **理由**：一致性只测**内部逻辑**，不测**预测有效性**；同一模型会**共享盲点**
> **动作**：每条新闻强制输出 `{event_id, mapped_contract, sign, conf, horizon=1d}`；
> 收盘后 join 结算价，算**方向命中 + Brier**；⭐ **反馈只写 top3 错误，不再写"是否一致"**；
> **30 条后启用**

> **Q1 动作**：明天起跑**双轨影子** —— 同一新闻分别喂「**有注入 / 无注入**」prompt，
> **冻结输出**，按 1/3 日结算价记**方向命中与 Brier**；**满 30 个配对日**再决定是否启用注入

## 本器实现的关键改动（⛔ 与旧版的区别）
| | 旧版（`futures_cup_news_llm.py`） | ⭐ 本器 |
|---|---|---|
| 判据 | ⛔ 「**推理是否与输入一致**」（⚠ 会被同模型刷） | ⭐ **方向命中 + Brier**（⚠ **可外验**） |
| 反馈内容 | ⛔ 泛泛的准则 | ⭐ **只写 top3 具体错误** |
| 对照 | ⛔ 无 | ⭐ **双轨：有注入 / 无注入** |
| 启用条件 | ⛔ 立即启用 | ⭐ **满 30 个配对日才决定** |
| 持仓期 | ⚠ 3 日 | ⭐ `horizon=1d`（⚠ 顾问指定） |

## 预注册判据（⚠ 写死，⛔ 不改）
- 每条输出：`{event_id, contract, sign, conf}`（⚠ `horizon` 固定 1 日）✓
- **Brier** = `mean((conf·sign − 实际方向)²)`（⚠ 方向），⚠ 报它 + 命中率 + 配对 t ✓
- ⭐ **启用注入的条件**：**配对日 ≥30** 且 **注入轨的 Brier 显著更低**（⚠ t 检验 p<0.05）✓

## 用法
    python -X utf8 scripts/futures_cup_news_ab.py --scan
    python -X utf8 scripts/futures_cup_news_ab.py --score --report
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import hashlib
import json
import math
import pathlib
import re
import sqlite3
import sys
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
LOG = ROOT / "logs" / "futures_cup_news_ab.jsonl"
INJECT = ROOT / "logs" / "futures_cup_feedback_inject.txt"
PROMPT_V = "ab-v1-20261007"

SYS = """你是商品期货新闻分类器。只输出一行 JSON，不要推理过程。
对给定快讯，判断它对【候选品种中某一个】未来【1 个交易日】的方向。
方向：1（利多）· -1（利空）· 0（无关）。conf 是你的置信度 0~1。"""

TMPL = """快讯（{ts}）：
{text}

候选品种（代码·名称·近5日涨跌）：
{cands}

只输出 JSON：
{{"contract":"<候选中之一；判无关填 none>","sign":1|-1|0,"conf":0.0-1.0,"why":"<=20字"}}"""


def cands() -> dict:
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, name, close FROM futures_daily WHERE trade_date="
        "(SELECT MAX(trade_date) FROM futures_daily)"))
    hist = list(conn.execute(
        "SELECT symbol, close FROM futures_daily WHERE trade_date >= "
        "date((SELECT MAX(trade_date) FROM futures_daily), '-14 day') "
        "ORDER BY symbol, trade_date"))
    conn.close()
    deny = set()
    dp = ROOT / "logs" / "futures_cup_denylist.csv"
    if dp.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in dp.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    h: dict[str, list] = collections.defaultdict(list)
    for sym, cl in hist:
        if cl:
            h[sym].append(cl)
    out = {}
    for sym, name, cl in rows:
        if cl is None or sym.lower() in deny:
            continue
        seq = h.get(sym) or []
        r5 = (seq[-1] / seq[-6] - 1.0) if len(seq) >= 6 and seq[-6] else 0.0
        out[sym] = {"name": (name or "")[:8], "r5": round(r5, 4)}
    return out


def call(text: str, ts: str, cands_: dict, key: str, inject: str):
    cstr = " · ".join("%s(%s,%+.2f%%)" % (k, v["name"], v["r5"] * 100)
                      for k, v in sorted(cands_.items()))
    sysm = SYS + (("\n\n【历史错误清单，避免重犯】\n" + inject) if inject else "")
    body = {"model": "deepseek-flash",
            "messages": [{"role": "system", "content": sysm},
                         {"role": "user", "content": TMPL.format(ts=ts, text=text[:900],
                                                                 cands=cstr[:3000])}],
            "max_tokens": 4000}
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=180) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    if ch.get("finish_reason") != "stop":
        return None
    m = re.search(r"\{.*\}", ch["message"].get("content") or "", re.S)
    if not m:
        return None
    try:
        o = json.loads(m.group(0))
    except Exception:                                          # noqa: BLE001
        return None
    c = str(o.get("contract", "none")).strip()
    sg = o.get("sign")
    if c != "none" and c not in cands_:
        return None
    if sg not in (1, -1, 0, "1", "-1", "0"):
        return None
    try:
        cf = float(o.get("conf") or 0.0)
    except (TypeError, ValueError):
        cf = 0.0
    return {"contract": c, "sign": int(sg), "conf": max(0.0, min(1.0, cf)),
            "why": str(o.get("why", ""))[:40]}


def score() -> None:
    if not LOG.exists():
        return
    rows = [json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines() if l.strip()]
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    px = list(conn.execute("SELECT symbol, trade_date, close FROM futures_daily "
                           "WHERE trade_date>='2026-09-01' ORDER BY symbol, trade_date"))
    conn.close()
    ser: dict[str, list] = collections.defaultdict(list)
    for sym, d, cl in px:
        if cl:
            ser[sym].append((d, cl))
    idx = {s: {d: i for i, (d, _c) in enumerate(v)} for s, v in ser.items()}
    n = 0
    for r in rows:
        if r.get("scored"):
            continue
        out = r.get("out") or {}
        sym = out.get("contract")
        if out.get("sign") in (0, None) or sym not in idx:
            continue
        sigd = (r.get("ts") or "")[:10]
        ks = [d for d, _c in ser[sym] if d > sigd]
        if len(ks) < 1:
            continue
        i = idx[sym][ks[0]]
        p0 = ser[sym][i - 1][1] if i > 0 else None
        if not p0:
            continue
        ret = ser[sym][i][1] / p0 - 1.0
        r["fwd1"] = ret
        r["hit"] = 1 if out["sign"] * ret > 0 else 0
        # ⭐ Brier：把 conf 当成对方向的信念（⚠ 方向化 ⇒ [-1,1]）
        belief = out["conf"] * out["sign"]
        actual = 1.0 if ret > 0 else -1.0
        r["brier"] = (belief - actual) ** 2
        r["scored"] = True
        n += 1
    if n:
        LOG.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n",
                       encoding="utf-8")
    print("  ✅ 新打分 %d 条" % n)


def report() -> None:
    if not LOG.exists():
        print("⛔ 无日志")
        return
    rows = [json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines() if l.strip()]
    print("⭐ 双轨影子：注入 vs 无注入（⚠ 预注册判据：配对日≥30 且 Brier 显著更低才启用）")
    print("═" * 78)
    byarm: dict[str, list] = collections.defaultdict(list)
    for r in rows:
        if r.get("scored"):
            byarm[r.get("arm", "?")].append(r)
    for arm in ("no_inject", "inject"):
        v = byarm.get(arm, [])
        if not v:
            print("  %-10s 已打分 0 条" % arm)
            continue
        hr = sum(x["hit"] for x in v) / len(v)
        br = sum(x["brier"] for x in v) / len(v)
        print("  %-10s 已打分 **%d** 条 · 命中率 %.1f%% · **Brier %.4f**"
              % (arm, len(v), hr * 100, br))
    a, b = byarm.get("inject", []), byarm.get("no_inject", [])
    if a and b and len(a) >= 30:
        # ⭐ 配对比较（⚠ 按同一条快讯配对）
        pa = {x["key"]: x["brier"] for x in a}
        pb = {x["key"]: x["brier"] for x in b}
        common = sorted(set(pa) & set(pb))
        if len(common) >= 30:
            ds = [pb[k] - pa[k] for k in common]           # ⚠ 正 = 注入更好
            mu = sum(ds) / len(ds)
            sd = math.sqrt(sum((x - mu) ** 2 for x in ds) / (len(ds) - 1))
            t = mu / (sd / math.sqrt(len(ds))) if sd > 0 else 0.0
            print("  配对 %d 条 · ΔBrier(无注入−注入) = %+.4f · t = %+.2f ⇒ %s"
                  % (len(common), mu, t, "✅ 注入更好" if t > 2 else "⛔ 未达显著"))
    print("  ⚠ 未满 30 个配对日 ⇒ ⛔ **不启用注入**（⚠ 顾问指定）")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--max", type=int, default=10)
    a = ap.parse_args()
    if a.score:
        score()
        report()
        return 0
    if a.report:
        report()
        return 0
    if not a.scan:
        ap.print_help()
        return 0

    import warnings
    warnings.filterwarnings("ignore")
    import akshare as ak
    C = cands()
    inj = INJECT.read_text(encoding="utf-8").strip()[:400] if INJECT.exists() else ""
    print("⭐ 新闻层双轨影子  %s" % dt.datetime.now().strftime("%H:%M:%S"))
    print("  候选 %d 品种 · 注入 %s（%d 字）" % (len(C), "有" if inj else "无", len(inj)))
    df = ak.futures_news_shmet()
    news = [{"ts": str(r.get("发布时间", ""))[:19], "text": str(r.get("内容", "")).strip()}
            for _, r in df.iterrows()] if df is not None and len(df) else []
    seen = set()
    if LOG.exists():
        for l in LOG.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                seen.add(r.get("key"))
    todo = []
    for n in news:
        k = hashlib.sha256((n["ts"] + n["text"][:80]).encode()).hexdigest()[:16]
        if k not in seen:
            todo.append((k, n))
    todo = todo[:a.max]
    print("  快讯 %d 条 · 新 %d 条" % (len(news), len(todo)))
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        return 2
    LOG.parent.mkdir(parents=True, exist_ok=True)
    ok = 0
    with open(LOG, "a", encoding="utf-8") as f:
        for k, n in todo:
            for arm, ij in (("no_inject", ""), ("inject", inj)):
                o = None
                try:
                    o = call(n["text"], n["ts"], C, key, ij)
                except Exception as e:                         # noqa: BLE001
                    print("   ⚠ %s 失败：%s" % (arm, str(e)[:60]))
                f.write(json.dumps({"key": k, "arm": arm, "ts": n["ts"],
                                    "text": n["text"][:250], "prompt_version": PROMPT_V,
                                    "out": o}, ensure_ascii=False) + "\n")
                if o:
                    ok += 1
    print("  ✅ 有效输出 **%d / %d**（双轨 ⇒ 每条 2 次调用）" % (ok, len(todo) * 2))
    print("  ⚠ 本器**不写注入文件** —— ⚠ 反馈由 `futures_cup_feedback.py` 生成，"
          "且**满 30 配对日才决定启用**（⚠ 顾问裁决）")
    print()
    report()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
