#!/bin/zsh
# Merge tools/<IDE>.xml into the External Tools of every installed version of that IDE. Re-runnable.
# Tools added by hand stay; a file about to change is copied to ~/.dotfiles-backup/<timestamp>/ first.

set -e
cd "${0:A:h}"
settings=~/Library/Application\ Support/JetBrains
backup=~/.dotfiles-backup/`date +%Y%m%d-%H%M%S`

for source in tools/*.xml; do
  ide=${source:t:r}
  versions=("$settings"/$ide<->.<->(N/))
  (( $#versions )) || echo "no $ide settings yet; start it once, then run jetbrains/install.zsh"
  for version in $versions; do
    target="$version/tools/External Tools.xml"
    pyenv exec python merge_tools.py $source "$target" "$backup${target#$HOME}"
  done
done
