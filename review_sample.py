"""Build a manual-review sheet from scored runs, and score it once filled in.

1) Sample (deterministic, seed 19): N random PASS runs + every verifier FAIL run
   (api_error runs are skipped: there is no model output to judge).

       python review_sample.py sample --in data/scored.jsonl --out data/manual_review.csv

   The CSV has empty ``human_pass`` (write 1 or 0) and ``human_note`` columns.
   ``auto_note`` pre-classifies FAIL rows (e.g. truncated output for no_answer).

2) After filling ``human_pass``, compute verifier/human agreement:

       python review_sample.py score --csv data/manual_review.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
from collections import Counter

from env import reset
from reference import solve

SAMPLE_SEED = 19
FIELDS = [
    "review_id", "task_id", "seed", "run", "capacity_a", "capacity_b", "target",
    "verifier_pass", "verifier_code", "verifier_reason", "actions", "final_state",
    "reference_len", "auto_note", "output", "human_pass", "human_note",
]

_STRICT = re.compile(r"^\s*ANSWER:")
_LOOSE = re.compile(r"answer\s*[:：]", re.IGNORECASE)
_TERMINAL = (".", "!", "?", ")", "`", "*", "]")


def classify_no_answer(output: str) -> str:
    """Explain why an output has no strict ``ANSWER:`` line."""
    loose = [line for line in output.splitlines() if _LOOSE.search(line)]
    if loose:
        return f"format_variant: answer-like line not accepted: {loose[-1].strip()[:80]!r}"
    if not output.rstrip().endswith(_TERMINAL):
        return "truncated: ends mid-sentence, no answer-like line anywhere"
    return "no_answer_line: output ends normally but never gives an answer"


def auto_note(record: dict) -> str:
    output = record.get("output") or ""
    code = record["code"]
    if code == "no_answer":
        return classify_no_answer(output)
    if code == "unknown_action":
        return "check: typo/truncated action name vs. real invalid move"
    if code == "wrong_final_state":
        return "check: does the prose reach the target while ANSWER line does not?"
    if code == "pass" and record.get("noop_steps"):
        return f"pass with {record['noop_steps']} no-op step(s)"
    return ""


def load(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def cmd_sample(args: argparse.Namespace) -> None:
    records = [r for r in load(args.inp) if r.get("code") != "api_error"]
    passes = [r for r in records if r["pass"]]
    fails = [r for r in records if not r["pass"]]
    rng = random.Random(SAMPLE_SEED)
    picked = rng.sample(passes, min(args.n_pass, len(passes))) + fails
    picked.sort(key=lambda r: (r["seed"], r["run"]))

    with open(args.out, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        for i, r in enumerate(picked, 1):
            task = reset(r["seed"])
            meta = task["meta"]
            writer.writerow({
                "review_id": i, "task_id": r["task_id"], "seed": r["seed"], "run": r["run"],
                "capacity_a": meta["capacity_a"], "capacity_b": meta["capacity_b"],
                "target": meta["target"], "verifier_pass": int(r["pass"]),
                "verifier_code": r["code"], "verifier_reason": r["reason"],
                "actions": ",".join(r.get("actions") or []),
                "final_state": json.dumps(r.get("final_state")) if r.get("final_state") else "",
                "reference_len": len(solve(task)), "auto_note": auto_note(r),
                "output": r.get("output") or "", "human_pass": "", "human_note": "",
            })

    no_answer = Counter(
        classify_no_answer(r.get("output") or "").split(":")[0]
        for r in records if r["code"] == "no_answer"
    )
    loose_elsewhere = sum(
        1 for r in records
        if r["code"] != "no_answer"
        and any(_LOOSE.search(l) and not _STRICT.match(l) for l in (r.get("output") or "").splitlines())
    )
    print(json.dumps({
        "evaluated_runs": len(records), "pass_runs": len(passes), "fail_runs": len(fails),
        "sampled_pass": min(args.n_pass, len(passes)), "sampled_fail": len(fails),
        "rows_written": len(picked), "out": args.out, "sample_seed": SAMPLE_SEED,
        "no_answer_classes": dict(no_answer),
        "other_runs_with_nonstrict_answer_lines": loose_elsewhere,
    }, indent=2, ensure_ascii=False))


def cmd_score(args: argparse.Namespace) -> None:
    with open(args.csv, encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    done = [r for r in rows if r["human_pass"].strip() in {"0", "1"}]
    if not done:
        sys.exit("no row has human_pass filled with 0 or 1")
    agree = [r for r in done if r["human_pass"].strip() == r["verifier_pass"]]
    disagree = [r for r in done if r not in agree]
    by_kind = Counter(
        ("verifier PASS, human FAIL" if r["verifier_pass"] == "1" else "verifier FAIL, human PASS")
        for r in disagree
    )
    print(json.dumps({
        "reviewed": len(done), "of_rows": len(rows), "agree": len(agree),
        "agreement": round(len(agree) / len(done), 3), "disagreements": dict(by_kind),
        "disagreement_ids": [
            f"{r['task_id']} run {r['run']} ({r['verifier_code']}): {r['human_note']}"
            for r in disagree
        ],
    }, indent=2, ensure_ascii=False))


def main() -> None:
    # Windows consoles default to cp1252; notes may contain Vietnamese.
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sample")
    p.add_argument("--in", dest="inp", default="data/scored.jsonl")
    p.add_argument("--out", default="data/manual_review.csv")
    p.add_argument("--n-pass", type=int, default=20)
    p.set_defaults(func=cmd_sample)
    s = sub.add_parser("score")
    s.add_argument("--csv", default="data/manual_review.csv")
    s.set_defaults(func=cmd_score)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
