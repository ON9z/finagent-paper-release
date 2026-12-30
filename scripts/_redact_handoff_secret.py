# -*- coding: utf-8 -*-
"""Redact the leaked API key value in the salvaged handoff report.

Reads the target file, replaces any credential-shaped token with a
<REDACTED:...> placeholder, writes it back. NEVER prints the value.

Idempotent. ASCII-only stdout.
"""
import re
import sys
from pathlib import Path

TARGET = Path(sys.argv[1]).resolve()

ASSIGN = re.compile(
    r"(?i)\b(DEEPSEEK_API_KEY|TUSHARE_TOKEN|IWENCAI_API_KEY|FEISHU_APP_SECRET|"
    r"FEISHU_APP_ID|GEMINI_API_KEY|OPENAI_API_KEY|THS_TOKEN)\b(\s*[:=]\s*)([\"']?)"
    r"([A-Za-z0-9_\-\.]{12,})([\"']?)"
)
SK = re.compile(r"\bsk-[A-Za-z0-9]{16,}")
JWT = re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{4,}")

text = TARGET.read_text(encoding="utf-8")
orig = text

n_assign = [0]


def _sub_assign(m):
    n_assign[0] += 1
    return "%s%s%s<REDACTED:%s:%d-chars>%s" % (
        m.group(1), m.group(2), m.group(3), m.group(1).lower(), len(m.group(4)), m.group(5))


text = ASSIGN.sub(_sub_assign, text)

n_sk = [0]
text = SK.sub(lambda m: (n_sk.__setitem__(0, n_sk[0] + 1), "<REDACTED:sk-style:%d-chars>" % len(m.group(0)))[1], text)

n_jwt = [0]
text = JWT.sub(lambda m: (n_jwt.__setitem__(0, n_jwt[0] + 1), "<REDACTED:jwt:%d-chars>" % len(m.group(0)))[1], text)

changed = text != orig
if changed:
    TARGET.write_text(text, encoding="utf-8")

print("TARGET=%s" % TARGET.name)
print("assign_redactions=%d  sk_redactions=%d  jwt_redactions=%d  file_changed=%s"
      % (n_assign[0], n_sk[0], n_jwt[0], changed))
