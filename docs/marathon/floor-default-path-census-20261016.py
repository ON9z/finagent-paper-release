"""Default entry, no flags.  Per package: GOOD rc, then 1 fact removed -> rc + any
floor-ish line.  Nothing is written to disk; tuple registries are rebound in memory.

Measured 2026-10-16 16:34-16:47 (12 pkgs): durability 0 / medicine 1 / environment 0 /
assessment 2 / psychology 0 / race-tactics 0 / recovery 0 / gear 2 / strength 2 /
biomechanics 2 / load-monitor 2 / periodization 2   (every RESTORED run = rc 0)

Added 17:2x, measured then: individual 2 / nutrition 2   -> 14 pkgs measured in total.
Of those 14, the DEFAULT entry reaches the floor for 8; coach is NOT measured (see the
census md).  The first pass named individual/nutrition in its scope sentence without
measuring them -- the sentence was promising two rows the run never produced.

NOTE: measurement script only -- NOT a guard / hook / alarm.  It sets NO exit-code
semantics: read the printed verdict lines, NOT rc (this script always exits 0).
Run with python -X utf8  (package output contains CJK).

INTERPRETER: every rc in this file's docstring and in the companion census md was measured
with `python -X utf8` as resolved on PATH = Python 3.14.6
(C:/Users/<USER>/AppData/Local/Python/pythoncore-3.14-64/python.exe);
corroborated by ext/*/__pycache__ = 39/39 cpython-314 at 2026-10-16 17:1x.
rc IS THE VERDICT OF THIS INTERPRETER, not a property of the package: the same unmodified
code has been seen to give rc=0 on 3.14 and rc=1 on 3.11, differing on the last
floating-point bit.  Name the interpreter whenever you quote an rc.

Usage
  python -X utf8 floor-default-path-census-20261016.py                # stage 1 (14 pkgs) + stage 2
  python -X utf8 floor-default-path-census-20261016.py --assess-only  # stage 2 only (~1 min)

Stage 2 answers the two-entry question for `assessment`: is the floor the SOLE cause of
the red, or is rc=2 over-determined by a second gate?  Method (same as stage 1, off-disk):
GOOD / BAD (pop the LAST fact) / BAD+FLOOROFF (patch FACTS_FLOOR to 1 in memory).
`--cov` is the flag that reaches the coverage-only entry; the default entry reaches the
same floor via run_suite -> check_coverage -> check_floors.
"""
import contextlib, importlib, io, os, re, sys, datetime
ROOT = r"C:/Users/<USER>\finagent\docs\marathon\ext"
PKGS = [("durability", "facts_durability", "run_durability"),
        ("medicine", "facts_medicine", "run_medicine"),
        ("environment", "facts_environment", "run_environment"),
        ("assessment", "facts_assess", "run_assess"),
        ("psychology", "facts_psychology", "run_psychology"),
        ("race-tactics", "facts_race_tactics", "run_race_tactics"),
        ("recovery", "facts_recovery", "run_recovery"),
        ("gear", "facts_gear", "run_gear"),
        ("strength", "facts_strength", "run_strength"),
        ("biomechanics", "facts_biomechanics", "run_biomechanics"),
        ("load-monitor", "facts_loadmon", "run_loadmon"),
        ("periodization", "facts_periodization", "run_periodization"),
        # added 2026-10-16 17:2x -- the two packages built on this line, which the
        # first pass named in the scope sentence but never measured.  Appended, so the
        # 12 rows above stay comparable with the 16:34/16:40/17:03 runs.
        ("individual", "facts_individual", "run_individual"),
        ("nutrition", "facts_nutrition", "run_nutrition")]
KW = re.compile(r"floor|\u4e0b\u754c|FLOOR")   # CJK escaped: this file stays pure ASCII


def call(entry, argv):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = entry(list(argv))
        return rc, buf.getvalue(), None
    except SystemExit as e:
        return (e.code if isinstance(e.code, int) else 1), buf.getvalue(), None
    except BaseException as e:
        return None, buf.getvalue(), f"{type(e).__name__}: {e}"


def stage1():
    print("stage 1 measured at", datetime.datetime.now().strftime("%H:%M:%S"), flush=True)
    for pkg, fmo, rmo in PKGS:
        d = os.path.join(ROOT, pkg)
        sys.path.insert(0, d)
        for m in (fmo, rmo):
            sys.modules.pop(m, None)
        F = importlib.import_module(fmo)
        RUN = importlib.import_module(rmo)
        rc_g, out_g, ex_g = call(RUN.main, [])
        print(f"\n{'=' * 76}\n[{pkg}]  default entry (no flags)\n{'=' * 76}", flush=True)
        print(f"  GOOD  rc={rc_g} exc={ex_g}", flush=True)
        if isinstance(F.FACTS, list):               # list: pop is fine
            saved = F.FACTS.pop()

            def undo():
                F.FACTS.append(saved)
            how = "list.pop"
        else:                                       # tuple: rebind the module attribute
            saved = F.FACTS
            F.FACTS = F.FACTS[:-1]

            def undo():
                setattr(F, "FACTS", saved)
            how = "tuple.rebind"
        n_bad = len(F.FACTS)
        rc_b, out_b, ex_b = call(RUN.main, [])
        flo = [l.strip() for l in out_b.splitlines() if KW.search(l)]
        print(f"  BAD   rc={rc_b} exc={ex_b}  ({how}, n={n_bad})", flush=True)
        for l in flo[:8]:
            print(f"      FL> {l[:150]}", flush=True)
        if not flo:
            print("      FL> (no floor-ish line at all)", flush=True)
        undo()
        rc_r, _, _ = call(RUN.main, [])
        print(f"  RESTORED rc={rc_r}", flush=True)
        sys.path.pop(0)
        for m in (fmo, rmo):
            sys.modules.pop(m, None)


def stage2_assess_overdetermined():
    """assessment only: default entry vs --cov.  Prints rc triples + the mechanism lines."""
    print("\n" + "=" * 76)
    print("stage 2 -- assessment: is the floor the SOLE cause, or is rc=2 over-determined?")
    print("measured at", datetime.datetime.now().strftime("%H:%M:%S"), flush=True)
    print("=" * 76, flush=True)
    sys.path.insert(0, os.path.join(ROOT, "assessment"))
    for m in ("facts_assess", "run_assess"):
        sys.modules.pop(m, None)
    F = importlib.import_module("facts_assess")
    RUN = importlib.import_module("run_assess")
    floor0 = RUN.FACTS_FLOOR

    def pick(out, pat):
        for l in out.splitlines():
            if re.search(pat, l):
                return l.strip()[:170]
        return "(no such line)"

    for argv, tag in (([], "default entry"), (["--cov"], "--cov")):
        rc_g, out_g, _ = call(RUN.main, argv)
        saved = F.FACTS.pop()
        removed = getattr(saved, "__name__", str(saved))
        rc_b, out_b, _ = call(RUN.main, argv)
        RUN.FACTS_FLOOR = 1
        rc_o, out_o, _ = call(RUN.main, argv)
        RUN.FACTS_FLOOR = floor0
        F.FACTS.append(saved)
        rc_r, _, _ = call(RUN.main, argv)
        if rc_b == 2 and rc_o == 0:
            verdict = ("floor IS the sole cause: with the constant off, rc goes back to 0"
                       " -> READ THE rc=0 AS 'floor load-bearing' (clean here)")
        elif rc_b == 2 and rc_o not in (0, None):
            verdict = (f"OVER-DETERMINED: rc stays {rc_o} with the constant off"
                       " -> the red does NOT belong to the floor alone")
        else:
            verdict = f"UNEXPECTED (BAD rc={rc_b}) -- investigate before quoting this row"
        # ⚠ 2026-10-31：`\[FAIL\]` 原来**直接写在 f-string 的表达式里** ⇒ Python ≤3.11
        #   直接 `SyntaxError: f-string expression part cannot include a backslash`
        #   （3.12+ 才允许）。即「在 3.14 下能跑、在 3.11 下 parse 不了」——
        #   而本仓的语法闸 `tests/test_staged_py_files_parse.py` 跑在 3.11 上 ⇒ 它一直是红的。
        #   ⇒ 把模式**提出来**，f-string 里只剩变量名 ⇒ 两个解释器都 parse 得了。
        _PAT_FAIL = r"\[FAIL\] FACTS"
        print(f"\n  [{tag}]  removed last fact = {removed}")
        print(f"    GOOD={rc_g}  BAD={rc_b}  BAD+FLOOROFF={rc_o}  RESTORED={rc_r}")
        print(f"    floor line in BAD? {'YES' if '[FAIL] FACTS' in out_b else 'no'}"
              f"   | still there with the constant off?"
              f" {'YES' if '[FAIL] FACTS' in out_o else 'NO'}")
        print(f"    GOOD        : {pick(out_g, r'^ *A14 ')}")
        print(f"    BAD         : {pick(out_b, _PAT_FAIL)}")
        print(f"    BAD+FLOOROFF: {pick(out_o, _PAT_FAIL)}")
        # ⚠ 2026-10-31：这两行原来把
        #   三条件全过 以转义写法直接写在 f-string 表达式里
        #   ⇒ 3.11 报 SyntaxError（反斜杠）。⇒ 同样提出来。
        _PAT_ALLPASS = "三条件全过"
        print(f"    BAD         : {pick(out_b, _PAT_ALLPASS)}")
        print(f"    BAD+FLOOROFF: {pick(out_o, _PAT_ALLPASS)}")
        print(f"    BAD+FLOOROFF: {pick(out_o, 'perturbation_real=False')}")
        print(f"    -> {verdict}")
    sys.path.pop(0)
    for m in ("facts_assess", "run_assess"):
        sys.modules.pop(m, None)


if __name__ == "__main__":
    if "--assess-only" not in sys.argv[1:]:
        stage1()
    stage2_assess_overdetermined()
    print("\n(measurement script: exits 0 regardless -- the verdict is the printed line)")
