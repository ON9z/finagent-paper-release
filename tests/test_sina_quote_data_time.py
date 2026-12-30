"""Sina quote parsing must carry the exchange's own date/time.

C3 root cause: the real data time is in the Sina payload (fields[30]=date,
fields[31]=time, Beijing time), but the parser discarded it, so the daemon had
to fall back to wall clocks. These tests pin the extraction at the source.
"""
from __future__ import annotations

from src.data.sources.sina_client import SinaClient, _STOCK_QUOTE_COLUMNS


def _line(fields: list[str], symbol: str = "sh600519") -> str:
    return f'var hq_str_{symbol}="' + ",".join(fields) + '";'


def _head() -> list[str]:
    # Indices 0-9 are the numeric fields the parser reads.
    return ["贵州茅台", "1700.00", "1690.00", "1710.00", "1720.00",
            "1680.00", "1709.90", "1710.10", "123456", "210000000.0"]


def _fields(date_s: str = "2026-11-28", time_s: str = "14:56:03") -> list[str]:
    # indices 10-29 filler, then 30=date, 31=time
    return _head() + ["0"] * 20 + [date_s, time_s]


def _client() -> SinaClient:
    # Avoid __init__ (cache backend / network); parsing only needs statics.
    return SinaClient.__new__(SinaClient)


def test_parse_stock_response_extracts_beijing_data_time():
    recs = _client()._parse_stock_response(_line(_fields()))
    assert len(recs) == 1
    assert recs[0]["code"] == "600519"
    assert recs[0]["data_time"] == "2026-11-28T14:56:03+08:00"


def test_parse_stock_response_missing_fields_is_none():
    # Only 10 fields: no date/time slots at all.
    recs = _client()._parse_stock_response(_line(_head()))
    assert recs[0]["data_time"] is None


def test_parse_stock_response_invalid_fields_is_none():
    recs = _client()._parse_stock_response(
        _line(_fields("not-a-date", "99:99:99")))
    assert recs[0]["data_time"] is None


def test_parse_stock_response_empty_date_is_none():
    recs = _client()._parse_stock_response(_line(_fields("", "")))
    assert recs[0]["data_time"] is None


def test_data_time_is_a_returned_column():
    assert "data_time" in _STOCK_QUOTE_COLUMNS
