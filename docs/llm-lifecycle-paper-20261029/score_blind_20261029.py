"""Score the blind labelling round against the predicate, per class.

Input  : a JSON file  {block_id: {"D1": v, "D2": v, "D3": v, "D4": v}}
         where v in {hit, clear, unjudged, na}. One entry per block in
         BLIND_SAMPLE_20261029.json.
Reference: BLIND_SAMPLE_20261029.json -> block_verdicts (the predicate's
         block-level value, frozen and hash-locked before labelling).

Reports, per class:
  * 4-way raw agreement over the blocks where either side is not `na`
  * hit-vs-rest Cohen kappa, or the words NOT COMPUTABLE when one side is
    constant (a kappa with a single category is undefined, not 0 and not 1)
  * the full disagreement list, so a class with a one-block control pool is
    reported as a list rather than dressed up as a coefficient

Exit codes: 0 = scored.  3 = cannot score (missing or malformed input).
A 3 is not a pass.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLE = HERE.parent.parent / "logs/tmp/_mc4/r2_d2_20261029/BLIND_SAMPLE_20261029.json"
CLASSES = ("D1", "D2", "D3", "D4")
VALUES = ("hit", "clear", "unjudged", "na")


def die(msg: str) -> None:
    print(f"[cannot score] {msg}")
    raise SystemExit(3)


def kappa_hit_vs_rest(pairs):
    """Cohen kappa on the binary split hit / not-hit. None when undefined."""
    n = len(pairs)
    if n == 0:
        return None
    a = [1 if p == "hit" else 0 for p, _ in pairs]
    b = [1 if l == "hit" else 0 for _, l in pairs]
    # A constant side makes kappa degenerate: it is exactly 0 whatever the
    # other side says, which reads like "no agreement" and is really "no
    # information". Refuse to print a number for it.
    if len(set(a)) == 1 or len(set(b)) == 1:
        return None
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    pa1, pb1 = sum(a) / n, sum(b) / n
    pe = pa1 * pb1 + (1 - pa1) * (1 - pb1)
    if pe in (0.0, 1.0):
        return None
    return (po - pe) / (1 - pe)


def row_to_label(rec, known: set[str]) -> tuple[str, dict]:
    """Normalise one coder record to (block_id, {class: value}).

    Accepts the flat shape ({"block_id": ..., "D1": ...}) and the nested one
    ({"block_id": ..., "verdicts": {...}}). Anything else is refused rather
    than guessed - a wrong guess here would silently score the wrong key.
    """
    if not isinstance(rec, dict):
        raise ValueError(f"record is {type(rec).__name__}, not an object")
    bid = None
    for key in ("block_id", "block", "file", "filename", "id", "name"):
        if key in rec and isinstance(rec[key], str):
            bid = Path(rec[key]).stem
            break
    if bid is None or bid not in known:
        raise ValueError(f"no recognisable block id in record keys {list(rec)[:8]}")
    for key in ("verdicts", "labels", "classes", "values"):
        if isinstance(rec.get(key), dict):
            return bid, rec[key]
    return bid, {c: rec[c] for c in CLASSES if c in rec}


def load_labels(path: Path, known: set[str]) -> dict:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() in (".jsonl", ".ndjson"):
        out = {}
        for i, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                bid, val = row_to_label(json.loads(line), known)
            except (json.JSONDecodeError, ValueError) as e:
                die(f"line {i} of {path.name}: {e}")
            out[bid] = val
        return out
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        die(f"labels are not valid JSON: {e}")
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        out = {}
        for i, rec in enumerate(data):
            try:
                bid, val = row_to_label(rec, known)
            except ValueError as e:
                die(f"record {i} of {path.name}: {e}")
            out[bid] = val
        return out
    die(f"labels must be an object, a list, or JSONL; got {type(data).__name__}")


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        die("usage: score_blind_20261029.py <labels.json | labels.jsonl>")
    try:
        sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
    except OSError as e:
        die(f"cannot read the locked sample {SAMPLE}: {e}")
    truth = sample["block_verdicts"]
    try:
        labels = load_labels(Path(argv[1]), set(truth))
    except OSError as e:
        die(f"cannot read labels {argv[1]}: {e}")

    missing = sorted(set(truth) - set(labels))
    extra = sorted(set(labels) - set(truth))
    if missing:
        die(f"{len(missing)} sampled block(s) have no label, first: {missing[:3]}")

    per_class = defaultdict(list)
    bad = []
    for block, verdict in truth.items():
        got = labels[block]
        for c in CLASSES:
            v = got.get(c)
            if v not in VALUES:
                bad.append((block, c, v))
                continue
            per_class[c].append((verdict[c], v))
    if bad:
        die(f"{len(bad)} label(s) not in {VALUES}, first: {bad[:3]}")

    print(f"blocks labelled: {len(labels)}" + (f"  (extra keys ignored: {len(extra)})" if extra else ""))
    for c in CLASSES:
        pairs = [(p, l) for p, l in per_class[c] if not (p == "na" and l == "na")]
        n = len(pairs)
        agree = sum(1 for p, l in pairs if p == l)
        rate = agree / n if n else float("nan")
        k = kappa_hit_vs_rest(pairs)
        print(f"\n== {c} ==")
        print(f"  compared       : {n}  (both-`na` dropped)")
        print(f"  raw agreement  : {agree}/{n} = {rate:.3f}" if n else "  raw agreement  : none")
        print(f"  kappa(hit/rest): {k:.3f}" if k is not None else "  kappa(hit/rest): NOT COMPUTABLE (one side constant - report the list, not a coefficient)")
        print(f"  predicate values: {dict(Counter(p for p, _ in pairs))}")
        print(f"  label values    : {dict(Counter(l for _, l in pairs))}")
        dis = [(p, l) for p, l in pairs if p != l]
        if dis:
            print(f"  disagreements   : {len(dis)} -> {dict(Counter(f'{p}->{l}' for p, l in dis))}")
        else:
            print("  disagreements   : 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
