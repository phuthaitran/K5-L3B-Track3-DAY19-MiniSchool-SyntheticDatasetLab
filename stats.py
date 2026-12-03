"""Compute reproducible funnel statistics and sample rejected records.

Usage:
    python stats.py --in data/raw.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from filter import dedup_key, task_group_key


def compute_stats(in_path: Path, sample_limit: int = 5) -> dict[str, Any]:
    """Count funnel metrics from a scored JSONL file."""
    total_runs = 0
    pass_runs = 0
    fail_runs = 0
    api_error_runs = 0
    unique_pass_keys: set[tuple[Any, ...]] = set()
    task_outcomes: dict[str, list[bool]] = defaultdict(list)
    all_task_keys: set[str] = set()
    code_counts: Counter[str] = Counter()
    rejected_samples: list[dict[str, Any]] = []
    seen_rejected_codes: set[str] = set()

    with in_path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            total_runs += 1
            passed = bool(record.get("pass"))
            code = str(record.get("code") or ("pass" if passed else "fail"))
            code_counts[code] += 1

            task_key = str(task_group_key(record))
            all_task_keys.add(task_key)

            # API failures are missing model outputs, not verifier FAILs.
            # Keep them in the overall funnel but exclude them from task
            # outcome distributions and rejected examples.
            if code == "api_error":
                api_error_runs += 1
                continue

            task_outcomes[task_key].append(passed)

            if passed:
                pass_runs += 1
                unique_pass_keys.add(dedup_key(record))
            else:
                fail_runs += 1
                if len(rejected_samples) < sample_limit and code not in seen_rejected_codes:
                    seen_rejected_codes.add(code)
                    rejected_samples.append(
                        {
                            "task_id": record.get("task_id"),
                            "seed": record.get("seed"),
                            "run": record.get("run"),
                            "code": code,
                            "reason": record.get("reason"),
                            "output_preview": str(record.get("output", ""))[:160],
                        }
                    )

    tasks_total = len(all_task_keys)
    tasks_with_evaluated_runs = len(task_outcomes)
    tasks_all_pass = sum(1 for outcomes in task_outcomes.values() if all(outcomes))
    tasks_all_fail = sum(1 for outcomes in task_outcomes.values() if not any(outcomes))
    tasks_mixed = tasks_with_evaluated_runs - tasks_all_pass - tasks_all_fail

    return {
        "total_runs": total_runs,
        "pass_runs": pass_runs,
        "fail_runs": fail_runs,
        "api_error_runs": api_error_runs,
        "verifier_fail_runs": fail_runs,
        "model_evaluated_runs": total_runs - api_error_runs,
        # pass_rate counts API errors in the denominator; pass_rate_evaluated
        # only counts runs where the model actually answered.
        "pass_rate": round(pass_runs / total_runs, 4) if total_runs else 0.0,
        "pass_rate_evaluated": (
            round(pass_runs / (total_runs - api_error_runs), 4)
            if total_runs - api_error_runs
            else 0.0
        ),
        "kept_after_dedup": len(unique_pass_keys),
        "tasks_total": tasks_total,
        "tasks_with_evaluated_runs": tasks_with_evaluated_runs,
        "tasks_without_evaluated_runs": tasks_total - tasks_with_evaluated_runs,
        "tasks_all_pass": tasks_all_pass,
        "tasks_all_fail": tasks_all_fail,
        "tasks_mixed_pass_fail": tasks_mixed,
        "by_code": dict(sorted(code_counts.items())),
        "rejected_samples": rejected_samples,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compute dataset funnel statistics.")
    parser.add_argument("--in", dest="in_path", type=Path, default=Path("data/raw.jsonl"))
    parser.add_argument("--samples", type=int, default=5, help="Max rejected samples to show.")
    args = parser.parse_args(argv)

    if not args.in_path.exists():
        print(f"input file not found: {args.in_path}", file=sys.stderr)
        return 1

    stats = compute_stats(args.in_path, sample_limit=args.samples)
    print(json.dumps(stats, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
