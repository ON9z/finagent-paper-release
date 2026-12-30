# -*- coding: utf-8 -*-
"""Natural language → strategy **draft** via an OpenAI-compatible endpoint.

Stdlib only. The API key is read from ``FINAGENT_LLM_API_KEY`` **here and
nowhere else**; it is sent only in the Authorization header and is never
returned, logged, or written to disk.

The model output is untrusted: every factor name is checked against the
public catalog and the result is re-validated by ``spec_draft``. Nothing is
executed, backtested, or persisted.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Iterable

DEFAULT_BASE = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-flash"
MAX_TEXT = 300
MAX_RESPONSE = 64 * 1024
MAX_TERMS = 8
MAX_WEIGHT = 3.0
WEIGHTINGS = ("equal", "score", "vol_inv", "risk_parity")
_FENCES = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def _key() -> str:
    return (os.environ.get("FINAGENT_LLM_API_KEY") or "").strip()


def configured() -> bool:
    return bool(_key())


def model_name() -> str:
    return (os.environ.get("FINAGENT_LLM_MODEL") or DEFAULT_MODEL).strip()


def _base() -> str:
    return (os.environ.get("FINAGENT_LLM_BASE") or DEFAULT_BASE).strip()


def _factor_lines(factors: Iterable[dict]) -> str:
    lines = []
    for item in factors:
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        desc = str(item.get("description") or "").replace("\n", " ")[:80]
        lines.append(f"- {name} | direction={item.get('direction') or '—'}"
                     f" | state={item.get('state') or '—'} | {desc}")
        if len(lines) >= 63:
            break
    return "\n".join(lines)


def terms_system(factors: Iterable[dict], lang: str = "zh") -> str:
    zh = lang != "en"
    system = (
        "你是量化研究台的策略草稿助手。只能从给定因子表中选 1–8 个因子，"
        "输出一个 JSON 对象，不要任何解释文字。格式："
        '{"terms":[{"name":"因子名","weight":-3..3 的非零数}],'
        '"top_k":5..50,"rebalance_days":1..20,'
        '"weighting":"equal|score|vol_inv|risk_parity","note":"一句话理由"}。'
        "不得编造因子名，不得输出代码，不得声称收益。\n\n因子表：\n"
        if zh else
        "You draft a strategy spec from the factor catalog. Choose 1-8 "
        "factors and answer with one JSON object only: "
        '{"terms":[{"name":"factor","weight":nonzero -3..3}],'
        '"top_k":5..50,"rebalance_days":1..20,'
        '"weighting":"equal|score|vol_inv|risk_parity","note":"one line"}. '
        "Never invent factor names, never emit code, never claim returns.\n\n"
        "Factors:\n")
    system += _factor_lines(factors)
    return system


def _messages(text: str, factors: Iterable[dict], lang: str,
              errors: list[str] | None = None) -> list[dict]:
    zh = lang != "en"
    system = terms_system(factors, lang)
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": text}]
    if errors:
        messages.append({
            "role": "user",
            "content": ("上一版被服务端拒绝，错误码：" + ", ".join(errors)
                        + "。只输出修正后的 JSON。") if zh else
                       ("The previous draft was rejected: " + ", ".join(errors)
                        + ". Reply with corrected JSON only.")})
    return messages


def _extract_json(text: str) -> Any:
    raw = _FENCES.sub("", text or "").strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no_json_object")
    return json.loads(raw[start:end + 1])


def validate_terms(data: Any, allowed: Iterable[str]) -> tuple[dict | None, list[str]]:
    return _validate(data, set(allowed))


def _validate(data: Any, allowed: set[str]) -> tuple[dict | None, list[str]]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return None, ["json_not_object"]
    terms = data.get("terms")
    if not isinstance(terms, list) or not 1 <= len(terms) <= MAX_TERMS:
        return None, ["terms_count"]
    clean = []
    for item in terms:
        if not isinstance(item, dict):
            errors.append("term_not_object")
            continue
        name = str(item.get("name") or "").strip()
        if name not in allowed:
            errors.append(f"unknown_factor:{name}")
            continue
        weight = item.get("weight")
        if isinstance(weight, bool) or not isinstance(weight, (int, float)):
            errors.append(f"weight_range:{name}")
            continue
        if weight == 0 or abs(float(weight)) > MAX_WEIGHT:
            errors.append(f"weight_range:{name}")
            continue
        clean.append({"name": name, "weight": float(weight)})
    if not clean:
        errors.append("no_valid_terms")
    top_k = data.get("top_k", 20)
    if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= 200:
        errors.append("top_k")
    rebalance = data.get("rebalance_days", 5)
    if (isinstance(rebalance, bool) or not isinstance(rebalance, int)
            or not 1 <= rebalance <= 60):
        errors.append("rebalance_days")
    weighting = data.get("weighting", "score")
    if weighting not in WEIGHTINGS:
        errors.append("weighting")
    if errors:
        return None, errors
    note = str(data.get("note") or "")[:160]
    return {"terms": clean, "top_k": top_k, "rebalance_days": rebalance,
            "weighting": weighting, "note": note}, []


def _call(messages: list[dict], key: str, timeout: float) -> tuple[dict | None, str]:
    body = json.dumps({
        "model": model_name(),
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": 600,
        "response_format": {"type": "json_object"},
    }).encode("utf-8")
    request = urllib.request.Request(
        _base().rstrip("/") + "/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {key}"},
        method="POST")
    started = time.time()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE + 1)
            status = response.status
    except urllib.error.HTTPError as exc:
        _log(status=exc.code, started=started)
        return None, f"llm_http:{exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = str(getattr(exc, "reason", exc)).lower()
        error = "llm_timeout" if "timed out" in reason or isinstance(
            exc, TimeoutError) else "llm_unreachable"
        _log(status=0, started=started)
        return None, error
    _log(status=status, started=started)
    if len(raw) > MAX_RESPONSE:
        return None, "llm_response_too_large"
    try:
        payload = json.loads(raw.decode("utf-8", "replace"))
        content = payload["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        return None, "llm_bad_response"
    return {"content": str(content)}, ""


def _log(*, status: int, started: float) -> None:
    """Only model/status/latency; never the key, prompt, or response body."""
    elapsed = int((time.time() - started) * 1000)
    print(f"llm model={model_name()} status={status} ms={elapsed}",
          file=sys.stderr, flush=True)


def draft_from_text(text: str, *, factors: Iterable[dict], lang: str = "zh",
                    timeout: float = 20.0) -> dict:
    """Return a validated draft or a stable error code. Never raises."""
    key = _key()
    if not key:
        return {"ok": False, "error": "llm_not_configured"}
    user_text = str(text or "").strip()[:MAX_TEXT]
    if len(user_text) < 2:
        return {"ok": False, "error": "text_too_short"}
    factor_list = list(factors)
    allowed = {str(f.get("name")) for f in factor_list if f.get("name")}
    messages = _messages(user_text, factor_list, lang)
    errors: list[str] = []
    for attempt in (1, 2):
        reply, error = _call(messages, key, timeout)
        if error:
            return {"ok": False, "error": error}
        try:
            data = _extract_json(reply["content"])
        except (ValueError, TypeError):
            return {"ok": False, "error": "llm_bad_json"}
        draft, errors = _validate(data, allowed)
        if draft:
            draft["model"] = model_name()
            return {"ok": True, **draft}
        if attempt == 1:
            messages = _messages(user_text, factor_list, lang, errors)
    return {"ok": False, "error": "llm_invalid_terms", "errors": errors}


# ── library-external hypotheses (factor formula / rule strategy) ─────────────
HYP_FIELDS = {
    "open", "high", "low", "close", "pre_close", "change_pct", "turnover",
    "volume", "amount", "pe_ttm", "pb", "total_mv", "circ_mv"}
HYP_FUNCS = {
    "mean", "std", "rank", "zscore", "ts_mean", "ts_std", "ts_rank",
    "delay", "corr", "min", "max", "abs", "log"}
_SLUG = re.compile(r"^[a-z][a-z0-9_]{2,40}$")
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_FORMULA_CHARS = re.compile(r"^[A-Za-z0-9_+\-*/(),\s]+$")
_FORMULA_WORDS = {"import", "from", "def", "class", "return", "lambda",
                  "exec", "eval", "open", "os", "sys", "subprocess"}


def hypothesis_schema(kind: str) -> str:
    if kind == "factor":
        return ('{"kind":"factor","name":"snake_case","title":"...",'
                '"definition":"<=240 chars","formula":"expression",'
                '"params":{"window":60},"direction":"high|low",'
                '"risks":["..."],"validation_plan":["..."]}')
    return ('{"kind":"strategy","name":"snake_case","title":"...",'
            '"definition":"<=240 chars",'
            '"rules":[{"when":"condition","action":"buy|sell|hold"}],'
            '"risks":["..."],"validation_plan":["..."]}')


def hypothesis_rules(kind: str) -> str:
    if kind == "factor":
        return ("formula 只能使用字段 " + ", ".join(sorted(HYP_FIELDS))
                + "，函数 " + ", ".join(sorted(HYP_FUNCS))
                + "，数字与 + - * / ( ) ,；禁止点号、引号、方括号、分号。")
    return ("rules 最多 6 条，when 用自然语言条件（不用代码），"
            "action 只能是 buy/sell/hold。")


def hypothesis_system(kind: str, lang: str = "zh") -> str:
    schema = hypothesis_schema(kind)
    rules = hypothesis_rules(kind)
    if lang != "en":
        return ("你为量化研究台起草一个**假设**，不是可执行代码。"
                f"只输出一个 JSON 对象，格式：{schema}。{rules} "
                "不要输出对象以外的解释。")
    return ("Draft a research hypothesis (never executable code). Reply with "
            f"one JSON object: {schema}. {rules} No prose outside the object.")


def _hyp_messages(text: str, kind: str, lang: str,
                  errors: list[str] | None = None) -> list[dict]:
    messages = [{"role": "system", "content": hypothesis_system(kind, lang)},
                {"role": "user", "content": text}]
    if errors:
        messages.append({"role": "user", "content": (
            "上一版被拒绝：" + ", ".join(errors) + "。只输出修正后的 JSON。")
            if lang != "en" else
            ("Rejected: " + ", ".join(errors) + ". Reply with corrected JSON only.")})
    return messages


def _text_list(value: Any, limit: int) -> tuple[list[str], bool]:
    if value is None:
        return [], True
    if not isinstance(value, list) or len(value) > limit:
        return [], False
    out = []
    for item in value:
        text = str(item).strip()
        if not text or len(text) > 120:
            return [], False
        out.append(text)
    return out, True


def validate_hypothesis(data: Any, kind: str) -> tuple[dict | None, list[str]]:
    """Whitelist validation only; the formula is never evaluated."""
    if not isinstance(data, dict):
        return None, ["json_not_object"]
    errors: list[str] = []
    if data.get("kind") not in ("factor", "strategy"):
        errors.append("kind")
    if data.get("kind") != kind:
        errors.append("kind_mismatch")
    name = str(data.get("name") or "").strip()
    if not _SLUG.match(name):
        errors.append("name")
    title = str(data.get("title") or "").strip()
    if not title or len(title) > 80:
        errors.append("title")
    definition = str(data.get("definition") or "").strip()
    if not definition or len(definition) > 240:
        errors.append("definition")
    risks, ok = _text_list(data.get("risks"), 5)
    if not ok:
        errors.append("risks")
    plan, ok = _text_list(data.get("validation_plan"), 5)
    if not ok:
        errors.append("validation_plan")
    params = data.get("params")
    clean_params: dict[str, int] = {}
    if params is not None:
        if not isinstance(params, dict) or len(params) > 4:
            errors.append("params")
        else:
            for key, value in params.items():
                if (not _SLUG.match(str(key)) or isinstance(value, bool)
                        or not isinstance(value, int)
                        or not 2 <= value <= 250):
                    errors.append(f"param:{key}")
                else:
                    clean_params[str(key)] = value
    formula = ""
    rules: list[dict] = []
    inputs: list[str] = []
    if kind == "factor":
        formula = str(data.get("formula") or "").strip()
        if not formula or len(formula) > 200:
            errors.append("formula")
        elif (not _FORMULA_CHARS.match(formula) or "." in formula
              or "__" in formula
              or any(word in _IDENT.findall(formula)
                     for word in _FORMULA_WORDS)):
            errors.append("formula_chars")
        else:
            if formula.count("(") != formula.count(")"):
                errors.append("formula_parens")
            idents = set(_IDENT.findall(formula))
            unknown = sorted(i for i in idents
                             if i not in HYP_FIELDS and i not in HYP_FUNCS)
            errors.extend(f"unknown_symbol:{u}" for u in unknown)
            inputs = sorted(idents & HYP_FIELDS)
            if not inputs:
                errors.append("formula_fields")
        if data.get("direction") not in ("high", "low"):
            errors.append("direction")
    else:
        raw_rules = data.get("rules")
        if not isinstance(raw_rules, list) or not 1 <= len(raw_rules) <= 6:
            errors.append("rules")
        else:
            for item in raw_rules:
                if not isinstance(item, dict):
                    errors.append("rule_not_object")
                    continue
                when = str(item.get("when") or "").strip()
                action = str(item.get("action") or "").strip().lower()
                if not when or len(when) > 160:
                    errors.append("rule_when")
                if action not in ("buy", "sell", "hold"):
                    errors.append("rule_action")
                else:
                    rules.append({"when": when, "action": action})
    if errors:
        return None, errors
    clean = {"kind": kind, "name": name, "title": title,
             "definition": definition, "risks": risks,
             "validation_plan": plan}
    if kind == "factor":
        clean.update({"formula": formula, "inputs": inputs,
                      "params": clean_params,
                      "direction": data.get("direction")})
    else:
        clean["rules"] = rules
    return clean, []


def prompt_for(kind: str, factors: Iterable[dict] = (), lang: str = "zh") -> dict:
    """Public prompt material; no secrets, safe to hand to a browser."""
    if kind == "terms":
        return {"kind": "terms", "system": terms_system(factors, lang)}
    if kind in ("factor", "strategy"):
        return {"kind": kind, "system": hypothesis_system(kind, lang)}
    return {"error": "bad_kind"}


def hypothesis_from_text(text: str, *, kind: str, lang: str = "zh",
                         timeout: float = 20.0) -> dict:
    """Draft a library-external hypothesis; never executed or stored."""
    if kind not in ("factor", "strategy"):
        return {"ok": False, "error": "bad_kind"}
    key = _key()
    if not key:
        return {"ok": False, "error": "llm_not_configured"}
    user_text = str(text or "").strip()[:MAX_TEXT]
    if len(user_text) < 2:
        return {"ok": False, "error": "text_too_short"}
    messages = _hyp_messages(user_text, kind, lang)
    errors: list[str] = []
    for attempt in (1, 2):
        reply, error = _call(messages, key, timeout)
        if error:
            return {"ok": False, "error": error}
        try:
            data = _extract_json(reply["content"])
        except (ValueError, TypeError):
            return {"ok": False, "error": "llm_bad_json"}
        draft, errors = validate_hypothesis(data, kind)
        if draft:
            draft["model"] = model_name()
            return {"ok": True, "hypothesis": draft}
        if attempt == 1:
            messages = _hyp_messages(user_text, kind, lang, errors)
    return {"ok": False, "error": "llm_invalid_hypothesis", "errors": errors}
