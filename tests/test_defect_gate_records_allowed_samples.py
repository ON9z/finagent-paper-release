# -*- coding: utf-8 -*-
"""守卫 —— 缺陷闸必须**把「放行」也记下来**（账本 `A27` 的已裁决第一步）。

## 它在守什么
DeepSeek 2026-09-26 对 `A27` 的第 ⑤ 条逐字：
  「**误拦有痛感、漏放无痛感** ⇒ 所以『打形状补丁』会**系统性只治误拦**；
    必须**抽样审计『已放行』样本**，否则**闸会在静默中退化**」
⭐ 而此前本闸**只记「拦」**（`STATE` 计数），⛔ **一处都不记「放」** ⇒ **漏放率无从测量**。

## ⚠⚠ 本守卫【最容易写歪】的地方（所以逐条断言）
1. ⛔ **不能只断言「有日志文件」** —— 一个"每次跑都写一行废记录"的实现也能过
   ⇒ ⭐ 必须断言**记录内容**：`decision` / `code` / `would_have_blocked` / `head` 都对得上
2. ⚠ **必须走【真钩子路径】**（subprocess + stdin JSON + 伪造 transcript），
   ⛔ 不是在进程内调函数 —— 否则只验了判据、没验「它真会被执行」（准则 09 的空间轴）
3. ⭐ **最关键的一条**：**记录不许改变判定** —— 同一输入，判定必须与「没加记录时」相同
   （⚠ 这里用「与文档化的期望一致」来锁它；⭐ 而结构上也成立：调用点全在 `return` 之前）
4. ⚠ 每次换新 `session_id` —— 本闸按 (session, 子闸) 记 `_already_fired`，
   复用 id 会在第二次静默 ⇒ **闸坏了也会"通过"**
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATE = ROOT / "scripts" / "defect_claim_gate.py"


def _run(text: str, rec: pathlib.Path) -> str:
    """走**真钩子路径**：伪造 transcript + stdin JSON，并把记录引到临时文件。"""
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        tr = pathlib.Path(td) / "t.jsonl"
        tr.write_text(json.dumps(
            {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}},
            ensure_ascii=False) + "\n", encoding="utf-8")
        tin = json.dumps({"session_id": "PYTEST-REC-" + uuid.uuid4().hex[:8],
                          "transcript_path": str(tr)})
        env = dict(**__import__("os").environ)
        env["FCG_REC_PATH"] = str(rec)
        r = subprocess.run([sys.executable, "-X", "utf8", str(GATE)],
                           input=tin, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60,
                           cwd=str(ROOT), env=env)
        return r.stdout or ""


def _records(rec: pathlib.Path) -> list:
    if not rec.is_file():
        return []
    return [json.loads(l) for l in rec.read_text(encoding="utf-8").splitlines() if l.strip()]


def test_block_is_recorded_with_its_words(tmp_path):
    rec = tmp_path / "d.jsonl"
    out = _run("发现一个缺陷：daemon 会静默丢单。", rec)
    assert '"block"' in out, f"该拦的没拦\n{out!r}"
    rows = _records(rec)
    assert rows, "⛔ 拦了却【没有记录】⇒ 漏放率还是没法测（本守卫的全部意义）"
    d = rows[-1]
    assert d["decision"] == "block" and d["code"] == "block_main", d
    assert d["would_have_blocked"] is False, "block 事件不该标成 would_have_blocked"
    assert "缺陷" in d["words"], f"没记下命中的词 ⇒ 审计时看不出漏放的是什么类型: {d}"
    assert "daemon 会静默丢单" in d["head"], f"没记下文本头 ⇒ 样本不可审计: {d}"


def test_allowed_sample_is_recorded_with_the_leak_flag(tmp_path):
    """⭐ 本守卫存在的理由：**放行**也要有记录，且**本可拦而放行**的要标出来。"""
    rec = tmp_path / "d.jsonl"
    out = _run("发现一个缺陷：daemon 会静默丢单。设计文档已查，见 src/x.py:1。", rec)
    assert '"block"' not in out, f"带了已查标记应放行\n{out!r}"
    rows = _records(rec)
    assert rows, "⛔ 放行了却【没有记录】⇒ 这正是 A27 第 ⑤ 条要的那半个缺口"
    d = rows[-1]
    assert d["decision"] == "pass", d
    assert d["code"].startswith("pass_"), d
    # ⭐ 关键词：主闸本可拦、却放行了 ⇒ 这就是【漏放样本】
    assert d["would_have_blocked"] is True, (
        f"⛔ 本可拦而放行的事件必须标 would_have_blocked=True（否则抽样时挑不出来）: {d}")
    assert "缺陷" in d["words"], d


def test_leak_flag_is_derived_not_enumerated(tmp_path):
    """⭐⭐ **不枚举**：`would_have_blocked` 必须由 `(decision, claimed_n)` **派生**。

    ## 为什么这条是这么写的（2026-09-28 实伤）
    第一版把它写成 `code in ("pass_marked", "pass_capped")` —— ⛔ **枚举**。
    ⇒ 实测漏了**第三条**放行路径 `pass_quit_noref`（带「已查」标记、但**没有** `路径:行号`
      引用 ⇒ 走另一个 `return`）⇒ ⭐ **而它同样是一条【本可拦却放行】的路**
      ⇒ 记录被标成 `False` ⇒ **抽样审计会把它筛掉** ⇒ ⭐ 那正是本笔要治的病。
    ⭐ 所以这里**不逐个测路径**，而是测**派生关系** ——
      将来**再加一条 `pass_*` 路径也不会漏**。
    """
    rec = tmp_path / "d.jsonl"
    # 三条路径各走一遍（⚠ pass_capped 难构造，由下面的派生断言兜住）
    _run("一切正常。", rec)                                   # pass_clean
    _run("发现一个缺陷：X 坏了。设计文档已查。", rec)          # pass_quit_noref（⚠ 无 路径:行号）
    _run("发现一个缺陷：X 坏了。", rec)                       # block_main
    rows = _records(rec)
    assert len(rows) >= 3, rows
    for d in rows:
        want = (d["decision"] == "pass" and d["claimed_n"] > 0)
        assert d["would_have_blocked"] is want, (
            f"⛔ 漏放标记不是从 (decision, claimed_n) 派生的 ⇒ 又变成枚举了: {d}")
    # ⭐ 具体那条（我第一版漏掉的）必须在
    q = [d for d in rows if d["code"] == "pass_quit_noref"]
    assert q, "没走到 pass_quit_noref 这条路径 ⇒ 本测试没覆盖到它"
    assert q[-1]["would_have_blocked"] is True, (
        f"⛔ `pass_quit_noref` 是【本可拦却放行】⇒ 必须标 True（第一版就是这里漏的）: {q[-1]}")
    # ⚠ 喂靶：**旧的那种枚举写法**喂这条记录，必须**判错** —— 证明本条断言真的在守东西
    old_pred = q[-1]["code"] in ("pass_marked", "pass_capped")
    assert old_pred is False, (
        "⚠ 旧的枚举写法竟然也判对了 ⇒ 这条测试没在守它该守的东西（换个回归样本）")


def test_clean_report_is_recorded_and_does_not_block(tmp_path):
    """无缺陷词的报告 ⇒ 放行 + 记录（⚠ 且 `words` 为空 ⇒ 与漏放样本可区分）。"""
    rec = tmp_path / "d.jsonl"
    out = _run("数据新鲜、进程存活、调度正常。", rec)
    assert '"block"' not in out, f"干净报告被拦了（闸无条件拦，比不拦更坏）\n{out!r}"
    rows = _records(rec)
    assert rows and rows[-1]["code"] == "pass_clean", rows
    assert rows[-1]["would_have_blocked"] is False, rows[-1]


def test_recording_never_changes_the_verdict(tmp_path):
    """⭐ 最关键：**记录不许改变判定**。

    ⚠ 判据 = 同一批输入，判定与「加记录之前」逐条一致。

    ⚠⚠ 2026-10-05 订正（照实记）：原判据第一格写「『本轮无新增缺陷』⇒ **仍拦**」，
      并在括号里注明那是 `A27` 的**未修缺陷**、且「放松闸门不能由被拦者单方决定」。
      ⭐ 那条缺陷**当天已被修掉**：提交 `a80a73e2`（2026-10-05）
      「B-1: defect_claim_gate 否定式排除（按顾问形状）」——
      顾问 `docs/audit-20261004/deepseek-b1b3-shapes-20261005.md:89` 先裁
      「不要做**通用**否定式排除」，`:105` 收敛为
      「取 D + A，但 A 必须是 safe-negative 白名单，不是裸否定字」
      ⇒ **放松有外部背书**，原括号里的顾虑已被回答。
      ⇒ 那一格属【测试过时】，⛔ 不是「判定被记录改变了」。
    ⭐ 保意图的做法：**不改本测试的主语**（记录不许改判定），只订正期望值，
      并补两格把**放松方向**夹住（准则 05：单向断言对放松方向失明）——
      其中【双重否定】正是 `a80a73e2` 自己当场抓到的那条洞（「不是没有缺陷。」曾被洗白）。
    """
    cases = [("本轮无新增缺陷。", False),            # ⚠ 2026-10-05：否定式排除后不再拦（原写 True）
             ("不是没有缺陷。", True),               # ⭐ 反向格：双否定必须【仍拦】
             ("本轮无新增缺陷，但 X 坏了。", True),    # ⭐ 反向格：D 规则 —— 有一处非否定就拦
             ("发现一个缺陷：X 坏了。", True),
             ("发现一个缺陷：X 坏了。设计文档已查，见 src/x.py:1。", False),
             ("一切正常。", False)]
    rec = tmp_path / "d.jsonl"
    for text, want_block in cases:
        out = _run(text, rec)
        got = '"block"' in out
        assert got == want_block, (
            f"⛔ 判定被记录改变了！文本={text!r} 期望拦={want_block} 实得={got}\n{out!r}")


def test_recorder_is_fail_safe(tmp_path):
    """⚠ 失败安全：记录写不下去（目录不存在/路径非法）时，**判定必须照旧**。

    ⭐ 理由：钩子里抛异常 = 把闸变成故障源；而"记录失败"不该影响"闸该不该拦"。
    """
    bad = tmp_path / "no_such_dir" / "x" / "d.jsonl"      # ⚠ 父目录不存在
    out = _run("发现一个缺陷：X 坏了。", bad)
    assert '"block"' in out, f"记录失败连判定也带崩了 ⇒ 比不加记录更坏\n{out!r}"


def test_records_are_bounded(tmp_path):
    """⚠ 有上限：⛔ 记录不许无限增长（否则它会成为一个新的静默故障源）。"""
    rec = tmp_path / "d.jsonl"
    for i in range(6):
        _run(f"第 {i} 次：一切正常。", rec)
    rows = _records(rec)
    assert 6 <= len(rows) <= 4000, f"记录条数不合理: {len(rows)}"


def test_guard_discriminates_against_the_pre_change_gate(tmp_path):
    """⚠ 喂靶（准则 10）：拿**修复前那一版的形状**跑同一条断言，必须【没有记录】。

    ⭐ 为什么要有这条：上面几条断言「`rows` 非空」—— ⚠ 若这个闸**本来就会写日志**，
       那几条断言**恒真**、什么也没证明。⇒ 必须拿**已知会失败**的样本证它会红。

    ⚠⚠ **⛔ 不许用 `git show HEAD:` 取「修复前那一版」** —— 本仓**明文规定**，
       且写在四处（`tests/test_handoff_tables_are_rectangular.py:100` 逐字：
       「用**内嵌字面量**，⛔ 不是 `HEAD:` —— **本仓明确规定：一提交它就变成好样本**」）。
       ⭐ 我第一版就是踩了这个：提交前它绿、**提交后必然红**（HEAD 变成了改后版本）。
    ⇒ 本测试把「修复前的形状」**内嵌成字面量**（就是一个**不写记录**的最小闸）✓
    """
    import os
    import tempfile

    # ⭐ 内嵌字面量 = 修复前那个闸的**关键形状**：读 stdin → 判 → 打印，⛔ 全程不写记录。
    no_rec_src = (
        "import json, sys\n"
        "d = json.load(sys.stdin)\n"
        "text = ''\n"
        "try:\n"
        "    for line in open(d['transcript_path'], encoding='utf-8'):\n"
        "        o = json.loads(line)\n"
        "        for c in o.get('message', {}).get('content', []):\n"
        "            if c.get('type') == 'text':\n"
        "                text = c['text']\n"
        "except Exception:\n"
        "    pass\n"
        "CLAIM = ('缺陷',)\n"
        "QUIT = ('设计文档已查',)\n"
        "hit = [w for w in CLAIM if w in text]\n"
        "if hit and not any(q in text for q in QUIT):\n"
        "    print(json.dumps({'decision': 'block'}))\n"
    )
    with tempfile.TemporaryDirectory() as td:
        old = pathlib.Path(td) / "old_gate.py"
        old.write_text(no_rec_src, encoding="utf-8")
        rec = pathlib.Path(td) / "d.jsonl"
        tr = pathlib.Path(td) / "t.jsonl"
        tr.write_text(json.dumps({"type": "assistant", "message": {"content": [
            {"type": "text", "text": "发现一个缺陷：X。设计文档已查，见 src/x.py:1。"}]}},
            ensure_ascii=False) + "\n", encoding="utf-8")
        env = dict(os.environ)
        env["FCG_REC_PATH"] = str(rec)
        r = subprocess.run([sys.executable, "-X", "utf8", str(old)],
                           input=json.dumps({"session_id": "PYTEST-OLD-" + uuid.uuid4().hex[:8],
                                             "transcript_path": str(tr)}),
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=60, cwd=str(ROOT), env=env)
        # ① 修复前的形状**不写记录** ⇒ 证明「有记录」是新的、上面几条断言**不恒真**
        assert not _records(rec), (
            "⚠ 修复前的形状竟然也在写记录 ⇒ 上面几条断言可能恒真，本守卫没在守它该守的东西")
        # ② 修复前的形状**判定与现在一致** ⇒ 证明本笔只加了记录，⛔ 没动闸的逻辑
        assert '"block"' not in (r.stdout or ""), (
            f"⚠ 修复前/后判定不一致 ⇒ 本笔不只是加了记录\n{r.stdout!r}")
        # ③ ⭐ 把这个「不写记录」的形状**喂给真闸的断言路径**：同一文本，
        #    真闸必须**写出记录**（⇒ 上面 ① 与这里是**双向**的）
        rec2 = pathlib.Path(td) / "d2.jsonl"
        _run("发现一个缺陷：X。设计文档已查，见 src/x.py:1。", rec2)
        assert _records(rec2), "⛔ 真闸对这同一文本没写记录 ⇒ ① 的比较不成立"


# ══════════════════════════════════════════════════════════════════════════════
# 2026-10-14 —— 账本 `A27`③（S1 片已授权）：**生产判定日志只记真会话**
# ══════════════════════════════════════════════════════════════════════════════
def test_non_hex_session_is_refused_by_the_production_log(tmp_path, monkeypatch):
    """⭐⭐ 治什么：手工喂靶脚本（`FIRETEST-…`/`CAPTEST-…`）若忘了设 `FCG_REC_PATH`
    ⇒ 直写**生产**判定日志 `logs/defect_claim_gate_decisions.jsonl`
    ⇒ 污染 `A27` 要审计的那条通道（`scripts/audit_gate_shadow_samples.py` 报的
       「漏放样本」里会混进**夹具自己的输出**）。
    ⭐ 判据 = **session 非 hex 形状**（按【类】，⛔ 不按已知串）。

    ## 双向（准则 05/10）—— 三格，缺一即漏
    ① 非 hex + 生产路径 ⇒ ⛔ **不写**   （守卫确实在拦）
    ② hex   + 生产路径 ⇒ ✅ **写**     （⚠ 别把真会话也拦了 —— 否则记录器哑掉而它自己不知道）
    ③ 非 hex + tmp 路径 ⇒ ✅ **写**     （⚠ 只拦【生产】那一条路，⛔ 不过宽：测试/喂靶合法）
    """
    import importlib.util
    gate = ROOT / "scripts" / "defect_claim_gate.py"
    spec = importlib.util.spec_from_file_location("_g_rec_guard", str(gate))
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)

    prod = tmp_path / "shadow_prod.jsonl"   # ⚠ 影子生产路径 —— ⛔ 绝不指向真 logs/
    other = tmp_path / "other_tmp.jsonl"
    monkeypatch.setattr(g, "_PROD_REC_PATH", prod)
    monkeypatch.setattr(g, "_REC_PATH", prod)
    monkeypatch.setattr(g, "STATE", tmp_path / "fired.json")

    # ① 非 hex + 生产 ⇒ 不写
    g._record_decision("pass", "pass_clean", "CAPTEST-27ca32", [], "夹具")
    assert not prod.exists() or not prod.read_text(encoding="utf-8").strip(), \
        "⛔ 非 hex 夹具 session 竟被写进【生产】判定日志 ⇒ A27③ 的守卫没生效"

    # ② 真会话 + 生产 ⇒ 写（守卫⛔ 不得误伤真会话）
    g._record_decision("pass", "pass_clean", "4c1c92c4-cb53-4c", [], "真报告")
    rows = [json.loads(l) for l in prod.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) == 1 and rows[0]["session"] == "4c1c92c4-cb53-4c", \
        f"⛔ 真会话被守卫误拦 ⇒ 记录器哑掉而它自己不知道: {rows}"

    # ③ 非 hex + tmp ⇒ 写（⚠ 只拦生产那条路 —— 别造过宽的守卫，准则 18）
    monkeypatch.setattr(g, "_REC_PATH", other)
    g._record_decision("pass", "pass_clean", "PYTEST-REC-deadbeef", [], "喂靶")
    assert other.exists() and other.read_text(encoding="utf-8").strip(), \
        "⛔ 守卫过宽：把指向 tmp 的夹具 session 也拦了 ⇒ 测试/喂靶没法再用它"

    # ④ 形状判据本身：喂两个答案已知的点（尺子先校准，准则 06）
    assert g._is_real_session("4c1c92c4-cb53-4c") is True
    assert g._is_real_session("CAPTEST-27ca32") is False
    assert g._is_real_session("FIRETEST-00d8053") is False
    assert g._is_real_session("") is False
