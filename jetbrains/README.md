# JetBrains External Tools

`tools/<IDE>.xml` holds the External Tools for one IDE, named like its settings folder without the
version (`RustRover`, `PyCharm`, `WebStorm`). `install.zsh`, which `setup.zsh` runs, merges each
into every installed version of that IDE. To give another IDE tools, add its file.

- Tools are merged, not linked: the IDE keeps all tools of a group in one file and rewrites it from
  memory when any of them changes in Settings.
- Installed tools get "(managed by dotfiles)" at the end of their description. Only those are
  updated or removed, so change them here rather than in the IDE.
- The IDE reads the file only at startup. Restart it after installing, before changing any External
  Tool in Settings, which would write the old list back.
- After an upgrade to a new version, run `install.zsh` again if the tools did not come along.
- The action ID, for `ideavimrc` or a keymap, is `Tool_External Tools_<tool name>`.
