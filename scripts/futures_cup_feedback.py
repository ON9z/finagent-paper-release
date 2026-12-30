# -*- coding: utf-8 -*-
"""⭐⭐⭐ 反馈回路（日记日报 + 周记模板）—— ⚠ 只作用于**新闻层**。

## 依据（⚠ 文献逐字，⛔ 不是我发明的）
[An Adaptive Multi-Agent Bitcoin Trading System](https://ar5iv.labs.arxiv.org/html/2510.08068v1)：
> ⭐ **`Signals`（读文本）因反馈改善；`Quants`/`Decision`（读数字）【不受影响】**
⇒ ⭐ **所以反馈只建在【新闻/LLM 层】** ✓

⚠ 两条**设计警告**（它也踩过，本器**硬编进 prompt**）：
1. ⛔ **不得越界**：不许叫新闻层去用**技术指标**（⚠ 它没有那些数据）✓
2. ⛔ **不得给具体配置**：不许说「把 au 提高 10%」——
   ⭐ 逐字理由：「会**破坏推理的完整性**」⇒ 决策必须由数据分析得出 ✓

⭐ 另借它一条：**周期反馈用【模板】**（⛔ 不用 LLM）⇒ 少一层不确定性 ✓

## 预注册判据（⚠ 写死，⛔ 跑完不改）
- **评价对象** = ⭐ **推理是否与【它当时可见的输入】一致**（⛔ 不是只看盈亏）✓
- **输出** = `{judged: [{id, consistent(bool), why}], notes: [str], inject: str}`
- ⭐ **`inject` 会被注入次日的 system prompt**（⚠ 这是反馈生效的唯一通道）✓
- ⚠ **注入字数上限 300 字**（⚠ 防它塞进具体配置）✓

## 用法
    python -X utf8 scripts/futures_cup_feedback.py --daily      # ⭐ 生成当日批评
    python -X utf8 scripts/futures_cup_feedback.py --weekly     # ⭐ 模板周记
    python -X utf8 scripts/futures_cup_feedback.py --show       # 看当前注入内容
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import pathlib
import re
import sys
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
NEWS = ROOT / "logs" / "futures_cup_news_llm.jsonl"
FB = ROOT / "logs" / "futures_cup_feedback.jsonl"
INJECT = ROOT / "logs" / "futures_cup_feedback_inject.txt"

SYS = """你是交易系统的【反思员】。你只评价【推理质量】，不评价盈亏。
你【禁止】做以下两件事（做了即无效）：
 ① 禁止建议使用任何技术指标（如均线/RSI/MACD/波动率）—— 该 agent 只能看到新闻文本与涨跌幅。
 ② 禁止给出具体仓位或配置建议（如"把 au 权重提到 10%"）—— 决策必须由数据推出。
只能指出：推理与其【可见输入】是否一致、哪里跳跃、哪里有偏见。
输出一行 JSON。"""

TMPL = """以下是今天的新闻判断记录（agent 当时只看到：快讯原文 + 候选品种近5日涨跌）。

{items}

请输出 JSON：
{{"judged":[{{"i":<序号>,"consistent":true|false,"why":"<=20字"}}],
  "notes":["<=25字，最多3条"],
  "inject":"<=300字，给明天的行动准则（不得含技术指标、不得含具体仓位）"}}"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--daily", action="store_true")
    ap.add_argument("--weekly", action="store_true")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()

    if a.show:
        print(("当前注入内容：\n%s" % INJECT.read_text(encoding="utf-8"))
              if INJECT.exists() else "⛔ 尚无注入内容")
        return 0

    if a.weekly:
        # ⭐ 模板周记（⚠ 文献做法：⛔ 不用 LLM）
        if not FB.exists():
            print("⛔ 无日记 ⇒ 先跑 --daily")
            return 2
        rows = [json.loads(l) for l in FB.read_text(encoding="utf-8").splitlines() if l.strip()]
        recent = rows[-5:]
        n = sum(r.get("n_items", 0) for r in recent)
        inc = sum(r.get("n_inconsistent", 0) for r in recent)
        scored = [r for r in rows if r.get("hit_rate") is not None]
        hr = (sum(r["hit_rate"] for r in scored) / len(scored)) if scored else None
        txt = ("【本周模板反馈】评价 %d 条判断，其中 %d 条推理与输入不一致。%s"
               % (n, inc,
                  ("按最近可打分记录，方向命中率 %.0f%%。" % (hr * 100)) if hr is not None
                  else "尚无可打分记录（需过 3 个交易日）。"))
        txt += "行动准则：优先使用高置信且【有明确主体】的快讯；对无主体或与商品无关的新闻一律判无关。"
        INJECT.write_text(txt, encoding="utf-8")
        print("✅ 模板周记已写（%d 字）：\n%s" % (len(txt), txt))
        return 0

    if not a.daily:
        ap.print_help()
        return 0

    if not NEWS.exists():
        print("⛔ 无新闻日志 ⇒ 先跑 futures_cup_news_llm.py --scan")
        return 2
    rows = [json.loads(l) for l in NEWS.read_text(encoding="utf-8").splitlines() if l.strip()]
    today = dt.date.today().isoformat()
    todays = [r for r in rows if (r.get("ts") or "")[:10] == today]
    if not todays:
        todays = rows[-10:]
    print("⭐ 生成日记反馈（⚠ 只作用于新闻层）  %s" % dt.datetime.now().strftime("%H:%M:%S"))
    print("  今日判断 %d 条" % len(todays))

    items = []
    for i, r in enumerate(todays):
        res = r.get("result") or {}
        items.append("%d) 快讯：%s\n   判定：commodity=%s direction=%s why=%s"
                     % (i, (r.get("text") or "")[:160], r.get("commodity"),
                        r.get("direction"), (r.get("why") or "")[:40]))
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("⛔ 无 key")
        return 2
    body = {"model": "deepseek-flash",
            "messages": [{"role": "system", "content": SYS},
                         {"role": "user", "content": TMPL.format(items="\n".join(items)[:6000])}],
            "max_tokens": 4000}
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    if ch.get("finish_reason") != "stop":
        print("⛔ 截断 ⇒ 无效（⚠ 本仓已踩过）")
        return 3
    m = re.search(r"\{.*\}", ch["message"].get("content") or "", re.S)
    if not m:
        print("⛔ 无 JSON")
        return 3
    try:
        o = json.loads(m.group(0))
    except Exception as e:                                     # noqa: BLE001
        print("⛔ JSON 解析失败：%s" % str(e)[:60])
        return 3

    inject = str(o.get("inject", ""))[:300]
    # ⚠⚠ 硬校验：注入内容**不得**含技术指标词或具体仓位（⚠ 文献的设计警告）
    BANNED = ("均线", "MA(", "RSI", "MACD", "ATR", "波动率", "布林", "ADX", "VWAP",
              "仓位", "权重", "%", "手")
    hitw = [w for w in BANNED if w in inject]
    judged = o.get("judged") or []
    n_inc = sum(1 for j in judged if isinstance(j, dict) and j.get("consistent") is False)
    rec = {"ts": dt.datetime.now().isoformat(), "n_items": len(todays),
           "n_judged": len(judged), "n_inconsistent": n_inc,
           "notes": o.get("notes"), "inject": inject, "banned_hits": hitw}
    if hitw:
        print("  ⚠⚠ 注入内容命中**禁止词** %s ⇒ ⛔ **不写注入文件**（⚠ 只用 notes）" % hitw)
        rec["inject_rejected"] = True
        INJECT.write_text("【昨日反思要点】" + "；".join(
            str(x) for x in (o.get("notes") or [])[:3])[:200], encoding="utf-8")
    else:
        INJECT.write_text(inject, encoding="utf-8")
    FB.parent.mkdir(parents=True, exist_ok=True)
    with open(FB, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print("  评价 %d 条 · 推理不一致 **%d** 条" % (len(judged), n_inc))
    for x in (o.get("notes") or [])[:3]:
        print("     · %s" % x)
    print("  ⭐ 注入次日 prompt（%d 字）：" % len(inject))
    print("     %s" % inject)
    print("  落盘 = %s · 注入 = %s" % (FB.name, INJECT.name))
    print()
    print("  ⚠ 三条边界：")
    print("     ① ⭐ 本器**硬校验**禁止词（技术指标/仓位/百分比/手）⇒ 命中则**拒写注入** ✓")
    print("     ② ⚠ 评价的是**推理与输入是否一致**，⛔ 不是盈亏（⚠ 文献做法）")
    print("     ③ ⚠ 注入**仅对新闻层生效** —— 数值层仍按政策走（⚠ 文献负结果）✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
