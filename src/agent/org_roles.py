"""Wave 1 role definitions. Only PM/challenger use LLM; others are deterministic."""
from __future__ import annotations

# Spec §4.7 / I17: a failure of any of these takes the whole account to
# REDUCE_ONLY. Non-critical roles (PM/challenger/ops) only degrade themselves.
CRITICAL_AGENTS = frozenset({
    "data_steward",
    "risk_officer",
    "compliance_officer",
    "execution_trader",
    "settlement_officer",
})

WAVE1_ROLES = {
    "data_steward": {"llm": False, "authority": ["halt_request"]},
    "portfolio_manager": {"llm": True, "authority": ["decision_final"]},
    "challenger": {"llm": True, "authority": ["critique"]},
    "risk_officer": {"llm": False, "authority": ["risk_veto"]},
    "compliance_officer": {"llm": False, "authority": ["compliance_veto"]},
    "execution_trader": {"llm": False, "authority": ["order_submit"]},
    "settlement_officer": {"llm": False, "authority": ["report"]},
    "ops_governor": {"llm": False, "authority": ["alert", "approval_request"]},
}

# Spec §11 O2 / §3.2. All three are deterministic (no LLM) and NON-critical:
# a failure degrades only that agent, never the account risk state (§4.7).
WAVE2_ROLES = {
    "macro_analyst": {"llm": False, "authority": ["proposal"]},
    "event_analyst": {"llm": False, "authority": ["proposal"]},
    "learning_officer": {"llm": False, "authority": ["lesson_proposal"]},
    # P1: read-only research view. Mounted with the Wave 2 handlers and
    # filtered out by --no-wave2 (a step without a handler would dead-letter).
    "quant_researcher": {"llm": False, "authority": ["proposal"]},
}

# O4-C Wave 3: read-only, deterministic and NON-activating. ``strategy_evolver``
# only ever emits ``active: false`` candidates; nothing here writes a lesson,
# parameter or config. A failure degrades only that agent (§4.7), so none of
# them joins CRITICAL_AGENTS.
WAVE3_ROLES = {
    "scenario_stress": {"llm": False, "authority": ["report"]},
    "meta_auditor": {"llm": False, "authority": ["audit"]},
    "strategy_evolver": {"llm": False, "authority": ["candidate"]},
}

SYNC_STEPS = {
    "preopen": [
        {"agent": "data_steward", "depends_on": []},
        # Wave 2: the macro/event views feed the PM's plan (§5 08:00-08:50).
        {"agent": "macro_analyst", "depends_on": ["data_steward"]},
        {"agent": "event_analyst", "depends_on": ["data_steward"]},
        {"agent": "portfolio_manager",
         "depends_on": ["macro_analyst", "event_analyst"]},
        # P1: the research brief ranks the plan symbol, so it needs the PM's
        # plan first; the challenger then reads the brief.
        {"agent": "quant_researcher", "depends_on": ["portfolio_manager"]},
        {"agent": "challenger",
         "depends_on": ["portfolio_manager", "quant_researcher"]},
        {"agent": "risk_officer", "depends_on": ["challenger"]},
        {"agent": "compliance_officer", "depends_on": ["risk_officer"]},
        # Wave 3 is APPENDED at the end so the stored ``step_no`` of every
        # earlier agent stays canonical (org_chair.build_agenda looks step_no
        # up by agent; inserting in the middle would alias stored statuses).
        {"agent": "scenario_stress", "depends_on": ["data_steward"]},
    ],
    # Spec §5 midday sync lists data / event / PM / risk. Wave 1 has no event
    # analyst, so the canonical Wave 1 subset is data -> PM -> risk.
    "midday": [
        {"agent": "data_steward", "depends_on": []},
        {"agent": "portfolio_manager", "depends_on": ["data_steward"]},
        {"agent": "risk_officer", "depends_on": ["portfolio_manager"]},
    ],
    "decision": [
        {"agent": "portfolio_manager", "depends_on": []},
        {"agent": "quant_researcher", "depends_on": ["portfolio_manager"]},
        {"agent": "challenger",
         "depends_on": ["portfolio_manager", "quant_researcher"]},
        {"agent": "risk_officer", "depends_on": ["challenger"]},
        {"agent": "compliance_officer", "depends_on": ["risk_officer"]},
        {"agent": "execution_trader", "depends_on": ["compliance_officer"]},
    ],
    "close": [
        {"agent": "settlement_officer", "depends_on": []},
        {"agent": "ops_governor", "depends_on": ["settlement_officer"]},
    ],
    "night": [
        # Wave 2: close the outcome -> lesson loop before the night report.
        {"agent": "learning_officer", "depends_on": []},
        {"agent": "ops_governor", "depends_on": ["learning_officer"]},
        # Wave 3, appended at the end: audit the day the org just ran, then
        # propose a candidate from that night's calibration. The auditor runs
        # first so a failing evolver still leaves an audit; it ignores its own
        # sync's rows at/after its step_no, so its report is not structurally
        # "pending" on itself or the evolver (spec review, round 2).
        {"agent": "meta_auditor", "depends_on": ["ops_governor"]},
        {"agent": "strategy_evolver", "depends_on": ["meta_auditor"]},
    ],
}
