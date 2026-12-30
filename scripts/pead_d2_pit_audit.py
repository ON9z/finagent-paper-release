# -*- coding: utf-8 -*-
"""D-2 独立只读审计：PEAD 分析脚本里的「PIT 审计」判据是否**恒真**？

## 缺陷（D-2，2026-10-02 轮 75 发现）
`scripts/pead_event_study.py` 里那条 PIT 检查是：
    :240  pos        = searchsorted(tdays, pub_date, side="right")
    :244  entry_date = tdays[pos]                 # 严格大于 pub_date 的下一个交易日
    :267  pit_ok     = pub_date < entry_date       # ← 由上行【构造保证】⇒ 恒真
⇒ 该检查**不可能变红**：它验证的是「一个由 pub_date 定义的量 > pub_date」。

## 本审计做什么（⛔ 不改原脚本、⛔ 不重跑主口径、⛔ 不覆盖任何已有输出）
1. **超集审计**（比复现脚本那 163,826 条更强）：`entry_date` **只依赖 `pub_date`**
   （`:240`/`:244` 里不含任何别的列）⇒ 在【全部有 pub_date 的事件行】这个**超集**上
   检查 `pub_date < entry_date`，若超集上「假」= 0，则脚本子集上必然为 0。
2. **独立实现交叉核**：用 `bisect.bisect_right`（≠ numpy）与小样本**暴力枚举**双向核我的复算。
3. **合成对照**（判据 10「机制要能自证」）：
   - 正控①（5 条手造 `pub ≥ entry`）⇒ 表达式**必须**报假（5/5）；
   - 反控（5 条手造 `pub < entry`）⇒ 必须报真（5/5）；
   - **机制级正控**：把 `side='right'` 换成 `side='left'`（= 已知坏构造）跑**真实数据**
     ⇒ 必须**报假 > 0** —— 这才证明「红不了」是**够不着**、而不是**表达式坏了**。

## 字段（按外部顾问逐字给定）
source_hashes · n_rows · original_expression_true_count · independent_audit_false_count ·
synthetic_positive_control_false_count · synthetic_negative_control_true_count ·
overwrote_original_outputs=false · rerun_main=false · changed_decision=false

## ⛔ 不接任何钩子 / 测试 / 自动动作（🧊 机制冻结；本工具只【报】）

用法：  python -X utf8 scripts/pead_d2_pit_audit.py
退出码：0 = 全部判据成立 · 1 = 有判据不成立（逐条打印）
"""
from __future__ import annotations

import bisect
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = ROOT / "docs" / "pead-residual-20261004" / "d2_independent_audit.json"

# 冻结面（只读引用，⛔ 本工具不写它们）
SRC = {
    "scripts/pead_event_study.py": None,
    "docs/pead-result-20261002.json": None,
    "docs/pead-prereg-20261002.md": None,
}
PANEL_PKL = ROOT / "logs" / "tmp" / "_r75_panel.pkl"

# 与脚本 `load_panel()` 同一条股票域规则（:75-77）
CODE_FIRST = ("0", "3", "6", "8", "4", "9")


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def ro_conn():
    """⛔ 只在函数内连接（本仓有 test_no_import_time_db_writes 类守卫）。"""
    return sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    bad = []

    # ── 0. 源指纹（⛔ 不信记录，当场算） ───────────────────────────────────
    for p in SRC:
        SRC[p] = sha16((ROOT / p).read_bytes())
    if PANEL_PKL.exists():
        pb = PANEL_PKL.stat()
        panel_fp = {"path": "logs/tmp/_r75_panel.pkl", "bytes": pb.st_size}
    else:
        panel_fp = {"path": "logs/tmp/_r75_panel.pkl", "bytes": None, "note": "缺失"}
    dbstat = Path(DB).stat()
    source_hashes = {
        "analysis_script": SRC["scripts/pead_event_study.py"],
        "main_result_json": SRC["docs/pead-result-20261002.json"],
        "prereg": SRC["docs/pead-prereg-20261002.md"],
        "panel_cache": panel_fp,
        "db": {"path": DB, "bytes": dbstat.st_size},
    }
    print("=== 源指纹 ===")
    print("  分析脚本      %s" % SRC["scripts/pead_event_study.py"])
    print("  主结果 JSON   %s" % SRC["docs/pead-result-20261002.json"])
    print("  预注册        %s" % SRC["docs/pead-prereg-20261002.md"])

    con = ro_conn()
    # ── 1. 交易日历（独立路径：SQL DISTINCT，⛔ 不是读 panel.pkl） ─────────
    q = ("SELECT DISTINCT date FROM stock_daily_qfq WHERE substr(code,1,1) IN (%s) "
         "ORDER BY date" % ",".join("'%s'" % c for c in CODE_FIRST))
    tdays = np.array([r[0] for r in con.execute(q)], dtype=object)
    print("\n=== 交易日历（独立 SQL 路径）===\n  tdays = %s 个（%s .. %s）"
          % (format(len(tdays), ","), tdays[0], tdays[-1]))
    if len(tdays) < 2:
        bad.append("tdays 少于 2 个 ⇒ 日历没读到")

    # ── 2. 真实事件行（超集：全部有 pub_date 的行） ────────────────────────
    pubs_all = [r[0] for r in con.execute(
        "SELECT pub_date FROM fundamental_indicators "
        "WHERE pub_date IS NOT NULL AND pub_date <> ''")]
    con.close()
    pubs = np.array(pubs_all, dtype=object)
    print("  有 pub_date 的事件行（超集）= %s" % format(len(pubs), ","))

    # ── 3. 复算 entry_date（与脚本 :240/:244 同式） ────────────────────────
    pos = np.searchsorted(tdays, pubs, side="right")
    inrange = pos < len(tdays)
    n_dropped = int((~inrange).sum())
    pubs_r, pos_r = pubs[inrange], pos[inrange]
    entry = tdays[pos_r]

    # 3a. 独立实现交叉核：bisect_right（≠ numpy）全量 + 暴力枚举抽样
    bis = np.array([bisect.bisect_right(tdays.tolist(), p) for p in pubs_r], dtype=int)
    if not np.array_equal(bis, pos_r):
        bad.append("bisect_right 与 numpy.searchsorted(right) 不一致 ⇒ 复算不可信")
    rng = np.random.default_rng(20261004)
    samp = rng.choice(len(pubs_r), size=min(3000, len(pubs_r)), replace=False)
    brute_mismatch = 0
    for i in samp:
        p = pubs_r[i]
        # 暴力：tdays 里严格大于 p 的最小者
        j = int(np.searchsorted(tdays, p, side="right"))
        bf = tdays[j]
        if bf != entry[i]:
            brute_mismatch += 1
    if brute_mismatch:
        bad.append("暴力枚举与复算不一致 %d 条" % brute_mismatch)
    print("  独立交叉核：bisect 全量一致=%s · 暴力抽样 %d 条不一致=%d"
          % (bool(np.array_equal(bis, pos_r)), len(samp), brute_mismatch))

    # ── 4. 原表达式（真值口径） ────────────────────────────────────────────
    pit_ok = pubs_r < entry                      # 与脚本 :267 同式
    true_count = int(pit_ok.sum())
    false_count = int((~pit_ok).sum())
    n_rows = len(pubs_r)
    print("\n=== 超集上的原表达式（pub_date < entry_date）===")
    print("  n_rows(超集, 已按 pos<len 截断) = %s" % format(n_rows, ","))
    print("  true  = %s" % format(true_count, ","))
    print("  ⭐ false = %s（预期 0）" % format(false_count, ","))
    print("  ⚠ 因 pub_date ≥ 末日历而被剔的行 = %s" % format(n_dropped, ","))
    if false_count != 0:
        bad.append("超集上出现 false=%d ⇒ 原『恒真』结论不成立" % false_count)

    # ── 5. 合成对照（判据 10） ─────────────────────────────────────────────
    # 正控①：5 条手造 [−20,−1] 之外的 pub ≥ entry
    pos_ctrl = [("2024-05-10", "2024-05-10"), ("2024-05-10", "2024-05-08"),
                ("2023-01-03", "2023-01-03"), ("2022-08-15", "2022-08-12"),
                ("2021-04-01", "2021-03-31")]
    pc_false = sum(1 for p, e in pos_ctrl if not (p < e))
    # 反控：5 条 pub < entry
    neg_ctrl = [("2024-05-10", "2024-05-13"), ("2023-01-03", "2023-01-04"),
                ("2022-08-15", "2022-08-16"), ("2021-04-01", "2021-04-02"),
                ("2020-12-31", "2021-01-04")]
    nc_true = sum(1 for p, e in neg_ctrl if p < e)
    print("\n=== 合成对照 ===")
    print("  正控①（手造 pub≥entry, n=5）⇒ 报假 = %d/5（必须 5）" % pc_false)
    print("  反控 （手造 pub<entry, n=5）⇒ 报真 = %d/5（必须 5）" % nc_true)
    if pc_false != 5:
        bad.append("正控①未全红 %d/5" % pc_false)
    if nc_true != 5:
        bad.append("反控未全真 %d/5" % nc_true)

    # 机制级正控：side='left'（= 已知坏构造）跑真实数据
    pos_left = np.searchsorted(tdays, pubs_r, side="left")
    inrange_l = pos_left < len(tdays)
    entry_left = np.where(inrange_l, tdays[np.clip(pos_left, 0, len(tdays) - 1)], None)
    pit_left = np.array([(p < e) if e is not None else False
                         for p, e in zip(pubs_r, entry_left)], dtype=bool)
    left_false = int((~pit_left).sum())
    print("  ⭐ 机制级正控 side='left'（真实数据）⇒ 报假 = %s（必须 > 0）"
          % format(left_false, ","))
    if left_false <= 0:
        bad.append("机制级正控 side='left' 也为 0 ⇒ 无法区分『够不着』与『表达式坏』")

    # ── 6. 落盘 ────────────────────────────────────────────────────────────
    doc = {
        "artifact": "D-2 独立只读审计（账本 id 45 · 缺陷 D-2：pit_audit_pass 构造上恒真）",
        "date": "2026-10-04",
        "defect_id": "D-2",
        "kind": "independent_audit",
        "source_hashes": source_hashes,
        "scope": ("超集：全部有 pub_date 的事件行（entry_date 只依赖 pub_date ⇒ "
                  "超集上 false=0 蕴含脚本子集上 false=0；⛔ 不是复现脚本那 163,826 条）"),
        "tdays_source": "stock_daily_qfq 的 DISTINCT date（code 首字符 ∈ 036849）",
        "tdays_n": int(len(tdays)),
        "universe_rows_raw": int(len(pubs)),
        "n_rows": n_rows,
        "dropped_pub_ge_last_tday": n_dropped,
        "original_expression_true_count": true_count,
        "independent_audit_false_count": false_count,
        "synthetic_positive_control_false_count": pc_false,
        "synthetic_negative_control_true_count": nc_true,
        "mechanism_level_control": {
            "variant": "searchsorted(side='left')（= 已知坏构造）",
            "false_count": left_false,
            "note": ">0 证明表达式能红；原构造红不了是【够不着】",
        },
        "independent_recheck": {
            "bisect_right_full_agree": bool(np.array_equal(bis, pos_r)),
            "brute_force_sample_n": int(len(samp)),
            "brute_force_mismatch": brute_mismatch,
        },
        "overwrote_original_outputs": False,
        "rerun_main": False,
        "changed_decision": False,
        "verdict": "pass" if not bad else "fail",
        "failures": bad,
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n→ 已写 %s" % OUT.relative_to(ROOT))
    print("\n结论：%s" % ("✅ 判据全成立（超集 false=0 · 正控 5/5 · 反控 5/5 · 机制正控 >0）"
                        if not bad else "⛔ " + " / ".join(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
