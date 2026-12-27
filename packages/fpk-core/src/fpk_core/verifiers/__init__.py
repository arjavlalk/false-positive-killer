"""Registered deterministic RuleVerifier plugins."""

from __future__ import annotations

from fpk_core.verifiers.base import RuleVerifier
from fpk_core.verifiers.command_exec import CommandExecVerifier
from fpk_core.verifiers.path_traversal import PathTraversalVerifier
from fpk_core.verifiers.sql_injection import SqlInjectionVerifier
from fpk_core.verifiers.unsafe_yaml import UnsafeYamlDeserializationVerifier


def get_default_verifiers() -> list[RuleVerifier]:
    """Return built-in pure-AST deterministic rule verifiers."""
    return [
        SqlInjectionVerifier(),
        CommandExecVerifier(),
        PathTraversalVerifier(),
        UnsafeYamlDeserializationVerifier(),
    ]


__all__ = [
    "CommandExecVerifier",
    "PathTraversalVerifier",
    "RuleVerifier",
    "SqlInjectionVerifier",
    "UnsafeYamlDeserializationVerifier",
    "get_default_verifiers",
]
