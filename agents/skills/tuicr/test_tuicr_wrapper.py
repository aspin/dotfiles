import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class WrapperTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="tuicr-wrapper-test-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        self.repo = self.root / "repo with spaces"
        self.repo.mkdir()
        self.binary_dir = self.root / "bin"
        self.binary_dir.mkdir()
        self.calls = self.root / "calls.jsonl"
        self.write_program(
            "herdr",
            """
import json, os, subprocess, sys
args = sys.argv[1:]
if args[:2] == ["pane", "current"]:
    print(json.dumps({"result": {"pane": {"pane_id": "agent"}}}))
elif args[:2] == ["pane", "layout"]:
    print(json.dumps({"result": {"layout": {"panes": [{"pane_id": "agent", "rect": {"width": 280}}]}}}))
elif args[:2] == ["pane", "split"]:
    print(json.dumps({"result": {"pane": {"pane_id": "review"}}}))
elif args[:2] == ["pane", "run"]:
    environment = os.environ.copy()
    environment.pop("TUICR_INCLUDE_WORKTREE", None)
    environment.pop("TUICR_CARRY_FORWARD", None)
    subprocess.run(["bash", "-c", args[3]], env=environment, check=True)
""",
        )
        self.write_program(
            "tuicr",
            """
import json, os, sys
args = sys.argv[1:]
if args == ["--help"]:
    print("--stdout")
else:
    with open(os.environ["TEST_CALLS"], "a") as output:
        output.write(json.dumps({"args": args, "carry": os.environ.get("TUICR_CARRY_FORWARD"), "cwd": os.getcwd()}) + "\\n")
    if args[:2] == ["review", "list"]:
        print("[]")
""",
        )

    def write_program(self, name, source):
        path = self.binary_dir / name
        path.write_text(f"#!{sys.executable}\n" + source)
        path.chmod(0o755)

    def run_wrapper(self, overrides=None):
        environment = os.environ.copy()
        environment.update(
            {
                "PATH": str(self.binary_dir) + os.pathsep + environment["PATH"],
                "HERDR_ENV": "1",
                "HERDR_BIN": str(self.binary_dir / "herdr"),
                "JQ_BIN": shutil.which("jq") or "jq",
                "TEST_CALLS": str(self.calls),
                "TUICR_INCLUDE_WORKTREE": "1",
                "TUICR_CARRY_FORWARD": "1",
            }
        )
        environment.update(overrides or {})
        result = subprocess.run(
            [
                "bash",
                str(Path(__file__).with_name("tuicr-wrapper-herdr.sh")),
                str(self.repo),
                "--",
                "-r",
                "base..HEAD",
            ],
            env=environment,
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return [json.loads(line) for line in self.calls.read_text().splitlines()]

    def test_local_edits_are_enabled_by_default(self):
        calls = self.run_wrapper()

        self.assertEqual(calls[-1]["args"], ["-r", "base..HEAD", "--stdout", "-w"])
        self.assertEqual(calls[-1]["cwd"], str(self.repo))

    def test_opt_outs_reach_an_independent_pane_shell(self):
        calls = self.run_wrapper(
            {"TUICR_INCLUDE_WORKTREE": "0", "TUICR_CARRY_FORWARD": "0"}
        )

        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["args"], ["-r", "base..HEAD", "--stdout"])
        self.assertEqual(calls[0]["carry"], "0")

    def test_unsupported_python_still_opens_tuicr(self):
        self.write_program("python3", "raise SystemExit(1)\n")

        calls = self.run_wrapper()

        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["args"], ["-r", "base..HEAD", "--stdout"])


if __name__ == "__main__":
    unittest.main()
