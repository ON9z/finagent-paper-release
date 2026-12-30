# -*- coding: utf-8 -*-
"""小增速 PEG 100 题（growth 0.1–5%）：代理实测在此族有 100× 标度错；学生代码精确。"""
from __future__ import annotations
import json,pathlib,random,sqlite3
DB=r"<EXCLUDED_DATA_ROOT>/database/market_data.db"; TMP=pathlib.Path("logs/tmp/_mc4")
def load_codes(paths):
    out=set()
    for p in paths:
        try:
            for l in pathlib.Path(p).read_text(encoding='utf-8').splitlines():
                if not l.strip(): continue
                r=json.loads(l)
                for c in [r.get("code")]+[s.get("code") for s in (r.get("sources") or [])]:
                    if c and len(str(c))==6: out.add(str(c))
        except Exception: pass
    return out
def main():
    con=sqlite3.connect(f"file:{DB}?mode=ro",uri=True); cur=con.cursor()
    D="2026-12-10"; rng=random.Random(20261300)
    excl=load_codes([TMP/f for f in ("_calc_battery.jsonl","_quote_battery_train.jsonl","_quote_train.jsonl",
        "_quote_eval.jsonl","_openbook_tasks.jsonl","_battery_confirm.jsonl","_quote_battery_eval.jsonl",
        "_fresh50.jsonl","_product40.jsonl","_gov120.jsonl","_hard150.jsonl","_hard_train400.jsonl",
        "_ood_dev200.jsonl","_ood_test200.jsonl","_distill_seeds200.jsonl")])
    rows=cur.execute("SELECT code,pe_ttm FROM stock_daily_qfq WHERE date=? AND pe_ttm IS NOT NULL AND close>0",(D,)).fetchall()
    fin={c:g for c,g in cur.execute(
        "SELECT code,profit_growth FROM fundamental_indicators "
        "WHERE report_date=(SELECT MAX(report_date) FROM fundamental_indicators)")}
    pool=[c for c,pe in rows if c not in excl and fin.get(c) is not None and 0.1<=fin[c]<=5.0]
    rng.shuffle(pool); out=[]
    for c in pool[:100]:
        pe=dict(rows)[c]; g=fin[c]; gold=round(pe/g,2)
        out.append({"id":f"pg_{len(out):03d}","kind":"peg","code":c,"date":D,
            "question":(f"{c} 的 PEG（PE_TTM ÷ 净利同比增速）是多少？口径：增速以百分数数值代入"
                        f"（如 {g} 表示 {g}%），保留 2 位小数；只答数值。"),
            "gold":gold,"sources":[{"table":"stock_daily_qfq","code":c,"date":D,"field":"pe_ttm","value":pe},
                                    {"table":"fundamental_indicators","code":c,"field":"profit_growth","value":g}]})
    (TMP/'_peg_hard100.jsonl').write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in out)+"\n",encoding='utf-8')
    import collections
    print("peg hard",len(out),"growth range",min(fin[x['code']] for x in out),max(fin[x['code']] for x in out))
    con.close(); return 0
if __name__=='__main__': raise SystemExit(main())
