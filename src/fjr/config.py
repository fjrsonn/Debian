"""Paths and simple .env configuration, implemented with the standard library."""
from __future__ import annotations

import os
from pathlib import Path


def data_dir() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "fjr"


def config_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "fjr"


def env_file() -> Path:
    return config_dir() / ".env"


def load_env() -> None:
    path = env_file()
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip("\"'")
        if key and key not in os.environ:
            os.environ[key] = value


def ensure_user_dirs() -> None:
    config_dir().mkdir(parents=True, exist_ok=True)
    (data_dir() / "history").mkdir(parents=True, exist_ok=True)
    (data_dir() / "workspaces").mkdir(parents=True, exist_ok=True)
    config_dir().chmod(0o700)
    (data_dir()).chmod(0o700)
    (data_dir() / "history").chmod(0o700)
    (data_dir() / "workspaces").chmod(0o700)
