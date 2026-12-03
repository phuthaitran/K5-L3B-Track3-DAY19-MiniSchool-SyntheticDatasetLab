"""Verifier for the two-jug environment.

``verify(task, output)`` reads a model's raw text output, extracts exactly one
``ANSWER:`` line, replays the actions with :func:`env.step` and checks that jug A
ends with exactly the target amount. It never trusts the model: every failure
mode (bad format, unknown action, exception, tampered task) returns FAIL with a
machine-readable ``code`` and a human-readable ``reason``.

v2 (after manual review of v1, 52/54 agreement): the sequence must stop as
soon as jug A first holds the target. Extra actions after that point (e.g.
``empty_b`` once A already has the target) are FAIL ``steps_after_goal``.

Re-score a JSONL file of model runs (each line needs ``seed`` and ``output``)::

    python verifier.py data/raw.jsonl --out data/scored.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any

from env import ACTION_IDS, reset, step

VERIFIER_VERSION = "v2"

# Hard limits. The longest shortest-solution over seeds 0..199 is 16 actions.
MAX_OUTPUT_CHARS = 20_000
MAX_ACTIONS = 40

_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_ANSWER_LINE = re.compile(r"^\s*ANSWER:(.*)$")


def _result(
    passed: bool, code: str, reason: str, **extra: Any
) -> dict[str, Any]:
    return {
        "pass": passed,
        "code": code,
        "reason": reason,
        "verifier_version": VERIFIER_VERSION,
        **extra,
    }


def _check_task(task: dict[str, Any]) -> str | None:
    """Return an error message if ``task`` differs from ``reset(task['seed'])``.

    The verifier rebuilds the task from its seed so a tampered ``meta`` (e.g. a
    changed target or capacity) cannot turn a wrong answer into a PASS.
    """
    try:
        canonical = reset(task["seed"])
    except (KeyError, TypeError) as exc:
        return f"task has no usable seed: {exc!r}"
    if task.get("meta") != canonical["meta"] or task.get(
        "initial_state"
    ) != canonical["initial_state"]:
        return "task meta/initial_state does not match reset(seed)"
    return None


def extract_answer(output: str) -> tuple[list[str] | None, str, str]:
    """Parse the single ``ANSWER:`` line.

    Returns ``(actions, code, reason)``; ``actions`` is ``None`` on failure.
    ``<think>...</think>`` blocks are removed first so reasoning drafts are not
    counted as answers.
    """
    visible = _THINK_BLOCK.sub("", output)
    answer_lines = [
        m.group(1)
        for line in visible.splitlines()
        if (m := _ANSWER_LINE.match(line))
    ]
    if not answer_lines:
        return None, "no_answer", "no line starting with 'ANSWER:'"
    if len(answer_lines) > 1:
        return (
            None,
            "multiple_answers",
            f"{len(answer_lines)} ANSWER lines; exactly one is allowed",
        )
    body = answer_lines[0].strip()
    if not body:
        return None, "empty_answer", "ANSWER line has no actions"
    actions = [token.strip() for token in body.split(",")]
    if any(not token for token in actions):
        return None, "bad_format", "empty item in comma-separated list"
    unknown = [token for token in actions if token not in ACTION_IDS]
    if unknown:
        return (
            None,
            "unknown_action",
            f"unknown action(s): {', '.join(repr(u) for u in unknown[:3])}",
        )
    if len(actions) > MAX_ACTIONS:
        return (
            None,
            "too_many_actions",
            f"{len(actions)} actions > limit {MAX_ACTIONS}",
        )
    return actions, "ok", "parsed"


def verify(task: dict[str, Any], output: Any) -> dict[str, Any]:
    """Return ``{"pass", "code", "reason", ...}`` for one model output."""
    task_error = _check_task(task)
    if task_error:
        return _result(False, "bad_task", task_error)
    if not isinstance(output, str) or not output.strip():
        return _result(False, "empty_output", "output is empty or not a string")
    if len(output) > MAX_OUTPUT_CHARS:
        return _result(
            False,
            "too_long",
            f"output has {len(output)} chars > limit {MAX_OUTPUT_CHARS}",
        )

    actions, code, reason = extract_answer(output)
    if actions is None:
        return _result(False, code, reason)

    canonical = reset(task["seed"])
    state = dict(canonical["initial_state"])
    target = canonical["meta"]["target"]
    noop_steps = 0
    first_goal_step: int | None = None  # 1-based index of first goal state
    try:
        for index, action in enumerate(actions, 1):
            new_state = step(canonical, state, action)
            if new_state == state:
                noop_steps += 1
            state = new_state
            if first_goal_step is None and state["a"] == target:
                first_goal_step = index
    except Exception as exc:  # any exception is a FAIL, never a PASS
        return _result(False, "replay_error", f"replay raised {exc!r}")

    steps_after_goal = (
        len(actions) - first_goal_step if first_goal_step is not None else 0
    )
    extra = {
        "actions": actions,
        "n_actions": len(actions),
        "noop_steps": noop_steps,
        "first_goal_step": first_goal_step,
        "steps_after_goal": steps_after_goal,
        "final_state": state,
    }
    if state["a"] != target:
        return _result(
            False,
            "wrong_final_state",
            f"jug A ends with {state['a']} L, target is {target} L",
            **extra,
        )
    if steps_after_goal:
        return _result(
            False,
            "steps_after_goal",
            f"jug A already holds {target} L after action {first_goal_step}; "
            f"{steps_after_goal} extra action(s) follow",
            **extra,
        )
    return _result(
        True,
        "pass",
        f"jug A ends with {target} L after {len(actions)} actions",
        **extra,
    )


def _rescore(path: str, output_path: str | None = None) -> None:
    """Score every JSONL record, optionally writing UTF-8 JSONL to a file."""
    counts: dict[str, int] = {}
    source = open(path, encoding="utf-8")
    destination = open(output_path, "w", encoding="utf-8", newline="\n") if output_path else None
    try:
        for line in source:
            if not line.strip():
                continue
            record = json.loads(line)
            # An API failure has no model output to rescore. Preserve it so a
            # re-score does not turn the original ``api_error`` into a parser
            # error such as ``empty_output``.
            if record.get("code") == "api_error" and not record.get("output"):
                result_code = "api_error"
            else:
                result = verify(reset(record["seed"]), record.get("output"))
                record.update(result)
                result_code = result["code"]
            counts[result_code] = counts.get(result_code, 0) + 1
            line_out = json.dumps(record, ensure_ascii=False)
            if destination:
                destination.write(line_out + "\n")
            else:
                print(line_out)
    finally:
        source.close()
        if destination:
            destination.close()
    total = sum(counts.values())
    summary = {"total": total, "pass": counts.get("pass", 0), "by_code": counts}
    print(json.dumps(summary, sort_keys=True), file=sys.stderr)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rescore JSONL model runs.")
    parser.add_argument("input", help="Input JSONL file.")
    parser.add_argument("--out", help="UTF-8 output JSONL path (recommended on PowerShell).")
    args = parser.parse_args()
    _rescore(args.input, args.out)
