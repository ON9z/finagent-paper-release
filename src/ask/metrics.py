# -*- coding: utf-8 -*-
"""Versioned metric definitions: the only place a number may come from."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import yaml

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "config" / "ask_metrics.yaml"
ALLOWED_TABLES = {"stock_daily", "stock_daily_qfq", "valuation_baostock_hist"}
_KEY_COLUMN = {"valuation_baostock_hist": "symbol"}


class MetricError(ValueError):
    pass


def load_metrics(path: str | Path | None = None) -> dict:
    p = Path(path) if path is not None else DEFAULT_PATH
    payload = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("metrics"), dict):
        raise MetricError("ask_metrics.yaml 缺 metrics")
    version = payload.get("version")
    if not isinstance(version, int) or version < 1:
        raise MetricError("ask_metrics.yaml 的 version 须为正整数")
    for name, spec in payload["metrics"].items():
        if not isinstance(spec, dict):
            raise MetricError(f"metric {name} 须为 dict")
        for key in ("label", "unit", "table", "column"):
            if not spec.get(key):
                raise MetricError(f"metric {name} 缺 {key}")
        if spec["table"] not in ALLOWED_TABLES:
            raise MetricError(f"metric {name} 的表不在白名单: {spec['table']}")
    payload["_path"] = str(p)
    return payload


def _key_column(table: str) -> str:
    return _KEY_COLUMN.get(table, "code")


def latest(conn: sqlite3.Connection, metrics: dict, name: str,
           symbol: str, as_of: str | None = None):
    spec = metrics["metrics"][name]
    table, column = spec["table"], spec["column"]
    key = _key_column(table)
    sql = (f"SELECT date, {column} FROM {table} WHERE {key}=?"
           f" AND {column} IS NOT NULL")
    params: list = [symbol]
    if as_of:
        sql += " AND date<=?"
        params.append(as_of)
    sql += " ORDER BY date DESC LIMIT 1"
    row = conn.execute(sql, params).fetchone()
    if not row:
        return None, None
    return float(row[1]), str(row[0])[:10]


def rank(conn: sqlite3.Connection, metrics: dict, name: str, as_of: str | None,
         top_n: int = 10) -> tuple[list[dict], str | None]:
    spec = metrics["metrics"][name]
    table, column = spec["table"], spec["column"]
    key = _key_column(table)
    if as_of is None:
        row = conn.execute(f"SELECT MAX(date) FROM {table}").fetchone()
        as_of = str(row[0])[:10] if row and row[0] else None
    if not as_of:
        return [], None
    rows = conn.execute(
        f"SELECT {key}, {column} FROM {table} WHERE date=? AND {column} IS NOT NULL"
        " ORDER BY " + column + " DESC LIMIT ?", (as_of, int(top_n))).fetchall()
    return [{"symbol": str(r[0]), "value": float(r[1])} for r in rows], as_of
