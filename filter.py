"""Filter and deduplicate scored two-jug runs into accepted and rejected JSONL files.

Usage:
    python filter.py --in data/raw.jsonl --accepted data/accepted.jsonl --rejected data/rejected.jsonl --errors data/api_errors.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from contextlib import nullcontext
from pathlib import Path
from typing import Any

from env import reset


def dedup_key(record: dict[str, Any]) -> tuple[Any, ...]:
    """Return a canonical key using semantic task identity, not only seed."""
    task_key = record.get("task_key")
    if task_key is None and record.get("seed") is not None:
        meta = reset(int(record["seed"]))["meta"]
        task_key = (meta["capacity_a"], meta["capacity_b"], meta["target"])
    elif isinstance(task_key, list):
        task_key = tuple(task_key)
    elif isinstance(task_key, dict):
        task_key = (
            task_key.get("capacity_a"),
            task_key.get("capacity_b"),
            task_key.get("target"),
        )
    if task_key is None:
        task_key = record.get("task_id")
    actions = record.get("actions")
    if isinstance(actions, list):
        return (task_key, tuple(actions))
    return (task_key, (record.get("output") or "").strip())


def task_group_key(record: dict[str, Any]) -> Any:
    """Return semantic task identity for statistics grouping."""
    key = dedup_key({**record, "actions": []})[0]
    return key


def filter_runs(
    in_path: Path,
    accepted_path: Path,
    rejected_path: Path,
    errors_path: Path | None = None,
) -> dict[str, int]:
    """Split runs, keeping API failures separate from verifier rejections."""
    accepted_path.parent.mkdir(parents=True, exist_ok=True)
    rejected_path.parent.mkdir(parents=True, exist_ok=True)
    if errors_path:
        errors_path.parent.mkdir(parents=True, exist_ok=True)

    seen_pass: set[tuple[Any, ...]] = set()
    total = 0
    raw_pass = 0
    kept = 0
    duplicates = 0
    failed = 0
    api_errors = 0

    with (
        in_path.open(encoding="utf-8") as src,
        accepted_path.open("w", encoding="utf-8") as acc_out,
        rejected_path.open("w", encoding="utf-8") as rej_out,
        (errors_path.open("w", encoding="utf-8") if errors_path else nullcontext()) as err_out,
    ):
        for line in src:
            if not line.strip():
                continue
            record = json.loads(line)
            total += 1

            if not record.get("pass"):
                if record.get("code") == "api_error":
                    api_errors += 1
                    err_out.write(json.dumps(record, ensure_ascii=False) + "\n")
                    continue
                failed += 1
                rej_out.write(json.dumps(record, ensure_ascii=False) + "\n")
                continue

            raw_pass += 1
            key = dedup_key(record)
            if key in seen_pass:
                duplicates += 1
                dup_record = dict(record)
                dup_record["filter_status"] = "duplicate_pass"
                dup_record["filter_reason"] = "duplicate action sequence for same task"
                rej_out.write(json.dumps(dup_record, ensure_ascii=False) + "\n")
                continue

            seen_pass.add(key)
            kept += 1
            acc_out.write(json.dumps(record, ensure_ascii=False) + "\n")

    return {
        "total": total,
        "raw_pass": raw_pass,
        "kept_after_dedup": kept,
        "duplicates_removed": duplicates,
        "failed": failed,
        "api_errors": api_errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Filter scored JSONL runs into accepted (deduped) and rejected."
    )
    parser.add_argument("--in", dest="in_path", type=Path, default=Path("data/raw.jsonl"))
    parser.add_argument("--accepted", type=Path, default=Path("data/accepted.jsonl"))
    parser.add_argument("--rejected", type=Path, default=Path("data/rejected.jsonl"))
    parser.add_argument("--errors", type=Path, default=Path("data/api_errors.jsonl"))
    args = parser.parse_args(argv)

    if not args.in_path.exists():
        print(f"input file not found: {args.in_path}", file=sys.stderr)
        return 1

    summary = filter_runs(args.in_path, args.accepted, args.rejected, args.errors)
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
