#!/usr/bin/env python3
"""
Simple test that loads the example DSL and prints the parsed agents.
Run with:
    python -m agents.test_parser agents/dsl_examples/example.yaml
"""

import sys
from pathlib import Path

# Ensure the repo root is on the PYTHON path
repo_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo_root))

from agents.parser import load_agents

def main():
    if len(sys.argv) != 2:
        print("Usage: python -m agents.test_parser <path-to-yaml>")
        sys.exit(1)

    yaml_path = sys.argv[1]
    try:
        agents = load_agents(yaml_path)
        print(f"Loaded {len(agents)} agent(s):")
        for agent in agents:
            print(f"  - {agent.get('name', 'unnamed')} ({agent.get('image', 'N/A')})")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()