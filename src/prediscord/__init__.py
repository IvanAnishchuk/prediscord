"""Pre-cache Discord module updates so startup is instant."""

from __future__ import annotations

__version__ = "0.0.1"

import json
import os
import zipfile
from pathlib import Path
from typing import Annotated

import httpx
import typer
from rich.console import Console
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    TextColumn,
    TransferSpeedColumn,
)
from rich.table import Table

app = typer.Typer(help="Pre-cache Discord module updates.")
console = Console()

API_BASE = "https://discord.com/api"
UPDATE_URL = f"{API_BASE}/updates/stable"
VERSIONS_URL = f"{API_BASE}/modules/stable/versions.json"
MODULE_URL = f"{API_BASE}/modules/stable"
CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "discord"
BOOTSTRAP_MANIFEST = Path("/opt/discord/resources/bootstrap/manifest.json")


def get_local_version() -> str | None:
    """Find the highest version directory in ~/.config/discord/."""
    candidates = sorted(
        (d for d in CONFIG_DIR.iterdir() if d.is_dir() and d.name.startswith("0.0.")),
        key=lambda p: int(p.name.rsplit(".", 1)[-1]),
        reverse=True,
    )
    return candidates[0].name if candidates else None


def get_latest_version() -> str:
    """Get the latest stable version from Discord's update API."""
    r = httpx.get(UPDATE_URL, params={"platform": "linux", "version": "0.0.0"})
    r.raise_for_status()
    return r.json()["name"]


def get_module_versions(host_version: str) -> dict[str, int]:
    r = httpx.get(
        VERSIONS_URL,
        params={"host_version": host_version, "platform": "linux"},
    )
    r.raise_for_status()
    return r.json()


def get_installed_modules(host_version: str) -> dict[str, int]:
    installed_path = CONFIG_DIR / host_version / "modules" / "installed.json"
    if installed_path.exists():
        data = json.loads(installed_path.read_text())
        return {k: v["installedVersion"] for k, v in data.items()}
    return {}


def get_bootstrap_modules() -> dict[str, int]:
    if BOOTSTRAP_MANIFEST.exists():
        return json.loads(BOOTSTRAP_MANIFEST.read_text())
    return {}


def modules_needing_update(
    host_version: str,
    *,
    all_modules: bool = False,
) -> dict[str, int]:
    """Return modules that need downloading."""
    remote = get_module_versions(host_version)
    installed = get_installed_modules(host_version)
    bootstrap = get_bootstrap_modules()

    core: dict[str, int] = {}
    optional: dict[str, int] = {}
    for module, remote_ver in remote.items():
        local_ver = installed.get(module, bootstrap.get(module, -1))
        if remote_ver > local_ver:
            if module in bootstrap:
                core[module] = remote_ver
            elif all_modules:
                optional[module] = remote_ver

    return {**core, **optional}


def download_module(
    client: httpx.Client,
    host_version: str,
    module: str,
    version: int,
    dest: Path,
    progress: Progress,
) -> None:
    filename = f"{module}-{version}.zip"
    target = dest / filename
    if target.exists():
        console.print(f"  [dim]{module}@{version} already cached[/dim]")
        return

    url = f"{MODULE_URL}/{module}/{version}"
    with client.stream(
        "GET",
        url,
        params={"platform": "linux", "host_version": host_version},
    ) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0))
        task = progress.add_task(module, total=total)
        tmp = target.with_suffix(".tmp")
        with tmp.open("wb") as f:
            for chunk in r.iter_bytes(8192):
                f.write(chunk)
                progress.advance(task, len(chunk))
        tmp.rename(target)


def install_module(zip_path: Path, modules_dir: Path, module: str, version: int) -> None:
    """Extract a module zip and update installed.json."""
    target_dir = modules_dir / module
    target_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(target_dir)

    installed_path = modules_dir / "installed.json"
    data = json.loads(installed_path.read_text()) if installed_path.exists() else {}
    data[module] = {"installedVersion": version}
    installed_path.write_text(json.dumps(data, indent=2))


def resolve_version() -> tuple[str, str | None]:
    """Return (latest_version, local_version)."""
    local = get_local_version()
    latest = get_latest_version()
    return latest, local


VersionOpt = Annotated[
    str,
    typer.Option(help="Host version (e.g. 0.0.132). Auto-detected if omitted."),
]
AllOpt = Annotated[
    bool,
    typer.Option("--all", help="Include optional modules (krisp, rpc, etc)."),
]
InstallOpt = Annotated[
    bool,
    typer.Option(
        "--install",
        help="Also extract modules so Discord skips the install step.",
    ),
]


@app.command()
def cache(
    version: VersionOpt = "",
    all_modules: AllOpt = False,
    install: InstallOpt = False,
) -> None:
    """Download pending module updates into Discord's cache."""
    if version:
        target, local = version, get_local_version()
    else:
        target, local = resolve_version()

    if target != local:
        console.print(f"[bold yellow]New version:[/bold yellow] {local} -> {target}")
    else:
        console.print(f"[bold]Host version:[/bold] {target}")

    to_download = modules_needing_update(target, all_modules=all_modules)
    if not to_download:
        console.print("[green]All modules are up to date.[/green]")
        return

    console.print(f"[bold]{len(to_download)}[/bold] module(s) to pre-cache for {target}")

    modules_dir = CONFIG_DIR / target / "modules"
    pending_dir = modules_dir / "pending"
    pending_dir.mkdir(parents=True, exist_ok=True)

    with (
        httpx.Client(timeout=60, follow_redirects=True) as client,
        Progress(
            TextColumn("[bold blue]{task.description}"),
            BarColumn(),
            DownloadColumn(),
            TransferSpeedColumn(),
            console=console,
        ) as progress,
    ):
        for module, ver in to_download.items():
            download_module(client, target, module, ver, pending_dir, progress)

    if install:
        console.print("[bold]Installing modules...[/bold]")
        for module, ver in to_download.items():
            zip_path = pending_dir / f"{module}-{ver}.zip"
            if zip_path.exists():
                install_module(zip_path, modules_dir, module, ver)
                console.print(f"  [green]{module}@{ver}[/green]")

    console.print("[green]Done.[/green]")


@app.command()
def check(version: VersionOpt = "", all_modules: AllOpt = False) -> None:
    """Check for available updates without downloading."""
    if version:
        target, local = version, get_local_version()
    else:
        target, local = resolve_version()

    if target != local:
        console.print(f"[bold yellow]Update available:[/bold yellow] {local} -> {target}")

    remote = get_module_versions(target)
    installed = get_installed_modules(target)
    bootstrap = get_bootstrap_modules()

    table = Table(title=f"Modules for {target}")
    table.add_column("Module")
    table.add_column("Local", justify="right")
    table.add_column("Remote", justify="right")
    table.add_column("Status")

    for module, remote_ver in sorted(remote.items()):
        local_ver = installed.get(module, bootstrap.get(module, -1))
        is_core = module in bootstrap
        if not all_modules and not is_core:
            continue
        status = "[yellow]pending[/yellow]" if remote_ver > local_ver else "[green]ok[/green]"
        table.add_row(
            f"{'*' if is_core else ' '}{module}",
            str(local_ver),
            str(remote_ver),
            status,
        )

    console.print(table)


_extra_args_default = typer.Argument(None, help="Extra args for Discord")


@app.command()
def launch(
    extra_args: list[str] = _extra_args_default,
    all_modules: AllOpt = False,
    install: InstallOpt = False,
) -> None:
    """Pre-cache modules then launch Discord."""
    target, _local = resolve_version()
    to_download = modules_needing_update(target, all_modules=all_modules)
    if to_download:
        cache(version=target, all_modules=all_modules, install=install)
    else:
        console.print("[green]Modules up to date.[/green]")
    cmd = ["/usr/bin/discord", *(extra_args or [])]
    console.print(f"[bold]Launching:[/bold] {' '.join(cmd)}")
    os.execvp(cmd[0], cmd)  # noqa: S606 -- intentional exec to replace process


@app.command()
def version() -> None:
    """Print the latest Discord stable version from the API."""
    console.print(get_latest_version())


if __name__ == "__main__":
    app()
