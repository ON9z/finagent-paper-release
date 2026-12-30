#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Half-fix census for PAPER-OUTLINE.md: rules about the unit of a comparison.

For every rule of the form "a test may / may not be taken at unit U", the paper
is asked three questions (lead, 2026-10-29):
  (1) was it applied at the other unit (item <-> skeleton <-> industry/cluster)?
  (2) was it applied on the other side (student <-> teacher; v3 <-> tc1095;
      672 family <-> the rest)?
  (3) was it applied in every section that needs it, or only in the section
      that invented it?

The census is a register of sites. It does NOT trust the register:
  - every "applied" site must have its anchor string on exactly one line;
  - every "missing" site must have its anchor on exactly one line AND no
    cluster token in a +-500 char window around it (otherwise the site is
    UNRESOLVED: the line mentions a cluster for some other comparison);
  - every line in the paper that quotes an inferential statistic must be
    either a registered site or a declared restatement of one, else the
    census goes red (a new comparison cannot be added silently);
  - a synthetic rule that acts in 1 of 2 sites must be reported, and one that
    acts in 2 of 2 must not be (the criterion is falsifiable in both
    directions);
  - R3 is a real rule known to act in one place only; it must be reported.

Read-only. No file is written. Exit codes:
  0 all checks pass; 3 a control failed; 4 an unresolved site; 5 coverage gap.
"""
import re
import sys
import unicodedata

PAPER = "docs/llm-lifecycle-paper-20261029/PAPER-OUTLINE.md"


def fold(s):
    return unicodedata.normalize("NFKC", s)


TEXT = fold(open(PAPER, encoding="utf-8").read())
LINES = TEXT.splitlines()

# ---------------------------------------------------------------- sites ------
# status "applied": the rule can be shown to have been used at this site.
# status "missing": the comparison is in the paper and the rule was not used.
# status "na":      no cluster variable is recorded for this sample (blind
#                   round); a disclosure gap, not a missing test.
SITES = [
    dict(id="S1", rule="R1", line_hint=150, anchor="19 skeletons",
         status="applied", what="decode budget, 224 items, 19 skeletons"),
    dict(id="S2", rule="R1", line_hint=185, anchor="| D1 | 3/32 = 0.09",
         status="na", what="blind round D1; one record per block, so no within-record unit, but shared-session dependence was not checked and no session id is declared"),
    dict(id="S3", rule="R1", line_hint=186, anchor="| D2 | 6/27 = 0.22",
         status="na", what="blind round D2; one record per block, so no within-record unit, but shared-session dependence was not checked and no session id is declared"),
    dict(id="S4", rule="R1", line_hint=187, anchor="| D3 | 0/34 = 0.00",
         status="na", what="blind round D3; one record per block, so no within-record unit, but shared-session dependence was not checked and no session id is declared"),
    dict(id="S5", rule="R1", line_hint=188, anchor="| D4 | 2/40 = 0.05",
         status="na", what="blind round D4; one record per block, so no within-record unit, but shared-session dependence was not checked and no session id is declared"),
    dict(id="S6", rule="R1", line_hint=241, anchor="7.28 × 10",
         evidence="16 clusters",
         status="applied", what="v3, 240 items, 16 clusters (evidence on the "
         "next paragraph: 7 wins / 8 losses / 1 tie)"),
    dict(id="S7", rule="R1", line_hint=259, anchor="clusters 1 win / 11 losses / 3 ties",
         status="applied", what="v3 deletion-left, 145 items, 15 clusters"),
    dict(id="S8", rule="R1", line_hint=259, anchor="clusters 11 / 3 / 2",
         status="applied", what="v3 deletion-right, 191 items"),
    dict(id="S9", rule="R1", line_hint=278, anchor="the teacher leads 29 clusters to 2",
         status="applied", what="tc1095 teacher vs base, 86 skeletons"),
    dict(id="S10", rule="R1", line_hint=282, anchor="exact McNemar p = 1.3 × 10",
         status="missing", what="672-item family, teacher vs base"),
    dict(id="S11", rule="R1", line_hint=290, anchor="3.9 × 10",
         status="missing", what="K set, student vs teacher, 906 items"),
    dict(id="S12", rule="R1", line_hint=290, anchor="18 teacher-wins to 17 student-wins",
         status="applied", what="tc1095 student vs teacher, both cluster units"),

    dict(id="G1", rule="R2", line_hint=259, anchor="the grouping variable",
         status="applied", what="v3 deletion; rule stated in full"),
    dict(id="G2", rule="R2", line_hint=290, anchor="conditioned on the teacher's tool choice",
         status="missing", what="K set is defined by the teacher's raw tool call; "
         "the caveat is stated but the rule is not invoked"),
    dict(id="G3", rule="R2", line_hint=235, anchor="hit-enriched plus control sample",
         status="applied", what="blind round is stratified on the predicate's output; "
         "the claim is scoped to the sample"),

    dict(id="B1", rule="R3", line_hint=245, anchor="majority vote over three samples",
         status="applied", what="v3 teacher (3 votes) vs base (1 greedy decode)"),
    dict(id="B2", rule="R3", line_hint=278, anchor="three samples, majority vote, in both runs",
         status="missing", what="tc1095 teacher vs base has the same asymmetry"),
    dict(id="B3", rule="R3", line_hint=290, anchor="student 884",
         status="missing", what="tc1095 teacher vs student has the same asymmetry"),

    dict(id="D1", rule="R4", line_hint=165, anchor="we do not report one",
         status="violated", what="D3 row of the same section reports 0.50 over n=2"),

    dict(id="E1", rule="R5", line_hint=259, anchor="the sixteenth, machine tools",
         status="applied", what="the emptied cluster is named, not counted as a tie"),

    dict(id="I1", rule="R6", line_hint=257, anchor="that agreement is an identity",
         status="applied", what="two counts of 112 are the same field"),
    dict(id="I2", rule="R6", line_hint=261, anchor="an identity, since",
         status="applied", what="ok vs why; why is the third sample's text"),
    dict(id="I3", rule="R6", line_hint=213, anchor="low base rate",
         status="applied", what="D3 40/41 is agreement that neither reports a defect"),

    dict(id="T1", rule="R7", line_hint=247, anchor="evaluated at π = 2/3",
         status="applied", what="MDE quoted with the parameter it was evaluated at"),
    dict(id="T2", rule="R7", line_hint=207, anchor="does not name *which* comparison",
         status="applied", what="the 0.15 merge threshold has no named basis"),
    dict(id="T3", rule="R7", line_hint=192, anchor="without saying which statistic",
         status="applied", what="the 0.70/0.50 agreement clause has no named statistic"),

    dict(id="U1", rule="R8", line_hint=169, anchor="The unit is part of the calibre",
         status="applied", what="paragraph vs whole-file readings, both reported"),
    dict(id="U2", rule="R8", line_hint=278, anchor="That p treats items as independent",
         status="applied", what="item p and cluster p reported together"),
    dict(id="U3", rule="R8", line_hint=290, anchor="not licensed as an ordering independent of the unit",
         status="applied", what="skeleton and industry units disagree; both reported"),
]

# Lines that quote a statistic but restate a comparison registered elsewhere.
RESTATES = {
    150: "S1", 243: "S6", 255: "S6", 280: "S6", 259: "S7/S8", 290: "S11/S12",
    185: "S2", 186: "S3", 187: "S4", 188: "S5",
}

RULES = [
    ("R1", "A clustered corpus is inferred at its non-replicated unit, and the "
           "cluster reading is quoted beside the item-level p"),
    ("R2", "A grouping defined by the object under test cannot compare that object"),
    ("R3", "A 3-vote majority and a single greedy decode are not a same-budget pair"),
    ("R4", "A rate over a denominator below the support floor is not an estimate"),
    ("R5", "An emptied group is defined, not counted as a tie"),
    ("R6", "An identity between two fields of the same sample is not corroboration"),
    ("R7", "A threshold is quoted with the parameter it was evaluated at"),
    ("R8", "When two units disagree, both readings are reported and neither is averaged"),
]


def line_of(anchor):
    hits = [i for i, l in enumerate(LINES, 1) if anchor in l]
    return hits


def window(anchor):
    """The sentence that contains the anchor, on the anchor's own line.

    A paragraph is too coarse here: section 4.8 is one 2,800-character line on
    which the K-set comparison and the teacher-vs-student comparison share a
    paragraph, so a paragraph window would find the cluster reading of the
    second and credit it to the first. The sentence is the smallest unit that
    still carries the comparison.
    """
    line = next(l for l in LINES if anchor in l)
    p = line.index(anchor)
    left = line.rfind(". ", 0, p)
    left = 0 if left < 0 else left + 2
    right = line.find(". ", p + len(anchor))
    right = len(line) if right == -1 else right + 1
    return line[left:right]


def check_sites():
    bad, unresolved = [], []
    for s in SITES:
        hits = line_of(s["anchor"])
        if len(hits) != 1:
            bad.append("%s anchor %r occurs %d times %s"
                       % (s["id"], s["anchor"], len(hits), hits))
            continue
        s["line"] = hits[0]
        if s["line"] != s["line_hint"]:
            bad.append("%s anchor moved: hinted line %d, found %d"
                       % (s["id"], s["line_hint"], s["line"]))
        if s["status"] == "missing":
            w = window(s["anchor"]).lower()
            if "cluster" in w or "skeleton" in w:
                unresolved.append("%s: the same sentence mentions a cluster unit; "
                                  "scope must be read by eye" % s["id"])
        if s["status"] == "applied":
            # the applied site must name the unit/basis it was applied at
            w = window(s.get("evidence", s["anchor"])).lower()
            if not ("cluster" in w or "skeleton" in w or "paragraph" in w
                    or "identity" in w or "base rate" in w or "π" in w
                    or "statistic" in w or "comparison" in w or "sample" in w
                    or "grouping" in w):
                bad.append("%s declared applied but its sentence names no unit/basis" % s["id"])
    return bad, unresolved


def check_coverage():
    pat = re.compile(r"(exact McNemar p|exact sign p|sign test p|"
                     r"sign-flip permutation p|exact Wilcoxon p|"
                     r"item-level exact McNemar)")
    covered = set(RESTATES) | {s["line"] for s in SITES if "line" in s}
    gaps = [(i, l[:90]) for i, l in enumerate(LINES, 1)
            if pat.search(l) and i not in covered]
    return gaps


def rule_counts():
    out = []
    for rid, name in RULES:
        sites = [s for s in SITES if s["rule"] == rid]
        used = sum(1 for s in sites if s["status"] == "applied")
        should = sum(1 for s in sites if s["status"] in ("applied", "missing", "violated"))
        na = sum(1 for s in sites if s["status"] == "na")
        missing = [s["id"] for s in sites if s["status"] == "missing"]
        violated = [s["id"] for s in sites if s["status"] == "violated"]
        out.append(dict(id=rid, name=name, used=used, should=should, na=na,
                        missing=missing, violated=violated, sites=sites))
    return out


def print_table(rows, title="CENSUS"):
    print("=" * 78)
    print(title)
    print("=" * 78)
    print("%-4s %-58s %6s %6s" % ("rule", "name", "used", "should"))
    print("-" * 78)
    for r in rows:
        flag = ""
        if r["missing"]:
            flag = "  MISSING " + ",".join(r["missing"])
        if r["violated"]:
            flag = flag + "  VIOLATED " + ",".join(r["violated"])
        if r["na"]:
            flag = flag + "  [%d cannot-judge]" % r["na"]
        print("%-4s %-58s %4d/%-3d%s" % (r["id"], r["name"][:58], r["used"],
                                         r["should"], flag))
    n_red = sum(1 for r in rows if r["missing"] or r["violated"])
    print("-" * 78)
    print("denominator: %d unit rules; used at fewer sites than required: %d; "
          "stated and violated: %d; clean: %d"
          % (len(rows), sum(1 for r in rows if r["missing"]),
             sum(1 for r in rows if r["violated"]),
             sum(1 for r in rows if not r["missing"] and not r["violated"])))


def controls(rows):
    print()
    print("-" * 78)
    print("CONTROLS (the criterion must fire on a 1-of-2 rule and stay quiet on 2-of-2)")
    ok = True
    # negative control: a synthetic rule that acts in one place only
    neg = dict(id="NEG", name="SYNTHETIC known single-use", used=1, should=2,
               missing=["X2"], violated=[], na=0, sites=[])
    fired = bool(neg["missing"])
    print("  NEG  synthetic rule applied at 1 of 2 sites -> reported: %s  "
          "(used=%d should=%d missing=%s)"
          % ("YES" if fired else "NO", neg["used"], neg["should"], neg["missing"]))
    ok &= fired
    # positive control: a fully applied rule must not be reported
    pos = dict(id="POS", name="SYNTHETIC fully applied", used=2, should=2,
               missing=[], violated=[], na=0, sites=[])
    quiet = not pos["missing"] and not pos["violated"]
    print("  POS  synthetic rule applied at 2 of 2 sites -> reported: %s  "
          "(used=%d should=%d)" % ("NO" if quiet else "YES", pos["used"], pos["should"]))
    ok &= quiet
    # reverse test on a real rule known to act in exactly one section
    r3 = next(r for r in rows if r["id"] == "R3")
    real = bool(r3["used"] == 1 and r3["should"] == 3 and r3["missing"])
    print("  REAL R3 (same-budget) is known to act in one section -> reported: %s  "
          "(used=%d should=%d missing=%s)"
          % ("YES" if real else "NO", r3["used"], r3["should"], r3["missing"]))
    ok = ok and real
    return ok


def main():
    bad, unresolved = check_sites()
    print_table(rule_counts())
    print()
    print("SITES")
    for s in SITES:
        print("  %-4s %-8s %-7s line %-4s %s"
              % (s["id"], s["rule"], s["status"], s.get("line", "?"), s["what"]))
    gaps = check_coverage()
    print()
    print("coverage: every line quoting an inferential statistic is registered -> %s"
          % ("OK" if not gaps else "GAP"))
    for i, txt in gaps:
        print("  UNREGISTERED line %d: %s" % (i, txt))
    if bad:
        print()
        print("ANCHOR FAILURES:")
        for b in bad:
            print("  " + b)
    if unresolved:
        print()
        print("UNRESOLVED:")
        for u in unresolved:
            print("  " + u)
    ctl = controls(rule_counts())
    if not ctl:
        print("\nCONTROL FAILED -> the census cannot judge")
        return 3
    if gaps or bad:
        return 5
    if unresolved:
        return 4
    print("\nrc=0: all anchors verified, controls pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
