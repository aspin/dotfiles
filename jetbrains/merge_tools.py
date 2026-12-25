"""Merges a tool set from this repo into an IDE's External Tools.xml, keeping tools added by hand."""

import os
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# Kept in the description because the IDE drops attributes it does not know when it saves the file
MARKER = " (managed by dotfiles)"


def is_managed(tool):
    return tool.get("description", "").endswith(MARKER)


def merge(existing, source):
    """Updates the tools installed earlier in place, drops those gone from source, adds the rest."""
    ours = {tool.get("name"): tool for tool in source}
    for tool in ours.values():
        tool.set("description", tool.get("description", "") + MARKER)
    merged = []
    for tool in existing:
        name = tool.get("name")
        if not is_managed(tool):
            merged.append(tool)
            if ours.pop(name, None) is not None:
                print(f"skipped {name}: a tool added by hand has that name")
        elif name in ours:
            merged.append(ours.pop(name))
    existing[:] = merged + list(ours.values())


def canonical(root):
    return ET.canonicalize(ET.tostring(root, encoding="unicode"), strip_text=True)


def install(source, target, backup):
    """Returns whether the target changed."""
    new = ET.parse(source).getroot()
    if target.exists():
        root = ET.parse(target).getroot()
        before = canonical(root)
    else:
        root = ET.Element(new.tag, new.attrib)
        before = None
    merge(root, new)
    if canonical(root) == before:
        return False
    if target.exists():
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup)
    target.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(root)
    temp = target.with_name(".External Tools.tmp")
    temp.write_text(ET.tostring(root, encoding="unicode") + "\n", encoding="utf-8")
    os.replace(temp, target)
    return True


if __name__ == "__main__":
    source, target, backup = map(Path, sys.argv[1:])
    if install(source, target, backup):
        print(f"updated {target}; restart {source.stem} to load it")
