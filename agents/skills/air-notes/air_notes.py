"""Reads and deletes the code notes JetBrains Air keeps for a project."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

JETBRAINS = (
    Path.home() / "Library/Application Support/JetBrains"
    if sys.platform == "darwin"
    else Path.home() / ".config/JetBrains"
)


def file_name(project):
    """Air names the file after Java's String.hashCode of the project path, in hex."""
    code = 0
    units = project.encode("utf-16-be")
    for high, low in zip(units[::2], units[1::2]):
        code = (31 * code + (high << 8 | low)) & 0xFFFFFFFF
    return f"{code:x}.json"


def note_files(project, root):
    return sorted(root.glob(f"*/air/code-notes/{file_name(project)}"))


def list_notes(project, root=JETBRAINS):
    return [
        note
        for path in note_files(project, root)
        for note in json.loads(path.read_text(encoding="utf-8"))["findings"]
    ]


def delete_notes(project, ids, root=JETBRAINS):
    deleted = []
    for path in note_files(project, root):
        data = json.loads(path.read_text(encoding="utf-8"))
        if set(data) != {"version", "findings"} or not isinstance(data["version"], int):
            sys.exit(f"{path} has an unknown format; delete the notes in the IDE instead.")
        found = [note["id"] for note in data["findings"] if note["id"] in ids]
        if found:
            data["findings"] = [note for note in data["findings"] if note["id"] not in ids]
            data["version"] += 1  # Air raises this on every save
            replace(path, json.dumps(data, indent=2, ensure_ascii=False))
            deleted += found
    return deleted


def delete_at(project, file, line, root=JETBRAINS):
    """Deletes one note covering the line: the one on the fewest lines, then the newest."""

    def covers(anchor):
        return anchor.get("file") == file and anchor["startLine"] <= line <= anchor["endLine"]

    def length(note):
        return note["anchor"]["endLine"] - note["anchor"]["startLine"]

    covering = [note for note in list_notes(project, root) if covers(note["anchor"])]
    if not covering:
        return None
    covering.sort(key=lambda note: note["timestamp"], reverse=True)
    note = min(covering, key=length)
    delete_notes(project, [note["id"]], root)
    return note


def replace(path, text):
    """Swaps the file in one step, so the IDE never reads a half-written one."""
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=".air-notes-")
    with os.fdopen(handle, "w", encoding="utf-8") as file:
        file.write(text)
    os.chmod(temp, path.stat().st_mode)
    os.replace(temp, path)


def git_root():
    command = ["git", "rev-parse", "--show-toplevel"]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", help="folder open in the IDE (default: this git checkout)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    commands.add_parser("delete").add_argument("ids", nargs="+")
    at = commands.add_parser("delete-at", help="delete the note covering a line")
    at.add_argument("file", help="path relative to the project")
    at.add_argument("line", type=int, help="counted from 1")
    args = parser.parse_args()
    project = args.project or git_root()
    if args.command == "list":
        print(json.dumps(list_notes(project), indent=2, ensure_ascii=False))
    elif args.command == "delete-at":
        note = delete_at(project, args.file, args.line)
        if note is None:
            sys.exit(f"No Air note covers {args.file}:{args.line} in {project}")
        print(f"deleted the note at {args.file}:{args.line}: {note['text']}")
    else:
        print("deleted:", *delete_notes(project, args.ids))


if __name__ == "__main__":
    main()
