"""Keep test Git commands inside the disposable checkout even under a Git hook."""

import os
import subprocess
from pathlib import Path


def fixture_env(**extra):
    return {
        **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        # Git also reads system and XDG attributes independently of gitconfig.
        "GIT_ATTR_NOSYSTEM": "1",
        "XDG_CONFIG_HOME": os.devnull,
        **extra,
    }


def fixture_git(repo, *args):
    root = Path(repo).resolve(strict=True)
    metadata = root / ".git"
    if not metadata.is_dir() or metadata.is_symlink():
        raise ValueError("Expected a standalone fixture repository")
    env = fixture_env()
    actual = subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"], cwd=root, env=env, encoding="utf-8"
    )
    if Path(actual.strip()).resolve() != root:
        raise ValueError("Unexpected fixture worktree")
    return subprocess.check_output(
        ["git", *args], cwd=root, env=env, stderr=subprocess.PIPE
    )
