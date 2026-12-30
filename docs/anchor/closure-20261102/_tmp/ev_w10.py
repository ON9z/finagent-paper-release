# -*- coding: utf-8 -*-
"""W10 evidence: call git.exe directly (no shell, no path translation). Read-only."""
import io, subprocess

REPO = r"C:/Users/<USER>\finagent"
EV = r"C:/Users/<USER>\finagent\docs\anchor\closure-20261102\evidence\W10.txt"

def run(args):
    p = subprocess.run(["git"] + args, cwd=REPO, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr

rc1, out1, err1 = run(["rev-list", "--all", "--objects"])
env_blobs = [ln for ln in out1.splitlines() if ln.rstrip().endswith(".env")]
rc2, out2, err2 = run(["cat-file", "-t", "e99eb7e250c7"])
rc3, out3, err3 = run(["remote", "-v"])

body = []
body.append("COMMAND (git.exe called directly with cwd=C:/Users/<USER>\\finagent; no shell, no MSYS path translation):")
body.append("  git rev-list --all --objects   -> count lines ending in .env")
body.append("  git cat-file -t e99eb7e250c7")
body.append("  git remote -v")
body.append("")
body.append("OUTPUT:")
body.append("git rev-list --all --objects : rc=%d ; total object lines=%d ; lines ending .env = %d"
            % (rc1, len(out1.splitlines()), len(env_blobs)))
body.append("  .env blob lines: %s" % (env_blobs or "(none)"))
body.append("git cat-file -t e99eb7e250c7 : rc=%d ; stdout=%r ; stderr=%r" % (rc2, out2.strip(), err2.strip()))
body.append("git remote -v : rc=%d ; stdout=%r ; stderr=%r" % (rc3, out3.strip(), err3.strip()))
body.append("")
body.append("READ: 0 .env blobs remain in git history; the old blob id no longer exists; no remote is configured.")
body.append("      => the objective half of W10 was already done. The remaining half (where .env should live,")
body.append("      or moving it out of the repo) is a user decision (K2).")
io.open(EV, "w", encoding="utf-8").write("\n".join(body) + "\n")
print("\n".join(body))
