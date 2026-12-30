# -*- coding: utf-8 -*-
"""D2/D5 六条「本轮实测、仍不可闭」的账本 append —— 时刻、写文本、写账本在同一条命令里。

⛔ 不翻首标记（不加 --set-lead / --allow-status-flip）；每笔逐笔度量 delta。
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"
TMP = ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp"
PY = sys.executable

ts = subprocess.run(["date", "+%Y-%m-%d %H:%M"], capture_output=True, text=True)
assert ts.returncode == 0, ts.stderr
STAMP = ts.stdout.strip()

BODY = {
    "24": (
        f"⭐ {STAMP} D2/D5 只读复量 —— 本行完成条件③ =「W59 的闸不再恒 False」；一手产物 "
        "scripts/_cost_rerun_results.json（mtime 2026-10-05 22:28）逐字 downstream_gate_W59 = "
        "state false · false_due_to [capacity_min_amount_falsified(C13)] · not_due_to "
        "[cost_caliber_rerun_script_missing] ⇒ 闸仍恒 False ⇒ 本行不可闭；⚠ 该产物 28 天未刷新，"
        "⚠ 本笔未重跑 reverify_cost.py（重跑 = 新研究/回测 ⇒ 超出「片 D 只做账本收口」）"
        "⇒ 结论取自盘上产物，⛔ 不是本轮现跑。⛔ 未改代码、未写库、未动首标记"
    ),
    "45": (
        f"⭐ {STAMP} D2 判据现跑 —— python -X utf8 scripts/pead_check_closure.py ⇒ rc=0，"
        "closure_verdict = blocked，阻塞 = Q3d not_computable（条件① D-5 残差 0 · 条件③ 冻结件 hash 未变 True）；"
        "⚠ 产物 docs/pead-residual-20261004/check_closure_audit.json 运行前后逐字节相同（2,337 B · "
        "sha256 14a90bd9…），备份 = _tmp/check_closure_audit.bak-20261102.json ⇒ 状态相较 2026-10-09 未变 "
        "⇒ 本行「等条件（覆盖增长）」归类继续成立，不可闭。⛔ 未改代码、未写库、未动首标记"
    ),
    "#201": (
        f"⭐ {STAMP} D2 残余现测 —— ① AST 扫 src/ 与 scripts/ 全量（ast.walk + keywords 含 as_of）："
        "is_st_by_name/is_st 带 as_of= 的调用点 = 0 ⇒ 生产侧仍无消费者（残余ⓐ成立）；"
        "② 守卫扫描域边界（scripts/ 6 文件 + tests/test_constraints.py）仍待裁（残余ⓑ）；"
        "③ #112 历史 ST 真值源 ⚠ 本轮未重查 ⇒ 标未核，⛔ 不沿用也不否证。⇒ 两条待裁短句原样有效，本行不可闭。"
        "⛔ 未改代码、未写库、未动首标记"
    ),
    "W59": (
        f"⭐ {STAMP} D5 重开判据现量（只读 file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro + query_only）—— "
        "exec_fills 总行数 = 0 · slippage_bps 非空 = 0（重开条件要求两者 ≥200）⇒ 重开条件不满足，"
        "「不重估、不覆盖 CAPACITY_MIN_AMOUNT」继续成立；旁证 exec_orders 现 76 行（本格 10-05 记 43 行）"
        "⚠ 那是纸面账本，⛔ 不是 Q1 要的成交样本类别。⛔ 未改阈值、未改代码、未写库、未动首标记"
    ),
    "U8": (
        f"⭐ {STAMP} D5 判据现量（只读 llm_calls）—— 近 7 日 295 行 · ok=0 行 0 · empty_content=1 行 8 · "
        "finish_reason='length' 行 20 ⇒ 本格⑤那条可复跑判据有读数；⚠ 而本行剩余出口仍是「给 announcement_parser "
        "加长度/重复率判据」= 为已被更强先行指标覆盖的缺口新增守卫 ⇒ MECH_FROZEN 下不动 ⇒ 机械挂起，⛔ 不是等你。"
        "⛔ 未改代码、未写库、未动首标记"
    ),
    "W72": (
        f"⭐ {STAMP} D5 现测 —— curl http://localhost:11434/api/tags ⇒ HTTP 000（ollama 未运行）"
        "⇒ 本行⑤的复跑判据条件不满足，P2/P4 仍「未被执行」（⛔ 不是「成立」）⇒ 本行不可闭；"
        "⚠ 与 2026-10-14 同向，判定仍取自 2026-10-06 那次实测文件。⛔ 未改代码、未写库、未动首标记"
    ),
}

ANCHOR = {
    "24": "| 24 |",
    "45": "| 45 |",
    "#201": "| **#201** |",
    "W59": "| **W59** |",
    "U8": "| U8 |",
    "W72": "| **W72** |",
}


def main() -> int:
    rc_all = 0
    for key in ["24", "45", "#201", "W59", "U8", "W72"]:
        text = BODY[key]
        assert "|" not in text, key
        assert "\n" not in text, key
        f = TMP / f"ap6_{key.replace('#','n')}.txt"
        f.write_text(text + "\n", encoding="utf-8")
        before = LEDGER.stat().st_size
        r = subprocess.run(
            [PY, "-X", "utf8", "scripts/_ledger_edit.py", "append",
             "--row", ANCHOR[key], "--text-file", str(f)],
            cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
        )
        after = LEDGER.stat().st_size
        ok = r.returncode == 0
        rc_all |= r.returncode
        print(f"{key}: rc={r.returncode} delta={after-before} text={len((text+chr(10)).encode())} "
              f"match={(after-before)==len((text+chr(10)).encode())-1}")
        tail = (r.stdout or r.stderr).strip().splitlines()
        for line in tail[-2:]:
            print("   ", line)
    print("STAMP", STAMP)
    return rc_all


if __name__ == "__main__":
    raise SystemExit(main())
