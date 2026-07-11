"""profiles.yaml の読み込み。"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

# パッケージ同梱の既定プロファイル（git / wheel インストールでも届く）
_PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_PROFILES_PATH = _PACKAGE_DIR / "profiles.yaml"


def models_dir() -> Path:
    """host_gguf_path の相対解決先。LOCAL_LLM_MODELS_DIR または ~/.local/share/local-llm-serve/models。"""
    env = os.environ.get("LOCAL_LLM_MODELS_DIR")
    if env:
        return Path(env).expanduser().resolve()
    return (Path.home() / ".local" / "share" / "local-llm-serve" / "models").resolve()


def resolve_profiles_path(path: Path | None = None) -> Path:
    if path is not None:
        return path
    env = os.environ.get("LOCAL_LLM_PROFILES")
    if env:
        return Path(env).expanduser().resolve()
    return DEFAULT_PROFILES_PATH


def load_profiles(path: Path | None = None) -> dict[str, Any]:
    p = resolve_profiles_path(path)
    if not p.is_file():
        raise FileNotFoundError(f"プロファイル YAML がありません: {p}")
    raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    profiles = raw.get("profiles")
    if not isinstance(profiles, dict):
        raise ValueError(f"プロファイル YAML に 'profiles' がありません: {p}")
    return profiles


def get_profile(profiles: dict[str, Any], name: str) -> dict[str, Any]:
    prof = profiles.get(name)
    if not isinstance(prof, dict):
        raise KeyError(name)
    return prof
