# -*- coding: utf-8 -*-
"""第二轮（按 team-lead 三条纠正）的进度块追加。时刻与写入同一条命令。"""
from __future__ import annotations

import pathlib
import subprocess

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
PROG = ROOT / "docs" / "anchor" / "closure-20261102" / "PROGRESS.md"

BLOCK = """
### 第二轮（按 team-lead 三条纠正重跑判据，写入时刻 __NOW__）

**纠正 1（账本 M 不是阻塞）**：已按此执行 —— 六笔全部走 `scripts/_ledger_edit.py append`（写入口只碰状态格，⛔ 未 insert-row、⛔ 未 commit）。
⚠ 选 append 而非 `update-cell` 的理由：`update-cell` 是**整格替换**，本批六行状态格长 3.6k–17.4k 字符，整格重写会把风险放大一个量级；两者写的都是同一个状态格，append 在语义上正是「追加进它自己的状态格」，且自带「首标记/done 态不变」断言。

**纠正 2（按本轮实测判，不拿格内自述当障碍；保留逐字否决）**：六条逐条现量 ——
| 条 | 本轮测量（命令/来源） | 读数 | 判定 |
|---|---|---|---|
| 24 | `scripts/_cost_rerun_results.json`（mtime 10-05 22:28） | `downstream_gate_W59.state=false`，`false_due_to=[C13]` | 不可闭；⚠ 产物 28 天未刷新、⛔ 未重跑（重跑=新研究） |
| 45 | `python -X utf8 scripts/pead_check_closure.py`（01:06:29） | `closure_verdict=blocked`（Q3d not_computable）；产物与备份**逐字节相同** 2,337 B | 不可闭；等覆盖增长 |
| #201 | AST 扫 `src/`+`scripts/` | `as_of=` 调用点 **0** | 残余ⓐ成立，不可闭；两条归用户 |
| W59 | 只读 `market_data.db` | `exec_fills` **0 行** · `slippage_bps` 非空 **0**（要求 ≥200） | 重开条件不满足 |
| U8 | 只读 `llm_calls` 近 7 日 | 295 行 · ok=0 **0** · empty **8** · length **20** | 机械挂起（非等你） |
| W72 | `curl :11434/api/tags`（01:06:09） | **HTTP 000** | P2/P4 仍未执行，不可闭 |

**保留的逐字否决（⛔ 未越）**：A56 用户「修④保⑤」· A38 口径归用户 · A135 待裁 · 106 交易路径 · A70 MECH_FROZEN + 须先预注册 · #202 迁移=写生产库 · A131 production 侧 NULL 6.6% 仍在。

**回头核**：`exec_orders` 现 76 行（本格 10-05 记 43 行）——⚠ 是纸面账本，⛔ 不是 Q1 要的成交样本类别，未拿它反推阈值。

**账本闸（第二次）**：`Python311/python.exe` · __NOW__ ⇒ **31 passed, rc=0**。
**计数**：622 / done 413 / open 77 / 第三态 132 / 覆盖闭合 ✓（与第一轮逐字相同）。
**纠正 3（B8）**：五个 id 盘上不存在 ⇒ 放弃该条，⛔ 未编造 id、⛔ 未写「已改判」。
"""


def main() -> int:
    ts = subprocess.run(["date", "+%Y-%m-%d %H:%M"], capture_output=True, text=True)
    assert ts.returncode == 0
    stamp = ts.stdout.strip()
    block = BLOCK.replace("__NOW__", stamp)
    data = block.encode("utf-8")
    before = PROG.stat().st_size
    with PROG.open("ab") as f:
        f.write(data)
    after = PROG.stat().st_size
    print(f"STAMP {stamp}")
    print(f"before={before} after={after} delta={after-before} block={len(data)} eq={after-before==len(data)}")
    print(f"CR={data.count(bytes([13]))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
