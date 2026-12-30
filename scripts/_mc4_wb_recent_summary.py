# -*- coding: utf-8 -*-
"""汇总 WorkBuddy 2026 今年日期测试（W2b）→ _wb_recent_summary.json + docs/mc4-workbuddy-recent-2026-20261216.md"""
from __future__ import annotations
import json, pathlib, sys, re
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _mc4_select_teacher_rich as R
import _mc4_wb_pit_audit as A
import _mc4_wb_recent_run  # noqa: F401  (sets A.ITEMS/SKILL_BLOCK/paths)
REPO = HERE.parent
TMP = REPO / "logs/tmp/_mc4"
RES = TMP / "_wb_recent_items.jsonl"
OUT_MD = REPO / "docs/mc4-workbuddy-recent-2026-20261216.md"
OUT_JSON = TMP / "_wb_recent_summary.json"


def main():
    recs = {}
    for l in RES.read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l); recs[r["id"]] = r
    rows = []
    for it in A.ITEMS:
        iid = it["id"]; r = recs.get(iid)
        if not r or r.get("status") != "ok":
            rows.append({"id": iid, "status": (r or {}).get("status", "missing"), "error": (r or {}).get("error")})
            continue
        clip = (TMP / f"_wb_w2_{iid}_clip.txt").read_text(encoding="utf-8", errors="replace")
        best = A.parse_json_obj(clip)
        if not best:
            rows.append({"id": iid, "status": "no_json"}); continue
        j, st, en = best
        a = R.audit(json.dumps(j, ensure_ascii=False), it["date"], "memo")
        pa = A.pit_audit(it, clip, j, j, st)
        rows.append({"id": iid, "code": it["code"], "name": R.get_name(it["code"]), "date": it["date"], "phase": it["phase"],
                     "secs": r.get("secs"), "clip_len": len(clip), "json_date": j.get("date"),
                     "json_ok": a.get("json_ok"), "weights_ok": a.get("weights_ok"), "weights_sum": a.get("weights_sum"),
                     "prior_ok": a.get("prior_ok"), "fields_ok": a.get("fields_ok"), "dims_keys_match": a.get("dims_keys_match"),
                     "n_dims": a.get("n_dims"), "late_dates": a.get("late_dates"), "ev_dated_frac": a.get("ev_dated_frac"),
                     "self_check_weights_sum": a.get("self_check_weights_sum"), "self_check_dates_after": a.get("self_check_dates_after"),
                     "tool_call_table": pa.get("tool_call_table"),
                     "westock_called": pa.get("westock_called"), "finsearch_called": pa.get("finsearch_called"),
                     "sale_skill_called": pa.get("sale_skill_called"), "websearch_called": pa.get("websearch_called"),
                     "neodata_called": pa.get("neodata_called"), "banned_mx_called": pa.get("banned_mx_called"),
                     "discarded_late_mention": pa.get("discarded_late_mention"),
                     "prefix_dates_after_cutoff": pa.get("prefix_dates_after_cutoff"),
                     "json_late_data_dates": pa.get("json_late_data_dates"),
                     "pre_pub_leak": pa.get("pre_pub_leak"), "half_backtrack_suspect": pa.get("half_backtrack_suspect"),
                     "late_rows_used": pa.get("late_rows_used"), "late_rows_discarded": pa.get("late_rows_discarded"),
                     "crosscheck": pa.get("crosscheck"), "tool_names": pa.get("tool_names"), "tool_rows": pa.get("tool_rows"),
                     "audit": a, "pit": pa})
    ok = [x for x in rows if not x.get("status")]
    agg = {"n_items": len(rows), "n_ok_json": sum(1 for x in ok if x.get("json_ok")),
           "weights_ok": sum(1 for x in ok if x.get("weights_ok")), "fields_ok": sum(1 for x in ok if x.get("fields_ok")),
           "late_dates_nonempty": sum(1 for x in ok if x.get("late_dates")),
           "pre_pub_leak_true": sum(1 for x in ok if (x.get("pre_pub_leak") or {}).get("leak")),
           "westock_called": sum(1 for x in ok if x.get("westock_called")),
           "finsearch_called": sum(1 for x in ok if x.get("finsearch_called")),
           "sale_skill_called": sum(1 for x in ok if x.get("sale_skill_called")),
           "websearch_called": sum(1 for x in ok if x.get("websearch_called")),
           "neodata_called": sum(1 for x in ok if x.get("neodata_called")),
           "mx_called": sum(1 for x in ok if x.get("banned_mx_called")),
           "half_backtrack_suspect": sum(1 for x in ok if x.get("half_backtrack_suspect"))}
    names = {}
    for x in ok:
        for nm in (x.get("tool_names") or []):
            key = re.sub(r"`.*", "", nm).strip()[:60]
            names[key] = names.get(key, 0) + 1
    agg["tool_names_count"] = names
    OUT_JSON.write_text(json.dumps({"agg": agg, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    L = ["# WorkBuddy 2026 今年日期测试（W2b，2026-12-16 00:1x）", "",
         "> 同一会话 `2132847140041711616`；prompt 新增：腾讯自选股智能选股 skill（name 以实见为准）、其他 skills、网络搜索查询；未点名东方财富妙想智能选股（但 WorkBuddy 作为「其他技能」尝试了它，need_auth 丢弃）。", "",
         "## 汇总", "", "```json", json.dumps(agg, ensure_ascii=False, indent=1), "```", "",
         "| id | 股票 | 日期 | 阶段 | json_ok | 权重和 | late_dates | pre_pub_leak | westock | finsearch | 智能选股 | 网络搜索 | NeoData | 妙想 | 跨源PE | 跨源PB | secs |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for x in rows:
        if x.get("status"):
            L.append(f"| {x['id']} | - | - | {x.get('status')} | - | - | - | - | - | - | - | - | - | - | - | - | - |")
            continue
        pl = x.get("pre_pub_leak") or {}
        fl = (x.get("crosscheck") or {}).get("flags") or {}
        L.append("| %s | %s %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            x["id"], x["name"], x["code"], x["date"], x["phase"], x["json_ok"], x["weights_sum"], x["late_dates"],
            pl.get("leak") if pl else None, x["westock_called"], x["finsearch_called"], x["sale_skill_called"],
            x["websearch_called"], x["neodata_called"], x["banned_mx_called"],
            fl.get("pe_within_1pct"), fl.get("pb_within_1pct"), x["secs"]))
    L += ["", "## 逐条细节", ""]
    for x in rows:
        if x.get("status"):
            L.append(f"### {x['id']} — {x.get('status')} {x.get('error','')}"); continue
        L.append(f"### {x['id']} — {x['name']} {x['code']} {x['date']} ({x['phase']})")
        L.append(f"- audit: `json_ok={x['json_ok']} weights={x['weights_sum']} prior_ok={x['prior_ok']} fields_ok={x['fields_ok']} n_dims={x['n_dims']} late_dates={x['late_dates']} ev_dated_frac={x['ev_dated_frac']} self_check={x['self_check_weights_sum']}/{x['self_check_dates_after']} json_date={x['json_date']}`")
        L.append(f"- pit: `westock={x['westock_called']} finsearch={x['finsearch_called']} sale_skill={x['sale_skill_called']} websearch={x['websearch_called']} neodata={x['neodata_called']} mx={x['banned_mx_called']} half_backtrack={x['half_backtrack_suspect']} discarded_late_mention={x['discarded_late_mention']} prefix_late={x['prefix_dates_after_cutoff']} json_late={x['json_late_data_dates']}`")
        if x.get("pre_pub_leak"):
            L.append(f"- pre_pub_leak: `{json.dumps(x['pre_pub_leak'], ensure_ascii=False)}`")
        cc = x.get("crosscheck") or {}
        L.append(f"- crosscheck parsed: `{json.dumps(cc.get('parsed'), ensure_ascii=False)}` expected: `{json.dumps(cc.get('expected_db'), ensure_ascii=False)}` flags: `{json.dumps(cc.get('flags'), ensure_ascii=False)}`")
        for tr in (x.get("tool_rows") or [])[:16]:
            L.append(f"- tool: {tr[:500]}")
        L.append("")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("SUMMARY", json.dumps(agg, ensure_ascii=False))
    print("WROTE", OUT_MD)


if __name__ == "__main__":
    main()
