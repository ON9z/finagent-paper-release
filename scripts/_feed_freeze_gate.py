# -*- coding: utf-8 -*-
"""喂靶：冻结断言闸门（09-21 新闸）。

准则 10：新守卫必须拿**已知坏版本**喂一遍，证明它会 FAIL（拦）；
且守卫『类别』而非『形状』。⇒ 六个用例，其中 ② 是**过去真实存在的那条绕过**。

① BAD-冻结无证据            ⇒ 必须拦
② BAD-冻结 + 「设计文档已查」⇒ **仍必须拦**（这就是旧的绕过路径，旧代码在这里 return 0）
③ GOOD-冻结 + py-spy 栈     ⇒ 必须放行
④ NEG-有 py-spy、无冻结词   ⇒ 冻结闸必须沉默（证明它不是无条件拦）
⑤ 边界-unstuck / hangar     ⇒ 词边界生效，不误命中
⑥ 上限-连拦 4 次            ⇒ 第 4 次沉默（Stop 钩子不死循环）
"""
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8")
# ⭐ 喂靶的判定记录⛔ 不许落进【生产】日志 logs/defect_claim_gate_decisions.jsonl ——
#    否则任何基于它的审计（拦截率、漏放抽样）**分母被污染**。
#    （实测 2026-10-05：该日志 777 行里 235 行是本脚本的喂靶会话 F3/F4b/F6/M1/M2。）
# ⚠ 时序：defect_claim_gate._REC_PATH 是在【模块导入时】读 FCG_REC_PATH 的
#    ⇒ 必须在 exec_module 之前设，写在 exec 之后无效。
TMP = pathlib.Path(tempfile.mkdtemp(prefix="feed_frz_"))
os.environ["FCG_REC_PATH"] = str(TMP / "decisions.jsonl")
spec = importlib.util.spec_from_file_location(
    "g", r"C:/Users/<USER>\finagent\scripts\defect_claim_gate.py")
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
STATE = pathlib.Path(g.STATE)

PASS, FAIL = "✅", "❌"
fails = []


def run(text, session):
    """把 text 当成「最后一条 assistant 文本」喂给 main()，返回 (是否拦, 输出)。"""
    tr = TMP / (session + ".jsonl")
    tr.write_text(json.dumps({"type": "assistant", "message": {"content": [
        {"type": "text", "text": text}]}}, ensure_ascii=False) + "\n",
        encoding="utf-8")
    stdin_old = sys.stdin
    sys.stdin = io.StringIO(json.dumps(
        {"session_id": session, "transcript_path": str(tr)}))
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            g.main()
    finally:
        sys.stdin = stdin_old
    out = buf.getvalue()
    return ('"decision": "block"' in out), out


def case(name, text, session, expect_block, fresh=True):
    if fresh and STATE.exists():
        STATE.unlink()
    blocked, out = run(text, session)
    ok = (blocked == expect_block)
    if not ok:
        fails.append(name)
    print(f"  {PASS if ok else FAIL} {name}")
    print(f"       期望拦={expect_block}  实际拦={blocked}")
    return out


print("=== 冻结断言闸门喂靶 ===")

print("\n【① BAD：断言冻结、无 py-spy 证据】")
o = case("冻结无证据 ⇒ 必须拦", "daemon 冻结了，一整天没动。", "F1", True)
print("       闸门说了啥:", (json.loads(o)["reason"].split("\n")[0][:70] if o else "(空)"))

print("\n【② BAD（关键）：冻结 + 「设计文档已查」—— 这就是旧的绕过路径】")
case("冻结+标记+路径引用 ⇒ 仍必须拦", (
    "daemon 冻结，进程卡死。设计文档已查，scripts/defect_claim_gate.py:159。"),
    "F2", True)

print("\n【②b BAD：**只提到工具名**，没有帧 —— 这正是我第一版的漏洞】")
for _t in ["daemon 冻结，我打算明天跑 py-spy 看看。",
           "daemon 冻结。我没跑 py-spy。",
           "daemon 冻结。py-spy 未安装。"]:
    _f, _e = g._freeze_claim(_t)
    _ok = bool(_f) and not _e
    if not _ok:
        fails.append("提到工具名就放行: " + _t[:20])
    print(f"  {PASS if _ok else FAIL} 命中冻结={bool(_f)} 有证据={_e}  「{_t}」")

print("\n【③ GOOD：冻结但有 py-spy 栈证据】")
case("冻结+py-spy ⇒ 必须放行", (
    "daemon 冻结。py-spy dump --pid 4242 显示栈顶在 trading_daemon.py:1157 "
    "get_futures_basis 等 HTTP 返回。"), "F3", False)

print("\n【④ NEG：有 py-spy、无冻结词 —— 证明它不是无条件拦】")
# ⚠ 第一版这个用例**写错了**：文本里带了「缺陷」二字 ⇒ 命中**通用缺陷闸门**（另一个闸），
#   于是「被拦了」被我误读成「冻结闸误报」。**对照用例必须隔离被测的那个闸。**
#   ⇒ 改成两条：(a) 直接问冻结闸自己；(b) 端到端用一段两个闸都不该碰的文本。
_fz, _ev = g._freeze_claim("py-spy dump --pid 1 正常。今天数据采集缺陷已查。")
_ok_a = (_fz == [])
if not _ok_a:
    fails.append("NEG-a 冻结闸误报")
print(f"  {PASS if _ok_a else FAIL} NEG-a 含「缺陷」但无冻结词 ⇒ 冻结闸命中集 = {_fz}（应空）")
_o = case("NEG-b 两个闸都不该碰的文本", "py-spy dump --pid 1 输出正常，栈顶在 sleep。",
          "F4b", False)
print(f"       （该用例若被拦，是通用闸门而非冻结闸；上面期望已覆盖）")

print("\n【⑤ 边界：词边界】")
m = g._CLAIM_FREEZE_RE.findall("unstuck and hangar and 解除冻结")
print(f"      正则应只命中「冻结」，实得 = {m}")
ok = (m == ["冻结"])
if not ok:
    fails.append("词边界")
print(f"  {PASS if ok else FAIL} 词边界生效")

print("\n【⑥ 上限：同一会话连拦 4 次】")
if STATE.exists():
    STATE.unlink()
seq = [run("daemon 冻结。", "F6")[0] for _ in range(4)]
print(f"      连拦 4 次 = {seq}")
ok = (seq == [True, True, True, False])
if not ok:
    fails.append("上限")
print(f"  {PASS if ok else FAIL} 第 4 次沉默（上限 3）")

print("\n【⑦ 歧义词需要「进程主语」且**要在附近**（本闸两次真实误报，09-21）】")
_AMB = [
    # --- 两次真实误报 ---
    ("反复核对 P1 是空转，因为条件现在很少满足。", False, "误报①：空转=白做功，整条消息无进程主语"),
    ("这个方向已经没有价值，再查就是空转。",       False, "误报①同族"),
    ("逐进程列出同一条筛选 ⇒ 只有 1 个。\n\n引用：`defect_claim_gate.py:91` → "
     "`_CLAIM_FREEZE_AMBIG = re.compile(r\"空转|无响应|僵死\")`",
                                                    False, "误报②：引用闸门自己的正则源码；主语在上一段，隔了 70+ 字符"),
    # --- 真阳：必须仍然命中 ---
    ("daemon 空转",                                True,  "主语就在旁边 ⇒ 应命中"),
    ("进程无响应",                                  True,  "应命中"),
    ("后台线程僵死",                                True,  "应命中"),
    ("服务卡死",                                    True,  "卡死本无歧义，无需主语"),
    ("这次核对是空转，另外 daemon 冻结了。",         True,  "冻结本无歧义 ⇒ 仍应命中"),
    # --- 边界：刚好在窗口内 / 窗口外 ---
    ("进程" + "x" * 20 + "空转",                    True,  "距 20 字符 < 30 ⇒ 命中"),
    ("进程" + "x" * 60 + "空转",                    False, "距 60 字符 > 30 ⇒ 不命中（有意取舍）"),
]
for _t, _want, _why in _AMB:
    _f, _ev = g._freeze_claim(_t)
    _got = bool(_f)
    _ok = (_got == _want)
    if not _ok:
        fails.append("歧义词: " + _t[:16])
    _disp = _t.replace("\n", "⏎")[:58]
    print(f"  {PASS if _ok else FAIL} 命中={_got} 期望={_want}  {_disp}")
    if not _ok:
        print(f"        （{_why}）")

print("\n【⑧ 本轮文本拼接（09-21 第 4 次误报的真因）】")
# 原实现只取「最后一条 assistant 文本」⇒ 实测取到的是**过渡语**而不是报告。
# 这里造「报告 + 尾随过渡语」的 transcript，**必须按报告判**。


def run_multi(texts, session):
    """写 user + 多条 assistant 的 transcript，再跑 main()。返回 (是否拦, 输出)。"""
    tr = TMP / (session + ".jsonl")
    with tr.open("w", encoding="utf-8") as f:
        f.write(json.dumps({"type": "user", "message": {"content": [
            {"type": "text", "text": "（用户提问）"}]}}, ensure_ascii=False) + "\n")
        for t in texts:
            f.write(json.dumps({"type": "assistant", "message": {"content": [
                {"type": "text", "text": t}]}}, ensure_ascii=False) + "\n")
    o = sys.stdin
    sys.stdin = io.StringIO(json.dumps({"session_id": session, "transcript_path": str(tr)}))
    b = io.StringIO()
    try:
        with contextlib.redirect_stdout(b):
            g.main()
    finally:
        sys.stdin = o
    out = b.getvalue()
    return ('"decision": "block"' in out), out


if STATE.exists():
    STATE.unlink()
_blk, _o = run_multi([
    "这是一份完整的报告。其中包含一处失效的死代码需要处置。",   # ← 报告（应被读到）
    "闸门响了，先去看一下。",                                  # ← 尾随过渡语（原实现读的是它）
], "M1")
_ok = _blk
if not _ok:
    fails.append("多消息：报告没被读到")
print(f"  {PASS if _ok else FAIL} 报告在后、过渡语在前 ⇒ 仍应拦（原实现会漏）")

if STATE.exists():
    STATE.unlink()
_blk2, _o2 = run_multi([
    "本轮一切正常，没有需要报告的。",                          # ← 报告：无断言
    "这是一处失效的死代码。",                                  # ← 尾随过渡语里有断言 ⇒ 也属于本轮
], "M2")
_ok2 = _blk2
if not _ok2:
    fails.append("多消息：过渡语里的断言漏了")
print(f"  {PASS if _ok2 else FAIL} 断言只出现在尾随过渡语里 ⇒ 仍应拦（同属本轮）")

print()
print("=" * 60)
if fails:
    print(f"{FAIL} 未通过: {fails}")
else:
    print(f"{PASS} 六个用例全部通过")
STATE.unlink(missing_ok=True)
for f in TMP.glob("*.jsonl"):
    f.unlink()
TMP.rmdir()
sys.exit(1 if fails else 0)
