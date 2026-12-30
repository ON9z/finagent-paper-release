"""I4 guard: every ``proposal_builder.propose(...)`` call site must be idempotent.

I4 (activation checklist §1.5): the two in-process call sites
(``trading_daemon._mirror_signals_to_agent_paper`` and
``orchestrator._emit_decision_proposals``) must pass a stable business key
``decision_key`` plus the ``trade_date`` it was made for. Without them
``propose`` mints a fresh ``decision_id`` every tick and the gateway
idempotency key changes on every retry.

The call-site check reads each file from **HEAD** (``git show HEAD:<path>``),
never from the worktree: an uncommitted patch must not be able to turn this
green. The I4 call sites currently live only in the other window's worktree,
so on a HEAD without them the test skips with the reason spelled out.

The guard itself is fed a known-bad sample in both directions (missing keys
red, both keys green) so it cannot pass vacuously.
"""
from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

#: Files that own a ``proposal_builder.propose`` call site (checklist §1.5).
CALL_SITE_FILES = (
    "src/agent/trading_daemon.py",
    "src/agent/orchestrator.py",
)

#: Keyword args a call site must carry for the idempotency key to be stable.
REQUIRED_KWARGS = ("decision_key", "trade_date")

#: Short aliases the repo uses for ``src.agent.proposal_builder``. ``_pb`` is
#: matched unconditionally (spec name); module aliases are discovered per file.
CANONICAL_ALIASES = frozenset({"_pb", "proposal_builder"})

_MODULE = "proposal_builder"


def _chain_names(node: ast.AST) -> list[str]:
    """Names in an attribute chain, e.g. ``a.b.c`` -> ``["c", "b", "a"]``."""
    names: list[str] = []
    while isinstance(node, ast.Attribute):
        names.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        names.append(node.id)
    return names


def _proposal_bindings(tree: ast.AST) -> tuple[set[str], set[str]]:
    """Return ``(module_aliases, function_aliases)`` bound to proposal_builder.

    ``import src.agent.proposal_builder as pb`` binds ``pb`` to the module;
    ``from src.agent.proposal_builder import propose`` binds ``propose`` (or
    its ``asname``) to the function. Matching these keeps the guard from going
    green when a call site changes its import style.
    """
    modules: set[str] = set(CANONICAL_ALIASES)
    functions: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            if node.module.split(".")[-1] != _MODULE:
                continue
            for alias in node.names:
                if alias.name == "propose":
                    functions.add(alias.asname or "propose")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[-1] == _MODULE and alias.asname:
                    modules.add(alias.asname)
    return modules, functions


def _is_proposal_call(call: ast.Call, modules: set[str],
                      functions: set[str]) -> bool:
    func = call.func
    if isinstance(func, ast.Attribute):
        if func.attr != "propose":
            return False
        return bool(modules & set(_chain_names(func.value)))
    if isinstance(func, ast.Name):
        return func.id in functions
    return False


def _propose_calls(source: str) -> list[ast.Call]:
    """All ``propose`` calls that belong to proposal_builder."""
    tree = ast.parse(source)
    modules, functions = _proposal_bindings(tree)
    return [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call) and _is_proposal_call(node, modules, functions)
    ]


def missing_dedupe_args(source: str) -> list[str]:
    """Report ``line:missing:<kw>|<kw>`` for each proposal call lacking args.

    The call is matched by its function chain (``_pb.propose`` /
    ``proposal_builder.propose`` / an alias of that module), so an unrelated
    ``propose`` from another module is not reported. A ``**kwargs`` splat makes
    the keyword set unknowable, so the call is reported as missing both keys
    (fail closed rather than assume the keys are inside).
    """
    try:
        calls = _propose_calls(source)
    except SyntaxError as exc:  # a file we cannot parse must not read as clean
        raise AssertionError(f"cannot parse source: {exc}") from exc
    findings: list[str] = []
    for call in calls:
        present = {kw.arg for kw in call.keywords if kw.arg is not None}
        missing = [name for name in REQUIRED_KWARGS if name not in present]
        if missing:
            findings.append(f"{call.lineno}:missing:{'|'.join(missing)}")
    return sorted(findings)


class HeadUnavailable(RuntimeError):
    """``git show HEAD:<path>`` could not be read (no git / no such object)."""


def _read_head_source(relpath: str) -> str:
    """Read ``relpath`` from HEAD; raise ``HeadUnavailable`` on any failure."""
    try:
        proc = subprocess.run(
            ["git", "show", f"HEAD:{relpath}"],
            cwd=str(REPO_ROOT), capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise HeadUnavailable(
            f"git unavailable, cannot read HEAD:{relpath}: {exc}") from exc
    if proc.returncode != 0:
        raise HeadUnavailable(
            f"git show HEAD:{relpath} failed: {proc.stderr.strip()}")
    return proc.stdout


def _head_source(relpath: str) -> str:
    """Read ``relpath`` from HEAD, never from the worktree."""
    try:
        return _read_head_source(relpath)
    except HeadUnavailable as exc:
        pytest.skip(str(exc))


#: Skip reason used when HEAD has no I4 call site yet (the worktree-only
#: phase). The go-live gate may treat ONLY this skip as a pass.
ABSENT_SKIP_REASON = (
    "has no proposal_builder.propose(...) call yet")


def head_call_site_status() -> tuple[str, str]:
    """HEAD call-site status for both files, usable outside pytest.

    Returns ``(status, detail)`` with:

    * ``absent``  -- neither ``CALL_SITE_FILES`` file at HEAD contains a
      ``proposal_builder.propose(...)`` call (the I4 sites are worktree-only
      until the owning window commits them);
    * ``ok``      -- at least one call exists and every call carries both
      ``decision_key`` and ``trade_date``;
    * ``missing`` -- at least one call exists without the keys, **or** HEAD
      could not be read at all (fail closed, never silently green).
    """
    total = 0
    findings: list[str] = []
    for relpath in CALL_SITE_FILES:
        try:
            source = _read_head_source(relpath)
        except HeadUnavailable as exc:
            return "missing", str(exc)
        try:
            calls = _propose_calls(source)
        except SyntaxError as exc:
            return "missing", f"HEAD:{relpath}: cannot parse: {exc}"
        if not calls:
            continue
        total += len(calls)
        for finding in missing_dedupe_args(source):
            findings.append(f"HEAD:{relpath}:{finding}")
    if total == 0:
        return "absent", "no proposal_builder.propose call sites at HEAD"
    if findings:
        return "missing", "; ".join(findings)
    return "ok", (f"{total} HEAD call site(s) carry "
                  f"{'+'.join(REQUIRED_KWARGS)}")


# --------------------------------------------------------------------------
# Known-bad / known-good samples: the guard must go red and green.
# --------------------------------------------------------------------------

_BAD_SNIPPET = '''\
from src.agent import proposal_builder as _pb
def emit(conn, sig, snap_id):
    did = _pb.propose(
        conn, account="agent_paper", stage="normal",
        symbol=sig["symbol"], intent="BUY", hypothesis="h",
        confidence=0.5, confidence_source="rule", snapshot_id=snap_id,
    )
    return did
'''

_GOOD_SNIPPET = '''\
from src.agent import proposal_builder as _pb
def emit(conn, sig, snap_id):
    did = _pb.propose(
        conn, account="agent_paper", stage="normal",
        symbol=sig["symbol"], intent="BUY", hypothesis="h",
        confidence=0.5, confidence_source="rule", snapshot_id=snap_id,
        decision_key="mirror:2026-12-01:600000:BUY",
        trade_date="2026-12-01",
    )
    return did
'''


def test_guard_goes_red_on_missing_keys():
    """Known-bad sample: both args absent -> both named, with the line."""
    assert missing_dedupe_args(_BAD_SNIPPET) == [
        "3:missing:decision_key|trade_date"]


def test_guard_goes_green_on_both_keys():
    """Known-good sample: same call with both keys -> clean."""
    assert missing_dedupe_args(_GOOD_SNIPPET) == []


@pytest.mark.parametrize(
    "kept, missing",
    [("decision_key", "trade_date"), ("trade_date", "decision_key")],
)
def test_guard_names_the_single_missing_arg(kept, missing):
    """Paired assertion: keeping one key must name exactly the other."""
    kw_line = {
        "decision_key": '        decision_key="mirror:2026-12-01:600000:BUY",\n',
        "trade_date": '        trade_date="2026-12-01",\n',
    }[kept]
    source = (
        "from src.agent import proposal_builder as _pb\n"
        "def emit(conn):\n"
        "    return _pb.propose(\n"
        '        conn, account="agent_paper",\n'
        + kw_line
        + "    )\n"
    )
    assert missing_dedupe_args(source) == [f"3:missing:{missing}"]


def test_guard_ignores_unrelated_propose_calls():
    """A ``propose`` from another module is not a proposal_builder call."""
    snippet = '''\
from src.agent.llm_proposal import propose
class Broker:
    def propose(self, conn):
        return propose(conn)


def emit(other, conn):
    return other.propose(conn)
'''
    assert missing_dedupe_args(snippet) == []


@pytest.mark.parametrize("call", [
    'pb.propose(conn)',
    'proposal_builder.propose(conn)',
    'src.agent.proposal_builder.propose(conn)',
    'propose(conn)',
])
def test_guard_matches_every_import_style(call):
    """Every way of naming the module/function is still matched."""
    prefix = {
        'pb.propose(conn)': "import src.agent.proposal_builder as pb\n",
        'proposal_builder.propose(conn)': "",
        'src.agent.proposal_builder.propose(conn)': "",
        'propose(conn)': "from src.agent.proposal_builder import propose\n",
    }[call]
    source = prefix + "def emit(conn):\n    " + call + "\n"
    expected_line = 3 if prefix else 2
    assert missing_dedupe_args(source) == [
        f"{expected_line}:missing:decision_key|trade_date"]


def test_guard_fails_closed_on_kwargs_splat():
    """``**opts`` makes the keyword set unknowable -> report both."""
    source = (
        "from src.agent import proposal_builder as _pb\n"
        "def emit(conn, opts):\n"
        "    return _pb.propose(conn, **opts)\n"
    )
    assert missing_dedupe_args(source) == [
        "3:missing:decision_key|trade_date"]


def test_guard_matches_the_real_call_shape():
    """The exact pre-patch call shape from the worktree must be caught."""
    source = '''\
import json


def _mirror_signals_to_agent_paper(self, signals, portfolio_name, today, session):
    from src.agent import proposal_builder as _pb
    for sig in signals[:10]:
        symbol = str(sig.get("symbol", "") or "")
        side = str(sig.get("direction", "BUY") or "BUY")
        did = _pb.propose(
            conn, account="agent_paper", stage=session, symbol=symbol,
            intent=side, hypothesis=str(sig.get("reason", ""))[:500],
            confidence=new_conf,
            confidence_source="rule", snapshot_id=snap_id,
            applied_lessons=applied,
            base_confidence=base_conf,
        )
        yield did, symbol, side
'''
    assert missing_dedupe_args(source) == [
        "9:missing:decision_key|trade_date"]


# --------------------------------------------------------------------------
# The real call sites, read from HEAD.
# --------------------------------------------------------------------------

@pytest.mark.parametrize("relpath", CALL_SITE_FILES)
def test_head_call_sites_carry_dedupe_args(relpath):
    source = _head_source(relpath)
    calls = _propose_calls(source)
    if not calls:
        pytest.skip(
            f"HEAD:{relpath} has no proposal_builder.propose(...) call yet; "
            "the I4 call sites are worktree-only until the owning window "
            "commits them. The guard turns on once they are in HEAD.")
    assert missing_dedupe_args(source) == [], (
        f"HEAD:{relpath}: proposal calls must pass "
        f"{' and '.join(REQUIRED_KWARGS)} so a retry reuses one decision_id")


def test_head_call_site_status_agrees_with_the_ast_helpers():
    """The non-pytest callable is the same verdict as the per-file helpers."""
    status, detail = head_call_site_status()
    assert status in {"absent", "ok", "missing"}
    assert isinstance(detail, str) and detail
    try:
        sources = {p: _read_head_source(p) for p in CALL_SITE_FILES}
    except HeadUnavailable:
        assert status == "missing"  # fail closed, never silently green
        return
    total = sum(len(_propose_calls(s)) for s in sources.values())
    findings = [f for s in sources.values()
                for f in missing_dedupe_args(s)]
    if total == 0:
        assert status == "absent", (status, detail)
    elif findings:
        assert status == "missing", (status, findings)
    else:
        assert status == "ok", (status, detail)


# --------------------------------------------------------------------------
# Shadow mode stays the default when the env var is unset.
# --------------------------------------------------------------------------

def test_agent_shadow_mode_defaults_true(monkeypatch):
    import importlib
    import os

    from src.agent import agent_flags

    original = os.environ.get("AGENT_SHADOW_MODE")
    monkeypatch.delenv("AGENT_SHADOW_MODE", raising=False)
    try:
        # flag() semantics: absent -> the caller-supplied default.
        assert agent_flags.flag("AGENT_SHADOW_MODE", True) is True
        assert agent_flags.flag("AGENT_SHADOW_MODE", False) is False
        # The module constant is evaluated at import time, so reload it.
        module = importlib.reload(agent_flags)
        assert module.AGENT_SHADOW_MODE is True
        # Opposite direction: an explicit off must still turn it off.
        monkeypatch.setenv("AGENT_SHADOW_MODE", "0")
        assert module.flag("AGENT_SHADOW_MODE", True) is False
        monkeypatch.setenv("AGENT_SHADOW_MODE", "1")
        assert module.flag("AGENT_SHADOW_MODE", True) is True
    finally:
        # Leave the module consistent with the environment restored at
        # teardown (the constant was computed at import time).
        if original is None:
            os.environ.pop("AGENT_SHADOW_MODE", None)
        else:
            os.environ["AGENT_SHADOW_MODE"] = original
        importlib.reload(agent_flags)
