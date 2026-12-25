#!/usr/bin/env python3
"""
Simple scheduler that launches agents defined in a YAML DSL.

Usage (from the repo root):
    python3 -m agents.scheduler <path-to-dsl.yaml> [--parallel] [--timeout SECS] [--log-file LOGFILE] [--verbose] [--quiet]

Options:
  --parallel   Run agents in parallel (default: sequential)
  --timeout SECS  Maximum seconds per agent (default: 300)
  --log-file LOGFILE   Path to a log file. If omitted, logs go to stdout.
  --verbose        Enable DEBUG‑level logging (show internal steps).
  --quiet        Suppress all log output except the final summary (ERROR level only).
  --json-output    Print the schedule result as JSON instead of plain text.

"""

import argparse
import subprocess
import sys
import time
from pathlib import Path
from typing import List, Dict, Any

# -------------------------------------------------
# Import the parser function (only once)
# -------------------------------------------------
from .parser import load_agents  # <-- correct import, only once

# -------------------------------------------------
# Logging configuration (module‑level logger)
# -------------------------------------------------
import logging
logger = logging.getLogger(__name__)

def _configure_logging(args: Any) -> None:
    """Initialise the root logger according to the CLI flags."""
    log_level = logging.ERROR if args.quiet else logging.INFO
    if args.verbose:
        log_level = logging.DEBUG

    handlers = [logging.StreamHandler(sys.stderr)]

    if args.log_file:
        handlers.append(logging.FileHandler(args.log_file, encoding="utf-8"))

    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=handlers,
        force=True,
    )

# -------------------------------------------------
# Helper: run a single agent
# -------------------------------------------------
def _run_agent(agent: dict, timeout: int | None) -> int:
    """
    Launch a single agent container with `docker compose run`.
    Returns the process exit code.
    """
    name = agent.get("name", "unknown")

    # Build the command line
    cmd = [
        "docker", "compose", "run", "--rm",
        *[e.replace("=", "=") for e in agent.get("env", [])],  # expand env vars
        agent["image"],
        *agent["command"]
    ]

    logger = logging.getLogger(__name__)   # module‑level logger
    logger.debug(f"Launching agent {agent.get('name')}")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        # Log the output (stdout / stderr) for debugging
        if result.stdout:
            logger.info("[%s] stdout:\n%s", name, result.stdout.rstrip())
        if result.stderr:
            if result.returncode == 0:
                logger.warning("[%s] stderr:\n%s", name, result.stderr.rstrip())
            else:
                logger.error("[%s] stderr:\n%s", name, result.stderr.rstrip())

        return result.returncode

    except subprocess.TimeoutExpired:
        print(f"[TIMEOUT] Agent {agent.get('name')} exceeded {timeout}s")
        return -1

    except FileNotFoundError:
        logger.error("Docker executable not found. Is Docker installed?")
        return 127

    except OSError:
        logger.exception("[%s] Failed to launch Docker", name)
        return 1


# -------------------------------------------------
# Core scheduler logic
# -------------------------------------------------
def run_schedule(agents: list[dict], args: Any, output_format: str = "text") -> dict:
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
                agent = futures[future]               # agent dict
                rc = future.result()               # <-- correct: use future.result()
                if rc == 0:
                    successes += 1
                else:
                    failures += 1
                    print(f"[FAIL] {agent.get('name', 'unknown')} → {rc}")

    else:
        # ---------- sequential version ----------
        for agent in agents:
            rc = _run_agent(agent, timeout=args.timeout)
            if rc == 0:
                successes += 1
            else:
                failures += 1
                print(f"[FAIL] {agent.get('name', 'unknown')} → {rc}")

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
        help="Maximum seconds per agent (default: 300)",
    )
    # Logging options (added for Day 4 polishing)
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
    # NEW: JSON output flag
    parser.add_argument(
        "--json-output",
        action="store_true",
        help="Print the schedule result as JSON instead of plain text.",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    agents = load_agents(args.dsl_path)

    # Choose output format (text vs json)
    output_format = "json" if args.json_output else "text"

    results = run_schedule(agents, args, output_format="text" if not args.json_output else "json")

    if args.json_output:
        # Print raw JSON (pretty‑printed)
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print("\n=== Schedule Summary ===")
        print(f"Success: {results['success']}  Failed: {results['failed']}  Time: {results['duration']}s")

    return 0 if results["failed"] == 0 else 1


if __name__ == "__main__":
    main()