# -*- coding: utf-8 -*-
"""冒烟：factor_pnl_tracker.rebuild() 的 qfq 面板常驻数 —— 修复后应 ≤1，修复前应 =3。

不加载真实面板（5.4GB）：把 `_factor_rows` 换成 stub，模拟 `pt._bt_for(h)` 首次创建
`FactorBacktester` 并缓存进模块级 `_BT_BY_H[h]`；把 `_conn`/`_ensure_table` 换成假对象。
走【真实】的 rebuild() 循环体（⛔ 不复制循环逻辑）。

双向（准则 10）：① 修复版（工作区）⇒ max_resident==1；② 修复前（git HEAD）⇒ max_resident==3。
真正跑的是同一个配置（h=20×8, h10, h60, h10, h60）。

用法：python -X utf8 scripts/_smoke_factor_pnl_horizon_residency.py
"""
from __future__ import annotations
import importlib.util
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agent import param_tuner as pt  # 面板缓存 _BT_BY_H 住在这里（模块级全局）


class _Track(dict):
    """记录每次 clear() 时的体量，用来观察重建期的窗口。"""
    def __init__(self, log):
        super().__init__()
        self._log = log

    def clear(self):
        self._log["clears"].append(len(self))
        super().clear()


class _FakeCursor:
    def fetchall(self):
        return []


class _FakeConn:
    def execute(self, *a, **k):
        return _FakeCursor()

    def executemany(self, *a, **k):
        pass

    def commit(self):
        pass

    def close(self):
        pass


def _load(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _run(mod, label: str) -> int:
    log = {"clears": [], "res": []}
    pt._BT_BY_H = _Track(log)   # 共享的模块级缓存 —— 两个版本都用它

    def stub(f, _log=log):
        # 等价于 _factor_rows -> _backtest_cached -> pt._backtest_factor -> pt._bt_for(h)
        pt._BT_BY_H.setdefault(f["horizon"], object())
        _log["res"].append(len(pt._BT_BY_H))
        return []

    mod._factor_rows = stub
    mod._conn = lambda heavy=False: _FakeConn()
    mod._ensure_table = lambda c: None

    n = mod.rebuild()
    order = [f["horizon"] for f in
             sorted(mod._load_factors(), key=lambda x: (x["horizon"], mod._ledger_key(x)))]
    print("[%s] rebuild->%d  clears(sizes)=%s  max_resident=%d  order=%s"
          % (label, n, log["clears"], max(log["res"]), order))
    return max(log["res"])


def main() -> int:
    fixed = _load(ROOT / "src/agent/factor_pnl_tracker.py", "fpt_fixed")

    head_src = subprocess.run(
        ["git", "show", "HEAD:src/agent/factor_pnl_tracker.py"],
        cwd=str(ROOT), capture_output=True, text=True).stdout
    assert head_src, "无法从 git HEAD 取修复前版本"
    with tempfile.NamedTemporaryFile("w", suffix="_fpt_head.py", delete=False,
                                     encoding="utf-8") as tf:
        tf.write(head_src)
        head_path = pathlib.Path(tf.name)
    old = _load(head_path, "fpt_head")

    r_fixed = _run(fixed, "FIXED ")
    r_old = _run(old, "PRE-FIX")

    ok = (r_fixed == 1 and r_old == 3)
    print("PASS: 修复版常驻≤1 且 修复前=3（双向）" if ok
          else "FAIL: fixed=%d (期望1) · pre-fix=%d (期望3)" % (r_fixed, r_old))
    head_path.unlink(missing_ok=True)
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
