# Installed by setup.zsh. WORK_MACHINE=1 skips the work_machine-guarded apps.

work_machine = ENV["HOMEBREW_WORK_MACHINE"] == "1"

# Take over apps already installed by hand instead of failing on them
cask_args adopt: true

# CLI
brew "git"
brew "wget"
brew "cmake"
brew "thefuck"
brew "the_silver_searcher"
brew "ripgrep"
brew "tmux"
brew "openssl@3"
brew "pyenv"
brew "pyenv-virtualenv"
brew "gh"
brew "jq"
brew "glow"
brew "hunk"
brew "herdr"
brew "tuicr"
brew "pre-commit"
brew "rustup"
brew "git-filter-repo"
brew "watchman"
brew "ykman"
brew "pinentry-mac"
brew "mas"

# Coding agents (Claude Code uses its native installer in setup.zsh, which auto-updates)
cask "codex"

# Apps
cask "alfred"
cask "readdle-spark"
cask "iterm2"
cask "arc"
cask "thebrowsercompany-dia"
cask "google-chrome"
cask "rectangle"
cask "caffeine"
cask "flux-app"
cask "scroll-reverser"
cask "fantastical"
cask "spotify"
cask "jetbrains-toolbox"
cask "macvim-app"
cask "postman"
cask "cyberduck"
cask "docker-desktop"
cask "gpg-suite"
cask "yubico-authenticator"
cask "logi-options+"
cask "wispr-flow"
cask "ledger-wallet"
cask "chatgpt"

# Mac App Store (sign in to the App Store first)
mas "Amphetamine", id: 937984704 # can stay awake with the lid closed

# Blocked on work machines, or installed and managed there by other means.
unless work_machine
  cask "1password"
  cask "claude"
  cask "slack"
  cask "zoom"
  cask "notion"
  cask "discord"
  cask "dropbox"
end
