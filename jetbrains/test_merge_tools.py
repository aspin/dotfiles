import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import merge_tools


def tool_set(*tools):
    body = "".join(
        f'<tool name="{name}" description="{description}"><exec>'
        f'<option name="COMMAND" value="{command}" /></exec></tool>'
        for name, description, command in tools
    )
    return f'<toolSet name="External Tools">{body}</toolSet>'


class MergeToolsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "RustRover.xml"
        self.target = self.root / "RustRover2026.3/tools/External Tools.xml"
        self.backup = self.root / "backup/External Tools.xml"

    def install(self, *tools):
        self.source.write_text(tool_set(*tools))
        return merge_tools.install(self.source, self.target, self.backup)

    def by_hand(self, *tools):
        self.target.parent.mkdir(parents=True)
        self.target.write_text(tool_set(*tools))

    def installed(self):
        return [
            (tool.get("name"), tool.find("exec/option").get("value"))
            for tool in ET.parse(self.target).getroot()
        ]

    def test_creates_the_file_when_the_ide_has_no_tools(self):
        self.assertTrue(self.install(("Ours", "d", "/bin/a")))
        self.assertEqual(self.installed(), [("Ours", "/bin/a")])
        self.assertEqual(ET.parse(self.target).getroot().get("name"), "External Tools")

    def test_keeps_tools_added_by_hand_and_backs_the_file_up(self):
        self.by_hand(("Mine", "d", "say &quot;hi&quot; $Prompt$"))
        before = self.target.read_text()
        self.install(("Ours", "d", "/bin/a"))
        self.assertEqual(self.installed(), [("Mine", 'say "hi" $Prompt$'), ("Ours", "/bin/a")])
        self.assertEqual(self.backup.read_text(), before)

    def test_running_again_changes_nothing(self):
        self.by_hand(("Mine", "d", "/bin/mine"))
        self.install(("Ours", "d", "/bin/a"))
        self.backup.unlink()
        before = self.target.read_text()
        self.assertFalse(self.install(("Ours", "d", "/bin/a")))
        self.assertEqual(self.target.read_text(), before)
        self.assertFalse(self.backup.exists())

    def test_updates_a_tool_it_installed_before(self):
        self.install(("Ours", "d", "/bin/a"))
        self.assertTrue(self.install(("Ours", "new", "/bin/b")))
        self.assertEqual(self.installed(), [("Ours", "/bin/b")])

    def test_removes_a_tool_that_left_the_repo(self):
        self.install(("Ours", "d", "/bin/a"), ("Old", "d", "/bin/old"))
        self.install(("Ours", "d", "/bin/a"))
        self.assertEqual(self.installed(), [("Ours", "/bin/a")])

    def test_keeps_a_tool_added_by_hand_under_the_same_name(self):
        self.by_hand(("Ours", "d", "/bin/mine"))
        self.assertFalse(self.install(("Ours", "d", "/bin/a")))
        self.assertEqual(self.installed(), [("Ours", "/bin/mine")])

    def test_leaves_a_file_it_cannot_read(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_text("<toolSet")
        with self.assertRaises(ET.ParseError):
            self.install(("Ours", "d", "/bin/a"))
        self.assertEqual(self.target.read_text(), "<toolSet")


if __name__ == "__main__":
    unittest.main()
