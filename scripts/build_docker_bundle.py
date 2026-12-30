# -*- coding: utf-8 -*-
"""Assemble a minimal ModelScope Docker Studio bundle.

    py -3.11 -m scripts.build_docker_bundle

The bundle contains only the stdlib gateway, the pure public API helpers, and
sanitized panel catalogs. It never copies the market DB, logs, .env, or config
credentials. Secrets are supplied as ModelScope Studio environment variables.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

PANEL_FILES = (
    "beta.json", "factor_catalog.json", "strategy_catalog.json",
    "experiment_catalog.json", "paper_catalog.json", "selection.json",
    "validated3f_selection.json", "forecast.json", "forecast_scores.json",
    "structure.json", "daily_digest.json", "realtime.json",
    "stock_names.json", "backtests.json", "selection_windows.json",
    "factor_usage.json", "agents.json", "scheduler.json",
    "strategy_allocation.json",
    "risk_gate.json", "sector_forecast.json", "tradability.json",
    "weight_arms.json",
)

DOCKERFILE = """FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FINAGENT_CONTAINER=1
ENV FINAGENT_LOGIN_LIMIT=30,60 FINAGENT_API_LIMIT=300,60 FINAGENT_KEY_LIMIT=120,60
ENV FINAGENT_FRAME_ANCESTORS="'self' https://modelscope.cn https://*.modelscope.cn https://modelscope.ai https://*.modelscope.ai"

WORKDIR /app
COPY app/ /app/
RUN chmod -R a+rX /app
USER 1000:1000

EXPOSE 7860
CMD ["python", "-X", "utf8", "-m", "scripts.beta_gateway", "--host", "0.0.0.0", "--port", "7860", "--allow-public-bind", "--from-env", "--cookie-secure", "--trust-proxy", "--panel", "/app/panel"]
"""

MS_DEPLOY = {
    "sdk_type": "docker",
    "resource_configuration": "platform/2v-cpu-16g-mem",
    "port": 7860,
}

README = """# FinAgent research beta (Docker Studio)

Read-only paper research. No orders, no real money, no advice.

Environment (ModelScope Studio secrets):

- `FINAGENT_BETA_SECRET`: 32+ bytes, or 64 hex chars.
- `FINAGENT_BETA_INVITE_CODE`: one invite code (stored only as SHA256 at boot).
- `FINAGENT_BETA_API_KEY`: one `fak_...` read-only key.

Optional:
- `FINAGENT_BETA_INVITES_JSON` / `FINAGENT_BETA_API_KEYS_JSON` for multiple.
- `FINAGENT_COOKIE_SECURE` is not needed; the CMD sets `--cookie-secure`.
- `FINAGENT_LLM_API_KEY`: server-side model key (`FINAGENT_LLM_BASE` /
  `FINAGENT_LLM_MODEL` optional). It is never baked into the image; when
  unset, `/api/v1/builder/llm` returns 503 and manual drafts still work.

Health: `/healthz`. Dashboard: `/`. API: `/api/v1/health`.
"""


def build(*, out: Path, panel: Path,
          resource: str = "platform/2v-cpu-16g-mem",
          scorecard: Path | None = None,
          forecast_dir: Path | None = None) -> dict:
    if out.exists():
        shutil.rmtree(out)
    (out / "app" / "scripts").mkdir(parents=True)
    (out / "app" / "src" / "research").mkdir(parents=True)
    (out / "app" / "panel").mkdir(parents=True)
    shutil.copy2(_ROOT / "scripts" / "beta_gateway.py",
                 out / "app" / "scripts" / "beta_gateway.py")
    shutil.copy2(_ROOT / "src" / "__init__.py",
                 out / "app" / "src" / "__init__.py")
    shutil.copy2(_ROOT / "src" / "research" / "__init__.py",
                 out / "app" / "src" / "research" / "__init__.py")
    shutil.copy2(_ROOT / "src" / "research" / "public_api.py",
                 out / "app" / "src" / "research" / "public_api.py")
    shutil.copy2(_ROOT / "src" / "research" / "ui_kit.py",
                 out / "app" / "src" / "research" / "ui_kit.py")
    shutil.copy2(_ROOT / "src" / "research" / "ui_presenters.py",
                 out / "app" / "src" / "research" / "ui_presenters.py")
    shutil.copy2(_ROOT / "src" / "research" / "catalog_qa.py",
                 out / "app" / "src" / "research" / "catalog_qa.py")
    shutil.copy2(_ROOT / "src" / "research" / "spec_draft.py",
                 out / "app" / "src" / "research" / "spec_draft.py")
    shutil.copy2(_ROOT / "src" / "research" / "llm_draft.py",
                 out / "app" / "src" / "research" / "llm_draft.py")
    (out / "app" / "scripts" / "__init__.py").write_text(
        "", encoding="utf-8")
    copied = []
    for name in PANEL_FILES:
        src = panel / name
        if not src.exists():
            continue
        shutil.copy2(src, out / "app" / "panel" / name)
        copied.append(name)
    # load_scorecard() resolves <panel>/../../forecast/scorecard/latest.json.
    if scorecard is None:
        scorecard = (panel.parent.parent / "forecast" / "scorecard"
                     / "latest.json")
    scorecard_ok = scorecard.is_file()
    if scorecard_ok:
        dest = out / "app" / "forecast" / "scorecard" / "latest.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(scorecard, dest)
    if forecast_dir is None:
        forecast_dir = panel.parent.parent / "forecast"
    forecast_files = []
    for horizon in (1, 20):
        files = sorted(forecast_dir.glob(f"*.h{horizon}.json"),
                       key=lambda p: p.stat().st_mtime, reverse=True)
        if not files:
            continue
        dest = out / "app" / "forecast" / files[0].name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(files[0], dest)
        forecast_files.append(files[0].name)
    selection_root = panel.parent.parent / "selection"
    selection_files = []
    if selection_root.is_dir():
        dated = sorted(
            (p for p in selection_root.glob("*.json")
             if p.stem[:4].isdigit() and len(p.stem) == 10),
            key=lambda p: p.name, reverse=True)[:30]
        for src in dated:
            dest = out / "app" / "selection" / src.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            selection_files.append(src.name)
    (out / "Dockerfile").write_text(DOCKERFILE, encoding="utf-8", newline="\n")
    deploy = dict(MS_DEPLOY)
    deploy["resource_configuration"] = resource
    (out / "ms_deploy.json").write_text(
        json.dumps(deploy, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    (out / "docker.yaml").write_text("dockerfile: Dockerfile\n",
                                     encoding="utf-8", newline="\n")
    (out / "README.md").write_text(README, encoding="utf-8", newline="\n")
    (out / ".dockerignore").write_text(
        "**/.env\n**/config\n**/*.secret\n**/beta_invites.json\n"
        "**/beta_api_keys.json\n", encoding="utf-8", newline="\n")
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    secret = (os.environ.get("FINAGENT_LLM_API_KEY") or "").strip()
    if secret:
        needle = secret.encode("utf-8")
        for path in out.rglob("*"):
            if path.is_file() and needle in path.read_bytes():
                shutil.rmtree(out)
                raise RuntimeError("llm_key_leaked_in_bundle")
    return {"out": str(out), "panel_files": copied, "bytes": size,
            "scorecard": scorecard_ok, "forecast_files": forecast_files,
            "selection_files": selection_files}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="build ModelScope Docker bundle")
    ap.add_argument("--out", default=str(_ROOT / "dist" / "ms_docker"))
    ap.add_argument("--panel", default=str(
        _ROOT / "logs" / "research" / "panel"))
    ap.add_argument("--resource", default="platform/2v-cpu-16g-mem")
    args = ap.parse_args(argv)
    try:
        summary = build(out=Path(args.out), panel=Path(args.panel),
                        resource=args.resource)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": type(exc).__name__},
                         ensure_ascii=False))
        return 2
    print(json.dumps({"ok": True, **summary}, ensure_ascii=False,
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
