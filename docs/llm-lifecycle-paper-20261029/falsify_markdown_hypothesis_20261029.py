r"""Test one competing explanation for the blind round, and try to kill it.

Hypothesis: the trigger lists miss because the corpus wraps numbers in
markdown emphasis (`**0**`), so an operator and its number are no longer
adjacent and `D1_CLAIM`'s `增益\s*[为是＝=]?\s*0` cannot match.

Controlled measurement: remove only `*` and backtick from each block, change
nothing else, and re-judge with the same predicate. The hypothesis predicts
that the target blocks flip from `na` to `hit`. We count how many do.

The two target sets are the ones the blind round split apart:
  D1  predicate `na` / labeller `hit`   24 blocks
  D3  predicate `na` / labeller `clear` 32 blocks

A script that can only ever print "0 recovered" would be a tautology, so it
first runs a self-test: a synthetic block whose only difference is `**`
between an operator and its number. That one MUST recover, or the instrument
is broken and the real result is not reported as evidence.

Exit: 0 = measured and the self-test recovered its known-good sample.
      3 = cannot measure (missing input) or the self-test failed.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(os.path.dirname(os.path.dirname(HERE)),
                    "logs", "tmp", "_mc4", "r2_d2_20261029")
SAMPLE = os.path.join(BASE, "BLIND_SAMPLE_20261029.json")
FLAT = os.path.join(BASE, "CODER_OUT_FLAT.jsonl")
BLOCKS = os.path.join(BASE, "blind41", "blocks")

# (class, text, judge-before stripping must be na, judge-after must be hit)
SELFTEST = [
    ("D1", "增益**为**0，**样本**一致。"),
    ("D3", "前**3**步更快。"),
]


def die(msg: str) -> None:
    print("[cannot measure] " + msg)
    raise SystemExit(3)


def load_predicates():
    spec = importlib.util.spec_from_file_location(
        "pred", os.path.join(HERE, "predicates_d1_d4.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def strip_markup(t: str) -> str:
    return t.replace("*", "").replace("`", "")


def main() -> int:
    pred = load_predicates()
    for p in (SAMPLE, FLAT, BLOCKS):
        if not os.path.exists(p):
            die("missing input: " + p)

    ok = 0
    for cls, text in SELFTEST:
        before, after = pred.judge(cls, text), pred.judge(cls, strip_markup(text))
        print("self-test %s: before=%-5s after=%-5s" % (cls, before, after))
        if before == "na" and after == "hit":
            ok += 1
    if ok != len(SELFTEST):
        die("self-test did not recover the known-good sample (%d/%d); "
            "this instrument cannot see a markup effect even when one exists"
            % (ok, len(SELFTEST)))

    frozen = json.load(open(SAMPLE, encoding="utf-8"))["block_verdicts"]
    coder = {}
    for line in open(FLAT, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            bid = os.path.splitext(os.path.basename(
                str(r.get("block_id") or r.get("block") or r.get("file"))))[0]
            coder[bid] = {c: r[c] for c in ("D1", "D2", "D3", "D4") if c in r}

    sets = [("D1", "hit"), ("D3", "clear")]
    for cls, want in sets:
        targets = [i for i in frozen
                   if frozen[i].get(cls) == "na" and coder.get(i, {}).get(cls) == want]
        if not targets:
            die("no na->%s %s records found" % (want, cls))
        before = after = 0
        recovered = []
        for bid in sorted(targets):
            path = os.path.join(BLOCKS, bid + ".md")
            if not os.path.exists(path):
                die("block file missing: " + bid)
            text = open(path, encoding="utf-8", errors="replace").read()
            vb, va = pred.judge(cls, text), pred.judge(cls, strip_markup(text))
            before += vb == "hit"
            after += va == "hit"
            if vb != va:
                recovered.append((bid, vb, va))
        print("%s: n=%d  hit before stripping=%d  hit after stripping=%d  "
              "verdicts changed=%d %s"
              % (cls, len(targets), before, after, len(recovered), recovered[:5]))

    print("=> a markup effect would have to show up as a change count above; "
          "0 means the hypothesis is falsified on this corpus")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
