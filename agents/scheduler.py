
#!/usr/bin/env python3
"""
Simple scheduler that launches agents defined in a YAML DSL.
"""

import argparse
import subprocess
import yaml

import sys
import time
import json
import logging
from pathlib import Path
from typing import Any

from .parser import load_agents

logger = logging.getLogger(__name__)

def _configure_logging(args: Any) -> None:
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



def _run_agent(agent: dict, timeout: int | None) -> int:
    """Run a single agent using Docker."""
    name = agent.get("name", "unknown")

    cmd = ["docker", "run", "--rm"]

    # Add environment variables
    for env in agent.get("env", []):
        cmd.extend(["-e", env])

    # Add Docker image
    cmd.append(agent["image"])

    # Add container command
    cmd.extend(agent["command"])

    logger.debug("Launching agent %s: %s", name, cmd)

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

        if result.stdout:
            logger.info(
                "[%s] stdout:\n%s",
                name,
                result.stdout.rstrip()
            )

        if result.stderr:
            if result.returncode == 0:
                logger.warning(
                    "[%s] stderr:\n%s",
                    name,
                    result.stderr.rstrip()
                )
            else:
                logger.error(
                    "[%s] stderr:\n%s",
                    name,
                    result.stderr.rstrip()
                )

        return result.returncode

    except subprocess.TimeoutExpired:
        logger.error(
            "[TIMEOUT] Agent %s exceeded %s seconds",
            name,
            timeout
        )
        return -1

    except OSError:
        logger.exception(
            "[%s] Failed to launch Docker",
            name
        )
        return 1


def run_schedule(
    agents: list[dict],
    args: Any,
    output_format: str = "text"
) -> dict:
    """Execute agents sequentially or in parallel."""

    successes = 0
    failures = 0
    start = time.time()

    if args.parallel:
        from concurrent.futures import ThreadPoolExecutor, as_completed

        with ThreadPoolExecutor(
            max_workers=max(1, min(10, len(agents)))
        ) as executor:

            futures = {
                executor.submit(
                    _run_agent,
                    agent,
                    args.timeout
                ): agent
                for agent in agents
            }

            for future in as_completed(futures):
                agent = futures[future]

                try:
                    rc = future.result()
                except Exception:
                    logger.exception(
                        "Agent %s crashed",
                        agent.get("name")
                    )
                    rc = 1

                if rc == 0:
                    successes += 1
                else:
                    failures += 1

                    if not args.json_output:
                        print(
                            f"[FAIL] {agent.get('name')} → {rc}"
                        )

    else:
        for agent in agents:
            rc = _run_agent(agent, args.timeout)

            if rc == 0:
                successes += 1
            else:
                failures += 1

                if not args.json_output:
                    print(
                        f"[FAIL] {agent.get('name')} → {rc}"
                    )

    duration = time.time() - start

    return {
        "success": successes,
        "failed": failures,
        "duration": round(duration, 2)
    }


def _parse_args():
    parser = argparse.ArgumentParser(
        description="Run a DSL-defined agent schedule."
    )

    parser.add_argument(
        "dsl_path",
        help="Path to the YAML DSL file defining the agents."
    )

    parser.add_argument(
        "--parallel",
        action="store_true",
        help="Run agents in parallel."
    )

    parser.add_argument(
        "--timeout",
        type=int,
        default=300,
        help="Maximum runtime for each agent in seconds."
    )

    parser.add_argument(
        "--log-file",
        type=Path,
        help="Optional file to write log output."
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable DEBUG level logging."
    )

    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress INFO messages."
    )

    parser.add_argument(
        "--json-output",
        action="store_true",
        help="Output results as JSON."
    )
    parser.add_argument(
    "--verbose",
    action="store_true",
    help="Print extra debugging information (DSL, agent list, timestamps).",
)

    return parser.parse_args()


def main():
    args = _parse_args()

    _configure_logging(args)

    try:
        agents = load_agents(args.dsl_path)

    except FileNotFoundError as e:
        print(
            f"Error loading DSL: {e}",
            file=sys.stdout
        )
        return 1

    except Exception as e:
        print(
            f"Error loading DSL: {e}",
            file=sys.stderr
        )
        return 1
        
  if args.verbose:
       import time
       print("=== Parsed DSL ===")
       print(yaml.safe_dump(agents_data, sort_keys=False))
       print("=== Agents ===")
       for a in agents:
           print(f"- {a['name']} ({a['image']})")
       print(f"Start: {time.time():.3f}")

    results = run_schedule(agents, args)

    if args.json_output:
        print(json.dumps(results, indent=2))

    else:
        print("\n=== Schedule Summary ===")
        print(
            f"Success: {results['success']}  "
            f"Failed: {results['failed']}  "
            f"Time: {results['duration']}s"
        )

    return 0 if results["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
