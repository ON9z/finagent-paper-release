# -*- coding: utf-8 -*-
"""⭐⭐⭐ 新闻 → LLM → 品种/方向（⚠ 逐日**前瞻记录**，⛔ 不假装能回测）。

## 为什么这条路（⚠ 本晚第二次订正后的结论）
⚠ 我在前 6 轮反复写「无新闻数据源、LLM 的真优势区用不上」⇒ ⛔ **那是错的**：
`ak.futures_news_shmet()` **一直可用**且**实时**（⚠ 实测抓到 2026-10-07 18:42 快讯）✓
⭐ 而 LLM 的**唯一真优势**就是**读文本** —— 我先前只喂它**匿名数字**，
⚠ 等于**把 LLM 当回归器用**（⚠ 那是它最弱的位置）✓

## ⚠⚠ 预注册判据（⭐ 写死在此，⛔ 不看完结果再定）
1. **输入**：SHMET 快讯（⚠ 最近 100 条）· ⚠ 每条额外给**候选品种的近 5 日涨跌**
   （⭐ 让 LLM 能判「**是否已被定价**」）
2. **输出**：`{commodity, direction(+1/-1/0), confidence(0~1), why(≤25字)}`
   - ⭐ `commodity` 必须从**我库里真有的品种**里选（⛔ 不许编）
   - ⭐ `direction` 三值：看多 / 看空 / 无关
3. ⭐ **评分**（⚠ 唯一判据）：以**该品种未来 3 日**的涨跌为准
   - **命中** = `direction × 未来3日收益 > 0`
   - ⚠ **`direction=0`（判无关）不计入**（⚠ 否则"什么都不判"会刷胜率）
   - ⭐ **报三件**：命中率 · 样本数 · **二项检验 p**（⚠ 防小样本假显著）
4. ⚠ **不据此下单** —— ⭐ 这是**测量**，⛔ 不是策略（⚠ 且无历史 ⇒ 无法回测）✓

## 用法
    python -X utf8 scripts/futures_cup_news_llm.py --scan            # ⭐ 抓+判+落盘
    python -X utf8 scripts/futures_cup_news_llm.py --score           # ⭐ 给已到期的打对错
    python -X utf8 scripts/futures_cup_news_llm.py --report          # ⭐ 汇总命中率
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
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
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
LOG = ROOT / "logs" / "futures_cup_news_llm.jsonl"
PROMPT_VERSION = "news-v1-20261007"     # ⚠ 改动即新实验，⛔ 不混算

SYS = """你是商品期货新闻分类器。只输出一行 JSON，不要推理过程。
任务：判断一条快讯对**指定候选品种**是利多、利空还是无关。
可选方向：1（利多）· -1（利空）· 0（无关）。"""

TMPL = """快讯（{ts}）：
{text}

候选品种（代码·名称·近5日涨跌）：
{cands}

只输出 JSON：{{"commodity":"<候选中之一;判无关则填 none>","direction":1|-1|0,"confidence":0.0-1.0,"why":"<=25字"}}"""


def _cands() -> dict:
    """⚠ 候选 = 我库里有的品种（⛔ 不许 LLM 编）"""
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, name, trade_date, close FROM futures_daily "
        "WHERE trade_date=(SELECT MAX(trade_date) FROM futures_daily) ORDER BY symbol"))
    hist = list(conn.execute(
        "SELECT symbol, trade_date, close FROM futures_daily "
        "WHERE trade_date >= date((SELECT MAX(trade_date) FROM futures_daily), '-14 day') "
        "ORDER BY symbol, trade_date"))
    conn.close()
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    h: dict[str, list] = collections.defaultdict(list)
    for sym, d, cl in hist:
        if cl:
            h[sym].append(cl)
    out = {}
    for sym, name, _d, cl in rows:
        if cl is None or sym.lower() in deny:
            continue
        seq = h.get(sym) or []
        r5 = (seq[-1] / seq[-6] - 1.0) if len(seq) >= 6 and seq[-6] else 0.0
        out[sym] = {"name": (name or "")[:8], "r5": round(r5, 4)}
    return out


def _news() -> list:
    import warnings
    warnings.filterwarnings("ignore")
    import akshare as ak
    df = ak.futures_news_shmet()
    if df is None or len(df) == 0:
        return []
    out = []
    for _, r in df.iterrows():
        out.append({"ts": str(r.get("发布时间", ""))[:19],
                    "text": str(r.get("内容", "")).strip()})
    return out


def ask(text: str, ts: str, cands: dict, key: str, inject: str = ""):
    cstr = " · ".join("%s(%s,%+.2f%%)" % (k, v["name"], v["r5"] * 100)
                      for k, v in sorted(cands.items()))
    # ⭐ 反馈注入（⚠ 文献机制）：把上一次的反思准则接到 system 后面
    #   ⚠ 只影响【新闻层】，⛔ 不碰数值层信号（⚠ 文献负结果：言语反馈对数值 agent 无效）
    sys_msg = SYS + (("\n\n【昨日反思准则，务必遵守】\n" + inject) if inject else "")
    body = {"model": "deepseek-flash",
            "messages": [{"role": "system", "content": sys_msg},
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
    if ch.get("finish_reason") != "stop":        # ⚠ 截断一律无效（⚠ 本仓已踩过）
        return None
    m = re.search(r"\{.*\}", ch["message"].get("content") or "", re.S)
    if not m:
        return None
    try:
        o = json.loads(m.group(0))
    except Exception:                                          # noqa: BLE001
        return None
    com = str(o.get("commodity", "none")).strip()
    d_ = o.get("direction")
    if com != "none" and com not in cands:
        return None                                # ⛔ LLM 编了不存在的品种 ⇒ 无效
    if d_ not in (1, -1, 0, "1", "-1", "0"):
        return None
    return {"commodity": com, "direction": int(d_), "why": str(o.get("why", ""))[:40],
            "confidence": float(o.get("confidence") or 0.0)}


def score(key: str) -> None:
    """⚠ 给已过 3 个交易日的记录打对错（⚠ 用库里的真实收益）"""
    if not LOG.exists():
        return
    rows = [json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines() if l.strip()]
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    px = list(conn.execute("SELECT symbol, trade_date, close FROM futures_daily "
                           "WHERE trade_date>='2026-08-01' ORDER BY symbol, trade_date"))
    conn.close()
    ser: dict[str, list] = collections.defaultdict(list)
    for sym, d, cl in px:
        if cl:
            ser[sym].append((d, cl))
    idx = {s: {d: i for i, (d, _c) in enumerate(v)} for s, v in ser.items()}
    n_upd = 0
    for r in rows:
        if r.get("direction") in (0, None) or r.get("scored"):
            continue
        sym = r.get("commodity")
        if sym not in idx:
            continue
        sigd = (r.get("ts") or "")[:10]
        ks = [d for d, _c in ser[sym] if d > sigd]
        if len(ks) < 3:
            continue
        i = idx[sym][ks[2]]
        p0 = ser[sym][idx[sym][ks[0]] - 1][1] if idx[sym][ks[0]] > 0 else None
        if not p0:
            continue
        ret = ser[sym][i][1] / p0 - 1.0
        r["fwd3"] = ret
        r["hit"] = 1 if r["direction"] * ret > 0 else 0
        r["scored"] = True
        n_upd += 1
    if n_upd:
        LOG.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                       encoding="utf-8")
    print("  ✅ 新打分 %d 条（共 %d 条）" % (n_upd, len(rows)))


def report() -> None:
    if not LOG.exists():
        print("⛔ 无日志")
        return
    rows = [json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines() if l.strip()]
    dirs = collections.Counter(r.get("direction") for r in rows)
    scored = [r for r in rows if r.get("scored")]
    hits = [r for r in scored if r.get("hit")]
    print("⭐ 新闻 → LLM 命中率（⚠ 预注册判据）")
    print("═" * 74)
    print("  prompt=%s · 总记录 **%d** 条" % (PROMPT_VERSION, len(rows)))
    print("  方向分布：看多 %d · 看空 %d · **判无关 %d**（⚠ 无关不计入评分）"
          % (dirs.get(1, 0), dirs.get(-1, 0), dirs.get(0, 0)))
    print("  已打分 %d 条（⚠ 需过 3 个交易日）" % len(scored))
    if scored:
        hr = len(hits) / len(scored)
        print("  ⭐ **命中率 = %.1f%%**（%d/%d）" % (hr * 100, len(hits), len(scored)))
        # ⚠ 二项检验（⚠ 正态近似）
        n = len(scored)
        se = math.sqrt(0.25 / n)
        z = (hr - 0.5) / se if se > 0 else 0.0
        p = 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))
        print("     二项检验：z = %+.2f ⇒ **p = %.4f** ⇒ %s"
              % (z, p, "✅ p<0.05 显著" if p < 0.05 else "⛔ 不显著"))
        print("  ⚠ 判据：**命中率 > 50% 且 p < 0.05** 才算有信息（⚠ 预先写死）")
    print()
    print("  ⚠ 三条边界：")
    print("     ① ⛔ **无历史快讯** ⇒ 无法回测 ⇒ ⭐ 只能**前瞻累积**（⚠ 天数越多越可信）")
    print("     ② ⚠ 评分只看**该品种未来 3 日** ⇒ ⛔ 不含「是否已被定价」的判定（⚠ 那更难）")
    print("     ③ ⛔ 本器**不下单** —— 它只**测量** LLM 读新闻是否有信息 ✓")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--max", type=int, default=25, help="本次最多判几条（⚠ 控额度）")
    a = ap.parse_args()
    if a.score:
        score("")
        return 0
    if a.report:
        report()
        return 0
    if not a.scan:
        ap.print_help()
        return 0

    cands = _cands()
    print("⭐ 新闻 → LLM（⚠ 前瞻记录，⛔ 不假装能回测）  %s"
          % dt.datetime.now().strftime("%H:%M:%S"))
    print("  候选品种 %d 个 · prompt %s" % (len(cands), PROMPT_VERSION))
    news = _news()
    print("  抓到快讯 **%d** 条" % len(news))
    if not news:
        return 2
    seen = set()
    if LOG.exists():
        for l in LOG.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                seen.add((r.get("ts"), (r.get("text") or "")[:60]))
    todo = [n for n in news if (n["ts"], n["text"][:60]) not in seen][:a.max]
    print("  新快讯 **%d** 条（⚠ 本次判 %d 条）" % (len(todo), len(todo)))
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("⛔ 无 key")
        return 2
    # ⭐ 读反馈注入（⚠ 文献机制：昨日的反思准则接到 system）
    inj = ""
    injp = ROOT / "logs" / "futures_cup_feedback_inject.txt"
    if injp.exists():
        inj = injp.read_text(encoding="utf-8").strip()[:400]
        print("  ⭐ 已载入反馈注入 %d 字" % len(inj))
    LOG.parent.mkdir(parents=True, exist_ok=True)
    ok = 0
    with open(LOG, "a", encoding="utf-8") as f:
        for n in todo:
            r = None
            try:
                r = ask(n["text"], n["ts"], cands, key, inj)
            except Exception as e:                             # noqa: BLE001
                print("   ⚠ 调用失败：%s" % str(e)[:70])
            rec = {"ts": n["ts"], "text": n["text"][:300], "prompt_version": PROMPT_VERSION,
                   "result": r}
            if r:
                rec.update(r)
                ok += 1
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("  ✅ 有效判断 **%d / %d**" % (ok, len(todo)))
    print("  落盘 = %s" % LOG.name)
    print()
    report()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
