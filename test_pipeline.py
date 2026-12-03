"""Integration tests for generate.py, filter.py, and stats.py."""

from __future__ import annotations

import json
from pathlib import Path

import generate
from env import reset
from filter import filter_runs
from reference import solve
from stats import compute_stats


def test_end_to_end_pipeline(tmp_path: Path, monkeypatch) -> None:
    def fake_call(
        base_url: str,
        api_key: str,
        model: str,
        prompt: str,
        temperature: float,
        seed: int,
        max_tokens: int,
        timeout: float,
    ) -> str:
        task_seed = seed // 1000
        run_idx = seed % 1000
        task = reset(task_seed)
        if run_idx in (0, 1):
            return "ANSWER: " + ",".join(solve(task))
        if run_idx == 2:
            return "ANSWER: fill_a"
        return "No answer tag here"

    monkeypatch.setattr(generate, "call_chat_completion", fake_call)

    raw_path = tmp_path / "raw.jsonl"
    acc_path = tmp_path / "accepted.jsonl"
    rej_path = tmp_path / "rejected.jsonl"

    summary = generate.generate_dataset(
        seeds=[0, 1, 2],
        runs=4,
        model="fake-model",
        temp=0.7,
        base_url="http://localhost:11434/v1",
        api_key="",
        out_path=raw_path,
    )
    assert summary == {"total": 12, "pass": 6, "api_errors": 0}

    filter_summary = filter_runs(raw_path, acc_path, rej_path)
    assert filter_summary == {
        "total": 12,
        "raw_pass": 6,
        "kept_after_dedup": 3,
        "duplicates_removed": 3,
        "failed": 6,
        "api_errors": 0,
    }

    stats = compute_stats(raw_path)
    assert stats["total_runs"] == 12
    assert stats["pass_runs"] == 6
    assert stats["kept_after_dedup"] == 3
    assert stats["tasks_total"] == 3
    assert stats["tasks_mixed_pass_fail"] == 3
    assert stats["tasks_all_pass"] == 0
    assert stats["tasks_all_fail"] == 0

    accepted_lines = [json.loads(line) for line in acc_path.read_text(encoding="utf-8").splitlines()]
    assert len(accepted_lines) == 3
    assert all(rec["pass"] for rec in accepted_lines)
