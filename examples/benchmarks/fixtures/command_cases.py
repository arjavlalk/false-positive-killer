"""Paired command execution fixtures (vulnerable, patched, and ambiguous)."""

from __future__ import annotations

import os
import subprocess
from typing import Any


def run_archive_shell_true(folder: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(f"tar -czf out.tar.gz {folder}", shell=True, check=True, text=True)


def run_os_system_dynamic(host: str) -> int:
    return os.system("ping -c 1 " + host)


def run_git_list_safe(repo_dir: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", repo_dir, "status", "--short"], shell=False, check=True, text=True
    )


def run_uname_constant_safe() -> bytes:
    return subprocess.check_output(["uname", "-a"])


def run_kwargs_ambiguous(cmd_args: list[str], extra_opts: dict[str, Any]) -> Any:
    return subprocess.run(cmd_args, **extra_opts)
