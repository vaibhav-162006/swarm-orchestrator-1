#!/usr/bin/env python3
"""
Simple YAML parser for the agent DSL.

The DSL is a YAML file with a top‑level key `agents:` that contains a list
of agent definitions. Each agent is a dictionary with keys such as:
    name        – human‑readable name
    image       – Docker image to run
    command     – command to execute inside the container
    env         – list of environment variables (each as a string "KEY=VALUE")
"""
import yaml
from pathlib import Path
from typing import List, Dict, Any

def load_agents(file_path: str) -> list[dict[str, Any]]:
    """
    Load a YAML file containing a top‑level `agents` key and return a list
    of agent dictionaries.

    Raises:
        FileNotFoundError: if the file does not exist.
        ValueError: if the YAML structure is not as expected.
    """
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"DSL file not found: {file_path}")

    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    # Treat an empty YAML document (None) as an empty list of agents
    if data is None:
        agents = []
    else:
        # Ensure the `agents` key exists and is a list; default to empty list
        agents = data.get("agents", [])

    if not isinstance(agents, list):
        raise ValueError("could not parse YAML")
    # Return a shallow copy so callers can modify without affecting the original
    return [agent.copy() for agent in agents]

if __name__ == "__main__":
    # Allow running the file directly for quick tests
    import sys

    if len(sys.argv) != 2:
        print("Usage: python3 -m agents.parser <path-to-yaml>")
        sys.exit(1)

    yaml_path = sys.argv[1]
    try:
        agents = load_agents(yaml_path)
        print("Parsed agents:")
        for i, agent in enumerate(agents, start=1):
            print(f"{i}. {agent}")
    except Exception as e:
        print(f"Error loading DSL: {e}")
        sys.exit(1)