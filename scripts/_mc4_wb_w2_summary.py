# -*- coding: utf-8 -*-
"""汇总 WorkBuddy W2 PIT 审计（读 _wb_w2_items.jsonl + clip/response，重算 PIT 专项，写报告）。"""
from __future__ import annotations
import json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _mc4_select_teacher_rich as R
import _mc4_wb_pit_audit as A
REPO = HERE.parent
TMP = REPO / "logs/tmp/_mc4"
RES = TMP / "_wb_w2_items.jsonl"
OUT_MD = REPO / "docs/mc4-workbuddy-w2-pit-audit-20261215.md"
OUT_JSON = TMP / "_wb_w2_summary.json"


def main():
    recs = {}
    for l in RES.read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l); recs[r["id"]] = r
    rows = []; details = []
    for it in A.ITEMS:
        iid = it["id"]; r = recs.get(iid)
        if not r or r.get("status") != "ok":
            rows.append({"id": iid, "status": (r or {}).get("status", "missing"), "error": (r or {}).get("error")})
            continue
        clip_path = TMP / f"_wb_w2_{iid}_clip.txt"
        clip = clip_path.read_text(encoding="utf-8", errors="replace")
        best = A.parse_json_obj(clip)
        if not best:
            rows.append({"id": iid, "status": "no_json"}); continue
        j, st, en = best
        a = R.audit(json.dumps(j, ensure_ascii=False), it["date"], "memo")
        pa = A.pit_audit(it, clip, j, j, st)
        row = {"id": iid, "code": it["code"], "name": R.get_name(it["code"]), "date": it["date"], "phase": it["phase"],
               "secs": r.get("secs"), "clip_len": len(clip),
               "json_ok": a.get("json_ok"), "weights_ok": a.get("weights_ok"), "weights_sum": a.get("weights_sum"),
               "prior_ok": a.get("prior_ok"), "fields_ok": a.get("fields_ok"), "dims_keys_match": a.get("dims_keys_match"),
               "n_dims": a.get("n_dims"), "late_dates": a.get("late_dates"), "ev_dated_frac": a.get("ev_dated_frac"),
               "self_check_weights_sum": a.get("self_check_weights_sum"), "self_check_dates_after": a.get("self_check_dates_after"),
               "westock_called": pa.get("westock_called"), "finsearch_called": pa.get("finsearch_called"),
               "banned_mx_called": pa.get("banned_mx_called"), "tool_call_table": pa.get("tool_call_table"),
               "discarded_late_mention": pa.get("discarded_late_mention"),
               "prefix_dates_after_cutoff": pa.get("prefix_dates_after_cutoff"),
               "json_late_data_dates": pa.get("json_late_data_dates"),
               "pre_pub_leak": pa.get("pre_pub_leak"), "half_backtrack_suspect": pa.get("half_backtrack_suspect"),
               "crosscheck": pa.get("crosscheck"), "tool_rows": pa.get("tool_rows"),
               "audit": a, "pit": pa}
        rows.append(row)
    n = len([x for x in rows if x.get("status") is None])
    agg = {
        "n_items": len(rows), "n_ok_json": sum(1 for x in rows if x.get("json_ok")),
        "weights_ok": sum(1 for x in rows if x.get("weights_ok")),
        "fields_ok": sum(1 for x in rows if x.get("fields_ok")),
        "late_dates_nonempty": sum(1 for x in rows if x.get("late_dates")),
        "pre_pub_leak_true": sum(1 for x in rows if (x.get("pre_pub_leak") or {}).get("leak")),
        "westock_called": sum(1 for x in rows if x.get("westock_called")),
        "finsearch_called": sum(1 for x in rows if x.get("finsearch_called")),
        "banned_mx_called": sum(1 for x in rows if x.get("banned_mx_called")),
        "half_backtrack_suspect": sum(1 for x in rows if x.get("half_backtrack_suspect")),
    }
    OUT_JSON.write_text(json.dumps({"agg": agg, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    L = ["# WorkBuddy W2 PIT 审计结果（2026-12-15，3 股 × 3 日）", "",
         "> 脚本：`scripts/_mc4_wb_pit_audit.py`（采集）+ `_mc4_wb_w2_summary.py`（汇总）；同一会话 `2132847140041711616`；prompt 点名 腾讯自选股-金融数据查询 + 金融资讯搜索（腾讯自选股团队）；用户指示 **东方财富妙想智能选股不用**。", "",
         "## 汇总", "", "```json", json.dumps(agg, ensure_ascii=False, indent=1), "```", "",
         "| id | 股票 | 日期 | 阶段 | json_ok | 权重和 | 13维/字段 | late_dates | pre_pub_leak | westock | finsearch | 丢弃最新 | 跨源PB | 跨源5d | secs |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for x in rows:
        if x.get("status"):
            L.append(f"| {x['id']} | - | - | {x.get('status')} | - | - | - | - | - | - | - | - | - | - | - |")
            continue
        pl = x.get("pre_pub_leak") or {}
        cfl = (x.get("crosscheck") or {}).get("flags") or {}
        L.append("| %s | %s %s | %s | %s | %s | %s | %s/%s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            x["id"], x["name"], x["code"], x["date"], x["phase"], x["json_ok"], x["weights_sum"],
            x["n_dims"], x["fields_ok"], x["late_dates"], pl.get("leak") if pl else None,
            x["westock_called"], x["finsearch_called"], x["discarded_late_mention"],
            cfl.get("pb_within_1pct"), cfl.get("chg5_within_0.1pp"), x["secs"]))
    L += ["", "## 逐条细节", ""]
    for x in rows:
        if x.get("status"):
            L.append(f"### {x['id']} — {x.get('status')} {x.get('error','')}")
            continue
        L.append(f"### {x['id']} — {x['name']} {x['code']} {x['date']} ({x['phase']})")
        L.append(f"- audit: `json_ok={x['json_ok']} weights={x['weights_sum']} prior_ok={x['prior_ok']} fields_ok={x['fields_ok']} n_dims={x['n_dims']} late_dates={x['late_dates']} ev_dated_frac={x['ev_dated_frac']} self_check={x['self_check_weights_sum']}/{x['self_check_dates_after']}`")
        L.append(f"- pit: `westock_called={x['westock_called']} finsearch_called={x['finsearch_called']} banned_mx={x['banned_mx_called']} discarded_late={x['discarded_late_mention']} prefix_late_dates={x['prefix_dates_after_cutoff']} json_late_dates={x['json_late_data_dates']} half_backtrack={x['half_backtrack_suspect']}`")
        if x.get("pre_pub_leak"):
            L.append(f"- pre_pub_leak: `{json.dumps(x['pre_pub_leak'], ensure_ascii=False)}`")
        cc = x.get("crosscheck") or {}
        L.append(f"- crosscheck parsed: `{json.dumps(cc.get('parsed'), ensure_ascii=False)}` expected: `{json.dumps(cc.get('expected_db'), ensure_ascii=False)}` flags: `{json.dumps(cc.get('flags'), ensure_ascii=False)}`")
        for tr in (x.get("tool_rows") or [])[:4]:
            L.append(f"- tool_row: {tr[:400]}")
        L.append("")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("SUMMARY", json.dumps(agg, ensure_ascii=False))
    print("WROTE", OUT_MD)


if __name__ == "__main__":
    main()
