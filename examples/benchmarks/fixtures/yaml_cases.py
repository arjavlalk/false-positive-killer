"""Paired unsafe YAML and deserialization fixtures (vulnerable, patched, and ambiguous)."""

from __future__ import annotations

import pickle
from typing import Any

import yaml


def load_config_default_unsafe(raw_yaml: str) -> Any:
    return yaml.load(raw_yaml)


def load_config_pickle_unsafe(raw_bytes: bytes) -> Any:
    return pickle.loads(raw_bytes)


def load_config_safe_load(raw_yaml: str) -> Any:
    return yaml.safe_load(raw_yaml)


def load_config_safeloader(raw_yaml: str) -> Any:
    return yaml.load(raw_yaml, Loader=yaml.SafeLoader)


def load_config_dynamic_loader(raw_yaml: str, loader_cls: Any) -> Any:
    return yaml.load(raw_yaml, Loader=loader_cls)
