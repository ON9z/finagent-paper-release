# -*- coding: utf-8 -*-
"""把 56 条「已挂起」按判据分类，并【真跑】其中判据是只读命令的那些。

规矩：只读；SQL 走 file:?mode=ro + uri=True + query_only；⛔ 不写库/不改代码/不 commit；
判据含写操作的 ⇒ 列出来不跑。
"""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sqlite3
import subprocess
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
TMP = ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp"
PY = sys.executable
DB = "file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"

rows = json.loads((TMP / "criteria.json").read_text(encoding="utf-8"))
susp = [r for r in rows if r["bucket"] == "已挂起"]
print("SUSPENDED", len(susp), "mine", sum(1 for r in susp if r["mine"]))

results: dict[str, dict] = {}


def ro_conn():
    c = sqlite3.connect(DB, uri=True)
    c.execute("PRAGMA query_only=1")
    return c


def run(cmd: list[str], timeout=120):
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def grep_py(patterns: list[str], roots: list[str], exts=(".md", ".py"),
            exclude=("audit", "backlog-master", "anchor-handoff", "closure-20261102")) -> dict:
    hits = {}
    for root in roots:
        for p in pathlib.Path(ROOT / root).rglob("*"):
            if not p.is_file() or p.suffix not in exts:
                continue
            s = str(p).replace("\\", "/")
            if any(x in s for x in exclude):
                continue
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            n = sum(len(re.findall(pt, txt)) for pt in patterns)
            if n:
                hits[s.replace(str(ROOT).replace("\\", "/") + "/", "")] = n
    return hits


def add(i, kind, cmd, out, satisfied, note=""):
    results[i] = {"kind": kind, "cmd": cmd, "out": out.strip()[:1200],
                  "satisfied": satisfied, "note": note}


# ---------- 1) A131：llm_call_log production 侧 task NULL ----------
try:
    c = ro_conn()
    n = c.execute("SELECT COUNT(*) FROM llm_call_log WHERE origin='production' AND task IS NULL").fetchone()[0]
    tot = c.execute("SELECT COUNT(*) FROM llm_call_log WHERE origin='production'").fetchone()[0]
    c.close()
    add("A131", "sql_ro",
        "SELECT COUNT(*) FROM llm_call_log WHERE origin='production' AND task IS NULL",
        f"NULL = {n} · production 总行 = {tot}", n == 0, "判据要求 = 0")
except Exception as e:  # noqa: BLE001
    add("A131", "sql_ro", "llm_call_log", f"ERROR {e}", None)

# ---------- 2) 106：北交所三条 ----------
try:
    c = ro_conn()
    a = c.execute("SELECT COUNT(*) FROM daily_basic_monthly WHERE ts_code LIKE '920%'").fetchone()[0]
    try:
        c.execute("SELECT COUNT(*) FROM daily_basic_monthly WHERE code LIKE '92%'").fetchone()
        b = "未按预期报错"
    except sqlite3.OperationalError as e:
        b = f"OperationalError: {e}"
    d = c.execute("SELECT COUNT(*) FROM exec_positions WHERE symbol LIKE '92%'").fetchone()[0]
    c.close()
    add("106", "sql_ro",
        "daily_basic_monthly ts_code LIKE '920%' / code LIKE '92%' / exec_positions symbol LIKE '92%'",
        f"920% = {a}（应 12670） · code 列 = {b} · exec_positions 92% = {d}（应 0）",
        a == 12670 and isinstance(b, str) and b.startswith("OperationalError") and d == 0,
        "三条全对才算满足")
except Exception as e:  # noqa: BLE001
    add("106", "sql_ro", "106 三条", f"ERROR {e}", None)

# ---------- 3) W59：exec_fills 重开条件 ----------
try:
    c = ro_conn()
    n = c.execute("SELECT COUNT(*) FROM exec_fills").fetchone()[0]
    try:
        s = c.execute("SELECT COUNT(*) FROM exec_fills WHERE slippage_bps IS NOT NULL").fetchone()[0]
    except sqlite3.OperationalError as e:
        s = f"OperationalError: {e}"
    c.close()
    add("W59", "sql_ro", "exec_fills 行数 / slippage_bps 非空行数",
        f"总行 = {n} · slippage 非空 = {s}（重开要求两者 ≥ 200）", n >= 200 and isinstance(s, int) and s >= 200,
        "重开条件，不是收口条件")
except Exception as e:  # noqa: BLE001
    add("W59", "sql_ro", "exec_fills", f"ERROR {e}", None)

# ---------- 4) W41：旁路是否进实施 ----------
rc, out = run([PY, "-X", "utf8", "-c",
               "import subprocess,sys;sys.exit(subprocess.run(['grep','-rn','list_score_available_before','src/','scripts/'],capture_output=True).returncode)"])
h = grep_py(["list_score_available_before"], ["src", "scripts"], (".py",))
add("W41", "grep", "grep -rn \"list_score_available_before\" src/ scripts/",
    f"命中文件数 = {len(h)} · 明细 = {list(h.items())[:5]}（判据要求 > 0）", len(h) > 0,
    "命中 = 旁路已进实施")

# ---------- 5) A26：AI_SELECT_ENABLED ----------
p = ROOT / "src" / "agent" / "orchestrator.py"
m = re.search(r"^AI_SELECT_ENABLED\s*=\s*(\S+)", p.read_text(encoding="utf-8", errors="ignore"), re.M)
val = m.group(1) if m else "NOT_FOUND"
add("A26", "grep", "grep -n \"^AI_SELECT_ENABLED\" src/agent/orchestrator.py",
    f"AI_SELECT_ENABLED = {val}（判据要求 True）", val == "True",
    "另两条件（.env key / 猎豹账户行）未核")

# ---------- 6) 27：SCHEDULE 与 EVENT_BUDGET_MIN 键集相等 ----------
try:
    sched = None
    for cand in ROOT.rglob("*.py"):
        if "scheduler" not in cand.name:
            continue
        try:
            src = cand.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if "EVENT_BUDGET_MIN" in src and "SCHEDULE" in src:
            sched = cand
            break
    if sched is None:
        add("27", "ast", "找 SCHEDULE / EVENT_BUDGET_MIN 定义", "未找到定义文件", None)
    else:
        tree = ast.parse(sched.read_text(encoding="utf-8", errors="ignore"))
        vals = {}
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name) and t.id in ("SCHEDULE", "EVENT_BUDGET_MIN"):
                        try:
                            vals[t.id] = ast.literal_eval(node.value)
                        except Exception:  # noqa: BLE001
                            vals[t.id] = None
        S = vals.get("SCHEDULE")
        B = vals.get("EVENT_BUDGET_MIN")
        if isinstance(S, dict) and isinstance(B, dict):
            ks, kb = set(S), set(B)
            add("27", "ast", f"ast: {sched.name} 里 SCHEDULE vs EVENT_BUDGET_MIN",
                f"SCHEDULE={len(ks)} 键 · BUDGET={len(kb)} 键 · 差 A-B={sorted(ks-kb)[:5]} · 差 B-A={sorted(kb-ks)[:5]}",
                ks == kb, "键集相等 = 判据成立")
        else:
            add("27", "ast", f"ast: {sched.name}", f"解析形状不符：SCHEDULE={type(S)} BUDGET={type(B)}", None)
except Exception as e:  # noqa: BLE001
    add("27", "ast", "SCHEDULE 键集", f"ERROR {e}", None)

# ---------- 7) A153：CONFIGS 9 键 / 6 异 / 3 同 ----------
try:
    f = ROOT / "scripts" / "mc4_qlora_train.py"
    tree = ast.parse(f.read_text(encoding="utf-8", errors="ignore"))
    cfgs = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "CONFIGS" for t in node.targets):
            cfgs = ast.literal_eval(node.value)
    probe, full = cfgs["probe"], cfgs["full"]
    ks, kf = set(probe), set(full)
    diff = sorted(k for k in ks & kf if probe[k] != full[k])
    same = sorted(k for k in ks & kf if probe[k] == full[k])
    add("A153", "ast", "ast: scripts/mc4_qlora_train.py CONFIGS[probe] vs CONFIGS[full]",
        f"probe {len(ks)} 键 · full {len(kf)} 键 · 差异 {len(diff)} {diff} · 相同 {len(same)} {same}",
        len(ks) == 9 and len(diff) == 6 and len(same) == 3, "判据 = 9 键 / 6 异 / 3 同")
except Exception as e:  # noqa: BLE001
    add("A153", "ast", "CONFIGS", f"ERROR {e}", None)

# ---------- 8) 52：pytest ----------
rc, out = run([PY, "-X", "utf8", "-m", "pytest", "-q",
               "tests/test_pending_orders_have_age_visibility.py"], timeout=180)
add("52", "pytest", "python -m pytest -q tests/test_pending_orders_have_age_visibility.py",
    f"rc={rc} · 末行 = {out.strip().splitlines()[-1] if out.strip() else ''}", rc == 0,
    "另一条件是 pending 超一天行数 = 0（盘上无该表）")

# ---------- 9) 53：自带判据脚本（只读连生产库） ----------
f53 = ROOT / "logs" / "tmp" / "_53_criterion.py"
if f53.exists():
    rc, out = run([PY, "-X", "utf8", str(f53)], timeout=180)
    add("53", "script_ro", "python -X utf8 logs/tmp/_53_criterion.py",
        f"rc={rc} · {out.strip()[-500:]}", rc == 0, "rc=3 = 无对象（⛔ 不是通过）；本条 K11 ⛔ 不 close")
else:
    add("53", "script_ro", "logs/tmp/_53_criterion.py", "脚本不存在", None)

# ---------- 10) 45：pead_check_closure（判据含写产物 ⇒ 不重跑） ----------
add("45", "not_run_write", "python -X utf8 scripts/pead_check_closure.py",
    "⛔ 不重跑：该脚本会写 docs/pead-residual-20261004/check_closure_audit.json。"
    "现有读数（2026-11-02 01:07 那次，跑前已备份、跑后逐字节相同）：rc=0 · closure_verdict = blocked · Q3d not_computable",
    False, "判据含写操作 ⇒ 按规矩列出不跑；结论仍 = 未满足")

# ---------- 11) 24：读产物 json ----------
p24 = ROOT / "scripts" / "_cost_rerun_results.json"
if p24.exists():
    j = json.loads(p24.read_text(encoding="utf-8"))
    st = j.get("downstream_gate_W59", {})
    add("24", "read_json", "read scripts/_cost_rerun_results.json → downstream_gate_W59",
        f"state = {st.get('state')} · false_due_to = {st.get('false_due_to')}", st.get("state") is True,
        "mtime 2026-10-05 22:28（28 天未刷新）")
else:
    add("24", "read_json", "scripts/_cost_rerun_results.json", "文件不存在", None)

# ---------- 12) A139：假 kind 且无警告 的件数 ----------
try:
    base = pathlib.Path(r"<EXCLUDED_DATA_ROOT>/_mc4_archive_20261101/_ruler_runs")
    files = list(base.glob("*.json"))
    fake = []
    for f in files:
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        k = j.get("kind")
        warn = "engine_label_warning" in j
        if isinstance(k, str) and not re.search(r"[\u4e00-\u9fff]", k) and not warn:
            fake.append(f.name)
    add("A139", "read_json", f"遍历 {base} 的 *.json，数「kind 为串且无 engine_label_warning」",
        f"文件 = {len(files)} · 命中 = {len(fake)}", len(fake) == 0,
        "判据要求「下一批产物」= 0；现存归档件仍 104 级")
except Exception as e:  # noqa: BLE001
    add("A139", "read_json", "ruler_runs 归档", f"ERROR {e}", None)

# ---------- 13/14/15/16/17/18) 措辞类扫描（只产候选集） ----------
def scan(name, pats, note):
    h = grep_py(pats, ["docs", "src", "scripts"], (".md", ".py"))
    add(name, "grep", f"扫 docs/src/scripts，排除 audit/账本/anchor-handoff/本线工作件：{pats}",
        f"命中文件 {len(h)} 个 · 合计命中 {sum(h.values())} 次 · 前 5 = {list(h.items())[:5]}",
        None if h else True, note)

scan("A141", [r"−12|(?<![\d.])-12(?![\d.])"], "粗 grep 只产候选集；判据要求「不带含口径罚分定语」= 0")
scan("A143", [r"K-906 *过|F-fin *过"], "需逐句看同句有无 margin/σ")
scan("A145", [r"不存在"], "需逐条人读；判据要求带「单 seed、单量级」定语")
scan("A146", [r"906|837"], "需看是否三数并报")
scan("A154", [r"68\.9%"], "⚠ team-lead 已裁定：裸串数永远到不了 0（20 个文件，含期货线另一量）")

# ---------- 19) W62：机制自服务比值 ----------
rc, out = run([PY, "-X", "utf8", "scripts/mechanism_self_service.py"], timeout=300)
add("W62", "script", "python -X utf8 scripts/mechanism_self_service.py",
    f"rc={rc} · {out.strip()[-400:]}", None, "判据要求复量 + 读面被量过一次（读面本笔未量）")

# ---------- 输出 ----------
by: dict[str, list[str]] = {}
for k, v in results.items():
    key = "satisfied" if v["satisfied"] is True else ("not_satisfied" if v["satisfied"] is False else "undecided")
    by.setdefault(key, []).append(k)
print("SATISFIED", by.get("satisfied", []))
print("NOT", by.get("not_satisfied", []))
print("UNDECIDED", by.get("undecided", []))
(TMP / "run_criteria.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")

for k, v in results.items():
    print("=" * 70)
    print(k, "|", v["kind"], "| satisfied =", v["satisfied"])
    print("CMD:", v["cmd"])
    print("OUT:", v["out"])
