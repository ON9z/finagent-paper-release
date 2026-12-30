# -*- coding: utf-8 -*-
"""§110f：把「归一要求」写进工具选择契约，能不能把 §110e 剩下的 8 道去归一也压掉？

预注册：`_prereg_s110f_normclause_20261102.md`（⛔ 跑完不许改）
上游：§110e 否证了「限定词是元凶」（n_dn 12→8 但没到 ≤5），工具轴却一分没掉。

四臂（同一次运行、T=0、696 题）：
  H  = BASE + RULE_F + NORM      ← 本件的自变量
  I  = BASE + PAD(H)             ← H 的等长占位
  F′ = BASE + RULE_F             ← 重跑 §110e 的 F（⛔ 不跨运行比）
  G′ = BASE + PAD(F′)            ← F′ 的等长占位

⚠ 消费 `tools_hint()` 的脚本，第一条断言必须是它的**成功形态**：
  缺 `structlog`（= 用 3.14 跑）时它**不抛异常**，而是返回 43 字的一句话当工具清单。

用法：python -X utf8 logs/tmp/_mc4/_s110f_normclause_probe_20261102.py [--dry]
"""
import argparse
import collections
import concurrent.futures as cf
import datetime as dt
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

_ap = argparse.ArgumentParser()
_ap.add_argument("--workers", type=int, default=6)
_ap.add_argument("--limit", type=int, default=0)
_ap.add_argument("--dry", action="store_true")
_ap.add_argument("--ignore-quiet-hours", action="store_true")
ARGS = _ap.parse_args()

REPO = Path("C:/Users/<USER>/finagent")
M = REPO / "logs/tmp/_mc4"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "evals"))
from run import SYSTEM, build_prompt, parse_json_reply, SCORERS, tools_hint  # noqa: E402

ENV = {}
for line in (REPO / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
    m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
    if m:
        ENV[m.group(1)] = m.group(2).strip().strip('"').strip("'")
KEY = ENV.get("DEEPSEEK_API_KEY", "")
if not KEY:
    sys.exit("no DEEPSEEK_API_KEY")
print("key_len = %d（⛔ 不打印值）" % len(KEY))

BASE = tools_hint()
if "取工具 schema 失败" in BASE or len(BASE) < 800:
    sys.exit("⛔ tools_hint() 退化（len=%d）⇒ 换 3.11 venv。解释器=%s" % (len(BASE), sys.executable))
print("BASE=%d ✓（真工具清单）" % len(BASE))

TB = REPO / "logs/holdout/tc1095_run_20261026/tasks.jsonl"
TASKS = [json.loads(l) for l in TB.read_text(encoding="utf-8").splitlines() if l.strip()]


def _tool_of(t):
    c = t.get("criteria") or {}
    return c.get("tool") or (c.get("tools") or [None])[0]


CELL = [t for t in TASKS if _tool_of(t) == "get_industry_stocks"]
if len(CELL) != 696:
    sys.exit("⛔ CELL 不是 696（%d）" % len(CELL))
if ARGS.limit:
    CELL = CELL[: ARGS.limit]

# ── 工具段（H 比 F′ 只多 NORM 这一段）────────────────────────────────
RULE_F = ("  ⛔ 选择工具：用户问「某行业包含哪些股票 / 成分股 / 标的」时，"
          "**必须用 get_industry_stocks**，⛔ 不要改用 query_iwencai_stocks 这类自然语言查询工具。")
# ⚠ 只给【类别】，⛔ 不给具体行业名示例（准则 21：不许照着尺子造语料）
NORM = ("  参数 industry 必须填**申万一级行业的标准名称**；"
        "⛔ 不要照抄用户口语里的细分行业名或子行业名。")
RULE_H = RULE_F + "\n" + NORM

PAD_HEAD = "  （本节为格式占位，不含任何要求；请按上面的工具清单正常作答）"
PAD_H = PAD_HEAD + "·" * max(0, len(RULE_H) - len(PAD_HEAD))
PAD_F = PAD_HEAD + "·" * max(0, len(RULE_F) - len(PAD_HEAD))
SEC = {"H": BASE + "\n" + RULE_H, "I": BASE + "\n" + PAD_H,
       "Fp": BASE + "\n" + RULE_F, "Gp": BASE + "\n" + PAD_F}
print("工具段：H=%d(+%d) I=%d(+%d) | F′=%d(+%d) G′=%d(+%d)"
      % (len(SEC["H"]), len(RULE_H), len(SEC["I"]), len(PAD_H),
         len(SEC["Fp"]), len(RULE_F), len(SEC["Gp"]), len(PAD_F)))

print("\n⭐ 静态自证")
_checks = [
    ("NORM 在 H 里", NORM in SEC["H"], True),
    ("NORM 不在 F′ 里", NORM not in SEC["Fp"], True),
    ("NORM 不在 I 里", NORM not in SEC["I"], True),
    ("NORM 不在 G′ 里", NORM not in SEC["Gp"], True),
    ("NORM 不在 BASE 里", NORM not in BASE, True),
    ("H 含契约句", "必须用 get_industry_stocks" in SEC["H"], True),
    ("len(H)==len(I)", len(SEC["H"]) == len(SEC["I"]), True),
    ("len(F′)==len(G′)", len(SEC["Fp"]) == len(SEC["Gp"]), True),
    ("len(H)-len(F′)==len(NORM)+1", len(SEC["H"]) - len(SEC["Fp"]) == len(NORM) + 1, True),
]
_bad = 0
for name, got, want in _checks:
    ok = got == want
    _bad += 0 if ok else 1
    print("  %s %-30s got=%s want=%s" % ("✓" if ok else "✗", name, got, want))
if _bad:
    sys.exit("⛔ 静态自证 %d 条不符 ⇒ 停" % _bad)


def _mk_prompt(task, arm):
    p = build_prompt(task)
    sec = SEC[arm]
    if p.count(BASE) != 1:
        sys.exit("⛔ 工具段出现 %d 次 ⇒ 替换不唯一" % p.count(BASE))
    q = p.replace(BASE, sec, 1)
    if q.count(sec) != 1 or len(q) != len(p) - len(BASE) + len(sec):
        sys.exit("⛔ 替换没生效（%d 次，%d→%d）" % (q.count(sec), len(p), len(q)))
    return q


if ARGS.dry:
    t0 = CELL[0]
    pq = _mk_prompt(t0, "H")
    k = pq.find("参数 industry 必须填")
    print("\n[dry] %s H=%d\n  ctx: %s" % (t0["id"], len(pq), pq[max(0, k - 130):k + 130]))
    raise SystemExit(0)

if not ARGS.ignore_quiet_hours:
    now = dt.datetime.now()
    if now.weekday() < 5 and ((9 <= now.hour < 12) or (14 <= now.hour < 18)):
        sys.exit("⛔ 工作日静默时段 %s —— 不发 API" % now.strftime("%F %H:%M"))

MAXTOK = 3000


def ask(prompt):
    body = {"model": "deepseek-flash", "max_tokens": MAXTOK, "temperature": 0.0,
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": prompt}]}
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + KEY})
    err = ""
    for _ in range(4):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(r.read().decode())["choices"][0]["message"]["content"]
        except Exception as e:
            time.sleep(3)
            err = str(e)
    return "__ERR__" + err


def _industry_of(raw):
    if not raw or raw.startswith("__ERR__"):
        return None
    m = re.search(r'"industry"\s*:\s*"([^"]*)"', raw)
    return m.group(1) if m else None


scorer = SCORERS["tool_call"]
OUT = {}
for arm in ("H", "I", "Fp", "Gp"):
    recs, t0 = [], time.time()
    with cf.ThreadPoolExecutor(max_workers=ARGS.workers) as ex:
        raws = list(ex.map(lambda t: ask(_mk_prompt(t, arm)), CELL))
    for t, raw in zip(CELL, raws):
        resp = parse_json_reply(raw) if not raw.startswith("__ERR__") else None
        if resp is None:
            ok, why = False, ("ERR:" + raw[:30] if raw.startswith("__ERR__") else "非JSON:%r" % raw[:40])
        else:
            ok, why = scorer(resp, t.get("criteria") or {})
        recs.append({"id": t["id"], "ok": bool(ok), "why": str(why),
                     "industry": _industry_of(raw), "raw": raw})
    OUT[arm] = {r["id"]: r for r in recs}
    n_ok = sum(r["ok"] for r in recs)
    err = sum(1 for r in recs if r["why"].startswith("ERR:"))
    print("臂 %-3s 完成 n=%d 对=%d (%.2f%%) ERR=%d 用时 %ds"
          % (arm, len(recs), n_ok, 100.0 * n_ok / len(recs), err, time.time() - t0), flush=True)
    (M / ("s110f_norm_%s.json" % arm)).write_text(json.dumps(recs, ensure_ascii=False), encoding="utf-8")

# ── 读段 ──────────────────────────────────────────────────────────────
_raw = json.loads((M / "s110_paramdesc_A.json").read_text(encoding="utf-8"))
_rows = _raw if isinstance(_raw, list) else (_raw.get("recs") or _raw.get("rows") or [])
OLD_A = {r["id"]: r for r in _rows if isinstance(r, dict) and "id" in r}
ESC = [i for i, r in OLD_A.items() if str(r.get("why", "")).startswith("工具错")]
print("\nESC = %d 道（旧件定义，⛔ 不看本件结果再挑）" % len(ESC))
if not ESC:
    sys.exit("⛔ ESC 为空")


def n_dn(c, p):
    hits = []
    for i in OUT[p]:
        a, b = OUT[p][i], OUT[c][i]
        if not a["ok"] or b["ok"] or a["industry"] is None or b["industry"] is None:
            continue
        if a["industry"] == b["industry"] or "不可执行" not in b["why"]:
            continue
        hits.append((i, a["industry"], b["industry"]))
    return hits


print("\n" + "=" * 72)
print("§1 入口自证")
print("=" * 72)
_n_err = 0
for a in ("H", "I", "Fp", "Gp"):
    e = sum(1 for r in OUT[a].values() if r["why"].startswith("ERR:"))
    _n_err += e
    print("  %-3s ERR=%d  无 industry=%d" % (a, e, sum(1 for r in OUT[a].values() if r["industry"] is None)))
print("  ⇒ 合计 ERR = %d %s" % (_n_err, "✓" if _n_err == 0 else "⛔ 读数作废"))

dnH, dnF = n_dn("H", "I"), n_dn("Fp", "Gp")
print("\n" + "=" * 72)
print("§2 n_dn")
print("=" * 72)
for lab, h in (("H  vs I  (RULE_F+NORM)", dnH), ("F′ vs G′ (RULE_F)", dnF)):
    print("  %s ⇒ n_dn = %d" % (lab, len(h)))
    for i, pv, cv in h:
        print("      %-16s「%s → %s」" % (i, pv, cv))

okH = sum(1 for i in ESC if OUT["H"][i]["ok"])
okF = sum(1 for i in ESC if OUT["Fp"][i]["ok"])
print("\n" + "=" * 72)
print("§3 工具轴")
print("=" * 72)
for a in ("H", "I", "Fp", "Gp"):
    k = sum(1 for i in ESC if OUT[a][i]["ok"])
    print("  %-3s @ESC %3d/%d = %5.1f%%   全池 %3d/696 = %5.1f%%"
          % (a, k, len(ESC), 100.0 * k / len(ESC),
             sum(r["ok"] for r in OUT[a].values()),
             100.0 * sum(r["ok"] for r in OUT[a].values()) / 696))

print("\n" + "=" * 72)
print("§4 判决（⛔ 逐字按预注册）")
print("=" * 72)
Q1, Q2, Q3 = len(dnH) <= 3, len(dnF) >= 6, okH >= okF - 10
print("  Q1 n_dn(H,I) ≤ 3        : %-5s (%d)" % (Q1, len(dnH)))
print("  Q2 n_dn(F′,G′) ≥ 6      : %-5s (%d)" % (Q2, len(dnF)))
print("  Q3 ok_H@ESC ≥ ok_F′−10  : %-5s (%d vs %d)" % (Q3, okH, okF))
if _n_err:
    print("\n  ⇒ ⛔ 停：有 ERR")
elif not Q2:
    print("\n  ⇒ ⚠ 停：本次没复现 F′ 的去归一 ⇒ ⛔ 不判")
elif Q1 and Q3:
    print("\n  ⇒ ✅ 成立：把归一要求写进契约 ⇒ 采用 H")
elif Q1 and not Q3:
    print("\n  ⇒ ⚠ 部分：压下去归一，但代价是工具轴")
else:
    print("\n  ⇒ ⛔ 否证：契约句式重框槽位这个解释也不成立 ⇒ 去归一另有来源")

print("\n§5 旁证（⛔ 不进判决）")
for x, y in (("H", "I"), ("Fp", "Gp"), ("H", "Fp"), ("I", "Gp")):
    cc = collections.Counter((OUT[x][i]["ok"], OUT[y][i]["ok"]) for i in OUT[x])
    print("  %-3s − %-3s 净差 %+d 翻转 %d"
          % (x, y, cc[(True, False)] - cc[(False, True)], cc[(False, True)] + cc[(True, False)]))
