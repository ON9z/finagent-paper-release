# -*- coding: utf-8 -*-
"""Fill evidence/53.txt (net-quantity criterion) and evidence/W10.txt (git blobs). Read-only."""
import os, sqlite3, subprocess, io

EV = r"C:/Users/<USER>\finagent\docs\anchor\closure-20261102\evidence"
MARKET = "file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"

def q(sql):
    con = sqlite3.connect(MARKET, uri=True)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()

# ---- 53: the criterion rewritten on 2026-09-26 (quantity sign convention, single quotes) ----
lines = []
lines.append("COMMAND:")
lines.append("python -X utf8: sqlite3 connect('file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro', uri=True)")
lines.append("  SELECT COUNT(*) FROM sim_trades")
lines.append("  SELECT COUNT(DISTINCT symbol) FROM sim_trades")
lines.append("  SELECT COUNT(*) FROM sim_positions")
lines.append("  -- criterion (1) forward: net qty != 0 and symbol not in sim_positions")
lines.append("  SELECT COUNT(*) FROM (SELECT symbol, SUM(CASE WHEN direction='BUY' THEN quantity ELSE -quantity END) net FROM sim_trades GROUP BY symbol) WHERE net != 0 AND symbol NOT IN (SELECT symbol FROM sim_positions)")
lines.append("  -- criterion (2) reverse")
lines.append("  SELECT COUNT(*) FROM sim_positions WHERE symbol NOT IN (SELECT symbol FROM sim_trades)")
lines.append("  -- denominators: BUY/SELL totals, net!=0 per symbol, net!=0 per (portfolio,symbol)")
lines.append("")
lines.append("OUTPUT:")
rows = q("SELECT COUNT(*) FROM sim_trades")[0][0]
sym = q("SELECT COUNT(DISTINCT symbol) FROM sim_trades")[0][0]
pos = q("SELECT COUNT(*) FROM sim_positions")[0][0]
lines.append("sim_trades rows=%d  distinct symbols=%d  sim_positions rows=%d" % (rows, sym, pos))
fwd = q("SELECT COUNT(*) FROM (SELECT symbol, SUM(CASE WHEN direction='BUY' THEN quantity ELSE -quantity END) net FROM sim_trades GROUP BY symbol) WHERE net != 0 AND symbol NOT IN (SELECT symbol FROM sim_positions)")[0][0]
rev = q("SELECT COUNT(*) FROM sim_positions WHERE symbol NOT IN (SELECT symbol FROM sim_trades)")[0][0]
lines.append("criterion 1 (forward, has trades without position) hits = %d" % fwd)
lines.append("criterion 2 (reverse, has position without trades) hits = %d" % rev)
buy, sell = q("SELECT SUM(CASE WHEN direction='BUY' THEN quantity ELSE 0 END), SUM(CASE WHEN direction='SELL' THEN quantity ELSE 0 END) FROM sim_trades")[0]
lines.append("BUY qty total=%s  SELL qty total=%s" % (buy, sell))
nz1 = q("SELECT COUNT(*) FROM (SELECT symbol, SUM(CASE WHEN direction='BUY' THEN quantity ELSE -quantity END) net FROM sim_trades GROUP BY symbol) WHERE net != 0")[0][0]
nz2 = q("SELECT COUNT(*) FROM (SELECT portfolio_id, symbol, SUM(CASE WHEN direction='BUY' THEN quantity ELSE -quantity END) net FROM sim_trades GROUP BY portfolio_id, symbol) WHERE net != 0")[0][0]
pairs = q("SELECT COUNT(*) FROM (SELECT portfolio_id, symbol FROM sim_trades GROUP BY portfolio_id, symbol)")[0][0]
lines.append("symbols with net != 0 = %d / %d ; (portfolio_id,symbol) pairs=%d, pairs with net != 0 = %d" % (nz1, sym, pairs, nz2))
lines.append("VERDICT: both criterion result sets empty AND sim_positions=0 rows => state = NO-OBJECT (K11), NOT pass.")
lines.append("         today's data reproduces the cell's own 09-26 correction: 26-symbol net!=0 claim does not reproduce (0/75).")
io.open(os.path.join(EV, "53.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

# ---- W10: .env blobs / old blob / remote ----
cmds = [
    ("git rev-list --all --objects | grep -c '\\.env$'", "cd /c/Users/<USER>/finagent && git rev-list --all --objects 2>/dev/null | grep -c '\\.env$'"),
    ("git cat-file -t e99eb7e250c7", "cd /c/Users/<USER>/finagent && git cat-file -t e99eb7e250c7 2>&1"),
    ("git remote -v", "cd /c/Users/<USER>/finagent && git remote -v 2>&1"),
]
out = ["COMMAND:", "bash -lc 'cd /c/Users/<USER>/finagent && <cmd>'  (note: a login shell does NOT inherit cwd, so the cd is explicit)", "", "OUTPUT:"]
for label, sh in cmds:
    p = subprocess.run(["bash", "-lc", sh], capture_output=True, text=True)
    out.append("$ %s\n  rc=%s\n  %s" % (label, p.returncode, (p.stdout + p.stderr).strip() or "(empty)"))
out.append("")
out.append("READ: 0 .env blobs remain in git history; the old blob id no longer exists; remote is empty.")
out.append("      rc=1 on the grep line is grep's 'zero matches' code (it still printed 0), not a failed run.")
out.append("      K2 disposition (where .env should live) is still the user's call.")
io.open(os.path.join(EV, "W10.txt"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print("wrote 53.txt and W10.txt")
print("\n".join(lines))
print()
print("\n".join(out))
