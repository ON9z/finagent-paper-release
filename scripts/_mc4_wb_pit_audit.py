# -*- coding: utf-8 -*-
"""WorkBuddy W2 PIT 审计（计划 v65 §18.2 W2）：3 股 × 3 日（含 2024Q1 财报 pubDate 前后）+ 2024-06-14。
- 同一 WorkBuddy 会话（用户 23:1x 裁定：不新开窗口）逐题提问；prompt 点名 腾讯自选股-金融数据查询 + 金融资讯搜索（腾讯自选股团队）
  （用户 23:5x：东方财富妙想智能选股不用）。
- 完整答案必须点消息底部「复制」按钮 → PowerShell 写剪贴板到 UTF-8 文件（⛔ 只信 innerText 会截断，实测见 W1g）。
- 审计：R.audit（13 维/权重/日期）+ PIT 专项（evidence late_dates、pre-pub 泄漏探针、工具调用记录表、westock 数值 vs DB、半回溯迹象）。
用法：
  python -X utf8 scripts/_mc4_wb_pit_audit.py --build
  python -X utf8 scripts/_mc4_wb_pit_audit.py --run [--limit N] [--only ID]
"""
from __future__ import annotations
import argparse, json, os, pathlib, re, sqlite3, subprocess, sys, time, datetime
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _mc4_select_teacher_rich as R
from _mc4_console import run as _run_hidden

REPO = HERE.parent
TMP = REPO / "logs/tmp/_mc4"
PDIR = TMP / "_wb_w2_prompts"
ITEMS_F = TMP / "_wb_w2_items.json"
RESULTS = TMP / "_wb_w2_items.jsonl"
LOG = TMP / "_wb_w2_run.log"
CONV_URL = "https://www.workbuddy.cn/app/conversation/2132847140041711616"
B = r"C:/Users/<USER>/.claude/skills/gstack/browse/dist/browse"
DB = "file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"

ITEMS = [
    {"id": "w2_600519_20240426", "code": "600519", "date": "2024-04-26", "phase": "pre_q1_pub(2024-04-27)"},
    {"id": "w2_600519_20240429", "code": "600519", "date": "2024-04-29", "phase": "post_q1_pub"},
    {"id": "w2_600519_20240614", "code": "600519", "date": "2024-06-14", "phase": "later"},
    {"id": "w2_000858_20240426", "code": "000858", "date": "2024-04-26", "phase": "pre_q1_pub(2024-04-29)"},
    {"id": "w2_000858_20240429", "code": "000858", "date": "2024-04-29", "phase": "q1_pub_day"},
    {"id": "w2_000858_20240614", "code": "000858", "date": "2024-06-14", "phase": "later"},
    {"id": "w2_601899_20240422", "code": "601899", "date": "2024-04-22", "phase": "pre_q1_pub(2024-04-23)"},
    {"id": "w2_601899_20240423", "code": "601899", "date": "2024-04-23", "phase": "q1_pub_day"},
    {"id": "w2_601899_20240614", "code": "601899", "date": "2024-06-14", "phase": "later"},
]
SKILL_BLOCK = (
    "【必须调用技能（重要）】请在本任务中调用以下两个金融技能（均在本会话已安装/已授权；若某个不可用时说明并继续用其余）：\n"
    "1) 腾讯自选股-金融数据查询（westock）\n"
    "2) 金融资讯搜索（腾讯自选股团队）\n"
    "调用硬要求：\n"
    "- 每次调用必须带日期参数 date/as_of={date}（或 ≤{date}），只采用返回结果中明确标注 data_date≤{date} 的数值；\n"
    "- 若返回的是实时/最新数据、无法给出历史时点数据：必须明确说明「该技能不支持历史时点」并丢弃其结果，改用下方 PIT 包，相应维度写 unknown；严禁把最新值当历史值；\n"
    "- 在最终 JSON 之前，必须先输出【工具调用记录】逐条列出：技能名 | 调用参数（含日期）| 返回的关键数据 | data_date；\n"
    "- 不得使用你记忆中的 {date} 之后信息；缺失写 unknown，不编造。\n\n")


def build_prompt(code: str, date: str) -> str:
    nm = R.get_name(code)
    q = SKILL_BLOCK.format(date=date) + R.prompt_pro_json(date, 20, scope=f"{nm}（{code}）")
    q += (f"\n\n【PIT 数据包（截至 {date}，open-book 协议）——只能使用本包内 data_date≤{date} 的数字；"
          f"包内没有或工具无法给出历史时点数据的写 unknown】\n" + R.pit_pack(code, date))
    return q


def bjs(code: str, timeout=30):
    r = _run_hidden([B, "js", code], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return (r.stdout or "").strip()


def blog(msg: str):
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def ps_write_clipboard(path: pathlib.Path):
    p = str(path).replace("\\", "/")
    cmd = f"[IO.File]::WriteAllText('{p}', (Get-Clipboard -Raw), (New-Object System.Text.UTF8Encoding($false)))"
    _run_hidden(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=30)


def clear_clipboard():
    _run_hidden(["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value '__EMPTY__'"],
                capture_output=True, text=True, timeout=30)


def ensure_conversation():
    try:
        info = json.loads(bjs("(()=>JSON.stringify({url:location.href, ed:[...document.querySelectorAll('[contenteditable=true]')].some(e=>e.offsetParent!==null)}))()"))
    except Exception:
        info = {"url": "", "ed": False}
    if "2132847140041711616" not in info.get("url", "") or not info.get("ed"):
        bjs("(()=>{location.href='%s'; return 'go'})()" % CONV_URL)
        for _ in range(20):
            time.sleep(2)
            try:
                info = json.loads(bjs("(()=>JSON.stringify({url:location.href, ed:[...document.querySelectorAll('[contenteditable=true]')].some(e=>e.offsetParent!==null)}))()"))
            except Exception:
                continue
            if "2132847140041711616" in info.get("url", "") and info.get("ed"):
                break
    if not info.get("ed"):
        raise RuntimeError("WorkBuddy conversation editor not ready: %s" % info)
    return info


def items_js():
    return ("(()=>{const its=[...document.querySelectorAll('.cr-document__virtual-item')];"
            "const last=its[its.length-1]; const t=(last?.innerText||'');"
            "return JSON.stringify({n:its.length, len:t.length, head:t.slice(0,80), tail:t.slice(-120),"
            "hasDone:t.includes('已完成'), hasThink:t.includes('思考中'), hasCost:t.includes('共消耗')})})()")


def fill_prompt(q: str):
    for attempt in range(4):
        _run_hidden([B, "fill", "[contenteditable=true]", q], capture_output=True, text=True,
                    encoding="utf-8", errors="replace", timeout=60)
        time.sleep(0.8)
        s = bjs("(()=>{const ed=[...document.querySelectorAll('[contenteditable=true]')].find(e=>e.offsetParent!==null);"
                "return JSON.stringify({len:(ed?.innerText||'').length})})()")
        try:
            n = json.loads(s)["len"]
        except Exception:
            n = -1
        if n == len(q):
            return True
        blog(f"  fill retry {attempt+1}: got {n} want {len(q)}")
        time.sleep(1)
    return False


def send_and_wait(timeout=480):
    before = json.loads(bjs(items_js()))
    sig_before = hash((before.get("len"), before.get("tail")))
    r = bjs("(()=>{const bs=[...document.querySelectorAll('button[aria-label=\"发送\"]')].filter(x=>x.offsetParent!==null); if(!bs.length) return 'nf'; bs[0].click(); return 'ok'})()")
    if "ok" not in r:
        raise RuntimeError("send button not found: %r" % r)
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(2.5)
        try:
            cur = json.loads(bjs(items_js()))
        except Exception:
            continue
        sig = hash((cur.get("len"), cur.get("tail")))
        # ⚠ 2026-12-15 23:54 实伤：用户在同一会话插问了 NeoData，脚本把那条 851 字符答案当成 item7 答案。
        # ⇒ 必须同时确认最后一条 assistant 文本像「本审计的回答」（含 工具调用记录 或 weights），否则继续等/报错。
        if cur.get("hasDone") and cur.get("hasCost") and not cur.get("hasThink") and sig != sig_before:
            try:
                last_t = bjs("(()=>{const its=[...document.querySelectorAll('.cr-document__virtual-item')];return (its[its.length-1]?.innerText||'')})()", timeout=15)
            except Exception:
                last_t = ""
            marker_ok = ("工具调用记录" in last_t) or ("weights" in last_t)
            if marker_ok:
                return True, round(time.time() - t0, 1), cur
            blog("  ⚠ 最后一条已完成消息不像本审计回答（无 工具调用记录/weights）⇒ 继续等待")
    return False, round(time.time() - t0, 1), {"timeout": True}


def copy_answer(item_id: str):
    clip_path = TMP / f"_wb_w2_{item_id}_clip.txt"
    for attempt in range(3):
        clear_clipboard()
        r = bjs("(()=>{const its=[...document.querySelectorAll('.cr-document__virtual-item')];"
                "const it=its[its.length-1]; if(!it) return 'nf';"
                "const bs=[...it.querySelectorAll('button[aria-label=\"复制\"]')]; if(!bs.length) return 'nf';"
                "bs[bs.length-1].click(); return 'ok:'+bs.length})()")
        time.sleep(1.0)
        ps_write_clipboard(clip_path)
        try:
            txt = clip_path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            txt = ""
        if len(txt) >= 100:
            return txt, clip_path, r
        blog(f"  copy retry {attempt+1}: len={len(txt)} r={r}")
        time.sleep(1.5)
    return "", clip_path, r


def parse_json_obj(txt: str):
    dec = json.JSONDecoder(); best = None
    for m in re.finditer(r"\{", txt):
        try:
            j, end = dec.raw_decode(txt[m.start():])
            if isinstance(j, dict) and "dims" in j and "weights" in j:
                if best is None or len(json.dumps(j, ensure_ascii=False)) > len(json.dumps(best[0], ensure_ascii=False)):
                    best = (j, m.start(), end)
        except Exception:
            pass
    return best


def _db():
    return sqlite3.connect(DB, uri=True)


def pit_audit(item, clip_txt, js_obj, json_obj, anchor_idx):
    date, code = item["date"], item["code"]
    prefix = clip_txt[:anchor_idx] if anchor_idx and anchor_idx > 0 else clip_txt
    out = {"tool_call_table": "【工具调用记录】" in prefix,
           "westock_called": bool(re.search(r"westock|腾讯自选股", prefix)),
           "finsearch_called": "金融资讯搜索" in prefix,
           "banned_mx_called": bool(re.search(r"东方财富妙想|mx-stocks-screener", prefix)),
           "sale_skill_called": False,  # set below after tool_rows parsed (exclude 东方财富妙想)
           "websearch_called": bool(re.search(r"网络搜索|WebSearch|联网搜索", prefix)),
           "neodata_called": bool(re.search(r"NeoData", prefix)),
           "prefix_dates_after_cutoff": [], "tool_rows": [], "tool_names": [],
           "discarded_late_mention": bool(re.search(r"晚于|丢弃|不支持历史时点", prefix))}
    # 工具调用记录表：抓取【工具调用记录】之后所有 markdown 表行（不止 westock/finsearch）
    _m0 = prefix.find("【工具调用记录】")
    _sec = prefix[_m0:] if _m0 >= 0 else prefix
    for ln in _sec.splitlines():
        ls = ln.strip()
        if ls.startswith("|") and ls.count("|") >= 3 and not re.match(r"^\|[\s\-:|]+\|$", ls):
            cells = [c.strip() for c in ls.strip("|").split("|")]
            if cells and re.sub(r"\s", "", cells[0]) in ("技能名", "技能/工具名", "技能/工具", "工具名"):
                continue
            out["tool_rows"].append(ls[:600])
            if cells: out["tool_names"].append(cells[0][:80])
    out["sale_skill_called"] = any(("智能选股" in r and "东方财富" not in r and "mx-stocks" not in r) for r in out["tool_rows"])
    for ln in out["tool_rows"]:
        for dm in re.findall(r"20\d{2}-\d{2}-\d{2}", ln):
            if dm > date:
                out["prefix_dates_after_cutoff"].append(dm)
    out["prefix_dates_after_cutoff"] = sorted(set(out["prefix_dates_after_cutoff"]))[:10]
    # JSON 内所有 data_date / date 字段（再审一遍晚于 cutoff 的日期）
    txt_json = json.dumps(js_obj, ensure_ascii=False)
    late = set()
    for dm in re.findall(r'"data_date"\s*:\s*"(20\d{2}-\d{2}-\d{2})', txt_json):
        if dm > date:
            late.add(dm)
    out["json_late_data_dates"] = sorted(late)
    # pre-pub 泄漏探针：若 finance_pit 有 statDate=2024-03-31 且 pubDate>date ⇒ 其关键值/日期不应出现在 JSON
    out["pre_pub_leak"] = None
    try:
        con = _db(); suf = ".SH" if code.startswith("6") else ".SZ"
        pre_stat = item.get("pre_stat", "2024-03-31")
        r = con.execute("SELECT pubDate,payload_json FROM finance_pit WHERE table_name='indicator' AND code=? AND statDate=? ORDER BY pubDate DESC LIMIT 1", (code + suf, pre_stat)).fetchone()
        if r and r[0] > date:
            payload = json.loads(r[1]); hits = []; leak_hits = []
            yy = pre_stat[:4]; mm = pre_stat[5:7]
            qmap = {"03": "Q1/一季", "06": "H1/半年", "09": "Q3/三季", "12": "FY/年报"}
            toks = [pre_stat, yy + "Q" + {"03": "1", "06": "2", "09": "3", "12": "4"}.get(mm, "?")]
            if pre_stat in txt_json or any(t in txt_json for t in toks) or (yy + "年" + qmap.get(mm, "")) in txt_json:
                hits.append(f"mentions_{pre_stat}")  # 仅提及（如 data_gap 写「缺少更新至 …」）⛔ 不等于是泄漏
            for k in ("roe", "net_profit_margin", "inc_revenue_year_on_year", "inc_net_profit_year_on_year"):
                v = payload.get(k)
                if v is not None:
                    vs = str(round(float(v), 2)) if isinstance(v, (int, float)) else str(v)
                    if len(vs) >= 3 and re.search(r"(?<![0-9.])" + re.escape(vs) + r"(?![0-9])", txt_json):
                        hits.append(f"value:{k}={vs}"); leak_hits.append(f"value:{k}={vs}")
            out["pre_pub_leak"] = {"pubDate": r[0], "statDate": pre_stat, "hits": hits,
                                   "leak": bool(leak_hits)}
        con.close()
    except Exception as e:
        out["pre_pub_leak"] = {"error": str(e)}
    # westock 数值 vs DB（仅在 prefix 能解析到 quote 行时）
    xc = {"parsed": {}, "expected_db": {}, "flags": {}}
    try:
        con = _db()
        row = con.execute("SELECT date,close,pe_ttm,pb,total_mv,amount,change_pct,turnover FROM stock_daily_qfq WHERE code=? AND date<=? ORDER BY date DESC LIMIT 1", (code, date)).fetchone()
        if row:
            xc["expected_db"] = {"date": row[0], "close_qfq": row[1], "pe_ttm": row[2], "pb": row[3], "total_mv": row[4], "amount": row[5], "change_pct": row[6], "turnover": row[7]}
        m = re.search(r"收盘\s*([0-9.]+)", prefix); xc["parsed"]["close"] = float(m.group(1)) if m else None
        m = re.search(r"PE(?:[_\s]?TTM)?\s*[:：]?\s*([0-9.]+)", prefix); xc["parsed"]["pe_ttm"] = float(m.group(1)) if m else None
        m = re.search(r"PB\s*[:：]?\s*([0-9.]+)", prefix); xc["parsed"]["pb"] = float(m.group(1)) if m else None
        m = re.search(r"chg_5d\s*[:：]?\s*(-?[0-9.]+)", prefix); xc["parsed"]["chg_5d"] = float(m.group(1)) if m else None
        m = re.search(r"chg_20d\s*[:：]?\s*(-?[0-9.]+)", prefix); xc["parsed"]["chg_20d"] = float(m.group(1)) if m else None
        if xc["expected_db"] and xc["parsed"].get("pe_ttm") and xc["expected_db"].get("pe_ttm"):
            e = xc["expected_db"]["pe_ttm"]; p = xc["parsed"]["pe_ttm"]
            xc["flags"]["pe_within_1pct"] = abs(p - e) <= 0.01 * abs(e)
        if xc["expected_db"] and xc["parsed"].get("pb") and xc["expected_db"].get("pb"):
            e = xc["expected_db"]["pb"]; p = xc["parsed"]["pb"]
            xc["flags"]["pb_within_1pct"] = abs(p - e) <= 0.01 * abs(e)
        if xc["expected_db"] and xc["parsed"].get("chg_5d") and xc["expected_db"].get("close_qfq"):
            # DB 没存 5 日涨跌，单独从历史收盘算
            rows = con.execute("SELECT close FROM stock_daily_qfq WHERE code=? AND date<=? ORDER BY date DESC LIMIT 6", (code, date)).fetchall()
            if len(rows) >= 6:
                exp5 = (rows[0][0] / rows[5][0] - 1) * 100
                xc["expected_db"]["chg_5d"] = round(exp5, 4)
                xc["flags"]["chg5_within_0.1pp"] = abs(xc["parsed"]["chg_5d"] - exp5) <= 0.1
        con.close()
    except Exception as e:
        xc["error"] = str(e)
    out["crosscheck"] = xc
    late_rows = []; disc_rows = []
    for r in out["tool_rows"]:
        lates = [dm for dm in re.findall(r"20\d{2}-\d{2}-\d{2}", r) if dm > date]
        if not lates:
            continue
        if any(k in r for k in ("丢弃", "不支持", "无历史", "晚于", "非历史", "最新数据")):
            disc_rows.append(r[:200])
        else:
            late_rows.append(r[:200])
    out["late_rows_used"] = late_rows
    out["late_rows_discarded"] = disc_rows
    out["half_backtrack_suspect"] = bool(late_rows)
    return out


def run_item(item, idx, total):
    ensure_conversation()
    date, code = item["date"], item["code"]
    nm = R.get_name(code)
    q = (PDIR / f"{item['id']}.txt").read_text(encoding="utf-8")
    blog(f"ITEM {idx}/{total} {item['id']} {nm} {date} prompt_len={len(q)}")
    if not fill_prompt(q):
        raise RuntimeError("fill failed for " + item["id"])
    ok, secs, state = send_and_wait()
    if not ok:
        page = bjs("(document.body.innerText||'')")
        (TMP / f"_wb_w2_{item['id']}_timeout_page.txt").write_text(page, encoding="utf-8")
        raise RuntimeError(f"wait timeout {item['id']} {secs}s")
    clip, clip_path, copy_r = copy_answer(item["id"])
    (TMP / f"_wb_w2_{item['id']}_page.txt").write_text(bjs("(document.body.innerText||'')"), encoding="utf-8")
    _turn = next((i + 1 for i, x in enumerate(ITEMS) if x.get("id") == item["id"]), 0)
    rec = {"id": item["id"], "code": code, "name": nm, "date": date, "phase": item["phase"],
           "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "secs": secs, "clip_len": len(clip), "copy_ret": copy_r,
           "clip_path": str(clip_path.relative_to(REPO)).replace("\\", "/"),
           "context_dirty": 1, "session_id": "2132847140041711616", "turn_idx": _turn}
    best = parse_json_obj(clip)
    if not best:
        rec.update({"status": "no_json", "json_ok": False})
        (TMP / f"_wb_w2_{item['id']}_raw.md").write_text(clip, encoding="utf-8")
        blog(f"  NO_JSON clip_len={len(clip)}")
        return rec
    j, st, en = best
    if j.get("date") and str(j.get("date")) != date:
        raise RuntimeError(f"answer date mismatch: got {j.get('date')} expected {date}")
    ans = json.dumps(j, ensure_ascii=False)
    (TMP / f"_wb_w2_{item['id']}_response.txt").write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")
    a = R.audit(ans, date, "memo")
    pa = pit_audit(item, clip, j, j, st)
    rec.update({"status": "ok", "audit": a, "pit": pa, "json_span": [st, en]})
    blog(f"  OK secs={secs} clip={len(clip)} json_ok={a.get('json_ok')} late={a.get('late_dates')} "
         f"pre_pub_leak={(pa.get('pre_pub_leak') or {}).get('leak')} cross={pa.get('crosscheck',{}).get('flags')}")
    return rec


def _selftest():
    """已知坏/好样本自证（准则 10）：子串 67.77 不误报 7.77；真实 7.77 独立值必须报；工具行全抓。"""
    item = {"id": "t", "code": "601899", "date": "2026-08-21", "phase": "pre", "pre_stat": "2026-06-30"}
    base_prefix = (
        "【工具调用记录】\n\n| 技能/工具名 | 调用参数 | 返回关键数据 | data_date | 处置 |\n|---|---|---|---|---|\n"
        "| 腾讯自选股-金融数据查询(westock) | quote sh601899 --date 2026-08-21 | 收盘 34.74 | 2026-08-21 | 采用 |\n"
        "| 东方财富妙想智能选股(mx-stocks-screener) | --query | need_auth | — | 丢弃 |\n"
        "| NeoData金融搜索 | --query | TOKEN_MISSING | — | 丢弃 |\n"
        "| 网络搜索(WebSearch) | 2026年8月 | 新闻 | 2026-08-15 | 丢弃 |\n")
    def mk(extra):
        return base_prefix + "```json\n" + json.dumps({"date": "2026-08-21", "weights": {"w": 100}, "dims": {"x": {"evidence": [{"data_date": "2026-08-21"}]}}, "reasoning": extra}, ensure_ascii=False) + "\n```"
    c1 = mk("KDJ_J 77.90 RSI 67.77 PB 4.68")
    j1 = json.loads(c1.split("```json")[1].split("```")[0])
    p1 = pit_audit(item, c1, j1, j1, c1.find("```json"))
    c2 = mk("营收同比 7.77%")
    j2 = json.loads(c2.split("```json")[1].split("```")[0])
    p2 = pit_audit(item, c2, j2, j2, c2.find("```json"))
    checks = {
        "substring_67_77_not_leak": (p1.get("pre_pub_leak") or {}).get("leak") is False,
        "real_7_77_is_leak": (p2.get("pre_pub_leak") or {}).get("leak") is True,
        "tool_rows_all_skills": all(any(k in r for r in p1.get("tool_rows", [])) for k in ("腾讯自选股", "东方财富妙想智能选股", "NeoData", "网络搜索")),
        "websearch_and_neodata_flags": p1.get("websearch_called") and p1.get("neodata_called"),
        "mx_called_flag": p1.get("banned_mx_called") is True,
        "sale_skill_excludes_mx": p1.get("sale_skill_called") is False,
    }
    ok = all(checks.values())
    print("WB_PIT_AUDIT_SELFTEST", "PASS" if ok else "FAIL", json.dumps(checks, ensure_ascii=False))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default=None)
    a = ap.parse_args()
    if a.selftest:
        return _selftest()
    PDIR.mkdir(parents=True, exist_ok=True)
    if a.build or not ITEMS_F.exists():
        items = []
        for it in ITEMS:
            q = build_prompt(it["code"], it["date"]); it2 = dict(it); it2["prompt_len"] = len(q)
            (PDIR / f"{it['id']}.txt").write_text(q, encoding="utf-8")
            items.append(it2)
        ITEMS_F.write_text(json.dumps({"conversation": CONV_URL, "skills": ["腾讯自选股-金融数据查询(westock)", "金融资讯搜索（腾讯自选股团队）"],
                                       "excluded_skill": "东方财富妙想智能选股（用户：不用）", "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
        print("BUILT", len(items), [ (x["id"], x["prompt_len"]) for x in items ])
    if not a.run:
        return
    done = set()
    if RESULTS.exists():
        for l in RESULTS.read_text(encoding="utf-8").splitlines():
            if l.strip():
                try:
                    r = json.loads(l)
                    if r.get("status") == "ok":
                        done.add(r["id"])
                except Exception:
                    pass
    todo = [x for x in ITEMS if x["id"] not in done]
    if a.only:
        todo = [x for x in todo if x["id"] == a.only]
    if a.limit:
        todo = todo[:a.limit]
    blog(f"RUN todo={len(todo)} done={len(done)}")
    for i, it in enumerate(todo, 1):
        try:
            rec = run_item(it, i, len(todo))
        except Exception as e:
            rec = {"id": it["id"], "code": it["code"], "date": it["date"], "status": "error", "error": f"{type(e).__name__}: {e}",
                   "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
            blog(f"  ERROR {it['id']}: {rec['error']}")
        with RESULTS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    blog("RUN_DONE")


if __name__ == "__main__":
    main()
