import copy
import unittest

from _tuicr_session import carry_forward


def session(commit, reviewed=False, content_hash=42):
    return {
        "version": "1.3",
        "repo_path": "/tmp/example-worktree",
        "branch_name": "feature",
        "diff_source": "commit_range",
        "commit_range": [commit],
        "pr_session_key": None,
        "review_comments": [],
        "files": {
            "src/example.py": {
                "reviewed": reviewed,
                "content_hash": content_hash,
                "status": "modified",
                "reviewed_hunks": [],
                "file_comments": [],
                "line_comments": {},
            }
        },
    }


class CarryForwardTest(unittest.TestCase):
    def test_commit_review_can_carry_into_editable_review(self):
        previous = session("before", reviewed=True)
        current = session("after")
        current["diff_source"] = "staged_unstaged_and_commits"

        result, copied = carry_forward(previous, current)

        self.assertTrue(result["files"]["src/example.py"]["reviewed"])
        self.assertEqual(copied, ["src/example.py"])

    def test_unchanged_diff_survives_new_commits_without_mutating_inputs(self):
        previous = session("before", reviewed=True)
        current = session("after")
        previous_copy, current_copy = copy.deepcopy((previous, current))

        result, copied = carry_forward(previous, current)

        self.assertTrue(result["files"]["src/example.py"]["reviewed"])
        self.assertEqual(copied, ["src/example.py"])
        self.assertEqual(previous, previous_copy)
        self.assertEqual(current, current_copy)
        self.assertEqual(result["commit_range"], ["after"])

    def test_changed_and_new_files_stay_unread(self):
        previous = session("before", reviewed=True)
        current = session("after", content_hash=99)
        current["files"]["src/new.py"] = copy.deepcopy(
            current["files"]["src/example.py"]
        )

        result, copied = carry_forward(previous, current)

        self.assertEqual(result, current)
        self.assertEqual(copied, [])

    def test_missing_hash_does_not_count_as_a_match(self):
        previous = session("before", reviewed=True, content_hash=None)
        current = session("after", content_hash=None)

        self.assertEqual(carry_forward(previous, current), (current, []))

    def test_comments_and_hunk_marks_are_not_copied(self):
        previous = session("before", reviewed=True)
        previous["files"]["src/example.py"].update(
            file_comments=[{"content": "old comment"}],
            line_comments={"8": [{"content": "old line comment"}]},
            reviewed_hunks=["old hunk"],
        )
        previous["review_comments"] = [{"content": "old review comment"}]
        current = session("after")

        result, _ = carry_forward(previous, current)

        file = result["files"]["src/example.py"]
        self.assertEqual(file["file_comments"], [])
        self.assertEqual(file["line_comments"], {})
        self.assertEqual(file["reviewed_hunks"], [])
        self.assertEqual(result["review_comments"], [])

    def test_existing_target_progress_is_preserved(self):
        previous = session("before", reviewed=True)
        for field, value in (
            ("reviewed", True),
            ("reviewed_hunks", ["hunk"]),
            ("file_comments", [{"content": "new comment"}]),
            ("line_comments", {"2": [{"content": "new comment"}]}),
        ):
            with self.subTest(field=field):
                current = session("after")
                current["files"]["src/example.py"][field] = value
                self.assertEqual(carry_forward(previous, current), (current, []))

    def test_other_contexts_are_skipped(self):
        previous = session("before", reviewed=True)
        for field, value in (
            ("repo_path", "/tmp/another-worktree"),
            ("branch_name", "another-branch"),
            ("diff_source", "staged"),
            ("pr_session_key", {"number": 1}),
            ("version", "2.0"),
            ("commit_range", ["before"]),
        ):
            with self.subTest(field=field):
                current = session("after")
                current[field] = value
                self.assertEqual(carry_forward(previous, current), (current, []))

    def test_renamed_file_requires_review(self):
        previous = session("before", reviewed=True)
        current = session("after")
        current["files"]["src/renamed.py"] = current["files"].pop("src/example.py")

        self.assertEqual(carry_forward(previous, current), (current, []))


if __name__ == "__main__":
    unittest.main()
