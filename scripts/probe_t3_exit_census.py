# -*- coding: utf-8 -*-
"""账本 `6`(#344 研究轨信号日志出口) 那条自陈边界「未穷举全库其余表是否记 t3」的机械补足。

只读（`mode=ro`，⛔ 不写任何库）。三问答什么：
  A. 【表名/列名】有没有带 t3 / horizon 字样的？（全库，不猜词 —— 先把名字全列出来）
  B. 【值】有没有哪个"像分类列"的列把来源记成 t3？（每列只看前 30 万行，有界）
  C. 疑似出口表逐张：行数 + 列名（人读用）

⛔ 本脚本只答「表里有没有」，**不答**「设计上该不该有」（那是设计决定 ⇒ 归用户）。
⚠ 边界（照实）：
  · 值扫描只覆盖【列名像分类列】的那些列（⛔ 不是 1145 列全文扫描）
  · 每列只看【前 30 万行】；distinct >= 3000 会打截断标记
  · 「记 t3」用的是字面串 `t3 / t+3 / t_plus_3 / 三日后 / 3日` ⇒
    ⛔ 一个不用这串来记 T+3 的表本脚本看不见（语义扫描 ≠ 字面扫描）

判据（下界，塌了即 rc=2 拒答 —— ⛔ 不许「塌成 0 还报成功」）：
  活库 >= 5 · market_data.db 表数 >= 100 · 总列数 >= 500 · 候选 (表,列) 对 >= 20
"""
import glob
import os
import re
import sqlite3
import sys

ROOTS = ("<EXCLUDED_DATA_ROOT>",)
SKIP_DIR_MARK = ("backup",)          # ⛔ 备份目录不是「库的当前面」
ROW_CAP = 300000                     # 每列只看前 30 万行
DISTINCT_CAP = 3000                  # distinct 超过它 ⇒ 打截断标记
BIG_DB_TAG = "market_data.db"

T3_NAME = re.compile(r"(^|[^a-z0-9])(t3|t_3|tplus3|t_plus_3|fwd3|ret3|day3)([^a-z0-9]|$)", re.I)
HZ_NAME = re.compile(r"horizon|h3$|nday|n_day", re.I)
VALUE_HIT = re.compile(r"t3|t\+3|t_plus_3|三日后|3日", re.I)
CAT_COL = re.compile(r"strategy|source|src|model|factor|band|horizon|tag|categ|kind", re.I)

LIKELY = ["strategy_signals", "pre_gate_signals", "observation_factor_pnl", "goal_ledger",
          "agent_decisions", "factor_registry", "backtest_runs", "gate_rejections",
          "environment_research", "t1_settlement", "factor_hypotheses"]


def find_dbs():
    out = []
    for root in ROOTS:
        for p in glob.glob(os.path.join(root, "**", "*.db"), recursive=True):
            q = os.path.normpath(p)
            low = q.lower().replace("\\", "/")
            if any(m in low for m in SKIP_DIR_MARK):
                continue
            out.append(q)
    return sorted(set(out))


def col_scan(con, t, c):
    """有界：先 LIMIT 再 DISTINCT ⇒ 大表也只看前 ROW_CAP 行。"""
    q = 'SELECT COUNT(DISTINCT "%s") FROM (SELECT "%s" FROM "%s" LIMIT %d)' % (c, c, t, ROW_CAP)
    n = con.execute(q).fetchone()[0]
    q2 = 'SELECT DISTINCT "%s" FROM (SELECT "%s" FROM "%s" LIMIT %d) LIMIT %d' % (
        c, c, t, ROW_CAP, DISTINCT_CAP)
    vals = [v[0] for v in con.execute(q2).fetchall()]
    return n, vals


def main():
    dbs = find_dbs()
    print("① 活库 %d 个（⛔ 已排除备份目录）:" % len(dbs))
    for p in dbs:
        print("     %-46s %11d 字节" % (p, os.path.getsize(p)))
    assert len(dbs) >= 5, "活库塌了：%d" % len(dbs)

    tot_cols = 0
    tot_tbls = 0
    name_hits, col_hits, hz_hits, val_hits = [], [], [], []
    cand_pairs = 0
    for p in dbs:
        try:
            con = sqlite3.connect("file:%s?mode=ro" % p.replace("\\", "/"), uri=True)
        except Exception as e:
            print("\n=== %s 打开失败 %r" % (p, e))
            continue
        try:
            tbls = [r[0] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view') ORDER BY name")]
        except Exception as e:
            print("\n=== %s 读 schema 失败 %r" % (p, e))
            continue
        if BIG_DB_TAG in p:
            assert len(tbls) >= 100, "market_data.db 表数塌了：%d" % len(tbls)
        tot_tbls += len(tbls)
        print("\n=== %s : %d 表/视图" % (p, len(tbls)))
        name_hits += [(p, t) for t in tbls if T3_NAME.search(t)]
        for t in tbls:
            try:
                cols = [c[1] for c in con.execute('PRAGMA table_info("%s")' % t)]
            except Exception:
                continue
            tot_cols += len(cols)
            for c in cols:
                if T3_NAME.search(c):
                    col_hits.append((os.path.basename(p), t, c))
                if HZ_NAME.search(c):
                    hz_hits.append((os.path.basename(p), t, c))
            for c in cols:
                if not CAT_COL.search(c):
                    continue
                cand_pairs += 1
                try:
                    n, vals = col_scan(con, t, c)
                except Exception as e:
                    val_hits.append((os.path.basename(p), t, c, "ERR:%r" % (e,)))
                    continue
                tags = []
                if n >= DISTINCT_CAP:
                    tags.append("distinct>=%d(截断)" % DISTINCT_CAP)
                for v in vals:
                    if isinstance(v, str) and VALUE_HIT.search(v):
                        val_hits.append((os.path.basename(p), t, c, v))
        con.close()

    print("\n② 表/视图总数 %d · 列总数 %d · 候选(表,列)对 %d" % (tot_tbls, tot_cols, cand_pairs))
    assert tot_cols >= 500, "列数塌了：%d" % tot_cols
    assert cand_pairs >= 20, "候选对塌了：%d" % cand_pairs
    print("③ 表名带 t3 字样：%d -> %r" % (len(name_hits), name_hits[:20]))
    print("④ 列名带 t3 字样：%d -> %r" % (len(col_hits), col_hits[:20]))
    print("⑤ 列名带 horizon/h3/nday：%d -> %r" % (len(hz_hits), hz_hits[:20]))
    print("⑥ 值里带 t3 字样：%d" % len(val_hits))
    for h in val_hits[:40]:
        print("      ", h)

    print("\n⑦ 疑似出口表（只查 market_data.db）：")
    mp = [p for p in dbs if BIG_DB_TAG in p]
    if mp:
        con = sqlite3.connect("file:%s?mode=ro" % mp[0].replace("\\", "/"), uri=True)
        have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for t in LIKELY:
            if t not in have:
                print("      %-24s ⛔ 不存在" % t)
                continue
            try:
                n = con.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]
            except Exception as e:
                n = "ERR %r" % (e,)
            cols = [c[1] for c in con.execute('PRAGMA table_info("%s")' % t)]
            print("      %-24s 行数=%-7s 列=%s" % (t, n, cols))
        con.close()

    print("\n⑧ ⛔ 本脚本只答「表里有没有」；「该不该建出口」= 设计决定，归用户")
    return 0


if __name__ == "__main__":
    sys.exit(main())
