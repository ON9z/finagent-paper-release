"""守卫自证：新的「响应错位」防护必须能在**修复前的代码**上 FAIL。

判据 **不是**「旧模块没有 `_guard_response` 所以 AttributeError」——
那只能证明函数不存在，证明不了缺陷。本脚本做的是**行为级**证明：

    构造一个「请求 000668、响应却是 000665 的」假 socket 响应，
    喂给**旧** `_query()` 与**新** `_query()`：
      · 旧版会把**别人的 11 列行情**当成 000668 的正常数据**返回**（非空）⇒ 缺陷复现；
      · 新版必须返回**空**（丢弃）。

旧版来源：`git log -S _ensure_clean_socket` 找到**引入防线的那次提交**，取其父提交。
不写死 commit hash。

用法: python -X utf8 scripts/_verify_baostock_desync_guard.py
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, ".")

# 一条**合法格式**的 11 列日线：date,open,high,low,close,preclose,volume,amount,pctChg,turn,tradestatus
_ROW = ["2024-01-02", "10.0", "11.0", "9.0", "10.5", "10.0",
        "1000000", "10500000.0", "5.0", "3.5", "1"]


class _FakeRS:
    """模拟 baostock 的错位响应：error_code='0'，但 code 是**别人**。"""

    def __init__(self, code: str):
        self.error_code = "0"
        self.error_msg = ""
        self.code = code
        self._i = 0

    def next(self):
        self._i += 1
        return self._i <= 1

    def get_row_data(self):
        return list(_ROW)


class _FakeBS:
    """无论请求谁，都返回 `served_code` 的数据。"""

    def __init__(self, served_code: str):
        self.served = served_code

    def query_history_k_data_plus(self, sym, *a, **kw):
        return _FakeRS(self.served)


def _load(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _discover_pre_fix_ref() -> str | None:
    try:
        out = subprocess.run(
            ["git", "log", "--format=%H", "-S", "_ensure_clean_socket",
             "--", "src/data/sources/baostock_client.py"],
            capture_output=True, text=True, check=True).stdout.split()
    except Exception:
        return None
    return f"{out[-1]}~1" if out else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default=None)
    a = ap.parse_args()
    ref = a.ref or _discover_pre_fix_ref()
    if not ref:
        print("❌ 无法自动发现修复前的 commit，请显式传 --ref", file=sys.stderr)
        return 2
    # ⚠ `encoding` 必给：子进程吐的是**该文件在那一版的 UTF-8 字节**（`baostock_client.py` 含中文），
    #   而父进程默认按 locale(cp936) 解 ⇒ ⛔ 要么 mojibake、要么 `UnicodeDecodeError`（stdout→None）。
    #   `errors="replace"`：git 读的是**历史 blob**（字节任意）⇒ 解码永不抛。
    src = subprocess.run(["git", "show", f"{ref}:src/data/sources/baostock_client.py"],
                         capture_output=True, text=True,
                         encoding="utf-8", errors="replace", check=True).stdout
    fd, tmp = tempfile.mkstemp(suffix=".py"); os.close(fd)
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(src)
    try:
        old = _load(tmp, "old_baostock")
        new = _load("src/data/sources/baostock_client.py", "new_baostock")
    finally:
        os.unlink(tmp)

    print(f"「修复前」= {ref}\n")
    results = {}
    for label, mod in (("旧版", old), ("新版", new)):
        bs = _FakeBS("sz.000665")                    # 请求 000668 却发来 000665
        df = mod._query(bs, "000668", "2024-01-01", "2024-01-31")
        n = len(df) if df is not None else 0
        got = "非空 ⇒ **把别人的行情当成 000668 的数据返回了**" if n else "空 ⇒ 已正确丢弃"
        print(f"  [{label}] 请求 000668 / 响应的 code 是 000665 ⇒ 返回 {n} 行  {got}")
        results[label] = n

    ok = results["旧版"] > 0 and results["新版"] == 0
    print()
    print(f"旧版返回行数 = {results['旧版']}（须 > 0，否则复现不出缺陷）")
    print(f"新版返回行数 = {results['新版']}（须 == 0）")
    print("=> 守卫自证:", "通过 ✅" if ok else "失败 ❌")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
