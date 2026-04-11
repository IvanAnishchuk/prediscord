"""Tests for prediscord."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

import prediscord

runner = CliRunner()


def test_version_attribute() -> None:
    assert prediscord.__version__ == "0.0.1"


def test_app_has_commands() -> None:
    command_names = [cmd.callback.__name__ for cmd in prediscord.app.registered_commands]
    assert "check" in command_names
    assert "cache" in command_names
    assert "launch" in command_names
    assert "version" in command_names


def test_get_bootstrap_modules_missing() -> None:
    with patch.object(prediscord, "BOOTSTRAP_MANIFEST", Path("/nonexistent/path")):
        assert prediscord.get_bootstrap_modules() == {}


def test_get_installed_modules_missing(tmp_path: Path) -> None:
    with patch.object(prediscord, "CONFIG_DIR", tmp_path):
        assert prediscord.get_installed_modules("0.0.999") == {}


def test_get_installed_modules_reads_json(tmp_path: Path) -> None:
    modules_dir = tmp_path / "0.0.999" / "modules"
    modules_dir.mkdir(parents=True)
    installed = {"discord_voice": {"installedVersion": 1}}
    (modules_dir / "installed.json").write_text(json.dumps(installed))

    with patch.object(prediscord, "CONFIG_DIR", tmp_path):
        result = prediscord.get_installed_modules("0.0.999")
    assert result == {"discord_voice": 1}


def test_install_module(tmp_path: Path) -> None:
    import zipfile

    modules_dir = tmp_path / "modules"
    modules_dir.mkdir()
    zip_path = tmp_path / "test_mod-1.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("index.js", "module.exports = {};")

    prediscord.install_module(zip_path, modules_dir, "test_mod", 1)

    assert (modules_dir / "test_mod" / "index.js").exists()
    data = json.loads((modules_dir / "installed.json").read_text())
    assert data["test_mod"]["installedVersion"] == 1


def test_install_module_appends(tmp_path: Path) -> None:
    import zipfile

    modules_dir = tmp_path / "modules"
    modules_dir.mkdir()
    (modules_dir / "installed.json").write_text(json.dumps({"existing": {"installedVersion": 1}}))
    zip_path = tmp_path / "new_mod-1.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("lib.so", b"\x00")

    prediscord.install_module(zip_path, modules_dir, "new_mod", 1)

    data = json.loads((modules_dir / "installed.json").read_text())
    assert data["existing"]["installedVersion"] == 1
    assert data["new_mod"]["installedVersion"] == 1


def test_modules_needing_update_core_only() -> None:
    with (
        patch.object(
            prediscord,
            "get_module_versions",
            return_value={
                "discord_voice": 2,
                "discord_krisp": 2,
            },
        ),
        patch.object(
            prediscord,
            "get_installed_modules",
            return_value={
                "discord_voice": 1,
            },
        ),
        patch.object(
            prediscord,
            "get_bootstrap_modules",
            return_value={
                "discord_voice": 0,
            },
        ),
    ):
        result = prediscord.modules_needing_update("0.0.132")
    assert "discord_voice" in result
    assert "discord_krisp" not in result


def test_modules_needing_update_all() -> None:
    with (
        patch.object(
            prediscord,
            "get_module_versions",
            return_value={
                "discord_voice": 2,
                "discord_krisp": 2,
            },
        ),
        patch.object(
            prediscord,
            "get_installed_modules",
            return_value={
                "discord_voice": 1,
            },
        ),
        patch.object(
            prediscord,
            "get_bootstrap_modules",
            return_value={
                "discord_voice": 0,
            },
        ),
    ):
        result = prediscord.modules_needing_update("0.0.132", all_modules=True)
    assert "discord_voice" in result
    assert "discord_krisp" in result


def test_modules_needing_update_order() -> None:
    with (
        patch.object(
            prediscord,
            "get_module_versions",
            return_value={
                "discord_krisp": 1,
                "discord_voice": 1,
                "discord_rpc": 1,
            },
        ),
        patch.object(prediscord, "get_installed_modules", return_value={}),
        patch.object(
            prediscord,
            "get_bootstrap_modules",
            return_value={
                "discord_voice": 0,
            },
        ),
    ):
        result = prediscord.modules_needing_update("0.0.132", all_modules=True)
    keys = list(result.keys())
    assert keys.index("discord_voice") < keys.index("discord_krisp")
    assert keys.index("discord_voice") < keys.index("discord_rpc")


def test_version_command() -> None:
    with patch.object(prediscord, "get_latest_version", return_value="0.0.132"):
        result = runner.invoke(prediscord.app, ["version"])
    assert result.exit_code == 0
    assert "0.0.132" in result.output


def test_check_command_up_to_date() -> None:
    with (
        patch.object(prediscord, "resolve_version", return_value=("0.0.132", "0.0.132")),
        patch.object(
            prediscord,
            "get_module_versions",
            return_value={
                "discord_voice": 1,
            },
        ),
        patch.object(
            prediscord,
            "get_installed_modules",
            return_value={
                "discord_voice": 1,
            },
        ),
        patch.object(
            prediscord,
            "get_bootstrap_modules",
            return_value={
                "discord_voice": 0,
            },
        ),
    ):
        result = runner.invoke(prediscord.app, ["check"])
    assert result.exit_code == 0
    assert "ok" in result.output


@pytest.mark.parametrize("flag", ["--all", "--install"])
def test_cache_no_updates(flag: str) -> None:
    with (
        patch.object(prediscord, "resolve_version", return_value=("0.0.132", "0.0.132")),
        patch.object(prediscord, "modules_needing_update", return_value={}),
    ):
        result = runner.invoke(prediscord.app, ["cache", flag])
    assert result.exit_code == 0
    assert "up to date" in result.output
