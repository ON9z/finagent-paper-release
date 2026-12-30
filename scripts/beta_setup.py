# -*- coding: utf-8 -*-
"""Create beta credentials: gateway secret, invite code, and read-only API keys.

    py -3.11 -m scripts.beta_setup --label friend
    py -3.11 -m scripts.beta_setup --api-key-label reader --api-key-expires 2027-01-08
    py -3.11 -m scripts.beta_setup --list-api-keys
    py -3.11 -m scripts.beta_setup --revoke-api-key <id>

Secrets are printed once; only SHA256 digests are written under ``config/``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import subprocess
from datetime import date
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
SECRET = _ROOT / "config" / "beta_gateway.secret"
INVITES = _ROOT / "config" / "beta_invites.json"
API_KEYS = _ROOT / "config" / "beta_api_keys.json"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _restrict(path: Path) -> None:
    try:
        path.chmod(0o600)
    except OSError:
        pass
    user = os.environ.get("USERNAME")
    if os.name == "nt" and user:
        try:
            subprocess.run(
                ["icacls", str(path), "/inheritance:r", "/grant:r",
                 f"{user}:F"], capture_output=True, check=False, timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")
    _restrict(path)


def _ensure_secret() -> None:
    if SECRET.exists():
        _restrict(SECRET)
        return
    SECRET.parent.mkdir(parents=True, exist_ok=True)
    SECRET.write_bytes(secrets.token_bytes(32))
    _restrict(SECRET)


def _issue_invite(label: str, expires: str | None) -> dict:
    data = _load(INVITES)
    code = secrets.token_urlsafe(18)
    data[_sha(code)] = {"label": label, "expires": expires}
    _write(INVITES, data)
    return {"label": label, "invite_code": code,
            "note": "printed once; only sha256 stored"}


def _issue_api_key(label: str, expires: str | None) -> dict:
    data = _load(API_KEYS)
    keys = data.get("keys")
    if not isinstance(keys, dict):
        keys = {}
    token = "fak_" + secrets.token_urlsafe(24)
    digest = _sha(token)
    key_id = digest[:12]
    keys[key_id] = {
        "sha256": digest,
        "label": label,
        "created": date.today().isoformat(),
        "expires": expires,
        "scopes": ["read"],
        "revoked": False,
    }
    data["keys"] = keys
    _write(API_KEYS, data)
    return {"label": label, "key_id": key_id, "api_key": token,
            "expires": expires,
            "note": "printed once; only sha256 stored"}


def _list_api_keys() -> dict:
    data = _load(API_KEYS)
    keys = data.get("keys") if isinstance(data.get("keys"), dict) else {}
    return {"keys": [
        {"id": key_id, "label": item.get("label"),
         "created": item.get("created"), "expires": item.get("expires"),
         "scopes": item.get("scopes"), "revoked": bool(item.get("revoked"))}
        for key_id, item in sorted(keys.items())
        if isinstance(item, dict)
    ]}


def _revoke_api_key(key_id: str) -> dict:
    data = _load(API_KEYS)
    keys = data.get("keys") if isinstance(data.get("keys"), dict) else {}
    item = keys.get(key_id)
    if not isinstance(item, dict):
        return {"ok": False, "error": "unknown_key_id"}
    item["revoked"] = True
    data["keys"] = keys
    _write(API_KEYS, data)
    return {"ok": True, "revoked": key_id}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="beta")
    ap.add_argument("--expires", default=None, help="YYYY-MM-DD")
    ap.add_argument("--api-key-label", default=None)
    ap.add_argument("--api-key-expires", default=None, help="YYYY-MM-DD")
    ap.add_argument("--list-api-keys", action="store_true")
    ap.add_argument("--revoke-api-key", default=None, metavar="ID")
    args = ap.parse_args(argv)
    _ensure_secret()
    if args.list_api_keys:
        print(json.dumps(_list_api_keys(), ensure_ascii=False))
        return 0
    if args.revoke_api_key:
        out = _revoke_api_key(args.revoke_api_key)
        print(json.dumps(out, ensure_ascii=False))
        return 0 if out.get("ok") else 2
    if args.api_key_label:
        print(json.dumps(_issue_api_key(args.api_key_label,
                                        args.api_key_expires),
                         ensure_ascii=False))
        return 0
    print(json.dumps(_issue_invite(args.label, args.expires),
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
