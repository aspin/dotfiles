import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import air_notes

PROJECT = "/Users/aspin/workspace/github.com/aspin/voidkey/.worktrees/core-folders"


def note(note_id):
    return {"id": note_id, "text": f"é {note_id}", "anchor": {"type": "code", "startLine": 3}}


def note_at(note_id, start, end, file="src/lib.rs", timestamp="2026-12-25T20:00:00Z"):
    anchor = {"type": "code", "file": file, "startLine": start, "endLine": end}
    return {"id": note_id, "text": f"text {note_id}", "timestamp": timestamp, "anchor": anchor}


class AirNotesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def store(self, ide, *ids, version=7):
        return self.store_notes(ide, [note(i) for i in ids], version)

    def store_notes(self, ide, notes, version=7):
        path = self.root / ide / "air/code-notes/5393123.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"version": version, "findings": notes}))
        return path

    def test_file_name_matches_the_one_air_uses(self):
        self.assertEqual(air_notes.file_name(PROJECT), "5393123.json")

    def test_lists_notes_from_every_ide(self):
        self.store("RustRover2026.3", "a")
        self.store("WebStorm2026.3", "b")
        notes = air_notes.list_notes(PROJECT, self.root)
        self.assertEqual([n["id"] for n in notes], ["a", "b"])

    def test_no_file_means_no_notes(self):
        self.assertEqual(air_notes.list_notes(PROJECT, self.root), [])

    def test_deletes_only_the_given_notes(self):
        path = self.store("RustRover2026.3", "a", "b", "c")
        self.assertEqual(air_notes.delete_notes(PROJECT, ["a", "c", "gone"], self.root), ["a", "c"])
        self.assertEqual(json.loads(path.read_text()), {"version": 8, "findings": [note("b")]})
        self.assertEqual([p.name for p in path.parent.iterdir()], [path.name])

    def test_refuses_to_change_an_unknown_format(self):
        path = self.store("RustRover2026.3", "a", version="2.0")
        before = path.read_text()
        with self.assertRaises(SystemExit):
            air_notes.delete_notes(PROJECT, ["a"], self.root)
        self.assertEqual(path.read_text(), before)

    def delete_at(self, line, file="src/lib.rs"):
        deleted = air_notes.delete_at(PROJECT, file, line, self.root)
        return deleted and deleted["id"]

    def remaining(self, path):
        return [n["id"] for n in json.loads(path.read_text())["findings"]]

    def test_delete_at_covers_the_first_to_the_last_line_of_a_note(self):
        for line, expected in [(2, None), (3, "a"), (4, "a"), (5, "a"), (6, None)]:
            with self.subTest(line=line):
                path = self.store_notes(f"RustRover{line}", [note_at("a", 3, 5)])
                self.assertEqual(self.delete_at(line), expected)
                self.assertEqual(self.remaining(path), [] if expected else ["a"])
                path.unlink()

    def test_delete_at_leaves_notes_in_other_files(self):
        path = self.store_notes("RustRover2026.3", [note_at("a", 3, 3, file="src/main.rs")])
        self.assertIsNone(self.delete_at(3))
        self.assertEqual(self.remaining(path), ["a"])

    def test_delete_at_takes_the_narrowest_note_first(self):
        notes = [note_at("wide", 1, 9), note_at("narrow", 3, 4), note_at("middle", 2, 5)]
        path = self.store_notes("RustRover2026.3", notes)
        self.assertEqual(self.delete_at(3), "narrow")
        self.assertEqual(self.remaining(path), ["wide", "middle"])

    def test_delete_at_takes_the_newest_of_equally_narrow_notes(self):
        notes = [
            note_at("old", 3, 3, timestamp="2026-12-25T20:10:58Z"),
            note_at("new", 3, 3, timestamp="2026-12-25T20:11:36Z"),
            note_at("oldest", 3, 3, timestamp="2026-12-24T20:11:36Z"),
        ]
        path = self.store_notes("RustRover2026.3", notes)
        self.assertEqual(self.delete_at(3), "new")
        self.assertEqual(self.remaining(path), ["old", "oldest"])

    def test_delete_at_skips_notes_without_a_line(self):
        path = self.store_notes("RustRover2026.3", [{"id": "a", "text": "x", "anchor": {}}])
        self.assertIsNone(self.delete_at(3))
        self.assertEqual(self.remaining(path), ["a"])

    def run_delete_at(self, line):
        home = self.root / "home"
        self.root = home / air_notes.JETBRAINS.relative_to(Path.home())
        path = self.store_notes("RustRover2026.3", [note_at("a", 3, 3)])
        command = [sys.executable, "-B", air_notes.__file__, "--project", PROJECT]
        result = subprocess.run(
            [*command, "delete-at", "src/lib.rs", str(line)],
            capture_output=True, text=True, env={**os.environ, "HOME": str(home)},
        )
        return result, self.remaining(path)

    def test_delete_at_command_prints_the_deleted_note(self):
        result, remaining = self.run_delete_at(3)
        self.assertEqual((result.returncode, remaining), (0, []), result.stderr)
        self.assertIn("src/lib.rs:3", result.stdout)
        self.assertIn("text a", result.stdout)

    def test_delete_at_command_fails_when_no_note_covers_the_line(self):
        result, remaining = self.run_delete_at(8)
        self.assertEqual((result.returncode, remaining), (1, ["a"]))
        self.assertIn("No Air note covers src/lib.rs:8", result.stderr)


if __name__ == "__main__":
    unittest.main()
