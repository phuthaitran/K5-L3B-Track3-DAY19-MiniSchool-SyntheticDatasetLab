"""Deterministic two-jug puzzle environment.

Task outputs are JSON-serializable. A solver returns a sequence of action IDs;
the verifier can replay that sequence with :func:`step` and check the goal.
"""

from __future__ import annotations

import random
from typing import Any


ACTION_IDS = (
    "fill_a",
    "fill_b",
    "empty_a",
    "empty_b",
    "pour_a_to_b",
    "pour_b_to_a",
)


def reset(seed: int) -> dict[str, Any]:
    """Create a repeatable, solvable puzzle for ``seed``.

    The target must be measured in jug A, and is selected so it is not simply
    a full jug. Reachability is guaranteed by choosing a target divisible by
    gcd(capacity_a, capacity_b).
    """
    rng = random.Random(seed)
    while True:
        capacity_a = rng.randint(4, 9)
        capacity_b = rng.randint(5, 10)
        if capacity_a == capacity_b:
            continue
        divisor = _gcd(capacity_a, capacity_b)
        candidates = [
            amount
            for amount in range(1, capacity_a)
            if amount % divisor == 0
        ]
        if candidates:
            break
    target = rng.choice(candidates)
    task_id = f"jug-{seed}"
    return {
        "id": task_id,
        "seed": seed,
        "prompt": (
            f"You have two unmarked jugs: jug A holds {capacity_a} liters and "
            f"jug B holds {capacity_b} liters. Starting with both empty, "
            f"measure exactly {target} liters in jug A. You may only fill a "
            "jug completely, empty a jug completely, or pour from one jug "
            "to the other until the source is empty or the destination is "
            "full. Return a comma-separated action sequence using only: "
            + ", ".join(ACTION_IDS)
            + ". Put it on one line as ANSWER: action,action,..."
        ),
        "meta": {
            "capacity_a": capacity_a,
            "capacity_b": capacity_b,
            "target": target,
        },
        "initial_state": {"a": 0, "b": 0},
        "actions": list(ACTION_IDS),
    }


def step(
    task: dict[str, Any], state: dict[str, int], action: str
) -> dict[str, int]:
    """Apply one legal action and return a new state.

    Raises ``ValueError`` for unknown actions and ``KeyError`` for malformed
    task metadata. The input state is not mutated.
    """
    a, b = state["a"], state["b"]
    cap_a = task["meta"]["capacity_a"]
    cap_b = task["meta"]["capacity_b"]
    if not (0 <= a <= cap_a and 0 <= b <= cap_b):
        raise ValueError("state volume is outside jug capacity")

    if action == "fill_a":
        a = cap_a
    elif action == "fill_b":
        b = cap_b
    elif action == "empty_a":
        a = 0
    elif action == "empty_b":
        b = 0
    elif action == "pour_a_to_b":
        moved = min(a, cap_b - b)
        a, b = a - moved, b + moved
    elif action == "pour_b_to_a":
        moved = min(b, cap_a - a)
        a, b = a + moved, b - moved
    else:
        raise ValueError(f"unknown action: {action!r}")
    return {"a": a, "b": b}


def is_goal(task: dict[str, Any], state: dict[str, int]) -> bool:
    """Return whether jug A contains exactly the requested target amount."""
    return state["a"] == task["meta"]["target"]


def task_key(task: dict[str, Any]) -> tuple[int, int, int]:
    """Return the seed-independent identity used to deduplicate equivalent tasks.

    Different seeds can produce the same puzzle. Dataset scripts should dedupe
    on this tuple (capacities and target), not on ``task['id']`` or ``seed``.
    """
    meta = task["meta"]
    return (meta["capacity_a"], meta["capacity_b"], meta["target"])


def _gcd(left: int, right: int) -> int:
    while right:
        left, right = right, left % right
    return left
