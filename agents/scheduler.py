
#!/usr/bin/env python3
"""
Simple scheduler that launches agents defined in a YAML DSL.

Usage:
    python3 -m agents.scheduler <path-to-dsl.yaml> [options]

Options:
    --parallel          Run agents in parallel.
    --timeout SECS      Maximum seconds per agent (default: 300).
    --log-file FILE     Write logs to a file.
    --verbose           Enable DEBUG logging.
    --quiet             Show only errors and final summary.
"""

import argparse
import logging
import subprocess
import sys
import time
import json

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from .parser import load_agents


# -------------------------------------------------
# Logging configuration
# -------------------------------------------------

def configure_logging(args: argparse.Namespace) -> None:
    if args.quiet:
        level = logging.ERROR
    elif args.verbose:
        level = logging.DEBUG
    else:
        level = logging.INFO

    handlers = [logging.StreamHandler(sys.stdout)]

    if args.log_file:
        handlers.append(logging.FileHandler(args.log_file, encoding="utf-8"))

    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=handlers,
        force=True,
    )


logger = logging.getLogger(__name__)


# -------------------------------------------------
# Run one agent
# -------------------------------------------------

def _run_agent(agent: dict, timeout: int | None) -> int:
    """
    Launch a single agent using Docker.
    Returns the process exit code.
    """

    name = agent.get("name", "unknown")

    env_args = []

    for entry in agent.get("env", []):
        if not isinstance(entry, str) or "=" not in entry:
            logger.error("[%s] Invalid environment variable: %r", name, entry)
            return 1

        env_args.extend(["-e", entry])

    command = agent.get("command", [])

    if not isinstance(command, list) or not all(
        isinstance(item, str) for item in command
    ):
        logger.error("[%s] Invalid command configuration", name)
        return 1

    image = agent.get("image")

    if not isinstance(image, str) or not image:
        logger.error("[%s] Missing or invalid Docker image", name)
        return 1

    cmd = [
        "docker",
        "run",
        "--rm",
        *env_args,
        image,
        *command,
    ]

    logger.info("[%s] Starting agent", name)
    logger.debug("[%s] Command: %s", name, cmd)

    start = time.monotonic()

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

        if result.stdout:
            logger.info("[%s] stdout:\n%s", name, result.stdout.rstrip())

        if result.stderr:
            if result.returncode == 0:
                logger.warning("[%s] stderr:\n%s", name, result.stderr.rstrip())
            else:
                logger.error("[%s] stderr:\n%s", name, result.stderr.rstrip())

        duration = time.monotonic() - start

        if result.returncode == 0:
            logger.info("[%s] Completed successfully in %.2fs", name, duration)
        else:
            logger.error(
                "[%s] Failed with exit code %d after %.2fs",
                name,
                result.returncode,
                duration,
            )

        return result.returncode

    except subprocess.TimeoutExpired:
        logger.error("[%s] Timed out after %s seconds", name, timeout)
        return -1

    except FileNotFoundError:
        logger.error("Docker executable not found. Is Docker installed?")
        return 127

    except OSError:
        logger.exception("[%s] Failed to launch Docker", name)
        return 1


# -------------------------------------------------
# Schedule execution
# -------------------------------------------------

def _format_results_json(results: dict) -> str:
    """
    Convert the scheduler result dict into a JSON string.
    The output is a single JSON object:
    {
        "success": <int>,
        "failed": <int>,
        "duration": <float>,
        "timestamp": "<ISO‑8601 timestamp>"
    }
    """
    # Add a timestamp for extra context (ISO‑8601 format)
    ts = time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime())
    payload = {
        "success": results["success"],
        "failed": results["failed"],
        "duration": results["duration"],
        "timestamp": ts,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)
def run_schedule(agents: list[dict], args: Any, output_format: str = "text") -> dict:
    """
    Core scheduler logic.
    - If --parallel is False (default), run agents sequentially.
    * If --parallel is True, we’ll launch them in parallel using a thread pool.
    Returns a dict with success / failure counts, elapsed time, and the requested format.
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

# -------------------------------------------------
# CLI arguments
# -------------------------------------------------

def _parse_args() -> argparse.Namespace:

    parser = argparse.ArgumentParser(
        description="Run a DSL-defined agent schedule."
    )

    parser.add_argument(
        "dsl_path",
        type=Path,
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

    parser.add_argument(
        "--log-file",
        type=Path,
        help="Path to a log file",
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable DEBUG logging",
    )

    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress informational logs",
    )

    parser.add_argument(
        "--json-output",
        action="store_true",
        help="Print the schedule result as JSON instead of plain text.",
    )
     parser.add_argument(
        "--json-output",
        action="store_true",
        help="Print the schedule result as JSON instead of plain text.",
    )

    args = parser.parse_args()

    if args.timeout <= 0:
        parser.error("--timeout must be greater than zero")

    if args.verbose and args.quiet:
        parser.error("--verbose and --quiet cannot be used together")

    if not args.dsl_path.is_file():
        parser.error(f"DSL file does not exist: {args.dsl_path}")

    return args


# -------------------------------------------------
# Main entry point
# -------------------------------------------------

def main() -> None:
    args = _parse_args()
    agents = load_agents(args.dsl_path)

    # Choose the output format based on the flag
    output_format = "json" if args.json_output else "text"

    results = run_schedule(agents, args, output_format=results_format)

    if args.json_output:
        # Print raw JSON (pretty‑printed)
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print("\n=== Schedule Summary ===")
        print(f"Success: {results['success']}  Failed: {results['failed']}  Time: {results['duration']}s")

    print("\n=== Schedule Summary ===")
    print(f"Total:   {results['total']}")
    print(f"Success: {results['success']}")
    print(f"Failed:  {results['failed']}")
    print(f"Time:    {results['duration']}s")

    return 0 if results["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
