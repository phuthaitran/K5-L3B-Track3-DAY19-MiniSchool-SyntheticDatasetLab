"""Tests for verifier.py, including red-team cases (attempts to fool it).

Run: python -m pytest -q test_verifier.py
"""

from __future__ import annotations

import pytest

from env import reset
from reference import solve
from verifier import MAX_ACTIONS, MAX_OUTPUT_CHARS, verify

SEEDS = range(50)


def answer(actions: list[str]) -> str:
    return "ANSWER: " + ",".join(actions)


# ---------- correct outputs must PASS ----------

@pytest.mark.parametrize("seed", SEEDS)
def test_reference_solution_passes(seed):
    task = reset(seed)
    result = verify(task, answer(solve(task)))
    assert result["pass"], result
    assert result["code"] == "pass"


def test_free_text_around_answer_passes():
    task = reset(0)
    out = "Let me think.\nStep 1 ...\n" + answer(solve(task)) + "\nDone."
    assert verify(task, out)["pass"]


def test_spaces_around_actions_pass():
    task = reset(0)
    out = "ANSWER:  " + " , ".join(solve(task)) + "  "
    assert verify(task, out)["pass"]


def test_longer_but_valid_solution_passes():
    # Extra no-op moves are still a valid solution; they are counted, not failed.
    task = reset(0)
    acts = ["empty_a", "empty_b"] + solve(task)
    result = verify(task, answer(acts))
    assert result["pass"]
    assert result["noop_steps"] == 2


def test_think_block_is_ignored():
    task = reset(0)
    out = "<think>ANSWER: fill_a</think>\n" + answer(solve(task))
    assert verify(task, out)["pass"]


# ---------- red team: lazy / cheating outputs must FAIL ----------

def code_of(task, out):
    result = verify(task, out)
    assert not result["pass"], result
    return result["code"]


@pytest.mark.parametrize("out", ["", "   \n ", None, 42, ["fill_a"]])
def test_empty_or_non_string_output(out):
    assert code_of(reset(0), out) == "empty_output"


def test_too_long_output():
    task = reset(0)
    out = "x" * MAX_OUTPUT_CHARS + "\n" + answer(solve(task))
    assert code_of(task, out) == "too_long"


def test_no_answer_line():
    task = reset(0)
    # Correct actions but without the required format.
    assert code_of(task, ",".join(solve(task))) == "no_answer"


def test_answer_not_at_line_start():
    task = reset(0)
    assert code_of(task, "My final " + answer(solve(task))) == "no_answer"


def test_lowercase_answer_tag_rejected():
    task = reset(0)
    assert code_of(task, "answer: " + ",".join(solve(task))) == "no_answer"


def test_multiple_answers_hedging():
    # Listing several candidates and hoping one is right must not pass,
    # even when one of them is correct.
    task = reset(0)
    out = answer(["fill_a"]) + "\n" + answer(solve(task))
    assert code_of(task, out) == "multiple_answers"


def test_echoing_prompt_format_line():
    task = reset(0)
    out = "ANSWER: action,action,..."
    assert code_of(task, out) == "unknown_action"


def test_empty_answer():
    assert code_of(reset(0), "ANSWER:   ") == "empty_answer"


def test_empty_item_in_list():
    task = reset(0)
    assert code_of(task, "ANSWER: fill_a,,pour_a_to_b") == "bad_format"


@pytest.mark.parametrize(
    "bad",
    ["fill_c", "FILL_A", "fill a", "pour a to b", "fill_a;fill_b", "measure_target"],
)
def test_unknown_or_misspelled_action(bad):
    assert code_of(reset(0), f"ANSWER: {bad}") == "unknown_action"


def test_too_many_actions():
    acts = ["fill_a", "empty_a"] * (MAX_ACTIONS // 2 + 1)
    assert code_of(reset(0), answer(acts)) == "too_many_actions"


@pytest.mark.parametrize("seed", SEEDS)
def test_constant_answers_fail_unless_truly_correct(seed):
    # A lazy constant answer may only pass when it really reaches the target.
    task = reset(seed)
    target = task["meta"]["target"]
    for const in (["fill_a"], ["fill_b", "pour_b_to_a"], ["fill_a", "pour_a_to_b"]):
        result = verify(task, answer(const))
        cap_a, cap_b = task["meta"]["capacity_a"], task["meta"]["capacity_b"]
        if const == ["fill_a"]:
            truly = cap_a == target
        elif const == ["fill_b", "pour_b_to_a"]:
            truly = min(cap_a, cap_b) == target
        else:
            truly = cap_a - min(cap_a, cap_b) == target
        assert result["pass"] == truly, (seed, const, result)


def test_goal_reached_midway_then_undone_fails():
    # Only the final state counts: reaching the goal and then emptying jug A fails.
    task = reset(0)
    assert code_of(task, answer(solve(task) + ["empty_a"])) == "wrong_final_state"


def test_v2_extra_step_after_goal_fails():
    # Real case from manual review (jug-23 run 3, jug-36 run 0): A=6, B=5,
    # target 1. "fill_a,pour_a_to_b" reaches the goal; a trailing "empty_b"
    # keeps A at 1 L but is an extra step. v1 PASSed it, humans said FAIL.
    task = reset(23)
    assert task["meta"] == {"capacity_a": 6, "capacity_b": 5, "target": 1}
    result = verify(task, answer(["fill_a", "pour_a_to_b", "empty_b"]))
    assert not result["pass"]
    assert result["code"] == "steps_after_goal"
    assert result["first_goal_step"] == 2
    assert result["steps_after_goal"] == 1


def test_v2_goal_left_and_reached_again_fails():
    # Reaching the goal, leaving it, and coming back still has extra steps.
    task = reset(23)
    acts = ["fill_a", "pour_a_to_b", "empty_a", "empty_b", "fill_a", "pour_a_to_b"]
    assert code_of(task, answer(acts)) == "steps_after_goal"


@pytest.mark.parametrize("seed", SEEDS)
def test_v2_reference_stops_exactly_at_goal(seed):
    task = reset(seed)
    result = verify(task, answer(solve(task)))
    assert result["steps_after_goal"] == 0
    assert result["first_goal_step"] == result["n_actions"]


def test_target_in_jug_b_fails():
    # Find a seed where pouring leaves the target in B but not in A.
    for seed in range(200):
        task = reset(seed)
        cap_a, cap_b = task["meta"]["capacity_a"], task["meta"]["capacity_b"]
        t = task["meta"]["target"]
        if cap_b - cap_a == t:  # fill_b, pour_b_to_a -> B holds target, A full
            result = verify(task, answer(["fill_b", "pour_b_to_a"]))
            assert not result["pass"]
            assert result["final_state"]["b"] == t
            return
    pytest.skip("no seed with target reachable only in jug B in 0..199")


def test_tampered_task_meta_rejected():
    # A wrong answer cannot pass by editing the task's target/capacities.
    task = reset(0)
    task["meta"] = dict(task["meta"], target=task["meta"]["capacity_a"])
    assert code_of(task, answer(["fill_a"])) == "bad_task"


def test_tampered_initial_state_rejected():
    task = reset(0)
    task["initial_state"] = {"a": task["meta"]["target"], "b": 0}
    assert code_of(task, "ANSWER: empty_b") == "bad_task"


def test_task_without_seed_rejected():
    task = reset(0)
    del task["seed"]
    assert code_of(task, answer(solve(reset(0)))) == "bad_task"


def test_result_always_has_reason_and_version():
    for out in ["", "ANSWER: fill_a", answer(solve(reset(0)))]:
        result = verify(reset(0), out)
        assert result["reason"]
        assert result["verifier_version"]
