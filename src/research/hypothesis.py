# -*- coding: utf-8 -*-
"""研报 claim → **可溯源假设候选**（EVO/QuantSkills doc-to-alphas 的诚实版）。

铁律：
- 报告 → claim-grounded hypothesis candidate，⛔ **不是** 报告 → alpha；
- 每条假设必须绑定输入的 claim id（可解析、非 contradicted/unit_conflict）；
- 假设/机制文本里的财务数字必须**出现在 claim 值里**（整数期限如 20 日除外）；
- `mechanism_signature.metric` 必须在本仓因子库/原始列里；
- 阈值由系统冻结，⛔ 不接受 LLM 提供的 `thresholds`；
- ⛔ 不自动登记/晋升：sidecar 只写证据与 draft，登记仍走人工/既有协议流程。
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from src.agent import factor_library as fl
from src.research.ingest import claims as claims_mod

__all__ = ["build_evidence", "validate_hypothesis", "write_sidecar"]

_BAD_STATUSES = {"contradicted", "unit_conflict"}
_NUMBER = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(%|亿元|亿|万元|万|倍|元)?")


def _sha(payload) -> str:
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_evidence(conn, claim_ids: list[str]) -> dict:
    if not isinstance(claim_ids, list) or not claim_ids:
        raise ValueError("claim_ids_empty")
    ids = list(dict.fromkeys(str(x).strip() for x in claim_ids if str(x).strip()))
    rows = []
    for cid in ids:
        try:
            row = claims_mod.get_claim(conn, cid)
        except claims_mod.ClaimRejected as exc:
            raise ValueError(f"unknown_claim:{cid}") from exc
        if row.get("status") in _BAD_STATUSES:
            raise ValueError(f"claim_{row['status']}:{cid}")
        rows.append(row)
    return {"claim_ids": ids, "claims": rows,
            "claim_snapshot_hash": _sha(rows)[:16]}


def _claim_values(evidence: dict) -> set[float]:
    return {round(float(row["value"]), 10)
            for row in evidence.get("claims", [])}


def _numbers(text: str):
    for match in _NUMBER.finditer(text or ""):
        yield match.group(1), match.group(2)


def validate_hypothesis(stage1: dict, evidence: dict, *,
                        factor_names: set[str] | None = None,
                        raw_columns: set[str] | None = None) -> dict:
    ids = stage1.get("evidence_claim_ids") or stage1.get("evidence")
    if not isinstance(ids, list) or not ids:
        raise ValueError("evidence_claim_ids_required")
    if not set(str(x) for x in ids) <= set(evidence["claim_ids"]):
        raise ValueError("evidence_not_in_input")
    text = " ".join(str(stage1.get(k) or "") for k in ("hypothesis",
                                                       "mechanism"))
    values = _claim_values(evidence)
    for number, unit in _numbers(text):
        value = float(number)
        if unit is None and value.is_integer() and abs(value) <= 365:
            continue   # 期限/计数（20 日、3 个因子）不是财务数字
        if round(value, 10) not in values:
            raise ValueError(f"number_not_in_claims:{number}{unit or ''}")
    metric = (stage1.get("mechanism_signature") or {}).get("metric")
    allowed = set(factor_names if factor_names is not None
                  else {d["name"] for d in fl.list_factors()})
    allowed |= set(raw_columns if raw_columns is not None
                   else {d["name"] for d in fl.raw_columns()})
    if metric not in allowed:
        raise ValueError(f"metric_not_in_library:{metric}")
    if "thresholds" in stage1:
        raise ValueError("llm_thresholds_not_allowed")
    payload = {"stage1": stage1,
               "claim_snapshot_hash": evidence["claim_snapshot_hash"]}
    return {"ok": True, "evidence_claim_ids": [str(x) for x in ids],
            "claim_snapshot_hash": evidence["claim_snapshot_hash"],
            "hypothesis_hash": _sha(payload)[:16]}


def write_sidecar(root: str | Path, stage1: dict, evidence: dict,
                  protocol_id: str | None = None) -> Path:
    """Write the evidence bundle + draft under ``<root>/hypotheses``."""
    check = validate_hypothesis(stage1, evidence)
    out_dir = Path(root) / "hypotheses"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{check['hypothesis_hash']}.json"
    payload = {"hypothesis_hash": check["hypothesis_hash"],
               "claim_snapshot_hash": check["claim_snapshot_hash"],
               "evidence_claim_ids": check["evidence_claim_ids"],
               "claims": evidence["claims"], "stage1": stage1,
               "protocol_id": protocol_id}
    path.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True)
                    + "\n", encoding="utf-8", newline="\n")
    return path
