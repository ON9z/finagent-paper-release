# -*- coding: utf-8 -*-
"""工具驱动的选股：LLM 直接在**全宇宙**上用数据工具自己筛、自己选（无预筛池）。

- 代码只提供 PIT 快照与 3 个工具：screen / count / get_fields；
- 模型自行定条件、取候选（每次≤50 行，匿名 C 码），最后选 10 个等权持有 10 日；
- 逐条记录工具调用（契约层）与最终 picks；⛔ 人筛、⛔ 表外信息。
输出 logs/tmp/_mc4/_agent_runs.jsonl（可续跑）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import pathlib
import re
import sys
import time
import urllib.request
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, r"C:/Users/<USER>\finagent")
sys.path.insert(0, r"C:/Users/<USER>\finagent\scripts")

from src.agent.factor_library import compute_factor  # noqa: E402
from _mc4_fwd_eval import prepare  # noqa: E402

OUT = pathlib.Path("logs/tmp/_mc4/_agent_runs.jsonl")
MODEL = "deepseek-flash"
FIELDS = ["ret20", "ret60", "vol20", "tz", "lamt", "pe", "pb", "mv",
          "roe", "nm", "rev_g", "np_g", "dta", "sue"]
TOOL_DEFS = [
    {"type": "function", "function": {
        "name": "screen",
        "description": "按条件筛选全宇宙，返回最多 50 行匿名候选（字段见 system）",
        "parameters": {"type": "object", "properties": {
            "filters": {"type": "object", "description":
                        "如 {'roe_min':15,'rev_g_min':20,'pe_max':30,'industry':'银行'}；"
                        "支持 <field>_min/_max 与 industry"},
            "sort_by": {"type": "string", "enum": FIELDS},
            "descending": {"type": "boolean"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 50}},
            "required": ["filters"]}}},
    {"type": "function", "function": {
        "name": "count",
        "description": "返回满足条件的股票数",
        "parameters": {"type": "object", "properties": {
            "filters": {"type": "object"}}, "required": ["filters"]}}},
    {"type": "function", "function": {
        "name": "get_fields",
        "description": "按匿名代码取字段（最多 20 个）",
        "parameters": {"type": "object", "properties": {
            "codes": {"type": "array", "items": {"type": "string"}}},
            "required": ["codes"]}}},
]
SYSTEM = """你是 A 股选股助手。代码只给你决策日收盘的 PIT 快照与 3 个数据工具（screen/count/get_fields）。
任务：在**全宇宙**上自己定条件、自己筛，最后选 10 只等权持有 10 个交易日。⛔ 不做资产配置/择时/交易执行。
只能依据工具返回的数据；不得使用表外信息、不得臆造。
字段：ret20/ret60=20/60日收益(%)；vol20=20日波动(%)；tz=换手率z；lamt=log10成交额；
pe/pb=估值；mv=总市值(亿)；roe=ROE(%,未年化)；nm=净利率(%)；rev_g=营收增速(%)；
np_g=净利增速(%)；dta=资产负债率(%)；sue=盈利惊喜(z)。
最终必须只输出一个 JSON（不要解释）：
{"picks":["C07",...共10个],"reasons":{"C07":"≤30字，引用一个字段"}}
"""


def _key() -> str:
    if os.environ.get("DEEPSEEK_API_KEY"):
        return os.environ["DEEPSEEK_API_KEY"]
    p = pathlib.Path(r"C:/Users/<USER>\finagent\.env")
    if p.exists():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("DEEPSEEK_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def call(msgs, key):
    body = json.dumps({"model": MODEL, "messages": msgs, "tools": TOOL_DEFS,
                       "tool_choice": "auto", "temperature": 0.0,
                       "max_tokens": 8192}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
                                 data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=300) as r:
        j = json.loads(r.read().decode("utf-8", "replace"))
    return (j.get("choices") or [{}])[0].get("message") or {}, (j.get("usage") or {})


def apply_filters(u: pd.DataFrame, f: dict) -> pd.DataFrame:
    out = u
    for k, v in (f or {}).items():
        if k == "industry":
            out = out[out["industry"].astype(str) == str(v)]
        elif k.endswith("_min"):
            col = k[:-4]
            if col in out:
                out = out[pd.to_numeric(out[col], errors="coerce") >= float(v)]
        elif k.endswith("_max"):
            col = k[:-4]
            if col in out:
                out = out[pd.to_numeric(out[col], errors="coerce") <= float(v)]
    return out


def rows_of(df: pd.DataFrame, limit: int) -> list[dict]:
    out = []
    for _, r in df.head(limit).iterrows():
        d = {"anon": r["anon"]}
        for c in FIELDS:
            v = r.get(c)
            d[c] = None if v is None or (isinstance(v, float) and not math.isfinite(v)) else (
                round(float(v), 2) if isinstance(v, (int, float, np.floating)) else v)
        d["industry"] = r.get("industry")
        out.append(d)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2025-11-01")
    ap.add_argument("--end", default="2026-10-31")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--max-rounds", type=int, default=8)
    a = ap.parse_args()
    d0, d1 = date.fromisoformat(a.start), date.fromisoformat(a.end)
    prep = prepare(d0, d1, extra_cols=["close", "pe_ttm", "pb", "roe_avg",
                                       "net_margin", "revenue_growth", "profit_growth",
                                       "debt_to_asset", "fpit_sue", "industry"],
                   freq="M", h=10, st_mode="none")
    work = prep.work
    feats = {
        "ret20": pd.Series(compute_factor(work, "ret", {"days": 20})).to_numpy(float) * 100,
        "ret60": pd.Series(compute_factor(work, "ret", {"days": 60})).to_numpy(float) * 100,
        "vol20": pd.Series(compute_factor(work, "idio_vol", {})).to_numpy(float),
        "tz": pd.Series(compute_factor(work, "turnover_zscore", {})).to_numpy(float),
        "sue": pd.Series(compute_factor(work, "fpit_sue", {})).to_numpy(float),
    }
    key = _key()
    dates = prep.dates[:a.limit] if a.limit else prep.dates
    done = set()
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["date"])
            except Exception:
                pass
    for d in dates:
        if d.isoformat() in done:
            continue
        base = prep.day_base[d]
        pos = prep.pos_by_date[d]
        day = work.iloc[pos]
        mask = base["mask"].to_numpy()
        tmp = day.loc[mask].copy()
        for k in ("ret20", "ret60", "vol20", "tz", "sue"):
            tmp[k] = feats[k][pos][mask]
        # 匿名：随机打乱后 C001..Cnnn（映射不进提示）
        seed = int(hashlib.sha256(f"{d}-agent".encode()).hexdigest()[:8], 16)
        tmp = tmp.sample(frac=1.0, random_state=seed).reset_index(drop=True)
        tmp["anon"] = [f"C{i+1:03d}" for i in range(len(tmp))]
        tmp["lamt"] = np.log10(np.maximum(1.0, pd.to_numeric(tmp["amount"], errors="coerce")))
        tmp["pe"] = pd.to_numeric(tmp["pe_ttm"], errors="coerce")
        tmp["pb"] = pd.to_numeric(tmp["pb"], errors="coerce")
        tmp["mv"] = pd.to_numeric(tmp["total_mv"], errors="coerce") / 1e4
        tmp["roe"] = pd.to_numeric(tmp["roe_avg"], errors="coerce")
        tmp["nm"] = pd.to_numeric(tmp["net_margin"], errors="coerce")
        tmp["rev_g"] = pd.to_numeric(tmp["revenue_growth"], errors="coerce")
        tmp["np_g"] = pd.to_numeric(tmp["profit_growth"], errors="coerce")
        tmp["dta"] = pd.to_numeric(tmp["debt_to_asset"], errors="coerce")
        u = tmp
        anon2code = dict(zip(u["anon"], u["code"].astype(str).str.zfill(6)))
        msgs = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"宇宙共 {len(u)} 只。请开始用工具筛选，"
                                            f"最多 {a.max_rounds} 轮工具调用，最后输出 10 个 picks。"}]
        tool_log, usage_all, content = [], {}, ""
        for rnd in range(a.max_rounds):
            msg, usage = call(msgs, key)
            usage_all = usage
            tcs = msg.get("tool_calls") or []
            if not tcs:
                content = msg.get("content") or ""
                break
            msgs.append({"role": "assistant", "content": msg.get("content") or "",
                         "tool_calls": tcs})
            for tc in tcs:
                fn = tc.get("function") or {}
                name = fn.get("name")
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {}
                if name == "screen":
                    sub = apply_filters(u, args.get("filters") or {})
                    sb = args.get("sort_by")
                    if sb in sub:
                        sub = sub.sort_values(sb, ascending=not bool(args.get("descending")))
                    res = rows_of(sub, int(args.get("limit") or 20))
                elif name == "count":
                    res = {"count": int(len(apply_filters(u, args.get("filters") or {})))}
                elif name == "get_fields":
                    codes = [str(x).upper() for x in (args.get("codes") or [])][:20]
                    res = rows_of(u[u["anon"].isin(codes)], 20)
                else:
                    res = {"error": "unknown tool"}
                tool_log.append({"tool": name, "args": args,
                                 "n": len(res) if isinstance(res, list) else None})
                msgs.append({"role": "tool", "tool_call_id": tc.get("id"),
                             "content": json.dumps(res, ensure_ascii=False)[:12000]})
        picks = []
        m = re.search(r"\{.*\}", content or "", re.S)
        if m:
            try:
                obj = json.loads(m.group(0))
                picks = [str(x).strip().upper() for x in (obj.get("picks") or [])]
            except json.JSONDecodeError:
                pass
        valid = (len(picks) == 10 and len(set(picks)) == 10
                 and all(p in anon2code for p in picks))
        rec = {"date": d.isoformat(), "picks": picks, "valid": valid,
               "codes": [anon2code.get(p) for p in picks],
               "tool_log": tool_log, "n_tools": len(tool_log),
               "usage": usage_all, "raw": (content or "")[:6000],
               "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        with OUT.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(d, "tools", len(tool_log), "valid", valid, "picks", len(picks), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
