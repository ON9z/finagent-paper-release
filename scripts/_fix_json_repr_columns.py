# -*- coding: utf-8 -*-
"""W48 存量回改：把【Python repr / 逗号纯文本】落盘的 json 列，改成真 JSON。

⛔ 不是闸、⛔ 不是钩子 —— 一次性数据迁移（先例：`scripts/_fix_timestamps.py`）。
⚠ 口径（本文件即口径的定义处，⛔ 别在别处再写一份）：
    【默认口径】纳入 = 非 NULL ∧ 非空串 ∧ `json_valid(x) IS NOT 1` ∧ 有**可证逆**的还原式。
      ⛔ 排除 = 空串（无信息可还原 ⇒ 目标值只能靠**裁**，不在默认口径里）。
      目标列 5 处（= 账本 W48 那个「存量 5,279」的 5 个写者位点）：
        news_sentiments.keywords_json        2711  repr
        news_sentiments.entities_json        1823  repr
        policy_events.affected_sectors_json   316  repr
        policy_events.affected_stocks_json     22  repr
        news_articles.tags_json               407  csv   （旧写者用 ','.join ⇒ 逆 = split）
      合 = 5279。
    【opt-in 分支 `--empty-tags-to-empty-list`】⭐ 2026-10-09 用户逐字裁「W48 空串改 []」⇒
      `news_articles.tags_json` 的**空串**格 → `'[]'`（语义 = 「无标签的空列表」）。
      ⚠ 与默认口径的差别：**目标值是【人裁】的，⛔ 不是从值本身推出来的**（空串没有信息可还原）。
      ⚠ 逆变换（`--revert` 用）= 空串本身（`''`），逐格实测 `old == ''` 才写。
      ⛔ 该分支**默认关闭** ⇒ 不打开时本脚本的判据（`计划改写 = 0 格`）逐字不变 ✓
⭐ 可逆性【逐格实测】而非声称：
    repr 类要求 `str(ast.literal_eval(v)) == v`（⇒ 逆变换 = `str(...)`，逐字可还原）
    csv  类要求 `','.join(v.split(','))  == v`（⇒ 逆变换 = `','.join(...)`）
    empty_to_list 类要求 `v == ''`（⇒ 逆变换 = `''`，人裁那一次的逆）
    条件不成立的格 ⇒ **reject，不写**。

用法（⚠ 一律点名 Python311）：
    python -X utf8 scripts/_fix_json_repr_columns.py                 # dry-run（默认，只读）
    python -X utf8 scripts/_fix_json_repr_columns.py --empty-tags-to-empty-list   # dry-run，含空串分支
    python -X utf8 scripts/_fix_json_repr_columns.py --apply --undo-file <路径>
    python -X utf8 scripts/_fix_json_repr_columns.py --revert --undo-file <路径>
"""
from __future__ import annotations

import argparse
import ast
import json
import sqlite3
import sys

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"

# (表, 列, 形态)
TARGETS = [
    ("news_sentiments", "keywords_json", "repr"),
    ("news_sentiments", "entities_json", "repr"),
    ("policy_events", "affected_sectors_json", "repr"),
    ("policy_events", "affected_stocks_json", "repr"),
    ("news_articles", "tags_json", "csv"),
]


def _convert(v, kind):
    """⇒ (new_json_str, reasons) 或 (None, reason)。⛔ 不写库。"""
    if v is None:
        return None, "null"
    if not isinstance(v, str):
        return None, "not_str:%s" % type(v).__name__
    if v.strip() == "":
        return None, "empty"
    if kind == "repr":
        try:
            obj = ast.literal_eval(v)
        except Exception as e:
            return None, "unparsable:%s" % type(e).__name__
        new = json.dumps(obj, ensure_ascii=False)
        # 语义无损：json 往返应得同一对象
        if ast.literal_eval(new) != obj:
            return None, "roundtrip_semantic"
        # 逐字可逆：这正是 --revert 的依据
        if str(obj) != v:
            return None, "not_self_invertible"
        return new, ""
    if kind == "csv":
        parts = v.split(",")
        if ",".join(parts) != v:
            return None, "not_self_invertible"
        return json.dumps(parts, ensure_ascii=False), ""
    raise ValueError(kind)


def _plan(con, include_empty_tags=False):
    """⇒ (计划, 逐类原因计数)。计划 = [(表, 列, rowid, 旧值, 新值, mode)]。"""
    plan, why = [], {}
    for t, c, kind in TARGETS:
        cur = con.cursor()
        # ⚠ 必须排掉【已经合法】的格：`'[]'` / `'[1]'` 这类 Python repr 与 JSON 文本同形，
        #   只按 IS NOT NULL 取会把它们一起「重写」（⚠ 2026-10-07 dry-run 实测：计划 8296 ≠ 5279）。
        rows = cur.execute(
            'SELECT rowid, "%s" FROM "%s" WHERE "%s" IS NOT NULL AND json_valid("%s") IS NOT 1'
            % (c, t, c, c)).fetchall()
        for rid, v in rows:
            new, r = _convert(v, kind)
            if new is None:
                why[r.split(":")[0]] = why.get(r.split(":")[0], 0) + 1
                continue
            plan.append((t, c, rid, v, new, kind))
    if include_empty_tags:
        # ⭐ opt-in（2026-10-09 用户裁「W48 空串改 []」）：tags_json 的空串 → '[]'。
        #   ⚠ 目标值是人裁的常量；逆变换 = 空串本身；逐格实测 old == '' 才纳入。
        rows = con.execute(
            'SELECT rowid, "tags_json" FROM "news_articles" '
            'WHERE "tags_json" IS NOT NULL AND TRIM("tags_json") = \'\'').fetchall()
        for rid, v in rows:
            if v != "":
                why["empty_not_bare"] = why.get("empty_not_bare", 0) + 1
                continue
            plan.append(("news_articles", "tags_json", rid, v, "[]", "empty_to_list"))
    return plan, why


def _recount(con):
    out = []
    for t, c, _ in TARGETS:
        cur = con.cursor()
        tot = cur.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]
        val = cur.execute('SELECT COUNT(*) FROM "%s" WHERE json_valid("%s")=1' % (t, c)).fetchone()[0]
        bad = cur.execute(
            'SELECT COUNT(*) FROM "%s" WHERE "%s" IS NOT NULL AND TRIM("%s")<>%s '
            'AND json_valid("%s") IS NOT 1' % (t, c, c, "''", c)).fetchone()[0]
        out.append((t, c, tot, val, bad))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--revert", action="store_true")
    ap.add_argument("--undo-file", default=None)
    ap.add_argument("--db", default=DB)
    ap.add_argument("--show", type=int, default=3)
    # ⭐ opt-in（默认关）：tags_json 的空串 → '[]'（2026-10-09 用户裁）
    ap.add_argument("--empty-tags-to-empty-list", action="store_true")
    a = ap.parse_args(argv)

    if a.apply or a.revert:
        if not a.undo_file:
            print("[拒绝] --apply/--revert 必须给 --undo-file（回滚/依据的唯一副本）")
            return 2
        con = sqlite3.connect(a.db)
        # ⚠ 本库有活写者（web_server 的夜间链路）⇒ 抢不到写锁就等，别立刻抛
        con.execute("PRAGMA busy_timeout=30000")
    else:
        con = sqlite3.connect("file:%s?mode=ro" % a.db, uri=True)

    try:
        print("DB =", a.db)
        print("模式 =", "revert" if a.revert else ("apply" if a.apply else "dry-run（只读）"))
        print()

        if a.revert:
            n = 0
            with open(a.undo_file, encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    r = json.loads(line)
                    if r["mode"] == "repr":
                        back = str(ast.literal_eval(r["new"]))
                    elif r["mode"] == "empty_to_list":
                        back = ""          # ⚠ 人裁那一次的逆 = 空串本身
                    else:
                        back = ",".join(json.loads(r["new"]))
                    if back != r["old"]:
                        print("[拒绝] 逆变换对不上 rowid=%s %s.%s ⇒ 中止（未写）"
                              % (r["rowid"], r["table"], r["col"]))
                        return 3
                    con.execute('UPDATE "%s" SET "%s"=? WHERE rowid=?'
                                % (r["table"], r["col"]), (back, r["rowid"]))
                    n += 1
            con.commit()
            print("已还原 %d 格" % n)
            for t, c, tot, val, bad in _recount(con):
                print("   %-26s %-24s 总%-7d 合法%-7d 非法%-7d" % (t, c, tot, val, bad))
            return 0

        plan, why = _plan(con, a.empty_tags_to_empty_list)
        print("逐类原因计数（未纳入的格，理由）:", why)
        print("计划改写 = %d 格" % len(plan))
        by_col, by_mode = {}, {}
        for t, c, rid, old, new, mode in plan:
            by_col[(t, c)] = by_col.get((t, c), 0) + 1
            by_mode[mode] = by_mode.get(mode, 0) + 1
        for (t, c), n in sorted(by_col.items(), key=lambda x: -x[1]):
            print("   %-26s %-24s %d" % (t, c, n))
        print("   按 mode:", by_mode)
        print()
        for t, c, rid, old, new, mode in plan[:a.show]:
            print("样本 %s.%s rowid=%s (mode=%s)" % (t, c, rid, mode))
            print("   旧: %s" % old[:110])
            print("   新: %s" % new[:110])
        print()
        print("改写前逐列计数:")
        for t, c, tot, val, bad in _recount(con):
            print("   %-26s %-24s 总%-7d 合法%-7d 非法%-7d" % (t, c, tot, val, bad))

        if not a.apply:
            print()
            print("[dry-run] ⛔ 未写任何一行。")
            return 0

        with open(a.undo_file, "w", encoding="utf-8") as f:
            for t, c, rid, old, new, mode in plan:
                f.write(json.dumps({"table": t, "col": c, "rowid": rid,
                                    "mode": mode, "old": old, "new": new},
                                   ensure_ascii=False) + "\n")
        print("undo 已写:", a.undo_file, "行数:", len(plan))

        con.execute("BEGIN")
        for t, c, rid, old, new, mode in plan:
            con.execute('UPDATE "%s" SET "%s"=? WHERE rowid=?' % (t, c), (new, rid))
        con.commit()
        print("已提交 %d 格" % len(plan))

        left, why2 = _plan(con, a.empty_tags_to_empty_list)
        print("改写后仍可改写的格 =", len(left), "（应为 0）")
        print("改写后逐列计数:")
        for t, c, tot, val, bad in _recount(con):
            print("   %-26s %-24s 总%-7d 合法%-7d 非法%-7d" % (t, c, tot, val, bad))
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())
