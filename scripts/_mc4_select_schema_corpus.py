# -*- coding: utf-8 -*-
"""选股蒸馏语料：用户输入（NL 问法）→ 老师（DeepSeek）条件 schema。

- 字段目录 = 标准化数据源字段（妙想/问财 的字段），⛔ 不列自建因子；
- 每条：(问法, 目录) → schema JSON；训练器三件套（tasks/train_prompts/y_hard）；
- 切分按问法 hash；y = schema 字符串（--target-raw）。
输出 logs/tmp/_mc4/mc4_select_schema_20261212/{train,test}/ + _select_schema_raw.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, r"C:/Users/<USER>\finagent")
sys.path.insert(0, r"C:/Users/<USER>\finagent\evals")
from run import build_prompt  # noqa: E402

ROOT = pathlib.Path("logs/tmp/_mc4/mc4_select_schema_20261212")
RAW = pathlib.Path("logs/tmp/_mc4/_select_schema_raw.jsonl")

CATALOG = """可用字段（标准化数据源；单位/口径）：
- main_net_5d / main_net_20d：近5/20日主力净额（亿元）
- roe_w：加权ROE（%，最新季报）
- pe_ttm / pb：市盈率TTM / 市净率
- ret5 / ret20 / ret60：5/20/60日涨跌幅（%）
- turnover：换手率（%）；amount：成交额（元）；mv：总市值（亿元）
- industry：申万一级行业（等值）
- news_score：消息面分数（0-100，越高越好）
- ann_cnt_5d：近5日公告数；limit_nums：最近连板数（0=未上榜）
- fund_ratio：最新季度基金持仓比例合计（%）
- holder_chg：股东户数环比变化（%）
- north_flow / margin_bal：北向/两融（仅市场聚合，不可按个股筛）
规则：只准用上面字段；概念筛选用 industry 等值；输出 JSON schema
{"as_of":"用户给定的日期","horizon":"T+1|W|M|Q|Y|shock","universe":"main|all",
 "filters":[{"field":"<字段>","op":">=|<=|>|<|==|!=","value":<数字或字符串>}],
 "sort":{"field":"<字段>","desc":true},"top_k":<1..200>}
没提到的排序/数量给默认（按 mv 降序，top_k=50）；不得编造字段。"""
QUERIES = [
    "近5日主力净流入为正、ROE>15、PE<30 的股票，按主力净流入降序取20只",
    "PE<15、PB<1、ROE>10 的股票，按ROE降序取20只",
    "近20日涨幅前20的股票",
    "近5日涨幅为正、换手率<5%、市值>100亿的股票",
    "ROE>15、营收增速>20%、净利增速>20%的股票",
    "近5日有负面新闻、且主力净流入为正的股票",
    "近5日公告数最多的20只股票",
    "近5日涨停连板数≥2的股票",
    "基金持仓比例>5%的股票，按持仓比例降序",
    "股东户数环比下降>10%的股票",
    "本周主力净流入前30的股票",
    "本月涨幅前30、PE<30的股票",
    "本季ROE>20%、负债率<50%的股票",
    "今年涨幅前20、市值>500亿的股票",
    "近20日波动最低的30只股票",
    "近5日主力净流入/成交额>5%的股票",
    "PE<20、ROE>12、近20日涨幅<0 的股票（低估值+回调）",
    "行业=银行、ROE>10、PB<1 的股票",
    "行业=医药生物、近20日涨幅前10的股票",
    "行业=电子、主力净流入为正、PE<40 的股票",
    "近5日消息面分数>60、主力净流入为正的股票",
    "近20日涨幅>20%、换手率>10%的股票（强势高换手）",
    "市值<50亿、ROE>15 的股票（小盘高质量）",
    "市值>1000亿、PE<15、ROE>10 的股票（大盘价值）",
    "近60日涨幅<0、PE<20、ROE>10 的股票（长期回调+价值）",
    "近5日主力净流入为负、但ROE>20 的股票（错杀？）",
    "近20日涨幅为正、近5日主力净流入为负的股票（背离）",
    "近5日公告数>3、市值>100亿的股票",
    "近5日涨停、且基金持仓比例>3%的股票",
    "行业=食品饮料、PE<25、ROE>15 的股票",
    "近5日主力净流入前50、且PB<2 的股票",
]


def key() -> str:
    if os.environ.get("DEEPSEEK_API_KEY"):
        return os.environ["DEEPSEEK_API_KEY"]
    p = pathlib.Path(r"C:/Users/<USER>\finagent\.env")
    if p.exists():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("DEEPSEEK_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def call_ds(user: str) -> str:
    body = json.dumps({"model": "deepseek-flash",
                       "messages": [{"role": "system", "content": CATALOG},
                                    {"role": "user", "content": user}],
                       "max_tokens": 3000, "temperature": 0.0}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key()})
    with urllib.request.urlopen(req, timeout=180) as r:
        j = json.loads(r.read().decode("utf-8", "replace"))
    return ((j.get("choices") or [{}])[0].get("message") or {}).get("content") or ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    qs = QUERIES[:a.limit] if a.limit else QUERIES
    done = set()
    if RAW.exists():
        for l in RAW.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(l)["query"])
            except Exception:
                pass
    for q in qs:
        if q in done:
            continue
        user = f"{CATALOG}\n\n问法：{q}\n日期：2026-12-11"
        raw = call_ds(user)
        m = re.search(r"\{.*\}", raw, re.S)
        schema, ok = None, False
        if m:
            try:
                schema = json.loads(m.group(0))
                ok = bool(schema.get("filters") is not None)
            except json.JSONDecodeError:
                pass
        rec = {"query": q, "schema": schema, "ok": ok, "raw": raw[:2000]}
        with RAW.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("OK" if ok else "BAD", q[:30], json.dumps(schema, ensure_ascii=False)[:120], flush=True)

    rows = [json.loads(l) for l in RAW.read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = [r for r in rows if r.get("ok")]
    for part in ("train", "test"):
        rows_p = [r for r in rows
                  if (int(hashlib.sha256(r["query"].encode()).hexdigest()[:8], 16) % 100 < 20)
                  == (part == "test")]
        out = ROOT / part
        out.mkdir(parents=True, exist_ok=True)
        tasks, prompts, ys = [], [], []
        for r in rows_p:
            qid = "sel_" + hashlib.sha256(r["query"].encode()).hexdigest()[:10]
            inp = f"{CATALOG}\n\n问法：{r['query']}\n日期：2026-12-11"
            t = {"id": qid, "type": "format", "input": inp, "criteria": {},
                 "skeleton_id": "sk_select_schema", "slots": {}}
            tasks.append(t)
            prompts.append({"id": qid, "prompt": build_prompt(t)})
            ys.append({"id": qid, "y_hard": json.dumps(r["schema"], ensure_ascii=False)})
        for name, data in (("tasks.jsonl", tasks), ("train_prompts.jsonl", prompts),
                           ("y_hard.jsonl", ys)):
            (out / name).write_text(
                "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in data),
                encoding="utf-8")
        print(part, len(tasks))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
