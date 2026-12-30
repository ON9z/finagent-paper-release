# -*- coding: utf-8 -*-
"""**只读判据脚本**（⛔ 不是闸、⛔ 不接线、⛔ 不进 tests/、⛔ 不计入任何自动通路）：

账本 `214` / `215` / `216` / `217` 各自【做完判据】的复跑入口 —— 供
`scripts/close_admit.py --probe` 用（A1 要 rc=0、A2 要输出里出现本条目 id）。

用法::

    python -X utf8 scripts/probe_rows_214_217_real_criterion.py --id 214

退出码：0 = 判据成立**且**已知坏样本真的会红；1 = 任一项不符。

## 每一 id 查了什么

- `214` —— `src/agent/memory_auditor.py::check_tn_backfill` 与**生产者**对齐。
  · 真库只读：`MemoryAuditor().check_tn_backfill("2026-10-06")` ⇒ 期望 `overdue == 0`；
  · 已知坏样本：`6e7c9fda^` 那份同参 ⇒ 期望 `overdue == 5`（⛔ 若也是 0 ⇒ 判据恒真）；
  · 回归锁：`tests/test_memory_auditor_tn_backfill_alignment.py`（含**双向**两半）。
- `215` —— `patterns` 形态分区从 `dimension='signal'` 拆到自己的 `'pattern'` 名下。
  · 真数据副本：读端 `cumulative_weaknesses` 必须把**历史行**（老形状）归一；
  · 已知坏样本：`6e7c9fda^` 那份读端 ⇒ 形态行**仍挂在 `signal` 下**；
  · 回归锁：`tests/test_attribution.py`。
- `216` —— 只加**文档标注**（甲），⛔ 不改写「龙虎榜」三个字（改写会消灭证据）。
  · 三处标注在位 · 原文「龙虎榜」逐字仍在 · 名实不符的**证据**（端点/参数）逐字仍在；
  · 已知坏样本：`6e7c9fda^` 的 `docs/ARCHITECTURE.md` **没有**那条注。
- `217` —— `_validate_content` 的字面量黑名单升级成**数字边缘类别规则**。
  · `'today 10 signals fired'` 必须**被接受**（假阳性已除）；
  · `'today 0 signals fired'` / `'0 signals'` 必须**仍被拒**（真 stale 不放过）；
  · 已知坏样本：`6e7c9fda^` 那份把 `'today 10 signals fired'` **拒**了；
  · 回归锁：`tests/test_memory_reject_blacklist_boundary.py`（主断言是**普查**）。

## ⚠ 为什么回归锁要断言【下界】而⛔ 不只看 rc

`pytest` 里 `pytest.skip()` 与「全绿」**同为 rc=0** ⇒ 一个整体被 skip 的套件
在这里看起来与通过不可区分（本仓教训：判据可被空满足）。⇒ 每个锁都断言
`0 skipped / 0 failed` 且 `passed >= 下界`，并**把实测数打出来**。
"""
from __future__ import annotations

import argparse
import datetime
import importlib.util
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]      # ⚠ 本件住在 scripts/ ⇒ 上溯 1 层
assert (ROOT / "scripts" / "close_admit.py").is_file(), "⛔ ROOT 算错了: %s" % ROOT
assert (ROOT / "src" / "agent" / "memory_auditor.py").is_file(), "⛔ ROOT 算错了: %s" % ROOT
sys.path.insert(0, str(ROOT))

PROD = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OLD_REV = "6e7c9fda^"          # S1 批次落地前的那一版（= a5fdc46c）
TN_ASOF = "2026-10-06"         # 账本 `214` 记的那个「今日现场」
KNOWN_DAY = datetime.date(2026, 8, 28)   # 与 tests/test_attribution.py 同参

# 回归锁的【下界】（= 2026-10-06 我实测的数；⚠ 只会随新增测试上升）
_FLOOR = {
    "tests/test_memory_auditor_tn_backfill_alignment.py": 7,
    "tests/test_attribution.py": 47,
    "tests/test_memory_reject_blacklist_boundary.py": 9,
}

BAD = 0


def chk(cond, msg: str) -> bool:
    global BAD
    print("    %s %s" % ("✓" if cond else "⛔", msg))
    if not cond:
        BAD += 1
    return bool(cond)


def _ro(db: str = PROD) -> sqlite3.Connection:
    return sqlite3.connect("file:%s?mode=ro" % db.replace("\\", "/"), uri=True)


def _load(path: pathlib.Path, modname: str):
    """按 `src.agent.*` 的包名加载一份文件（相对 import 才解析得到）。"""
    spec = importlib.util.spec_from_file_location(modname, str(path))
    m = importlib.util.module_from_spec(spec)
    sys.modules[modname] = m
    old = sys.argv
    sys.argv = ["_probe"]
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = old
    return m


def _old_module(rel: str, modname: str, tmp: pathlib.Path):
    """把 `OLD_REV` 那一版的源文件 git show 到 tmp 再加载（⛔ 不 checkout、⛔ 不碰工作树）。

    ⚠ 2026-10-06 加固（外部 §5 点名「旧版加载污染」这个假绿形状）—— 本函数现在**自证**：
      ① 落盘的字节数 == `git cat-file -s <rev>:<rel>`（⛔ 不是「我写了就一定是那样」）；
      ② **加载完成后**断言 `m.__file__` 真的在 `tmp` 下（⛔ 不靠 `sys.path` 猜）。
    ⛔ 这两条此前都没有 —— 前者会让「取到空/截断内容」静默通过，后者会让
       「其实加载的还是工作树那份新版」把「旧版坏结果」变成一条恒真的假绿。
    """
    r = subprocess.run(["git", "cat-file", "-s", "%s:%s" % (OLD_REV, rel)], cwd=str(ROOT),
                       capture_output=True, text=True)
    want_n = int((r.stdout or "").strip() or -1)
    txt = subprocess.run(["git", "show", "%s:%s" % (OLD_REV, rel)], cwd=str(ROOT),
                         capture_output=True, check=True).stdout
    if not txt.strip():
        raise SystemExit("⛔ git show %s:%s 取到空内容" % (OLD_REV, rel))
    if len(txt) != want_n:
        raise SystemExit("⛔ 旧版内容长度对不上：写到 %d 字节，git 说 %d 字节" % (len(txt), want_n))
    dst = tmp / (modname.rsplit(".", 1)[-1] + ".py")
    dst.write_bytes(txt)
    m = _load(dst, modname)
    got = pathlib.Path(m.__file__).resolve()
    if got != dst.resolve():
        raise SystemExit("⛔ 旧版加载污染：模块其实来自 %s（应为 %s）" % (got, dst.resolve()))
    return m


def _assert_new_is_worktree(mod, rel: str):
    """⚠ 加固：**新版**那一半必须真的来自工作树的那条路径（⛔ 不是别处的副本）。"""
    got = pathlib.Path(mod.__file__).resolve()
    want = (ROOT / rel).resolve()
    if got != want:
        raise SystemExit("⛔ 新版不是工作树那一份：%s ≠ %s" % (got, want))


def _pytest(rel: str):
    """跑一条回归锁。返回 (ok, 摘要行)。⚠ 用 `sys.executable` —— 解释器与被本脚本同一只。"""
    r = subprocess.run([sys.executable, "-X", "utf8", "-m", "pytest", rel, "-q", "--no-header"],
                       cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600)
    out = (r.stdout or "") + (r.stderr or "")
    tail = [ln for ln in out.strip().splitlines() if ln.strip()][-1:] or [""]
    tail = tail[0]

    def _n(word: str) -> int:
        m = re.search(r"(\d+) %s" % word, out)
        return int(m.group(1)) if m else 0

    passed, failed, skipped, errors = _n("passed"), _n("failed"), _n("skipped"), _n("error")
    # ⚠ 2026-10-06 加固（外部 §5 点名）：`xfail` / `xpass` / `deselected`
    #   **都不计入 failed/skipped** ⇒ 只断言 `passed >= 下界` 时，一个把测试
    #   整体标成 xfail 或按 `-k` 选没了的套件会与「真的跑了」不可区分。
    xfailed, xpassed, deselected = _n("xfailed"), _n("xpassed"), _n("deselected")
    floor = _FLOOR.get(rel, 1)
    ok = (r.returncode == 0 and failed == 0 and errors == 0 and skipped == 0
          and xfailed == 0 and xpassed == 0 and deselected == 0 and passed >= floor)
    print("    回归锁 %s ⇒ rc=%d  passed=%d failed=%d skipped=%d error=%d "
          "xfailed=%d xpassed=%d deselected=%d（下界 %d）"
          % (rel, r.returncode, passed, failed, skipped, errors,
             xfailed, xpassed, deselected, floor))
    print("        摘要: %s" % tail)
    return ok, tail


def _copy_attribution_stats(tmp: pathlib.Path):
    """把 `attribution_stats` 整表复制进 tmp（⚠ 只读打开生产库，⛔ 连 WAL 都不建）。"""
    ro = _ro()
    try:
        ddl = ro.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
                         ("attribution_stats",)).fetchone()
        if not ddl or not ddl[0]:
            raise SystemExit("⛔ 生产库里没有表 attribution_stats")
        cols = [d[1] for d in ro.execute("PRAGMA table_info(attribution_stats)")]
        rows = ro.execute("SELECT * FROM attribution_stats").fetchall()
    finally:
        ro.close()
    p = tmp / "attr.db"
    c = sqlite3.connect(str(p))
    c.execute(ddl[0])
    c.executemany("INSERT INTO attribution_stats VALUES (%s)" % ",".join("?" * len(cols)), rows)
    c.commit()
    c.close()
    return p, len(rows)


def do_214() -> None:
    print("[214] 审计器与【生产者】对齐（`check_tn_backfill`）")
    from src.agent.memory_auditor import MemoryAuditor
    import src.agent.memory_auditor as _m
    _assert_new_is_worktree(_m, "src/agent/memory_auditor.py")
    r = MemoryAuditor().check_tn_backfill(TN_ASOF)
    print("    真库只读 check_tn_backfill(%s) = %r" % (TN_ASOF, r))
    chk(r.get("overdue") == 0, "214 新判据：overdue == 0（原 5 条是假阳性）")
    chk("outside_window" in r, "214 新判据：结果里带 outside_window 分量（总体错配已单列）")

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="r214_"))
    old = _old_module("src/agent/memory_auditor.py", "src.agent._aud_old", tmp)
    r_old = old.MemoryAuditor().check_tn_backfill(TN_ASOF)
    print("    %s 只读 check_tn_backfill(%s) = %r" % (OLD_REV, TN_ASOF, r_old))
    chk(r_old.get("overdue") == 5, "214 已知坏样本真的会红：旧版同参 overdue == 5")

    ok, _ = _pytest("tests/test_memory_auditor_tn_backfill_alignment.py")
    chk(ok, "214 回归锁全绿（含双向两半）")


def do_215() -> None:
    print("[215] 形态分区从 `dimension='signal'` 拆到 `'pattern'`")
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="r215_"))
    db, n = _copy_attribution_stats(tmp)
    print("    真数据副本 attribution_stats 行数 = %d ⇒ %s" % (n, db))

    c = sqlite3.connect(str(db))
    try:
        legacy = c.execute(
            "SELECT COUNT(*), COALESCE(SUM(count),0) FROM attribution_stats "
            "WHERE dimension='signal' AND detail LIKE 'pattern.%'").fetchone()
        newshape = c.execute(
            "SELECT COUNT(*), COALESCE(SUM(count),0) FROM attribution_stats "
            "WHERE dimension='pattern'").fetchone()
    finally:
        c.close()
    print("    老形状（dimension='signal' + pattern.*）= %d 行 / 合计 %d" % legacy)
    print("    新形状（dimension='pattern'）        = %d 行 / 合计 %d" % newshape)
    chk(legacy[0] > 0, "215 读端归一的靶子非空（历史行真的存在，⛔ 不是空满足）")

    from src.agent.attribution import cumulative_weaknesses
    import src.agent.attribution as _m
    _assert_new_is_worktree(_m, "src/agent/attribution.py")
    w_new = cumulative_weaknesses(KNOWN_DAY, days=7, acct="main_paper", db=db)
    pat_new = [e for e in w_new if str(e.get("detail", "")).startswith("pattern.")]
    print("    新版读端 %s days=7 ⇒ %d 条；其中形态行 %d 条"
          % (KNOWN_DAY, len(w_new), len(pat_new)))
    chk(len(w_new) > 0, "215 新版读端返回非空")
    chk(bool(pat_new), "215 形态行存在（⛔ 不是空满足）")
    chk(all(e["dimension"] == "pattern" for e in pat_new),
        "215 形态行都挂在 dimension='pattern' 下")
    chk(all(not str(e.get("detail", "")).startswith("pattern.")
            for e in w_new if e["dimension"] == "signal"),
        "215 signal 桶里**没有**形态行（两个总体已分开）")
    from src.agent.attribution import _weak_label
    # ⚠ 这里量的是【两代标签逐字相同】，⛔ 不是「都长成 模式:…」——
    #   实测 `_WEAK_LABELS` 里**同时**有 `('signal','pattern.x')` 与 `('pattern','pattern.x')`
    #   两组键 ⇒ 已映射的形态行两代都拿到那张人话标签，只有**未映射**的才走 `模式:` 兜底。
    same = [e for e in pat_new if e.get("weak") == _weak_label("signal", e["detail"])]
    print("    形态行标签：%s" % [e.get("weak") for e in pat_new])
    chk(len(same) == len(pat_new), "215 两代数据对外标签逐字相同（读端归一⛔ 不改文案）")
    chk(_weak_label("pattern", "pattern.未登记的新形态")
        == _weak_label("signal", "pattern.未登记的新形态") == "模式:未登记的新形态",
        "215 兜底分支也两代同文案（`模式:` 那条路没被归一弄丢）")

    old = _old_module("src/agent/attribution.py", "src.agent._attr_old", tmp)
    w_old = old.cumulative_weaknesses(KNOWN_DAY, days=7, acct="main_paper", db=db)
    pat_old = [e for e in w_old if str(e.get("detail", "")).startswith("pattern.")]
    print("    %s 读端同参 ⇒ %d 条；其中形态行 %d 条，dimension 取值 = %r"
          % (OLD_REV, len(w_old), len(pat_old), sorted({e["dimension"] for e in pat_old})))
    chk(bool(pat_old) and all(e["dimension"] == "signal" for e in pat_old),
        "215 已知坏样本真的会红：旧读端把形态行**挂在 signal 下**")

    ok, _ = _pytest("tests/test_attribution.py")
    chk(ok, "215 回归锁全绿")


def do_216() -> None:
    print("[216] 只加文档标注（甲）—— ⛔ 不改写「龙虎榜」三个字")
    arch = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    skl = (ROOT / ".claude" / "skills" / "finagent.md").read_text(encoding="utf-8")
    tl = (ROOT / "src" / "agent" / "trade_learner.py").read_text(encoding="utf-8")

    chk("账本 `216` 加注" in arch, "216 `docs/ARCHITECTURE.md` 有那条注")
    chk("深市主板涨幅榜前 20" in arch, "216 注里逐字写了实际语义")
    chk("`trade_learner`(龙虎榜/北向)" in arch,
        "216 原文「龙虎榜」逐字仍在（⛔ 没被改写成「涨幅榜」= 证据未消灭）")
    chk("账本 `216` 加注" in skl, "216 `.claude/skills/finagent.md` 有那条注")
    chk("龙虎榜写者" in arch and (ROOT / "src" / "data" / "market" / "dragon_tiger.py").is_file(),
        "216 注里指名了真龙虎榜写者，且那个文件真的在")
    chk("Dragon Tiger Board (龙虎榜)" in tl,
        "216 名实不符的**证据**仍在（`trade_learner.py` 仍自称龙虎榜）")
    chk('"fs": "m:0+t:6+f:!2,m:0+t:13+f:!2"' in tl,
        "216 名实不符的**证据**仍在（仍是那个涨幅榜端点参数）")

    txt = subprocess.run(["git", "show", "%s:docs/ARCHITECTURE.md" % OLD_REV], cwd=str(ROOT),
                         capture_output=True, check=True).stdout.decode("utf-8", "replace")
    chk("账本 `216` 加注" not in txt, "216 已知坏样本真的会红：%s 的 ARCHITECTURE.md 没有这条注" % OLD_REV)


def do_217() -> None:
    print("[217] 黑名单数字边缘守卫（`_validate_content`）")
    from src.agent.memory import AgentMemory
    import src.agent.memory as _m
    _assert_new_is_worktree(_m, "src/agent/memory.py")
    cases = [("today 10 signals fired", True), ("today 20 signals fired", True),
             ("today 0 signals fired", False), ("0 signals", False)]
    for s, want in cases:
        got = AgentMemory._validate_content(s)
        chk(got is want, "217 新判据：_validate_content(%r) == %r" % (s, want))

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="r217_"))
    old = _old_module("src/agent/memory.py", "src.agent._mem_old", tmp)
    got_old = old.AgentMemory._validate_content("today 10 signals fired")
    print("    %s _validate_content('today 10 signals fired') = %r" % (OLD_REV, got_old))
    chk(got_old is False, "217 已知坏样本真的会红：旧版把合理记忆静默拒存了")

    ok, _ = _pytest("tests/test_memory_reject_blacklist_boundary.py")
    chk(ok, "217 回归锁全绿（主断言是普查）")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True, choices=["214", "215", "216", "217"])
    a = ap.parse_args()
    {"214": do_214, "215": do_215, "216": do_216, "217": do_217}[a.id]()
    print()
    print("== %s 判据 %s ==" % (a.id, "成立（且已知坏样本真的会红）" if not BAD else "❌ %d 项不符" % BAD))
    return 1 if BAD else 0


if __name__ == "__main__":
    raise SystemExit(main())
