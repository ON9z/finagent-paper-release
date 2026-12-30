# -*- coding: utf-8 -*-
"""
p15_reconcile.py -- P1.5 对账判据（主控件）。
用法
    python -X utf8 docs/marathon/p15_reconcile.py
退出码
    0 : 三处一致（实现值 == 文档引用值）
    1 : 不一致（打印每一处的一手原文）
    2 : 入口条件不成立（文件缺 / 抓不到数）—— '没跑到' 不是 '通过'

⛔ 本脚本只 print，⛔ 不写任何文件（准则 31：生成物不许落进自己扫描的命名空间）。
"""
from __future__ import annotations
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
SIM = HERE / "sim" / "model.py"
A2 = HERE / "A2-ontology-units.md"
A4 = HERE / "A4-abstractions.md"

CANON_SW = ["食品饮料", "电子", "电力设备", "国防军工", "非银金融", "房地产", "医药生物", "家用电器"]


def _read(p: pathlib.Path) -> str:
    if not p.exists():
        print(f"  [ENTRY] ✗ 文件不存在：{p}  ⇒ 未核（⛔ 不是通过）")
        sys.exit(2)
    t = p.read_text(encoding="utf-8", errors="replace")
    if not t.strip():
        print(f"  [ENTRY] ✗ 文件为空：{p}  ⇒ 未核（⛔ 不是通过）")
        sys.exit(2)
    return t


def main() -> int:
    print("=" * 78)
    print("P1.5 对账 —— τ_ATL（疲劳时间常数）三处一致性")
    print("=" * 78)
    sim_t = _read(SIM)
    a2_t = _read(A2)
    a4_t = _read(A4)

    # ── 1. 实现值（可执行件 = 运行时真值）
    m = re.search(r"^\s*tau2:\s*float\s*=\s*([0-9.]+)", sim_t, re.M)
    if not m:
        print("  [ENTRY] ✗ sim/model.py 里抓不到 `tau2: float = …` ⇒ 未核（⛔ 不是通过）")
        return 2
    sim_v = float(m.group(1))

    # ── 2. A2 符号表里 ATL 行引的 τ
    a2_line = next((ln for ln in a2_t.splitlines()
                    if ln.lstrip().startswith("|") and "`ATL`" in ln), None)
    a2_v = None
    if a2_line:
        # ⚠ 只取【实现列】（第 4 个数据格），⛔ 不取整行：
        #   裁决后 A2 的 ATL 行【同一行里同时出现 12 d（实现列）与「Coggan PMC 的 7 d」（出处列）】
        #   ⇒ 整行取首个 `N d` 在 A2 改写措辞后会静默抓到出处列的另一个数（假红/假绿）。
        #   (2026-10-15：A2 已按裁决把实现列改为 12 d，而旧正则要 `τ=N d` ⇒ 抓不到 ⇒ 假 MISMATCH)
        cells = a2_line.split("|")
        impl_cell = cells[4] if len(cells) > 4 else a2_line
        mm = (re.search(r"τ\s*=\s*([0-9.]+)\s*d", impl_cell)
              or re.search(r"([0-9.]+)\s*d", impl_cell))
        a2_v = float(mm.group(1)) if mm else None

    # ── 3. A4 里的 τ₂ 提法（只报，不算冲突 —— A4 引的是文献带）
    #  ⚠ 抓取要容忍 LaTeX：A4 写的是 `$\tau_2\!\approx\!15$d`（`\!` 与 `$` 都会让窄正则静默漏匹配）
    a4_hits = re.findall(r"\\tau_2[^0-9]{0,24}?([0-9]+(?:\.[0-9]+)?)", a4_t)
    if not a4_hits:
        a4_hits = re.findall(r"τ\s*_?\s*2\s*[^0-9]{0,12}?([0-9]+(?:\.[0-9]+)?)", a4_t)
    if not a4_hits:
        # 最后一道：宁可报「未抓到」，⛔ 不许静默当作「没有」
        print("  [WARN] ⚠ A4 的 τ₂ 提法**抽不出**（⛔ 不是「A4 没写」）—— 需人读原文核对")

    print(f"  [1] 实现值  sim/model.py:49  tau2 = {sim_v} d        ← 运行时真值")
    print(f"  [2] A2 表    {('τ=' + str(a2_v) + ' d') if a2_v else '未抓到'}  行：{(a2_line or '(无)').strip()[:110]}")
    print(f"  [3] A4 文    τ₂ 提法 = {a4_hits or '未抓到'}（⚠ 文献带，非实现值）")

    ok = True
    if a2_v is None:
        print("  [GATE] ⚠ A2 的 ATL 行里抓不到 `τ=N d` ⇒ 未核（⛔ 不是通过）")
        ok = False
    elif abs(a2_v - sim_v) > 1e-9:
        print(f"  [GATE] ✗ 不一致：A2 声明 τ={a2_v} d，而实现是 τ={sim_v} d")
        ok = False
    else:
        print(f"  [GATE] ✓ A2 与实现一致（τ={sim_v} d）")

    print("-" * 78)
    print(f"RESULT: {'OK' if ok else 'MISMATCH'} (rc={0 if ok else 1})")
    print("=" * 78)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
