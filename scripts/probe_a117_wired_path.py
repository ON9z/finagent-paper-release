# -*- coding: utf-8 -*-
"""**只读探针**（⛔ 不是闸、⛔ 不接线、⛔ 不进 tests/、不计入任何自动通路）：
账本 `A117` 的「**接线侧无回归**」—— 把 diff 级推理换成**实测对照**。

⚠ 与 `scripts/guard_coverage_probe.py` 同类：它**只量、不判**，返回值只表达「本探针自己的
  断言过没」，⛔ 不参与 pre-commit、⛔ 不产生待办。（MECH_FROZEN 下：它**不做**任何行为改动。）

## 它回答两件事

**A. 生产接线侧端到端**（`dry_run=False, reparse=False`；`src/web_server.py` 的调用点
   一个参数都不带 ⇒ 走的就是这两个默认值）：种子临时库里
   · 该被选中的（`summary IS NULL` + 正文够长）被选中并写回；
   · **不该被动的**（已解析的行、正文太短的行）逐字未变；**非重跑路径不打哨兵**。
   ⚠ 判据是**双向**的 —— 单向断言对「放松」方向失明。

**B. 旧 vs 新 对照**（从 git 取 `3664b6c^` 那一版，⛔ 不 checkout、⛔ 不动工作树）：
   · 参数组 A（生产接线侧）⇒ 期望 **旧 == 新**（库状态 + stdout + 返回值 ⇒ 「无回归」= 实测）；
   · 参数组 B（`dry_run=True, reparse=True`，即 `A117` 缺陷本体）⇒ 期望 **旧 ≠ 新**，
     且**旧真的写库**、新版一字未动 ⇒ ⭐ 给那条「反向夹逼」测试补上**已知坏样本**背书。

⛔ 全程不碰 `<EXCLUDED_DATA_ROOT>/**`（两个模块的 `DB` 都被指到各自 tmp 目录）。
⚠ `parsed_at` 是时间戳，两次运行必然不同 ⇒ 比对前**显式归一化**（⛔ 不假装它一致）。

跑法：`python -X utf8 scripts/probe_a117_wired_path.py`  （rc=0 = 两组期望全满足）
"""
from __future__ import annotations

import importlib.util
import io
import json
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# ⚠ 2026-10-06 修：**替身必须与真模块接口同形**，而本探针当时**不是**。
#   阶段② 自 `A129` 第 1 步起，`parse_pending` 里那句是
#   `from src.agent.llm_client import LLMClient, normalize_structured`
#   ⇒ 本探针只塞了一个**只有 `LLMClient`** 的替身 ⇒ 真 import 抛
#     `ImportError: cannot import name 'normalize_structured' ... (unknown location)`
#   ⇒ ⭐ 本探针**作为判据已经腐烂**（是【探针】坏了，⛔ 不是生产坏了）。
#   ⭐ 修法两层：① 复用**真的**校验器/归一器（⛔ 不另写一份 —— 另写一份就成了「测我的 mock」，
#     与 `tests/test_reparse_two_phase_keeps_summary.py:58` 同一理由）；
#     ② 替身改为**按构造接口完整**（见 `_fake_llm_client()`），这样**同一类腐烂不会再来一次**。
import src.agent.llm_client as _real_llm  # noqa: E402
from src.agent.llm_client import (  # noqa: E402
    normalize_structured as _real_normalize,
    validate_structured as _real_validate,
)

NEW_SRC = ROOT / "src" / "agent" / "announcement_parser.py"
OLD_REV = "3664b6c^"
PEND = "PEND"
DONE = "DONE"
SHORT = "SHORT0"


class _FakeLLM:
    """⛔ 不打网络（零件照抄 `tests/test_reparse_two_phase_keeps_summary.py` 的 `_FakeLLM`）。"""

    model = "fake-model"

    def __init__(self, **kw):
        pass

    def chat(self, **kw):
        return json.dumps({"summary": "假摘要", "importance": 3, "sentiment": "中性"})

    def chat_structured(self, prompt, schema, **kw):
        """阶段② 现在的入口（`A129` 第 1 步）—— 返回**真的过了一遍校验**的信封。

        ⚠ 复用**生产的那一个** `validate_structured`（模块顶部导入），
          ⛔ 不是本文件另写一套判据 —— 否则「有效应答能被写回」就成了对 mock 的断言。
        """
        raw = self.chat()
        obj = json.loads(raw)
        errs = _real_validate(obj, schema)
        return {"raw": raw, "parsed": obj, "ok": not errs, "schema_valid": not errs,
                "errors": errs, "degraded": False, "provider": None, "model": self.model,
                "requested_mode": "json_object", "actual_mode": "json_object",
                "capability": "unsupported", "attempts": 1,
                "schema_hash": "fake", "trace_id": "faketrace"}


def _fake_llm_client() -> types.ModuleType:
    """⭐ 替身**按构造**与真模块接口同形 —— ⛔ 不是手抄一份名字清单。

    ⚠ 为什么不用手抄：本探针 2026-10-06 就是**因为手抄而腐烂**的 ——
      当时只写了 `fc.LLMClient = _FakeLLM`，而源码后来加了一个 `normalize_structured`
      ⇒ 那句 import 当场抛 `ImportError`，**判据静默失效**（准则 23：修一类要全文复查；
      准则 13 的镜像：**准入名单是手写的 ⇒ 它只会漏掉新加的那一个**）。
    ⇒ ⭐ 现在先把**真模块的全部公开名字**搬过来，只把**网络那一层**（`LLMClient`）换掉。
    """
    m = types.ModuleType("src.agent.llm_client")
    for k in dir(_real_llm):
        if not k.startswith("__"):
            setattr(m, k, getattr(_real_llm, k))
    m.LLMClient = _FakeLLM          # ⛔ 只有这一个名字被换掉
    return m


def _load(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec)
    old_argv = sys.argv
    sys.argv = ["_ap"]
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = old_argv
    return m


def _materialize_old(tmp: pathlib.Path) -> pathlib.Path:
    """把旧版写到 tmp（⛔ 不是 `git checkout`，⛔ 工作树不受影响）。"""
    dst = tmp / "_old_announcement_parser.py"
    txt = subprocess.run(["git", "show", "%s:src/agent/announcement_parser.py" % OLD_REV],
                         cwd=str(ROOT), capture_output=True, check=True).stdout
    if not txt.strip():
        raise SystemExit("⛔ git show 取到空内容")
    dst.write_bytes(txt)
    return dst


def _build(db: pathlib.Path, min_chars: int) -> None:
    c = sqlite3.connect(str(db))
    c.execute("CREATE TABLE apocdata_announcements ("
              "symbol TEXT, ann_date TEXT, title TEXT, category TEXT, source TEXT, "
              "publish_time TEXT, url TEXT, content TEXT, sentiment TEXT, fetched_at TEXT, "
              "summary TEXT, importance INTEGER, sentiment_ai TEXT, parsed_at TEXT, "
              "parsed_chars INTEGER, truncated INTEGER, parse_model TEXT)")
    ins = ("INSERT INTO apocdata_announcements(symbol, ann_date, title, content, "
           "summary, importance, sentiment_ai, parse_model) VALUES (?,?,?,?,?,?,?,?)")
    for i in range(3):                                    # 应被选中
        c.execute(ins, ("PEND%02d" % i, "2026-09-%02d" % (i + 1), "pend%d" % i,
                        "x" * 400, None, None, None, None))
    for i in range(2):                                    # 不该动①：已解析
        c.execute(ins, ("DONE%02d" % i, "2026-09-%02d" % (i + 10), "done%d" % i,
                        "x" * 400, "旧摘要%d" % i, 3, "中性", "deepseek-v4-flash"))
    c.execute(ins, ("SHORT0", "2026-09-20", "short0",     # 不该动②：正文太短
                    "y" * max(1, min_chars // 2), None, None, None, None))
    c.commit()
    c.close()


def _fingerprint(db: pathlib.Path, ap) -> str:
    c = sqlite3.connect(str(db))
    try:
        schema = c.execute("SELECT sql FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
        rows = c.execute("SELECT symbol, ann_date, title, content, summary, importance, "
                         "sentiment_ai, parsed_chars, truncated, parse_model "
                         "FROM apocdata_announcements ORDER BY symbol").fetchall()
        nulls = c.execute("SELECT COUNT(*) FROM apocdata_announcements "
                          "WHERE content IS NOT NULL AND summary IS NULL").fetchone()[0]
        sent = c.execute("SELECT COUNT(*) FROM apocdata_announcements WHERE parse_model = ?",
                         (ap._REPARSE_PENDING,)).fetchone()[0]
        return "%s\n%s\nNULLs=%d sentinel=%d" % (schema, rows, nulls, sent)
    finally:
        c.close()


def _run(mod_path: pathlib.Path, mdl: str, workdir: pathlib.Path, cap: int,
         dry: bool, rep: bool):
    ap = _load(mod_path, mdl)
    db = workdir / "t.db"
    _build(db, ap.MIN_CHARS)
    ap.DB = str(db)
    fc = _fake_llm_client()
    fr = types.ModuleType("src.agent.llm_router")
    fr.route_model = lambda *a, **k: "fake"
    fr.require_off_peak = lambda *a, **k: None
    saved = {k: sys.modules.get(k) for k in ("src.agent.llm_client", "src.agent.llm_router")}
    sys.modules["src.agent.llm_client"] = fc
    sys.modules["src.agent.llm_router"] = fr
    buf, real = io.StringIO(), sys.stdout
    sys.stdout = buf
    try:
        n = ap.parse_pending(cap=cap, dry_run=dry, reparse=rep)
    finally:
        sys.stdout = real
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    out = re.sub(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", "<TS>", buf.getvalue())
    return n, out, db, ap


def part_a(tmp: pathlib.Path) -> int:
    """生产接线侧端到端：7 条双向断言。"""
    print("=" * 78)
    print("[A] 生产接线侧 dry_run=False, reparse=False —— 双向断言")
    w = tmp / "a"; w.mkdir()
    n, out, db, ap = _run(NEW_SRC, "_ap_new_a", w, 10, False, False)
    c = sqlite3.connect(str(db))
    pend = c.execute("SELECT symbol, summary, importance, parse_model, parsed_at "
                     "FROM apocdata_announcements WHERE symbol LIKE ? ORDER BY symbol",
                     (PEND + "%",)).fetchall()
    done = c.execute("SELECT symbol, summary, parse_model FROM apocdata_announcements "
                     "WHERE symbol LIKE ? ORDER BY symbol", (DONE + "%",)).fetchall()
    short = c.execute("SELECT symbol, summary, parse_model FROM apocdata_announcements "
                      "WHERE symbol = ?", (SHORT,)).fetchone()
    sent = c.execute("SELECT COUNT(*) FROM apocdata_announcements WHERE parse_model = ?",
                     (ap._REPARSE_PENDING,)).fetchone()[0]
    nulls = c.execute("SELECT COUNT(*) FROM apocdata_announcements "
                      "WHERE content IS NOT NULL AND summary IS NULL").fetchone()[0]
    c.close()
    checks = [
        ("① 返回值 == 3", n == 3),
        ("② 3 行都写回真值（summary + parsed_at 非空）", all(r[1] and r[4] for r in pend)),
        ("③ 3 行 parse_model = fake-model（⛔ 不是哨兵）", all(r[3] == "fake-model" for r in pend)),
        ("④ 不该动的【已解析 2 行】逐字未变",
         done == [("DONE00", "旧摘要0", "deepseek-v4-flash"),
                  ("DONE01", "旧摘要1", "deepseek-v4-flash")]),
        ("⑤ 不该动的【太短那行】逐字未变", short == ("SHORT0", None, None)),
        ("⑥ 非重跑路径 ⛔ 没打哨兵", sent == 0),
        ("⑦ 仍为 NULL 的只剩太短那 1 行", nulls == 1),
    ]
    bad = 0
    for label, ok in checks:
        print("   %s %s" % ("OK  " if ok else "FAIL", label))
        bad += (not ok)
    print("   ⇒ %d/%d" % (len(checks) - bad, len(checks)))
    return bad


def part_b(tmp: pathlib.Path) -> int:
    """旧 vs 新，两组参数。"""
    old = _materialize_old(tmp)
    bad = 0
    groups = (("A 接线侧 dry=False reparse=False", 10, False, False),
              ("B 缺陷本体 dry=True  reparse=True", 10, True, True))
    for label, cap, dry, rep in groups:
        key = label[0]
        wn = tmp / ("bn" + key); wn.mkdir()
        wo = tmp / ("bo" + key); wo.mkdir()
        n_new, out_new, _, _ = _run(NEW_SRC, "_ap_new_" + key, wn, cap, dry, rep)
        n_old, out_old, _, _ = _run(old, "_ap_old_" + key, wo, cap, dry, rep)
        ap_n = _load(NEW_SRC, "_fp_new_" + key)
        ap_o = _load(old, "_fp_old_" + key)
        fp_new = _fingerprint(wn / "t.db", ap_n)
        fp_old = _fingerprint(wo / "t.db", ap_o)
        same = (fp_new == fp_old) and (out_new == out_old) and (n_new == n_old)
        s_new = re.search(r"sentinel=(\d+)", fp_new).group(1)
        s_old = re.search(r"sentinel=(\d+)", fp_old).group(1)
        print("=" * 78)
        print("[B-%s] 返回值 新=%r 旧=%r · 库+stdout 新==旧 ? %s · sentinel 新/旧 = %s/%s"
              % (key, n_new, n_old, same, s_new, s_old))
        if label.startswith("A"):
            ok = same
            print("   期望【相同】⇒ %s（接线侧无回归 = 实测版）"
                  % ("OK" if ok else "FAIL"))
        else:
            ok = (not same) and (s_old != "0") and (s_new == "0")
            print("   期望【不同 + 旧真写库 + 新一字未动】⇒ %s（已知坏样本真的会红）"
                  % ("OK" if ok else "FAIL"))
            if not same:
                a = fp_new.split("\n")[1].split("), (")
                b = fp_old.split("\n")[1].split("), (")
                for x, y in zip(a, b):
                    if x != y:
                        print("     差异定位：新 …%s\n                 旧 …%s" % (x[-60:], y[-60:]))
                        break
        bad += (not ok)
    return bad


def main() -> int:
    # ⭐ 入口自检（准则 10「机制要能自证」）—— 在 2026-10-06 那个 `ImportError` **之前**
    #   ⛔ 本探针**没有**这一步，而那正是它能**静默腐烂**的原因：
    #   崩在 `parse_pending` 里，看起来像「探针跑不了」，⛔ 不像「判据失效」。
    #   ⇒ 现在把「替身是否与真模块同形」变成**入口条件**，不成立就 ⛔ 不许往下跑。
    _fc = _fake_llm_client()
    # ⚠ 用 `getattr(..., None)` 而 ⛔ 不是 `_fc.normalize_structured` —— 喂靶实测（准则 10）：
    #   直接取属性时，替身**缺这个名字**会抛 `AttributeError` 而不是给出判词
    #   ⇒ ⭐ 那正是 2026-10-06 那次腐烂的**同一种坏法**（崩，而不是红）。
    if (getattr(_fc, "normalize_structured", None) is not _real_normalize
            or getattr(_fc, "validate_structured", None) is not _real_validate):
        print("❌ 入口条件不成立：替身暴露的 normalize/validate 不是【真】的那一个")
        print("   ⇒ 本探针会量到它自己的 mock ⇒ ⛔ 结论不可用")
        return 1
    if not isinstance(getattr(_fc, "LLMClient", None), type):
        print("❌ 入口条件不成立：替身没换掉 LLMClient ⇒ 会打真网络")
        return 1

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="probe_a117_"))
    bad = part_a(tmp) + part_b(tmp)
    print("=" * 78)
    print("结论：%s" % ("✅ A/B 两组期望全部满足" if bad == 0 else "❌ 有 %d 项不符" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
