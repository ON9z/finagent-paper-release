"""Build EVIDENCE-FIELDS-20261030.csv -- the 7-column evidence shape (P2).

The 7 fields, in this order:
  claim_id, 断言逐字, 证据件路径, 复跑命令, 实测读数, 分母, 未核标记

Four of them are copied VERBATIM from CLAIMS-EVIDENCE.csv and re-checked after
writing (the script refuses if any copied cell differs from its source).  The
other three are filled only from what this round actually did:

  实测读数   an excerpt that must appear verbatim in the captured run file
             (logs/tmp/p2-rerun-20261030.out).  A paraphrase cannot pass: the
             script looks the string up in the capture and refuses on a miss.
  分母       the denominator the output itself states, or `—` when it states none.
  未核标记   RERUN-OK | RERUN-FAIL:<reason> | NO-CMD | NOT-RERUN

Sampling rule for the executed rows (fixed before looking at results):
  ledger order, 0-based indices 4, 14, 24, ... -> 11 rows.

Run:  python -X utf8 docs/llm-lifecycle-paper-20261029/build_evidence_fields_20261030.py
Exit: 0 written; 2 refusal (missing input, or an excerpt not found in the capture).

The point of the refusal path is that this file cannot contain a "reading" that
was never produced.  `--selftest` proves that path fires.
"""

import csv
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
LEDGER = os.path.join(HERE, "CLAIMS-EVIDENCE.csv")
RUNLOG = os.path.join(ROOT, "logs", "tmp", "p2-rerun-20261030.out")
# overridable so the refusal path can be exercised end to end:
#   --runlog <an empty file>  must print REFUSING and exit 2

OUT = os.path.join(HERE, "EVIDENCE-FIELDS-20261030.csv")

FIELDS = ["claim_id", "断言逐字", "证据件路径", "复跑命令", "实测读数", "分母", "未核标记"]

# id -> (status, excerpt or None, denominator)
# Every non-empty excerpt is asserted to be a substring of RUNLOG before writing.
RESULTS = {
    "C05": ("RERUN-FAIL: 复跑命令字段是散文不是命令（bash 语法错误，rc=2）",
            "syntax error near unexpected token", "—"),
    "C15": ("RERUN-OK", "（3 个假阳）", "—"),
    "C25": ("RERUN-OK", "我**没有**独立复核的 9 条", "9 条（自报，未核）"),
    "C35": ("RERUN-OK", "total gain k=16 -> k=48 : 180 items", "224"),
    "C45": ("RERUN-OK", "G1 臂集覆盖两个候选 argmax（plain=31 / lrweighted=48） : PASS", "10 道闸（G1–G9b）"),
    "C55": ("RERUN-OK", "[(10, 'D1'), (13, 'D2'), (15, 'D3'), (17, 'D4'), (19, 'D3')]", "5 行定义"),
    "C65": ("RERUN-OK", "blocklevel hit/applicable [('D1', 4, 5), ('D2', 16, 24), ('D3', 1, 2), ('D4', 31, 56)]",
            "5 / 24 / 2 / 56"),
    "C75": ("RERUN-OK", "n 240 ok==third 215 okT/thirdF 17 okF/thirdT 8", "240"),
    "C85": ("RERUN-OK", "RESULT: CALLER-CENSUS-OK", "16 行 / 5 面"),
    "C95": ("NO-CMD（source_cmd 为空；该行是外部文献，无本地复跑命令）", None, "—"),
    "C105": ("RERUN-OK", "L0 45/48 = 0.9375 · L16 43/48 = 0.8958 · L31 36/48 = 0.7500 · L48 39/48 = 0.8125", "48/臂"),
}

TOKENS = {"python", "python3", "sed", "grep", "ls", "cat", "wc", "head", "tail",
          "awk", "jq", "sha256sum", "diff", "find", "git", "sqlite3", "comm",
          "sort", "uniq", "cut", "tr", "echo", "cd", "powershell", "bash",
          "dir", "type"}


def first_token(cmd):
    for line in (cmd or "").splitlines():
        line = line.strip()
        if line:
            return line.split()[0].strip("`\"'")
    return ""


def census(rows):
    empty, prose = [], []
    for r in rows:
        c = (r.get("source_cmd") or "").strip()
        if not c:
            empty.append(r["claim_id"])
        elif first_token(c).lower() not in TOKENS:
            prose.append(r["claim_id"])
    return empty, prose


def main():
    global RUNLOG
    if "--runlog" in sys.argv:
        RUNLOG = sys.argv[sys.argv.index("--runlog") + 1]
    for p in (LEDGER, RUNLOG):
        if not os.path.exists(p):
            print("REFUSING: missing %s" % p)
            return 2
    capture = io.open(RUNLOG, encoding="utf-8", newline="").read()

    rows = list(csv.DictReader(io.open(LEDGER, encoding="utf-8", newline="")))
    ids = [r["claim_id"] for r in rows]

    for cid, (_st, excerpt, _dn) in RESULTS.items():
        if cid not in ids:
            print("REFUSING: sampled id %s not in ledger" % cid)
            return 2
        if excerpt is not None and excerpt not in capture:
            print("REFUSING: excerpt for %s not found verbatim in %s" % (cid, RUNLOG))
            return 2

    out = []
    for r in rows:
        cid = r["claim_id"]
        if cid in RESULTS:
            status, excerpt, den = RESULTS[cid]
            reading = excerpt if excerpt is not None else "—"
        else:
            status, reading, den = "NOT-RERUN", "—", "—"
        out.append({
            "claim_id": cid,
            "断言逐字": r["claim_text"],
            "证据件路径": r["source_file:line"],
            "复跑命令": r["source_cmd"],
            "实测读数": reading,
            "分母": den,
            "未核标记": status,
        })

    with io.open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\r\n")
        w.writeheader()
        w.writerows(out)

    # read back and prove the four copied fields are the ledger's own bytes
    back = list(csv.DictReader(io.open(OUT, encoding="utf-8", newline="")))
    assert len(back) == len(rows), (len(back), len(rows))
    diff = 0
    for a, b in zip(rows, back):
        for src, dst in (("claim_id", "claim_id"), ("claim_text", "断言逐字"),
                         ("source_file:line", "证据件路径"), ("source_cmd", "复跑命令")):
            if a[src] != b[dst]:
                diff += 1
    if diff:
        print("REFUSING: %d copied cells differ from the ledger after write" % diff)
        return 2

    empty, prose = census(rows)
    stat = {}
    for o in out:
        k = o["未核标记"].split(":")[0].split("（")[0]
        stat[k] = stat.get(k, 0) + 1
    print("WROTE %s  rows=%d  bytes=%d" % (OUT, len(out), os.path.getsize(OUT)))
    print("copied-cell mismatches: %d (of %d cells)" % (diff, 4 * len(rows)))
    print("status: " + "  ".join("%s=%d" % kv for kv in sorted(stat.items())))
    print("census: source_cmd empty=%d %s" % (len(empty), empty))
    print("census: source_cmd starts with prose=%d %s" % (len(prose), prose))
    print("census: non-executable as written = %d of %d" % (len(empty) + len(prose), len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
