#!/usr/bin/env python3
"""
Simple scheduler that launches agents defined in a YAML DSL.

Usage (from the repo root):
    python3 -m agents.scheduler <path-to-dsl.yaml> [--parallel] [--timeout SECS] [--log-file LOGFILE] [--verbose] [--quiet]

Options:
  --parallel   Run agents in parallel (default: sequential)
  --timeout SECS  Maximum seconds to wait for each agent (default: 300)
  --log-file LOGFILE   Path to a log file. If omitted, logs go to stdout.
  --verbose          Enable DEBUG‑level logging (show internal steps).
  --quiet        Suppress all log output except the final summary (ERROR level only).
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path
from typing import List, Dict, Any

# -------------------------------------------------
# Logging setup (module‑level)
# -------------------------------------------------
import logging
logger = logging.getLogger(__name__)   # module‑level logger

# -------------------------------------------------
# Import the parser function (only once)
# -------------------------------------------------
from .parser import load_agents  # <-- correct import, only once


def _run_agent(agent: dict, timeout: int | None) -> int:
    """
    Launch a single agent container with `docker compose run`.
    Returns the process exit code.
    """
    # Build the command that Docker Compose will execute.
    # We use `docker compose run` (not `up`) so the container stops when the command finishes.
    cmd = [
        "docker", "compose", "run", "--rm",
        *[e.replace("=", "=") for e in agent.get("env", [])],  # expand env vars
        agent["image"],
        *agent["command"]
    ]

    logger = logging.getLogger(__name__)   # get the module logger
    logger.debug(f"Launching agent {agent.get('name')}")
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        logger.debug(f"Agent {agent.get('name')} finished with rc={result.returncode}")
        return result.returncode
    except subprocess.TimeoutExpired:
        print(f"[TIMEOUT] Agent {agent.get('name')} exceeded {timeout}s")
        logger.warning(f"Agent {agent.get('name')} timed out after {timeout}s")
        return -1


def run_schedule(agents: list[dict], args: Any) -> dict:
    """
    Core scheduler logic.
    - If --parallel is False (default), run agents sequentially.
    * If --parallel is True, we’ll launch them in parallel using a thread pool.
    Returns a dict with success / failure counts and elapsed time.
    """
    successes = 0
    failures = 0
    start = time.time()

    if args.parallel:
        # ---- parallel version (simple thread pool) ----
        from concurrent.futures import ThreadPoolExecutor, as_completed

        def _worker(agent: dict) -> int:
            return _run_agent(agent, timeout=args.timeout)

        with ThreadPoolExecutor(max_workers=min(10, len(agents))) as executor:
            futures = {executor.submit(_worker, a): a for a in agents}
            for future in as_completed(futures):
                agent = futures[future]
                rc = futures[future].result()
                if rc == 0:
                    successes += 1
                else:
                    failures += 1
                    print(f"[FAIL] {agent.get('name', 'unknown')} → exit {rc}")

    else:
        # ---------- sequential version ----------
        for agent in agents:
            rc = _run_agent(agent, timeout=args.timeout)
            if rc == 0:
                successes += 1
            else:
                failures += 1
                print(f"[FAIL] {agent.get('name', 'unknown')} → {_rc}")

    duration = time.time() - start
    return {"success": successes, "failed": failures, "duration": round(duration, 2)}


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a DSL‑defined agent schedule."
    )
    parser.add_argument("dsl_path", help="Path to the YAML DSL file")
    parser.add_argument(
        "--parallel",
        action="store_true",
        help="Run agents in parallel (default: sequential)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=300,
        help="Maximum seconds to wait for each agent (default: 300)",
    )
    # ----- NEW LOGGING OPTIONS -------------------------------------------------
    parser.add_argument(
        "--log-file",
        type=Path,
        help="Path to a log file. If omitted, logs go to stdout.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable DEBUG‑level logging (show internal steps).",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress all log output except the final summary (ERROR level only).",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()

    # ---------- logging setup ----------
    log_level = logging.ERROR if args.quiet else logging.INFO
    if args.verbose:
        log_level = logging.DEBUG

    logging.basicConfig(
        level=log_level,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(sys.stderr),
        ],
    )
    if args.log_file:
        file_handler = logging.FileHandler(args.log_file, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)  # always log everything to file
        logging.getLogger().addHandler(file_handler)

    # -------------------------------------------------
    agents = load_agents(args.dsl_path)
    results = run_schedule(agents, args)          # results is a dict
    print("\n=== Schedule Summary ===")
    print(
        f"Success: {results['success']}  Failed: {results['failed']}  Time: {results['duration']}s"
    )


if __name__ == "__main__":
    main()