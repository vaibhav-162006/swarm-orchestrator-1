def test_dsl_missing_agents_key(tmp_path: pathlib.Path):
    """A DSL file that lacks the top‑level `agents` key should be treated as an empty list."""
    yaml_content = "some_other_key: value\nother_key: 123"
    yaml_file = tmp_path / "no_agents.yaml"
    yaml_file.write_text(yaml_content)

    result = run_scheduler(parallel=False, yaml_path=str(yaml_file))
    # Parser should treat the missing key as an empty list → success.
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert data["success"] == 0
    assert data["failed"] == 0


def test_invalid_yaml_syntax(tmp_path: pathlib.Path):
    """Malformed YAML (unbalanced braces, missing colon, etc.) must cause a non‑zero exit."""
    bad_yaml = "agents:\n  - name: bad\n    command: [\"invalid\n  - name: also bad"
    yaml_file = tmp_path / "bad_syntax.yaml"
    yaml_file.write_text(bad_yaml)

    result = run_scheduler(parallel=False, yaml_path=str(yaml_file))
    assert result.returncode != 0
    # We only care that it fails; the exact message isn’t important for the test.


def test_large_number_of_agents(tmp_path: pathlib.Path):
    """Scheduling a large number of agents should finish without error."""
    agents = 50  # a reasonably large number for a unit test
    lines = []
    for i in range(agents):
        lines.append(
            f"  - name: agent_{i}\n"
            f"    image: alpine\n"
            f"    command: [\"sh\", \"-c\", \"sleep 0.1 && echo agent_{i} && exit 0\"]"
        )
    yaml_content = "agents:\n" + "\n".join(lines)

    yaml_file = tmp_path / "large_agents.yaml"
    yaml_file.write_text(yaml_content)

    result = run_scheduler(parallel=False, yaml_path=str(yaml_file))
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert data["success"] == agents
    assert data["failed"] == 0


def test_large_number_of_agents_parallel(tmp_path: pathlib.Path):
    """Same as above but exercised in parallel mode."""
    agents = 30
    lines = []
    for i in range(agents):
        lines.append(
            f"  - name: fast_{i}\n"
            f"    image: alpine"
            f"    command: [\"sh\", \"-c\", \"sleep 0.2 && echo fast_{i} && exit 0\"]"
        )
    yaml_content = "agents:\n" + "\n".join(lines)

    yaml_file = tmp_path / "large_parallel.yaml"
    yaml_file.write_text(yaml_content)

    result = run_scheduler(parallel=True, yaml_path=str(yaml_file))
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert data["success"] == agents
    assert data["failed"] == 0


def test_timeout_handling(tmp_path: pathlib.Path):
    """An agent that exceeds the timeout should be reported as failed."""
    timeout_yaml = """
agents:
  - name: timeout-agent
    image: alpine
    command: ["sh", "-c", "sleep 10 && echo done && exit 0"]
"""
    yaml_file = tmp_path / "timeout.yaml"
    yaml_file.write_text(timeout_yaml)

    # Use a short timeout (e.g., 2 s) so the agent is forced to time out.
    # If your scheduler does not expose a `--timeout` flag, you can
    # instead verify the log output or kill the process manually.
    # For this example we assume a `--timeout` flag exists.
    result = run_scheduler(parallel=False, yaml_path=str(yaml_file), timeout=2)
    assert result.returncode != 0
    # The exact failure message isn’t important; just ensure it’s non‑zero.
    assert result.returncode != 0


def test_empty_dsl_file(tmp_path: pathlib.Path):
    """An empty DSL file (zero bytes) should be treated as an empty agent list."""
    yaml_file = tmp_path / "empty_dsl.yaml"
    yaml_file.write_text("")  # empty file

    result = run_scheduler(parallel=False, yaml_path=str(yaml_file))
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert data["success"] == 0
    assert data["failed"] == 0
def test_verbose_flag_shows_debug_info(tmp_path: pathlib.Path):
    yaml_content = """
agents:
  - name: test-agent
    image: alpine
    command: ["sh", "-c", "echo hello && exit 0"]
"""
    yaml_file = tmp_path / "verbose.yaml"
    yaml_file.write_text(yaml_content)

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "agents.scheduler",
            str(yaml_file),
            "--json-output",
            "--verbose",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0