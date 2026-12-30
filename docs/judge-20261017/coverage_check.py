# 只读复跑：把 notes.tsv 里「26 = 24 合格分层 + 1 判据误报 + 1 NO 维持」算一遍。
# 为什么要有它：notes.tsv 是散文式声明，⛔ 不能被「聚合进一行数」以外的方式复核。
# 用法：python -X utf8 docs/judge-20261017/coverage_check.py [--expect N]
#   rc=0 一致 · rc=2 漂移（⚠ 漂移时把两个数都打出来，⛔ 不静默通过）
import io, os, sys

D = os.path.dirname(os.path.abspath(__file__))


def rows(p):
    with io.open(os.path.join(D, p), encoding="utf-8") as fh:
        return [l.rstrip("\n").split("\t") for l in fh if l.strip()]


def data(p, header_verdict_col):
    # ⚠ p2-b*.tsv 只有 b2/b5/b6 有表头；b*.tsv 六个都有 ⇒ 按【第二格的字面值】认表头，
    #   ⛔ 不按「首行就是表头」统一跳（2026-10-17 我就是这么丢了两条 YES）。
    return [r for r in rows(p) if r[1].strip() != header_verdict_col]


p2b, b, py = [], [], []
for i in range(1, 7):
    p2b += data("p2-b%d.tsv" % i, "verdict")
    b += data("b%d.tsv" % i, "verdict")
py = rows("p2-yes.tsv")
yes = [r for r in p2b if r[1].strip() == "YES"]
flag = [r for r in b if r[1].strip() in ("是", "YES")]

norm = lambda s: s.strip().removeprefix("work-style-").removeprefix("finagent-")
S = lambda rs: {norm(r[0]) for r in rs}
hr = [r for r in rows("handread.tsv") if r[7].strip() != "reading"]      # 首行是表头
hr2 = [r for r in rows("handread-p2yes.tsv") if r[7].strip() != "reading"]  # 同上

got = {
    "handread_rows": len(hr),
    "handread_p2yes_rows": len(hr2),
    "p2b_data_rows": len(p2b),
    "b_data_rows": len(b),
    "flagged_p2b": len(yes),
    "flagged_pass1": len(flag),
    "flagged_union": len(S(yes) | S(flag)),
    "handread_eq_p2b_yes": int(S(hr) == S(yes)),
    "handread_p2yes_eq_pass1_flags": int(S(hr2) == S(flag)),
}
tally = {}
for r in hr + hr2:
    key = r[7].strip()
    tally[key] = tally.get(key, 0) + 1
got["failed_rows"] = tally.get("判据误报", 0)
got["no_kept"] = tally.get("判据保持 NO（手读确认）", 0)
got["qualified"] = sum(v for k, v in tally.items() if k.startswith("合格分层"))
got["sum_ok"] = int(got["qualified"] + got["failed_rows"] + got["no_kept"] == got["flagged_union"])

for k in sorted(got):
    print("%-30s %s" % (k, got[k]))
print("tally", tally)

expect = None
if "--expect" in sys.argv:
    expect = int(sys.argv[sys.argv.index("--expect") + 1])
bad = [k for k, v in got.items() if k in ("sum_ok", "handread_eq_p2b_yes", "handread_p2yes_eq_pass1_flags") and v != 1]
if expect is not None and got["flagged_union"] != expect:
    bad.append("flagged_union=%d != --expect %d" % (got["flagged_union"], expect))
if bad:
    print("⛔ DRIFT:", ", ".join(bad))
    sys.exit(2)
print("OK")
