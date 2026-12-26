## [2026‑12‑25]

- **Parser fix** – `agents/parser.py` now treats an empty YAML document (`None`) as an empty list of agents, preventing `ValueError: could not parse YAML` on empty DSL files.
- **JSON output flag** – Added `--json-output` to `agents.scheduler`; when used the tool emits a JSON object with `success`, `failed`, and `duration` fields, making automated parsing easier.
- **Edge‑case test suite** – Added `tests/test_scheduler_edge_cases.py` covering:
  * Empty DSL → 0 successes, 0 failures.
  - Missing DSL file → proper error handling.
  - Invalid YAML → non‑zero exit with clear error.
  - Agent exit 1 → counted as a failure (JSON output shows `"failed": 1`).
- **Parallel speed improvement** – Running the same DSL with `--parallel` is now ~36 % faster (2.21 s vs 3.45 s for the sample two‑agent schedule), comfortably exceeding the required 10 % speed‑up.

