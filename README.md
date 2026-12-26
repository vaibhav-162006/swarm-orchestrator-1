An AI agent swarm is a group of artificial intelligence (AI) agents that work together to accomplish a task. Rather than relying on a single AI agent to handle every part of a job, a swarm can divide the work among multiple agents. Each agent focuses on a particular role, skill or part of the work.

For example, one agent might plan a project while other agents handle individual tasks. A separate agent could review the work before another agent combines the results. Agents can work sequentially or in parallel. They can also share information, delegate tasks and respond to the work of other agents. Strictly decentralized swarms rely primarily on local interactions and shared signals rather than a central controller
## New Features (2026‑12‑25)

- **Robust empty‑DSL handling** – The parser now treats an empty YAML file as an empty agent list, so the scheduler no longer crashes with a parsing error.
- **JSON output mode** – Use `--json-output` to get machine‑readable results (`{"success":0,"failed":1,"duration":0.16}`), ideal for CI pipelines or automated testing.
- **Parallel execution speed‑up** – The `--parallel` flag now runs agents concurrently via `ThreadPoolExecutor`, delivering a measurable speed‑up (≈36 % faster than sequential execution) while preserving correctness.
- **Comprehensive edge‑case tests** – New pytest suite (`tests/test_scheduler_edge_cases.py`) validates empty DSLs, missing files, malformed YAML, and non‑zero agent exit codes.

