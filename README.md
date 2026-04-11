# prediscord

Pre-cache Discord module updates so startup is instant.

Discord on Linux downloads and installs ~6 native modules on every cold
start (voice, spellcheck, etc). On a slow connection this blocks the
splash screen for 30-60 seconds. **prediscord** fetches those modules
ahead of time and writes `installed.json` so Discord finds everything
ready and skips straight to launch.

## Install

```
uv tool install git+https://github.com/IvanAnishchuk/prediscord
```

Or run directly from the repo:

```
git clone https://github.com/IvanAnishchuk/prediscord.git
cd prediscord
uv run prediscord check
```

## Usage

### Check what needs updating

```
$ prediscord check
                Modules for 0.0.132
┏━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━┳━━━━━━━━━┓
┃ Module                ┃ Local ┃ Remote ┃ Status  ┃
┡━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━╇━━━━━━━━━┩
│ *discord_desktop_core │     0 │      1 │ pending │
│ *discord_erlpack      │     0 │      1 │ pending │
│ *discord_spellcheck   │     0 │      1 │ pending │
│ *discord_utils        │     0 │      1 │ pending │
│ *discord_voice        │     0 │      1 │ pending │
│ *discord_zstd         │     0 │      1 │ pending │
└───────────────────────┴───────┴────────┴─────────┘
```

Include optional modules (krisp, rpc, game_utils, etc):

```
$ prediscord check --all
```

### Get the latest Discord version

```
$ prediscord version
0.0.132
```

### Pre-cache and install modules

Download and extract all core modules so Discord starts instantly:

```
$ prediscord cache --install
Host version: 0.0.132
6 module(s) to pre-cache for 0.0.132
discord_desktop_core ━━━━━━━━━━━━━━━━━━━━━━━ 2.3/2.3 MB 2.6 MB/s
discord_erlpack      ━━━━━━━━━━━━━━━━━━━━━━━ 2.3/2.3 MB 2.3 MB/s
discord_spellcheck   ━━━━━━━━━━━━━━━━━━━━━━━ 10.1/10.1 MB 1.8 MB/s
discord_utils        ━━━━━━━━━━━━━━━━━━━━━━━ 5.6/5.6 MB 1.3 MB/s
discord_voice        ━━━━━━━━━━━━━━━━━━━━━━━ 39.4/39.4 MB 1.3 MB/s
discord_zstd         ━━━━━━━━━━━━━━━━━━━━━━━ 379.6/379.6 kB 992.3 kB/s
Installing modules...
  discord_desktop_core@1
  discord_erlpack@1
  discord_spellcheck@1
  discord_utils@1
  discord_voice@1
  discord_zstd@1
Done.
```

Include everything (adds ~45 MB for krisp noise cancellation, etc):

```
$ prediscord cache --all --install
```

### Cache and launch in one step

```
$ prediscord launch --install
```

## How it works

Discord's Electron app does this on startup:

1. Tries to install modules from `/opt/discord/resources/bootstrap/*.zip`
   (missing on Gentoo/Arch -- the package doesn't ship them)
2. Checks `~/.config/discord/<version>/modules/installed.json`
3. If modules are outdated, downloads zips from `discord.com/api/modules/stable/`
4. Extracts them and updates `installed.json`

**prediscord** does steps 3-4 ahead of time. When Discord starts and
finds `installed.json` already has the right versions with extracted
module directories, it prints `No updates to install` and goes straight
to the main window.

### Measured improvement

| Scenario | `bootstrap-startupdate-duration` |
|----------|--------------------------------:|
| Without prediscord | ~45,000 ms |
| With `prediscord cache --install` | ~580 ms |

## Commands

| Command | Description |
|---------|-------------|
| `check` | Show module status table, detect new host versions |
| `cache` | Download module zips with progress bars |
| `launch` | Cache then exec Discord |
| `version` | Print latest Discord stable version from the API |

## Options

| Flag | Description |
|------|-------------|
| `--version TEXT` | Target a specific host version (auto-detected by default) |
| `--all` | Include optional modules (krisp, rpc, game_utils, etc) |
| `--install` | Extract zips and write `installed.json` (recommended) |

## Development

```sh
git clone https://github.com/IvanAnishchuk/prediscord.git
cd prediscord
uv sync --dev
uv run pre-commit install --install-hooks
uv run pre-commit install --hook-type commit-msg
uv run pre-commit install --hook-type pre-push
uv run pytest          # run tests
uv run ruff check src/ # lint
uv run ty check src/   # type check
```

## License

[CC0 1.0 Universal](LICENSE.md) -- public domain dedication.
