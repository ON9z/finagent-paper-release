# -*- coding: utf-8 -*-
"""**只读判据脚本**（⛔ 不是闸、⛔ 不接线、⛔ 不进 tests/、⛔ 不计入任何自动通路）：
账本 `A117` 自己写的【做完判据】—— 在**【真数据的副本】**上复跑（⛔ 不碰生产库）。

判据（账本 `:306` 格[1] 逐字）：
  「`python -m src.agent.announcement_parser --reparse --dry-run` 前后各跑一次
    `SELECT COUNT(*) … WHERE parse_model = "__REPARSE_PENDING__"`（⚠ 只读）
    ⇒ ⭐ **两个数必须相等**（⚠ 今天实测：会 +116）。」

⚠ 为什么跑副本而不是生产库：本判据**在修复之前会真的写生产库**（这正是缺陷本体）。
  ⭐ 副本的做法让「判据可复跑」与「⛔ 不写生产」同时成立 —— 用 `mode=ro` 读、写只写 tmp。
⚠ 双向：
  · 新版（工作树）⇒ 期望 **两个数相等**；
  · 旧版（`3664b6c^`，写进 tmp 的临时文件，⛔ 不 checkout）⇒ 期望 **不相等** ⇒
    ⭐ 证明这条判据**不是恒真**（喂靶：已知坏样本真的会红）。
⚠ 并且断言「⛔ 没调 LLM」—— `_dry_preview` 的契约是「只看」。做法：把 LLM 模块换成**一构造就炸**的替身。
"""
from __future__ import annotations

import importlib.util
import io
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]   # ⚠ 本件住在 scripts/ ⇒ 上溯 1 层
assert (ROOT / "scripts" / "probe_a117_real_data_criterion.py").is_file(), "⛔ ROOT 算错了"
assert (ROOT / "src" / "agent" / "announcement_parser.py").is_file(), "⛔ ROOT 算错了：%s" % ROOT
sys.path.insert(0, str(ROOT))

SRC_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OLD_REV = "3664b6c^"
NEW_SRC = ROOT / "src" / "agent" / "announcement_parser.py"
TABLE = "apocdata_announcements"


def _copy_real_table() -> tuple[pathlib.Path, int, int, int]:
    """只读打开生产库 ⇒ 把该表整表复制进 tmp。返回 (tmpdb, 总行数, content非空行数, 已是哨兵的行数)。"""
    uri = "file:%s?mode=ro" % SRC_DB.replace("\\", "/")
    ro = sqlite3.connect(uri, uri=True)
    try:
        ddl = ro.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
                         (TABLE,)).fetchone()
        if not ddl or not ddl[0]:
            raise SystemExit("⛔ 生产库里没有表 %s" % TABLE)
        cols = [d[1] for d in ro.execute("PRAGMA table_info(%s)" % TABLE)]
        rows = ro.execute("SELECT * FROM %s" % TABLE).fetchall()
    finally:
        ro.close()
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="a117_real_")) / "t.db"
    c = sqlite3.connect(str(tmp))
    c.execute(ddl[0])
    c.executemany("INSERT INTO %s VALUES (%s)" % (TABLE, ",".join("?" * len(cols))), rows)
    c.commit()
    n_all = len(rows)
    n_content = c.execute("SELECT COUNT(*) FROM %s WHERE content IS NOT NULL" % TABLE).fetchone()[0]
    c.close()
    return tmp, n_all, n_content, len(cols)


def _sentinel(db: pathlib.Path, sentinel: str) -> int:
    c = sqlite3.connect(str(db))
    try:
        return c.execute("SELECT COUNT(*) FROM %s WHERE parse_model = ?" % TABLE,
                         (sentinel,)).fetchone()[0]
    finally:
        c.close()


def _load(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec)
    old = sys.argv
    sys.argv = ["_ap"]
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = old
    return m


def _materialize_old(tmp: pathlib.Path) -> pathlib.Path:
    dst = tmp / "_old_announcement_parser.py"
    txt = subprocess.run(["git", "show", "%s:src/agent/announcement_parser.py" % OLD_REV],
                         cwd=str(ROOT), capture_output=True, check=True).stdout
    if not txt.strip():
        raise SystemExit("⛔ git show 取到空内容")
    dst.write_bytes(txt)
    return dst


class _ExplodingLLM:
    """⛔ 只要被构造就炸 ⇒ 「没调 LLM」就成了**可观测**的断言（⛔ 不是读它的说明文字）。"""

    def __init__(self, **kw):
        raise AssertionError("⛔ 判据被违反：--dry-run 竟然去构造了 LLMClient")


def _run_once(mod_path: pathlib.Path, mdl: str, db_file: pathlib.Path,
              tmp: pathlib.Path) -> tuple[int, str]:
    ap = _load(mod_path, mdl)
    ap.DB = str(db_file)
    fc = types.ModuleType("src.agent.llm_client")
    fc.LLMClient = _ExplodingLLM
    fr = types.ModuleType("src.agent.llm_router")
    fr.route_model = lambda *a, **k: "fake"
    fr.require_off_peak = lambda *a, **k: None
    saved = {k: sys.modules.get(k) for k in ("src.agent.llm_client", "src.agent.llm_router")}
    sys.modules["src.agent.llm_client"] = fc
    sys.modules["src.agent.llm_router"] = fr
    buf, real = io.StringIO(), sys.stdout
    sys.stdout = buf
    try:
        n = ap.parse_pending(cap=10, dry_run=True, reparse=True)
    finally:
        sys.stdout = real
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    return n, re.sub(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", "<TS>", buf.getvalue())


def main() -> int:
    tmpdir = pathlib.Path(tempfile.mkdtemp(prefix="a117_crit_"))
    base, n_all, n_content, n_cols = _copy_real_table()
    print("真数据副本：表 %s · 总行 %d · content 非空 %d · 列数 %d" % (TABLE, n_all, n_content, n_cols))
    print("副本路径：%s" % base)

    bad = 0
    for label, src, mdl in (("新版（工作树）", NEW_SRC, "_ap_new"),
                            ("旧版（%s）" % OLD_REV, _materialize_old(tmpdir), "_ap_old")):
        db = tmpdir / ("d_" + mdl + ".db")
        db.write_bytes(base.read_bytes())          # 每次从同一份副本起跑
        ap = _load(src, mdl + "_peek")
        sent = getattr(ap, "_REPARSE_PENDING")
        before = _sentinel(db, sent)
        try:
            n, out = _run_once(src, mdl, db, tmpdir)
            boom = ""
        except AssertionError as e:
            n, out, boom = None, "", str(e)
        after = _sentinel(db, sent)
        same = (before == after)
        print("=" * 78)
        print("[%s] 哨兵 before=%d after=%d · 返回值=%r · 相等? %s"
              % (label, before, after, n, same))
        print("    stdout 首行：%s" % (out.strip().splitlines()[0] if out.strip() else "(空)"))
        if boom:
            print("    ⛔ LLM 被构造了：%s" % boom)
        if label.startswith("新版"):
            ok = same and not boom
            print("   期望【两个数相等 + 没调 LLM】⇒ %s" % ("OK" if ok else "FAIL"))
        else:
            ok = (not same) and not boom
            print("   期望【两个数【不】相等】= 已知坏样本真的会红 ⇒ %s" % ("OK" if ok else "FAIL"))
            if not same:
                print("   旧版真的写了库：+%d 行（⚠ 这正是本条缺陷本体）" % (after - before))
        bad += (not ok)

    print("=" * 78)
    print("结论：%s" % ("✅ 判据成立，且已知坏样本真的会红（⛔ 不是恒真断言）"
                      if bad == 0 else "❌ 有 %d 项不符" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
