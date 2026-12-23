import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from _tuicr_session import editable_arguments, latest_snapshot, restore, storage_lock
from test_tuicr_session import session


class ArgumentsTest(unittest.TestCase):
    def test_ranges_include_local_edits(self):
        for arguments in (["-r", "main..HEAD"], ["--revisions=main..HEAD"], ["-rHEAD"]):
            with self.subTest(arguments=arguments):
                self.assertEqual(editable_arguments(arguments), [*arguments, "-w"])

    def test_other_scopes_and_explicit_opt_out_are_preserved(self):
        for arguments in (
            ["pr", "123"],
            ["-w"],
            ["--file", "example.py"],
            ["-r", "HEAD", "-p", "src"],
            ["review", "list"],
            ["-A"],
            ["-r", "HEAD", "--working-tree"],
        ):
            with self.subTest(arguments=arguments):
                self.assertEqual(editable_arguments(arguments), arguments)
        with patch.dict(os.environ, {"TUICR_INCLUDE_WORKTREE": "0"}):
            self.assertEqual(editable_arguments(["-r", "HEAD"]), ["-r", "HEAD"])


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.reviews = Path(self.directory.name).resolve()
        (self.reviews / "sessions").mkdir()
        self.target = self.reviews / "sessions/current.json"
        self.previous = session("before", reviewed=True)
        self.previous["updated_at"] = "2026-12-01T10:00:00Z"
        self.current = session("after")
        self.current["updated_at"] = "2026-12-02T10:00:00Z"
        self.target.write_text(json.dumps(self.current))
        self.registry = self.reviews / "active_sessions.json"
        self.registry.write_text(
            json.dumps({"sessions": [{"pid": 123, "path": str(self.target)}]})
        )
        self.index = self.reviews / "index.json"
        self.index.write_text(
            json.dumps(
                {
                    "version": "2.0",
                    "entries": {
                        "example": [
                            {
                                "path": "sessions/current.json",
                                "display": {"reviewed_count": 0},
                            }
                        ]
                    },
                }
            )
        )
        self.saved = {self.reviews / "sessions/previous.json": self.previous}

    def test_restore_updates_marks_and_index_with_backups(self):
        original = self.target.read_bytes()

        count = restore(self.reviews, self.target, 123, self.saved)

        self.assertEqual(count, 1)
        self.assertTrue(
            json.loads(self.target.read_text())["files"]["src/example.py"]["reviewed"]
        )
        self.assertEqual(
            json.loads(self.index.read_text())["entries"]["example"][0]["display"][
                "reviewed_count"
            ],
            1,
        )
        backups = list((self.reviews / "carry-forward-backups").glob("*/session.json"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), original)
        self.assertFalse((self.reviews / ".tuicr.lock").exists())

    def test_restore_preserves_existing_sessions_even_if_unreviewed(self):
        self.saved[self.target] = copy.deepcopy(self.current)

        self.assertEqual(restore(self.reviews, self.target, 123, self.saved), 0)
        self.assertEqual(json.loads(self.target.read_text()), self.current)

    def test_restore_rechecks_process_identity(self):
        self.registry.write_text(
            json.dumps({"sessions": [{"pid": 456, "path": str(self.target)}]})
        )

        self.assertEqual(restore(self.reviews, self.target, 123, self.saved), 0)
        self.assertEqual(json.loads(self.target.read_text()), self.current)

    def test_latest_review_does_not_resurrect_older_marks(self):
        latest = copy.deepcopy(self.previous)
        latest["updated_at"] = "2026-12-01T11:00:00Z"
        latest["files"]["src/example.py"]["reviewed"] = False
        self.saved[self.reviews / "sessions/latest.json"] = latest

        self.assertEqual(latest_snapshot(self.saved, self.current), latest)
        self.assertEqual(restore(self.reviews, self.target, 123, self.saved), 0)

    def test_storage_lock_does_not_remove_another_owners_lock(self):
        lock = self.reviews / ".tuicr.lock"
        lock.write_text("another process")

        with self.assertRaises(TimeoutError):
            with storage_lock(self.reviews, timeout=0):
                self.fail("acquired another owner's lock")

        self.assertEqual(lock.read_text(), "another process")

    def test_unknown_index_format_leaves_session_unchanged(self):
        self.index.write_text('{"version":"unknown"}')

        with self.assertRaises(ValueError):
            restore(self.reviews, self.target, 123, self.saved)

        self.assertEqual(json.loads(self.target.read_text()), self.current)


if __name__ == "__main__":
    unittest.main()
