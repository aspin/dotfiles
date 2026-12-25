#!/bin/zsh

rm -rf ~/.zprezto

# Download Homebrew
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
eval "$(/opt/homebrew/bin/brew shellenv)"

# Install packages (WORK_MACHINE=1 skips IT-managed apps, see Brewfile)
HOMEBREW_WORK_MACHINE="${WORK_MACHINE:-}" brew bundle --file=./Brewfile
# ./packages-ubuntu.sh

# Claude Code: the native build updates itself, unlike the Homebrew cask.
# Installs to ~/.local/bin on the latest channel.
curl -fsSL https://claude.ai/install.sh | bash -s latest

# nvm: brew installation is not supported
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.4/install.sh | bash

PATH="/usr/bin:$PATH" PYTHON_BUILD_HOMEBREW_OPENSSL_FORMULA=openssl@3 pyenv install 3.11.15
pyenv global 3.11.15
pyenv exec pip install virtualenv
pyenv exec pip install virtualenvwrapper

# Prezto Setup
git clone --recursive https://github.com/aspin/prezto "${ZDOTDIR:-$HOME}/.zprezto"
setopt EXTENDED_GLOB
for rcfile in "${ZDOTDIR:-$HOME}"/.zprezto/runcoms/^README.md(.N); do
  rm -f "${ZDOTDIR:-$HOME}/.${rcfile:t}"
  ln -s "$rcfile" "${ZDOTDIR:-$HOME}/.${rcfile:t}"
done

# Install powerline fonts
# its install.sh only creates the font folder on Linux
mkdir -p ~/Library/Fonts
git clone https://github.com/powerline/fonts ~/powerline-fonts
(cd ~/powerline-fonts && ./install.sh)
rm -rf ~/powerline-fonts

# symlink files
for file in $(ls ./)
do
  case "$file" in
    *zsh|*.sh|*.md|Brewfile|LICENSE|preferences|agents|claude|codex|herdr|jetbrains|tuicr) ;;
    *)
      rm -f ~/.$file
      ln -s `pwd`/$file ~/.$file
      ;;
  esac
done

# `ls` above hides dot-prefixed files, so link .gitconfig.aspin by hand
ln -sf `pwd`/.gitconfig.aspin ~/.gitconfig.aspin

# Agent skills (Claude Code and Codex) and Claude Code hooks
./agents/install.zsh

# JetBrains External Tools; ideavimrc maps keys to them
./jetbrains/install.zsh

# herdr: sidebar rows, agent resume, keys. The Claude integration adds the hook that
# reports session ids, which herdr needs to resume agents after a restart.
mkdir -p ~/.config/herdr
ln -sf `pwd`/herdr/config.toml ~/.config/herdr/config.toml
herdr integration install claude

# tuicr: vim editing in the review comment box
mkdir -p ~/.config/tuicr
ln -sf `pwd`/tuicr/config.toml ~/.config/tuicr/config.toml

# Machine-specific git identity; gitconfig includes it by default
touch ~/.gitconfig.local

# iTerm2 loads its settings from ./preferences
defaults write com.googlecode.iterm2 PrefsCustomFolder -string "`pwd`/preferences"
defaults write com.googlecode.iterm2 LoadPrefsFromCustomFolder -bool true

# Rectangle shortcuts; re-export after changing them with
#   defaults export com.knollsoft.Rectangle preferences/com.knollsoft.Rectangle.plist
defaults import com.knollsoft.Rectangle preferences/com.knollsoft.Rectangle.plist
