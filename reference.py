"""Breadth-first reference solver for the two-jug environment."""

from __future__ import annotations

from collections import deque
from typing import Any

from env import ACTION_IDS, is_goal, reset, step


def solve(task: dict[str, Any]) -> list[str]:
    """Return a shortest action sequence that reaches the task goal.

    Raises ``ValueError`` if no solution exists. BFS explores the finite state
    space of jug volumes and records predecessors instead of full paths.
    """
    start = task["initial_state"]
    start_key = (start["a"], start["b"])
    queue = deque([start_key])
    previous: dict[tuple[int, int], tuple[tuple[int, int], str] | None] = {
        start_key: None
    }
    goal_key: tuple[int, int] | None = None
    while queue:
        current = queue.popleft()
        state = {"a": current[0], "b": current[1]}
        if is_goal(task, state):
            goal_key = current
            break
        for action in ACTION_IDS:
            next_state = step(task, state, action)
            next_key = (next_state["a"], next_state["b"])
            if next_key not in previous:
                previous[next_key] = (current, action)
                queue.append(next_key)
    if goal_key is None:
        raise ValueError(f"task {task.get('id')} has no solution")

    actions: list[str] = []
    cursor = goal_key
    while previous[cursor] is not None:
        parent, action = previous[cursor]  # type: ignore[misc]
        actions.append(action)
        cursor = parent
    actions.reverse()
    return actions


def replay(task: dict[str, Any], actions: list[str]) -> dict[str, int]:
    """Replay a solution sequence and return its final state."""
    state = dict(task["initial_state"])
    for action in actions:
        state = step(task, state, action)
    return state


def audit_seeds(count: int = 50) -> dict[str, int]:
    """Solve and replay seeds ``0..count-1``; return compact audit counts."""
    solved = 0
    total_actions = 0
    for seed in range(count):
        task = reset(seed)
        actions = solve(task)
        final_state = replay(task, actions)
        if final_state["a"] != task["meta"]["target"]:
            raise AssertionError(f"reference solution failed for seed {seed}")
        solved += 1
        total_actions += len(actions)
    return {"seeds_checked": count, "solved": solved, "total_actions": total_actions}


if __name__ == "__main__":
    import json

    print(json.dumps(audit_seeds(), sort_keys=True))
