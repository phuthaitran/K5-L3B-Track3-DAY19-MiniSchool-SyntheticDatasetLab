"""Generate model runs for the two-jug environment and score them with verifier.py.

Calls any OpenAI-compatible ``/chat/completions`` endpoint (Ollama, LM Studio,
vLLM, OpenAI, Groq, etc.) using Python's standard library so no extra packages
are required.

Example (local Ollama):
    python generate.py --model qwen3:4b --seeds 0:50 --runs 4 --temp 0.7

Example (cloud / custom OpenAI-compatible API):
    python generate.py --base-url https://api.example.com/v1 --api-key $KEY ^
        --model my-model --seeds 0:50 --runs 4 --temp 0.7
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from env import reset
from verifier import VERIFIER_VERSION, verify

DEFAULT_SYSTEM_PROMPT = (
    "You are solving a two-jug water puzzle. Think briefly if needed, then end "
    "with exactly one line in the format: ANSWER: action,action,..."
)


def parse_seed_range(spec: str) -> list[int]:
    """Parse ``start:end`` (exclusive) or comma-separated integers into seeds."""
    if ":" in spec:
        parts = spec.split(":")
        if len(parts) not in (2, 3):
            raise ValueError(f"invalid seed range: {spec!r}")
        start = int(parts[0])
        stop = int(parts[1])
        step = int(parts[2]) if len(parts) == 3 else 1
        return list(range(start, stop, step))
    return [int(item.strip()) for item in spec.split(",") if item.strip()]


def call_chat_completion(
    base_url: str,
    api_key: str,
    model: str,
    prompt: str,
    temperature: float,
    seed: int,
    max_tokens: int,
    timeout: float,
    system_prompt: str = DEFAULT_SYSTEM_PROMPT,
    send_seed: bool = False,
) -> str:
    """Call ``<base_url>/chat/completions`` and return assistant message text."""
    url = base_url.rstrip("/") + "/chat/completions"
    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if send_seed:
        payload["seed"] = seed
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            last_exc = ValueError(f"HTTP {exc.code}: {detail}")
            if exc.code in (429, 503) and attempt < 2:
                time.sleep(2.0 * (attempt + 1))
                continue
            raise last_exc from exc
    else:
        assert last_exc is not None
        raise last_exc
    choices = body.get("choices") or []
    if not choices:
        raise ValueError(f"empty choices in API response: {body!r}")
    message = choices[0].get("message") or {}
    content = message.get("content")
    if content is None:
        return ""
    return str(content)


def build_record(
    task: dict[str, Any],
    run_idx: int,
    model: str,
    temp: float,
    output: str,
    api_error: str | None = None,
) -> dict[str, Any]:
    """Verify one model output and return a JSON-serializable dataset record."""
    if api_error is not None:
        result = {
            "pass": False,
            "code": "api_error",
            "reason": api_error,
            "verifier_version": VERIFIER_VERSION,
        }
    else:
        result = verify(task, output)

    return {
        "task_id": task["id"],
        "seed": task["seed"],
        "task_key": [
            task["meta"]["capacity_a"],
            task["meta"]["capacity_b"],
            task["meta"]["target"],
        ],
        "run": run_idx,
        "model": model,
        "temp": temp,
        "output": output,
        "pass": result["pass"],
        "code": result["code"],
        "reason": result["reason"],
        "verifier_version": result["verifier_version"],
        "actions": result.get("actions"),
        "n_actions": result.get("n_actions"),
        "noop_steps": result.get("noop_steps"),
        "final_state": result.get("final_state"),
    }


def generate_dataset(
    seeds: list[int],
    runs: int,
    model: str,
    temp: float,
    base_url: str,
    api_key: str,
    out_path: Path,
    max_tokens: int = 512,
    timeout: float = 60.0,
    sleep_sec: float = 0.0,
    workers: int = 4,
) -> dict[str, int]:
    """Run ``model`` for ``len(seeds) * runs`` episodes and write JSONL to ``out_path``."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    jobs: list[tuple[dict[str, Any], int]] = []
    for seed in seeds:
        task = reset(seed)
        for run_idx in range(runs):
            jobs.append((task, run_idx))

    def _run_one(job: tuple[dict[str, Any], int]) -> dict[str, Any]:
        task, run_idx = job
        call_seed = int(task["seed"]) * 1000 + run_idx
        output = ""
        api_error: str | None = None
        try:
            output = call_chat_completion(
                base_url=base_url,
                api_key=api_key,
                model=model,
                prompt=task["prompt"],
                temperature=temp,
                seed=call_seed,
                max_tokens=max_tokens,
                timeout=timeout,
            )
        except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            api_error = f"{type(exc).__name__}: {exc}"
        if sleep_sec > 0:
            time.sleep(sleep_sec)
        return build_record(
            task=task,
            run_idx=run_idx,
            model=model,
            temp=temp,
            output=output,
            api_error=api_error,
        )

    if workers <= 1:
        records = [_run_one(job) for job in jobs]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            records = list(pool.map(_run_one, jobs))

    total = len(records)
    passed = sum(1 for r in records if r["pass"])
    errors = sum(1 for r in records if r["code"] == "api_error")
    with out_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    return {"total": total, "pass": passed, "api_errors": errors}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate and verify two-jug runs into data/raw.jsonl."
    )
    parser.add_argument("--model", required=True, help="Model name for the API.")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("OPENAI_BASE_URL", "http://localhost:11434/v1"),
        help="OpenAI-compatible base URL (default: http://localhost:11434/v1).",
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("OPENAI_API_KEY", ""),
        help="API key (optional for local Ollama).",
    )
    parser.add_argument(
        "--seeds",
        default="0:50",
        help="Seed range 'start:end' or comma-separated list (default: 0:50).",
    )
    parser.add_argument("--runs", type=int, default=4, help="Runs per seed (default: 4).")
    parser.add_argument("--temp", type=float, default=0.7, help="Sampling temperature.")
    parser.add_argument("--max-tokens", type=int, default=512, help="Max completion tokens.")
    parser.add_argument("--timeout", type=float, default=60.0, help="HTTP timeout in seconds.")
    parser.add_argument("--sleep", type=float, default=0.0, help="Pause between requests (sec).")
    parser.add_argument("--workers", type=int, default=4, help="Concurrent API workers (default: 4).")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/raw.jsonl"),
        help="Output JSONL path (default: data/raw.jsonl).",
    )
    args = parser.parse_args(argv)

    seeds = parse_seed_range(args.seeds)
    summary = generate_dataset(
        seeds=seeds,
        runs=args.runs,
        model=args.model,
        temp=args.temp,
        base_url=args.base_url,
        api_key=args.api_key,
        out_path=args.out,
        max_tokens=args.max_tokens,
        timeout=args.timeout,
        sleep_sec=args.sleep,
        workers=args.workers,
    )
    print(json.dumps({"out": str(args.out), **summary}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
