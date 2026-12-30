# -*- coding: utf-8 -*-
"""东财板块归属逐日快照（真正的 membership，不是涨幅样本）。

背景（2026-12-06 实测推翻旧路径）：
- 同花顺概念详情页按**当日涨跌幅**分页（field/199112 默认 desc），前 5 页 =
  当天涨幅前 50 名 ⇒ 82 天的 `concept_member_snapshot` 是**涨幅样本**，不是成分；
  p6+ 直接 chameleon 挑战，拿不到全量。
- 东财 `clist`（按板块取成分）在本机被连接重置；但 `slist`（按个股取所属板块）
  可达：一次请求返回该股全部行业/概念/地域板块（f12=BK码, f14=名称）。
  ⇒ 用「个股 → 板块」再倒排成「板块 → 成员」，才是 membership。

    python -X utf8 scripts/collect_em_board_membership.py --limit 20
    python -X utf8 scripts/collect_em_board_membership.py --sleep 0.8

安全：逐股 1 请求 + 抖动；连续 `--max-net-errors` 次网络错误 ⇒ 中止 rc4
（⛔ 不在疑似封禁时继续打）。rc3 = 已有实例持锁。
"""
from __future__ import annotations

import argparse
import json
import random
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.utils.resource_lock import resource_lock, window_lock_path  # noqa: E402

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
BASE = "https://push2.eastmoney.com/api/qt/slist/get"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}
LOCK = window_lock_path(str(_ROOT / "logs" / "locks"), "em_board_membership",
                        "all")

SCHEMA = """
CREATE TABLE IF NOT EXISTS em_board_membership_snapshot (
  snapshot_date TEXT NOT NULL,
  code TEXT NOT NULL,
  board_code TEXT,
  board_name TEXT NOT NULL,
  src TEXT NOT NULL DEFAULT 'em',
  PRIMARY KEY (snapshot_date, code, board_name)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS idx_em_board_date_name
  ON em_board_membership_snapshot(snapshot_date, board_name);
"""


def secid(code: str) -> str:
    """SH=1, SZ/BJ=0（BJ 用 0.920xxx；rc102 的代码按不支持跳过）。"""
    code = str(code).zfill(6)
    return ("1." if code[0] in "69" else "0.") + code


def parse_boards(payload: dict) -> list[tuple[str, str]]:
    data = (payload or {}).get("data") or {}
    diff = data.get("diff") or {}
    items = diff.values() if isinstance(diff, dict) else diff
    out = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = str(item.get("f14") or "").strip()
        if name:
            out.append((str(item.get("f12") or "").strip(), name))
    return out


def _get(secid_value: str, pi: int = 0) -> dict:
    params = urllib.parse.urlencode({
        "secid": secid_value, "spt": "3", "pi": str(pi), "pz": "100",
        "fields": "f12,f13,f14,f3,f2", "fltt": "2", "po": "1"})
    req = urllib.request.Request(f"{BASE}?{params}", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_boards(code: str) -> tuple[list[tuple[str, str]], str]:
    """返回 (boards, reason)；reason 为空表示成功。"""
    try:
        payload = _get(secid(code))
    except Exception as exc:  # noqa: BLE001 - 网络层
        raise ConnectionError(f"{type(exc).__name__}: {exc}") from exc
    if payload.get("rc") != 0:
        return [], f"rc={payload.get('rc')}"
    boards = parse_boards(payload)
    total = int(((payload.get("data") or {}).get("total")) or len(boards))
    page = 1
    while len(boards) < total and page <= 5:
        try:
            more = parse_boards(_get(secid(code), pi=page))
        except Exception as exc:  # noqa: BLE001
            raise ConnectionError(f"{type(exc).__name__}: {exc}") from exc
        if not more:
            break
        boards += more
        page += 1
    return boards, ""


def universe(conn: sqlite3.Connection, as_of: str) -> list[str]:
    row = conn.execute("SELECT MAX(date) FROM stock_daily WHERE date<=?",
                       (as_of,)).fetchone()
    day = row[0] if row else None
    if not day:
        return []
    return [str(r[0]) for r in conn.execute(
        "SELECT DISTINCT code FROM stock_daily WHERE date=?", (day,))]


def run(as_of: str, *, limit: int | None = None, sleep_s: float = 0.6,
        max_net_errors: int = 5, db: str = DB, dry_run: bool = False) -> dict:
    conn = sqlite3.connect(db)
    conn.execute("PRAGMA busy_timeout=30000")
    conn.executescript(SCHEMA)
    try:
        codes = universe(conn, as_of)
        if not dry_run:
            done = {str(r[0]) for r in conn.execute(
                "SELECT DISTINCT code FROM em_board_membership_snapshot"
                " WHERE snapshot_date=?", (as_of,))}
            codes = [c for c in codes if c not in done]
        if limit:
            codes = codes[: int(limit)]
        print(f"股票 {len(codes)} 只待采（{as_of}）", flush=True)
        rows = ok = bad = net_errors = 0
        boards_seen: set[str] = set()
        t0 = time.time()
        for i, code in enumerate(codes):
            try:
                boards, reason = fetch_boards(code)
            except ConnectionError as exc:
                net_errors += 1
                print(f"  [{i+1}/{len(codes)}] {code}: 网络 {exc} "
                      f"({net_errors}/{max_net_errors})", flush=True)
                if net_errors >= int(max_net_errors):
                    print("⛔ 连续网络错误达到上限 ⇒ 中止（疑似限流/封禁，"
                          "⛔ 不要立即重试）", flush=True)
                    return {"ok": False, "reason": "network_abort", "rows": rows,
                            "stocks_ok": ok, "stocks_bad": bad,
                            "net_errors": net_errors,
                            "duration_s": round(time.time() - t0, 1)}
                time.sleep(max(2.0, sleep_s * 3))
                continue
            net_errors = 0
            if reason:
                bad += 1
                print(f"  [{i+1}/{len(codes)}] {code}: 跳过 {reason}", flush=True)
                continue
            ok += 1
            if dry_run:
                print(f"  [{i+1}/{len(codes)}] {code}: {len(boards)} boards "
                      f"{[b[1] for b in boards[:5]]}", flush=True)
            else:
                for board_code, board_name in boards:
                    cur = conn.execute(
                        "INSERT OR IGNORE INTO em_board_membership_snapshot"
                        " (snapshot_date, code, board_code, board_name)"
                        " VALUES(?,?,?,?)",
                        (as_of, code, board_code, board_name))
                    rows += cur.rowcount
                conn.commit()
                boards_seen.update(b for _, b in boards)
            if (i + 1) % 100 == 0:
                el = time.time() - t0
                rate = (i + 1) / el if el else 0
                eta = (len(codes) - i - 1) / rate / 60 if rate else 0
                print(f"  [{i+1}/{len(codes)}] {code}: ok={ok} bad={bad} "
                      f"rows={rows} | {el/60:.1f}min | ETA {eta:.0f}min",
                      flush=True)
            time.sleep(sleep_s + random.random() * 0.3)
        return {"ok": True, "reason": None, "rows": rows, "stocks_ok": ok,
                "stocks_bad": bad, "net_errors": net_errors,
                "boards": len(boards_seen),
                "duration_s": round(time.time() - t0, 1)}
    finally:
        conn.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Eastmoney board membership daily snapshot")
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--sleep", type=float, default=0.6)
    parser.add_argument("--max-net-errors", type=int, default=5)
    parser.add_argument("--db", default=DB)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    with resource_lock(LOCK, timeout_s=0.0) as got:
        if not got:
            print("[锁] 已有实例在跑 ⇒ 本次跳过", flush=True)
            return 3
        try:
            out = run(args.date, limit=args.limit, sleep_s=args.sleep,
                      max_net_errors=args.max_net_errors, db=args.db,
                      dry_run=args.dry_run)
        except Exception as exc:  # noqa: BLE001
            print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 2
    print(json.dumps(out, ensure_ascii=False, sort_keys=True))
    if out.get("reason") == "network_abort":
        return 4
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
