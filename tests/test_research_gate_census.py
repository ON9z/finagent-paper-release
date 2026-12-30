# -*- coding: utf-8 -*-
"""``scripts/research_gate_census.py`` 的行为判据（R3）。

两条必须咬：

1. **空库 ⇒ ``NO_DATA`` + rc 2** —— ⛔ 不得输出「全部通过」（零行没有 pass 率）；
2. **synthetic 失败行 ⇒ 计数正确** —— 3 条已知覆盖闸失败的行必须读成
   ``failed == 3``；研究台账的同形状记录同样计数。

另外检查 markdown 里**每道闸都有自己的表行**（不是只报总数）。
"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _load_script():
    path = _ROOT / "scripts" / "research_gate_census.py"
    spec = importlib.util.spec_from_file_location("research_gate_census_test", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _empty_db(path: Path) -> Path:
    conn = sqlite3.connect(path)
    conn.close()
    return path


def _market_db(path: Path) -> Path:
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE factor_hypotheses (id INTEGER PRIMARY KEY, name TEXT,"
        " factor TEXT, status TEXT, metrics TEXT)")
    rows = []
    for i in range(5):
        failed_coverage = i < 3          # 3 条覆盖闸失败，2 条通过
        metrics = {
            "verdict": "FAIL" if failed_coverage else "PASS",
            "failed_gates": ["覆盖>=20%(非覆盖子集因子)"] if failed_coverage else [],
            "gates": [
                {"gate": "test超额>0且|t|>=2", "pass": True},
                {"gate": "覆盖>=20%(非覆盖子集因子)", "pass": not failed_coverage},
                # 这条所有行都失败 ⇒ 0% pass，用于结构结论
                {"gate": "DSR>=0.95(去膨胀,T=50)", "pass": False},
            ],
            "test": {"excess_per_horizon": 0.01, "excess_t": 3.0},
            "full": {"coverage": 0.01 if failed_coverage else 0.5,
                     "capacity_med_amount": 5e7},
            "dsr": 0.2,
        }
        rows.append((i + 1, f"h{i}", f"f{i}", "pending",
                     json.dumps(metrics, sort_keys=True)))
    conn.executemany(
        "INSERT INTO factor_hypotheses (id,name,factor,status,metrics) VALUES (?,?,?,?,?)",
        rows)
    conn.commit()
    conn.close()
    return path


def _research_db(path: Path) -> Path:
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE research_experiments (experiment_id TEXT PRIMARY KEY,"
        " verdict TEXT, gate_margins_json TEXT)")
    rows = []
    for i in range(3):
        margins = {
            "rank_ic": {"value": 0.001, "threshold": 0.02,
                        "margin": 0.001 - 0.02, "passed": False},
            "pbo": {"value": 0.10, "threshold": 0.30,
                    "margin": 0.30 - 0.10, "passed": True},
        }
        rows.append((f"exp-{i}", "FAIL", json.dumps(margins, sort_keys=True)))
    conn.executemany(
        "INSERT INTO research_experiments (experiment_id,verdict,gate_margins_json)"
        " VALUES (?,?,?)", rows)
    conn.commit()
    conn.close()
    return path


def _run(mod, market: Path, research: Path, tmp_path: Path):
    out = tmp_path / "census.md"
    js = tmp_path / "census.json"
    rc = mod.main(["--market-db", str(market), "--research-db", str(research),
                   "--out", str(out), "--json", str(js)])
    return rc, out.read_text(encoding="utf-8"), json.loads(js.read_text(encoding="utf-8"))


def test_empty_inputs_are_no_data_not_all_green(tmp_path):
    mod = _load_script()
    market = _empty_db(tmp_path / "market.db")
    research = _empty_db(tmp_path / "research.db")
    rc, md, payload = _run(mod, market, research, tmp_path)
    assert rc == 2
    assert "NO_DATA" in md
    # 空库必须**显式否定**「全部通过」，而不是给出一个全绿结论。
    assert "这不是「全部通过」" in md
    assert "未发现" not in md
    assert payload["no_data"] is True
    assert payload["conclusions"] == []


def test_synthetic_fail_rows_are_counted(tmp_path):
    mod = _load_script()
    market = _market_db(tmp_path / "market.db")
    research = _research_db(tmp_path / "research.db")
    rc, md, payload = _run(mod, market, research, tmp_path)
    assert rc == 0

    fgates = payload["factor_hypotheses"]["gates"]
    assert fgates["覆盖>=20%(非覆盖子集因子)"]["failed"] == 3
    assert fgates["覆盖>=20%(非覆盖子集因子)"]["observed"] == 5
    assert fgates["覆盖>=20%(非覆盖子集因子)"]["pass_rate"] == 0.4
    # DSR 闸 5/5 失败 ⇒ judged=5（达到最小分母）+ margin 远离阈值 ⇒ 结构结论
    dsr = fgates["DSR>=0.95(去膨胀,T=50)"]
    assert dsr["failed"] == 5
    assert dsr["judged"] == 5
    assert dsr["structurally_excluding"] is True
    assert dsr["structural_status"] == "structural"
    assert any("结构上排除一切" in c for c in payload["conclusions"])
    assert any("DSR" in c and "judged=5" in c for c in payload["conclusions"])

    rgates = payload["research_experiments"]["gates"]
    assert rgates["rank_ic"]["failed"] == 3
    assert rgates["rank_ic"]["judged"] == 3
    assert rgates["rank_ic"]["pass_rate"] == 0.0
    # judged=3 < 5 ⇒ 只写 insufficient_n，⛔ 不出结构结论
    assert rgates["rank_ic"]["structurally_excluding"] is False
    assert rgates["rank_ic"]["structural_status"] == "insufficient_n"
    assert rgates["pbo"]["passed"] == 3

    # markdown 里每道闸都有一行（⛔ 不是只报总数）。
    # 闸名含 ``|`` 时表格单元格里是转义的 ``\|`` ⇒ 先还原再比。
    lines = [ln.replace("\\|", "|") for ln in md.splitlines()]
    for gate in list(fgates) + list(rgates):
        assert any(line.startswith("| ") and gate in line for line in lines), gate
    assert any("insufficient_n (n=3)" in ln for ln in lines)


@pytest.mark.parametrize("passed,judged,excl,status", [
    (0, 1, False, "insufficient_n"),   # 0/1 ⇒ ⛔ 不出结构结论
    (0, 4, False, "insufficient_n"),
    (0, 5, True, "structural"),        # 达到最小分母 ⇒ 可以判
    (0, 6, True, "structural"),
    (0, 100, True, "structural"),
    # 判据的另一半：6/100 = 6% 高于 5% 地板 ⇒ 分母再大也⛔ 不判。
    (6, 100, False, None),
    (50, 100, False, None),
])
def test_structural_gate_minimum_denominator(passed, judged, excl, status):
    """0/1 即使 margin 远离阈值也⛔ 不得输出「结构上排除一切」；
    分母足够（judged>=5）且 pass<5%、margin 远 ⇒ 才判。"""
    mod = _load_script()
    summary = {"pass_rate": passed / judged, "margin_median": -0.19,
               "threshold_median": 0.2, "value_abs_median": 0.01, "judged": judged}
    structural, scale, got_status = mod._structural_gate(summary)
    assert structural is excl
    assert got_status == status
    assert scale == ("threshold" if excl else None)
