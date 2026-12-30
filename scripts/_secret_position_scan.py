# -*- coding: utf-8 -*-
"""Credential-position scanner: reports LOCATION + PATTERN + LENGTH only.

NEVER prints any part of a secret value (project rule: report position/length/tracked,
never the value). ASCII-only stdout.

Usage: python -X utf8 scripts/_secret_position_scan.py <dir>
"""
import re
import subprocess
import sys
from pathlib import Path

PATTERNS = [
    ("env-var-assign", re.compile(r"(?i)\b(DEEPSEEK_API_KEY|TUSHARE_TOKEN|IWENCAI_API_KEY|FEISHU_APP_SECRET|FEISHU_APP_ID|GEMINI_API_KEY|OPENAI_API_KEY|THS_TOKEN|PANDA_?UID|PANDA_?TOKEN)\b\s*[:=]\s*[\"']?([A-Za-z0-9_\-\.]{12,})")),
    ("sk-style", re.compile(r"\bsk-[A-Za-z0-9]{16,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{4,}")),
    ("tushare-hex56", re.compile(r"\b[0-9a-f]{56}\b")),
    ("feishu-cli", re.compile(r"\bcli_[a-z0-9]{12,}")),
    ("miemie-em", re.compile(r"\bem_[A-Za-z0-9]{12,}")),
    ("generic-secret-kv", re.compile(r"(?i)\b(api[_-]?key|secret|passwd|password|token)\b\s*[:=]\s*[\"']([A-Za-z0-9_\-\.]{20,})[\"']")),
]

root = Path(sys.argv[1]).resolve()
files = sorted(p for p in root.rglob("*") if p.is_file())
hits = []
for p in files:
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        print("READ-FAIL %s (%s)" % (p, type(e).__name__))
        continue
    for i, line in enumerate(text.splitlines(), 1):
        for name, rx in PATTERNS:
            for m in rx.finditer(line):
                groups = [g for g in m.groups() if g]
                # Patterns may have no capture groups -> fall back to whole match.
                ln = max(len(g) for g in groups) if groups else len(m.group(0))
                hits.append((str(p.relative_to(root)), i, name, ln))

print("FILES_SCANNED=%d" % len(files))
print("HITS=%d" % len(hits))
for rel, i, name, ln in hits:
    print("POS %s:%d | pattern=%s | secret_len=%d" % (rel, i, name, ln))

# tracked?
if hits:
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "--error-unmatch", hits[0][0]],
                             capture_output=True, text=True, encoding="utf-8")
        print("FIRST_HIT_TRACKED=%s" % (out.returncode == 0))
    except Exception as e:
        print("git check failed: %s" % type(e).__name__)
