
#!/usr/bin/env python3
"""
Simple scheduler that launches agents defined in a YAML DSL.

Usage:
    python3 -m agents.scheduler <path-to-dsl.yaml> [--parallel] [--timeout SECS]

Options:
    --parallel       Run agents in parallel (default: sequential)
    --timeout SECS   Maximum seconds per agent (default: 300)
"""

import argparse
import subprocess
import time
from typing import Any

from .parser import load_agents


def _run_agent(agent: dict, timeout: int | None) -> int:
    """
    Launch a single agent container using docker run.
    Returns the process exit code.
    """

    cmd = [
        "docker",
        "run",
        "--rm",
        *[
            arg
            for env_var in agent.get("env", [])
            for arg in ("-e", env_var)
        ],
        agent["image"],
        *agent["command"],
    ]

    try:
        print(f"\n[RUNNING] {agent.get('name', 'unknown')}")
        print("Command:", " ".join(cmd))

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

        # Display container output.
        if result.stdout:
            print(result.stdout, end="")

        if result.stderr:
            print(result.stderr, end="")

        if result.returncode == 0:
            print(f"[PASS] {agent.get('name', 'unknown')}")
        else:
            print(
                f"[FAIL] {agent.get('name', 'unknown')} "
                f"→ exit {result.returncode}"
            )

        return result.returncode

    except subprocess.TimeoutExpired:
        print(
            f"[TIMEOUT] Agent {agent.get('name', 'unknown')} "
            f"exceeded {timeout}s"
        )
        return -1

    except FileNotFoundError:
        print("[ERROR] Docker executable not found.")
        return -1


def run_schedule(agents: list[dict], args: Any) -> dict:
    """
    Execute agents sequentially or in parallel.
    Returns success count, failure count and duration.
    """

    successes = 0
    failures = 0
    start = time.time()

    if args.parallel:
        from concurrent.futures import ThreadPoolExecutor, as_completed

        max_workers = min(10, len(agents))

        if max_workers == 0:
            return {
                "success": 0,
                "failed": 0,
                "duration": 0,
            }

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(_run_agent, agent, args.timeout): agent
                for agent in agents
            }

            for future in as_completed(futures):
                try:
                    rc = future.result()
                except Exception as error:
                    agent = futures[future]
                    print(f"[ERROR] {agent.get('name')}: {error}")
                    rc = -1

                if rc == 0:
                    successes += 1
                else:
                    failures += 1

    else:
        for agent in agents:
            try:
                rc = _run_agent(agent, timeout=args.timeout)
            except Exception as error:
                print(f"[ERROR] {agent.get('name')}: {error}")
                rc = -1

            if rc == 0:
                successes += 1
            else:
                failures += 1

    duration = time.time() - start

    return {
        "success": successes,
        "failed": failures,
        "duration": round(duration, 2),
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a DSL-defined agent schedule."
    )

    parser.add_argument(
        "dsl_path",
        help="Path to the YAML DSL file",
    )

    parser.add_argument(
        "--parallel",
        action="store_true",
        help="Run agents in parallel",
    )

    parser.add_argument(
        "--timeout",
        type=int,
        default=300,
        help="Maximum seconds per agent (default: 300)",
    )

    return parser.parse_args()


def main() -> None:
    args = _parse_args()

    agents = load_agents(args.dsl_path)

    results = run_schedule(agents, args)

    print("\n=== Schedule Summary ===")
    print(
        f"Success: {results['success']}  "
        f"Failed: {results['failed']}  "
        f"Time: {results['duration']}s"
    )


if __name__ == "__main__":
    main()
