import json
import subprocess
import sys
from pathlib import Path


def test_json_output(tmp_path):
    yaml_file = tmp_path / "tmp_example.yaml"
    yaml_file.write_text("""
agents:
  - name: test-agent
    image: alpine
    command: ["sh", "-c", "echo hello && exit 0"]
""")

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "agents.scheduler",
            str(yaml_file),
            "--json-output",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode == 0, result.stderr

    output = json.loads(result.stdout)
    assert isinstance(output, (dict, list))
