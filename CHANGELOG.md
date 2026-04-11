# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.0.1] - 2026-04-11

### Added

- `check` command: show module status table, detect new host versions
- `cache` command: download module zips with progress bars
- `--install` flag: extract modules and write `installed.json` so Discord
  skips its own download/install phase entirely
- `--all` flag: include optional modules (krisp, rpc, game_utils, etc)
- `launch` command: cache then exec Discord
- `version` command: print latest Discord stable version from the API
- XDG_CONFIG_HOME support with ~/.config fallback

[Unreleased]: https://github.com/IvanAnishchuk/prediscord/compare/v0.0.1...HEAD
[0.0.1]: https://github.com/IvanAnishchuk/prediscord/releases/tag/v0.0.1
